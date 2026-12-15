"""Standalone intake and report views (PRODUCT-INTEL.1B, extended 4B, 4C-C, 4D-C-SEC, PILOT-RELEASE-1).

PRODUCT-INTEL.4D-C-SEC adds vendor_commercial_access_allowed boolean to the
research detail context, evaluated server-side from REMOTE_ADDR-only policy.

Two views, and between them the whole browser workflow:

```text
GET  /research/new      the form (with optional MPN/description prefill from query)
POST /research/new      -> ResearchRequest -> ResearchRun (CREATED) -> execute -> redirect
GET  /research/<uuid>   the durable report (with optional price snapshot, 4B)
POST /research/<uuid>/retry  create a new run from a FAILED run and execute it
```

Query flags used for transient error notices:
- ?start_error=1  — execution could not be started (run remains CREATED)
- ?retry_error=1  — retry could not be started (old run is shown)
"""

from logging import getLogger

import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone as dj_timezone
from django.views.decorators.http import require_POST
import logging

logger = logging.getLogger(__name__)


from product_intelligence.execution import (
    ComparableResearchExecutionError,
    ExecutionError,
    VendorRefreshExecutionError,
    execute_claimed_vendor_refresh_with_default_providers,
    execute_comparable_research_with_default_providers,
    execute_research_run,
    replay_compact_quote_projection,
    replay_public_compact_quote_projection,
)
from product_intelligence.runs import (
    ClaimExecutionFailed,
    ComparableResearchClaimError,
    ComparableResearchTriggerError,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    SemanticEvaluationSurfaceError,
    V2ReviewPriceAuthorityError,
    VendorRefreshExecution,
    VendorRefreshState,
    VendorRefreshTriggerDecision,
    VendorRefreshTriggerSource,
    derive_semantic_evaluation_surface,
    derive_v2_review_price_partitions,
    retry_run,
    trigger_and_claim_vendor_refresh,
    trigger_comparable_research,
    v2_candidate_structurally_binds,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    ComparableResearchExecution,
    ComparableResearchState,
    PriceIntelligenceSnapshot,
    ResearchMicronAliasSnapshot,
    ResearchRun,
)

from product_intelligence.web.commercial_access import vendor_price_access_allowed

from .forms import ResearchRequestForm
from .presentation import (
    ExclusionCrossReference,
    _DisplayExclusion,
    build_report_presentation,
    build_semantic_evaluation_presentation,
    build_variant_offer_presentations,
)
from product_intelligence.research.aggregation import (
    PriceAggregationResult,
    ReviewedListingOrigin,
)
from product_intelligence.research.price_result_codec import (
    PriceResultCodecError,
    decode_price_aggregation_result,
)
from product_intelligence.research.semantic_v2_price_authority import (
    aggregate_reviewed_listing_prices_v2,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2ReviewAdmissionDecodeError,
    decode_v2_review_admission_record,
)
from product_intelligence.research.comparable_result_codec import (
    ComparableResultCodecError,
    decode_comparable_result,
)
from product_intelligence.research.compact_quote import (
    CompactQuoteProjectionError,
)
from product_intelligence.research.commercial_supplement_codec import (
    SupplementCodecError,
    decode_research_supplement_result,
)
from product_intelligence.research.fx_codec import FxCodecError
from product_intelligence.research.micron_alias_codec import (
    MicronAliasCodecError,
    decode_micron_alias_snapshot,
)
from .comparable_presentation import (
    build_comparable_result_presentation,
)
from .compact_quote_presentation import (
    build_compact_quote_presentation,
)
from .micron_alias_presentation import (
    build_micron_alias_presentation,
)
from .vendor_status_presentation import (
    build_vendor_api_status_presentation,
)
from .vendor_refresh_presentation import (
    build_vendor_refresh_presentation,
)

# VENDOR-REFRESH-WEB: the bounded recorded operator for a browser
# trigger. The pilot has no application authentication (8C remains
# deferred), so no actor identity exists to record: the operator is
# the bounded trigger-surface literal, never a claim of who clicked
# (the DESIGN2 4.5 convention: operator is self-reported provenance,
# NOT authentication). The trigger source is the bounded WEB_UI
# vocabulary member (a web trigger is never mislabeled as
# MANAGEMENT_COMMAND).
_WEB_REFRESH_OPERATOR = "web"

# VENDOR-REFRESH-WEB: the persisted post-claim defect reasons — a
# web-invoked executor failure carrying one of these means the child
# was durably FAILED by the single bounded fail write (the same
# mapping the command uses).
_VENDOR_REFRESH_PERSISTED_FAILURE_REASONS = frozenset(
    {
        "MPN_BINDING_VIOLATION",
        "VENDOR_LOOKUP_CONFIG_MISSING",
        "MPN_QUERY_NORMALIZATION_MISMATCH",
        "RESULT_ENCODING_FAILED",
        "INTERNAL_ERROR",
    }
)

# VENDOR-REFRESH-WEB: the bounded transient notice STATES the
# ?vendor_refresh= query flag may carry (client-supplied CANDIDATES).
# VENDOR-REFRESH-WEB FU1 (F1): a candidate renders only when the ACTUAL
# persisted refresh state of the parent backs it — see
# ``_backed_vendor_refresh_notice``. An arbitrary GET flag never creates
# a success, failure, or in-progress claim. Only fixed vocabulary
# members are considered; each renders a bounded fixed line; the flag
# never carries vendor data.
_VENDOR_REFRESH_NOTICE_STATES = frozenset(
    {
        "completed",
        "failed",
        "in_progress",
        "cooldown",
        "not_eligible",
        "error",
    }
)

# VENDOR-REFRESH-WEB FU1 (F1): the transient cooldown notice mirrors the
# shared decision service's five-minute repeat safeguard window (STRICT
# ``< 300 s`` over the latest terminal child's ``finished_at`` — the same
# persisted fact the service's [c]/[D2] step uses, in the same
# ``finished_at DESC, id DESC`` order). This constant backs the NOTICE
# claim only; the safeguard itself remains in the shared service
# (unchanged).
_VENDOR_REFRESH_COOLDOWN_NOTICE_SECONDS = 300


def _decode_refresh_payload(payload):
    """Decode one persisted refresh payload with the frozen supplement
    codec (the view's ALLOWED branch is the sole decoder for this
    phase). Returns ``(decoded, unreadable)``: ``unreadable`` is True
    for any payload that did not pass the frozen codec (non-dict or
    codec error) — fail-closed; no numeric fabrication, ever."""
    if not isinstance(payload, dict):
        return None, True
    try:
        return decode_research_supplement_result(payload), False
    except SupplementCodecError:
        return None, True


def _refresh_payload_is_identity_bound(
    *,
    parent_mpn,
    requested_mpn,
    decoded,
) -> bool:
    """VENDOR-REFRESH-WEB FU2 (F4): the read-side identity verification
    at the authorized refresh presentation boundary.

    The frozen supplement codec is NOT an identity authority for this
    ResearchRun: it admits only EXACT / NORMALIZED_EXACT match types
    per observation, but it does not establish that the payload
    belongs to the current run. A codec-valid payload can carry an
    unrelated part number, and the persisted row's ``requested_mpn``
    can disagree with the parent. Before any vendor price is shown,
    the binding is re-established here with the frozen 2A comparator
    (the same semantics the execution core binds with):

    * the row's ``requested_mpn`` must agree with the parent
      ResearchRun's MPN — an actually established EXACT /
      NORMALIZED_EXACT match (an empty side or an UNKNOWN comparison
      is refused);
    * EVERY price observation's ``explicit_candidate_mpn`` must be an
      actually established EXACT / NORMALIZED_EXACT match against the
      row's requested MPN, consistent with the observation's recorded
      ``vendor_mpn_match_type`` (the recorded type must equal the type
      the frozen comparator actually establishes — an over-claim or an
      under-claim is refused, not silently downgraded).

    Fail-closed: any missing value, any unestablished comparison, or
    any recorded/actual mismatch returns False — no payload fact
    (price, lookup status, retrieval instant, issue) from an
    unverified payload is displayed. The frozen codec, binder,
    scoring, and persistence contracts are not modified.
    """
    from product_intelligence.domain.enums import ESTABLISHED_MATCH_TYPES
    from product_intelligence.research.identity import compare_part_numbers

    if decoded is None:
        return False
    parent = (parent_mpn or "").strip()
    requested = (requested_mpn or "").strip()
    if not parent or not requested:
        return False
    # 1. The persisted row's binding must agree with the parent.
    if (
        compare_part_numbers(parent, requested).match_type
        not in ESTABLISHED_MATCH_TYPES
    ):
        return False
    # 2. Every price observation must be actually bound to the
    #    requested MPN, consistent with its recorded match type.
    vcr = getattr(decoded, "vendor_commercial_result", None)
    if vcr is None:
        return False
    for obs in tuple(getattr(vcr, "observations", ())):
        candidate = getattr(obs, "explicit_candidate_mpn", None)
        recorded = getattr(obs, "vendor_mpn_match_type", None)
        if not isinstance(candidate, str) or not candidate.strip():
            return False
        if recorded not in ("EXACT", "NORMALIZED_EXACT"):
            return False
        actual = compare_part_numbers(requested, candidate)
        if actual.match_type not in ESTABLISHED_MATCH_TYPES:
            return False
        if actual.match_type.value != recorded:
            return False
    return True


def _decoded_result_has_usable_quote(
    decoded, *, parent_mpn, requested_mpn
) -> bool:
    """VENDOR-REFRESH-WEB FU1 (F2; design §8.3 concept 3) + FU2 (F4):
    a codec-validated supplement result carries a usable identity-bound
    vendor quote only when it records a vendor commercial result, the
    lookup is SUCCESS or PARTIAL, at least one observation survived
    the frozen codec, AND the payload's identity binding is actually
    re-established against this parent by the frozen 2A comparator
    (FU2 F4: codec validity alone does not bind the payload to the
    current ResearchRun — a codec-valid payload with an unrelated MPN
    is never a usable quote). A FAILED lookup, a zero-observation
    result, a missing vendor result, or an unverified binding is NOT
    a usable quote."""
    if not _refresh_payload_is_identity_bound(
        parent_mpn=parent_mpn,
        requested_mpn=requested_mpn,
        decoded=decoded,
    ):
        return False
    vcr = getattr(decoded, "vendor_commercial_result", None)
    if vcr is None:
        return False
    if getattr(vcr, "lookup_status", None) not in ("SUCCESS", "PARTIAL"):
        return False
    return len(tuple(getattr(vcr, "observations", ()))) >= 1


def _backed_vendor_refresh_notice(
    *,
    flag,
    active_row,
    latest_terminal_row,
    last_usable_row,
    terminal_rows,
    parent_has_snapshot,
    parent_mpn,
):
    """VENDOR-REFRESH-WEB FU1 (F1): back the client-supplied
    ``?vendor_refresh=`` candidate against the ACTUAL persisted refresh
    state of this parent.

    The POST/Redirect/GET flow hands the transient candidate to the
    next GET; the candidate is never trusted. A success, failure,
    in-progress, cooldown, or not-eligible claim renders ONLY when the
    persisted state above backs it; a forged flag over absent or
    conflicting persisted state renders NO claim (the section still
    shows the persisted truth — the latest attempt record, the last
    usable quote, or "no record yet").

    Backing rules (each mirrors the shared decision service's own
    persisted facts, never the client):

    * ``completed`` — the latest refresh attempt must be a terminal
      COMPLETED record. The "prices were refreshed" success line
      renders only when that record IS the last usable vendor quote
      (concept 3); a COMPLETED lookup that recorded no usable quote is
      reported as such (``completed_no_quote``), never as success.
    * ``failed`` — the latest refresh attempt must be a durably FAILED
      terminal record.
    * ``in_progress`` — a persisted active (PENDING/RUNNING) child
      must exist.
    * ``cooldown`` — the latest terminal child (``finished_at DESC, id
      DESC`` — the service's [c] order) must have finished STRICT
      ``< 300 s`` ago (the service's [D2] fact, re-checked on this
      GET; the safe direction is to render nothing).
    * ``not_eligible`` — the section renders only for a COMPLETED
      parent; over such a parent the service's bounded ineligibility
      is exactly the trigger's defensive checks: no price snapshot or
      no MPN (``parent_not_found`` / ``parent_not_completed`` are
      excluded by the section gate; ``invalid_operator`` /
      ``invalid_trigger_source`` are unreachable over the fixed web
      trigger input).
    * ``error`` — bounded transient line only; its wording asserts no
      recorded fact (FU1 F3) and never claims that the particular
      request failed (FINAL-CORRECTION F5 truthfulness). The line is
      NEUTRAL in both shapes: with NO persisted refresh attempt the
      neutral ``error_no_record`` line renders (the client-controlled
      flag alone must not assert that a refresh occurred, succeeded,
      failed, or was rolled back — it states only the established
      persisted truth: no record); with a persisted attempt (an
      active or a terminal child — the operation is established) the
      neutral ``error`` line renders: it reports the page's error
      indication and directs the user to the actual persisted refresh
      state shown below (a historical row — even a successfully
      COMPLETED one — is not proof that the current browser request
      failed).

    Returns the backed notice state (or ``None``: render nothing).
    """
    if flag == "completed":
        if active_row is not None or latest_terminal_row is None:
            return None
        if latest_terminal_row.state != VendorRefreshState.COMPLETED:
            return None
        if (
            last_usable_row is not None
            and last_usable_row.id == latest_terminal_row.id
        ):
            return "completed"
        return "completed_no_quote"
    if flag == "failed":
        latest = active_row or latest_terminal_row
        if latest is not None and latest.state == VendorRefreshState.FAILED:
            return "failed"
        return None
    if flag == "in_progress":
        return "in_progress" if active_row is not None else None
    if flag == "cooldown":
        finished = [r for r in terminal_rows if r.finished_at is not None]
        if finished:
            latest_finished = max(finished, key=lambda r: (r.finished_at, r.id))
            age = dj_timezone.now() - latest_finished.finished_at
            if age < timedelta(seconds=_VENDOR_REFRESH_COOLDOWN_NOTICE_SECONDS):
                return "cooldown"
        return None
    if flag == "not_eligible":
        if not parent_has_snapshot or not parent_mpn:
            return "not_eligible"
        return None
    if flag == "error":
        # FINAL-CORRECTION (F5 truthfulness): the notice line is
        # neutral in both shapes and never claims that this
        # particular request failed. Without any persisted refresh
        # attempt no actual operation can be established from the
        # client-controlled flag alone: the neutral no-record line
        # states only the persisted truth (no record). With a
        # persisted attempt the neutral line directs the user to the
        # actual persisted refresh state shown below (a historical
        # row — even a successfully COMPLETED one — is not proof
        # that the current request failed).
        if active_row is None and not terminal_rows:
            return "error_no_record"
        return "error"
    return None


def _format_fx_retrieved_at(value: str | None) -> str | None:
    """Display-only rendering of the original provider retrieval instant.

    PRODUCT-INTEL.8A-FX-A1: formats the persisted FX snapshot's
    ``retrieved_at`` (codec V1 format: ISO-8601 UTC, second precision)
    for the bounded FX freshness display line. The value was already
    validated by the fail-closed FX codec when the snapshot was
    decoded by the replay. ``None`` means no retrieval instant is
    stored (nothing rendered).
    """
    if value is None:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def healthz(request: HttpRequest) -> HttpResponse:
    """Operational health check endpoint (PILOT-RELEASE-1).

    GET /healthz returns a minimal health response:
    - HTTP 200 when the process is healthy
    - HTTP 503 when the database is unavailable

    Requirements:
    - GET only (POST returns 405)
    - No authentication (internal network-restricted pilot)
    - No research execution
    - No provider calls
    - No LLM calls
    - No sensitive configuration
    - No model/provider identifiers
    - No database record counts
    - No customer data
    - No UUIDs

    The endpoint performs a minimal database connectivity check.
    It does NOT mutate database state.
    """
    if request.method != "GET":
        return JsonResponse(
            {"status": "error", "message": "Method not allowed"},
            status=405,
        )

    # Minimal database connectivity check
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "healthy"}, status=200)
    except Exception:
        return JsonResponse(
            {"status": "unhealthy", "message": "Database unavailable"},
            status=503,
        )



def _validate_comparable_result_parent_binding(
    result: object,
    parent_mpn: str,
) -> bool:
    """Validate that a decoded comparable result is bound to the correct parent.

    Uses the frozen 2A part-number comparison primitive. Accepts only
    EXACT or NORMALIZED_EXACT matches (or empty MPN for NO_REQUESTED_MPN).

    This lives in views (read-side web integrity path), not in the
    display-only comparable_presentation module.
    """
    from product_intelligence.domain.enums import ESTABLISHED_MATCH_TYPES
    from product_intelligence.research.comparable_research_results import (
        ComparableResultKind,
    )
    from product_intelligence.research.identity import compare_part_numbers

    # NO_REQUESTED_MPN: both must be empty
    if result.kind is ComparableResultKind.NO_REQUESTED_MPN:
        return (
            not parent_mpn.strip() and not result.target_mpn.strip()
        )

    # For all other kinds, compare via frozen 2A primitive
    if not parent_mpn.strip() or not result.target_mpn.strip():
        return False

    comparison = compare_part_numbers(parent_mpn, result.target_mpn)

    # Accept only EXACT or NORMALIZED_EXACT
    if comparison.match_type not in ESTABLISHED_MATCH_TYPES:
        return False

    return True


def _classify_bound_candidate_for_working_quote(candidate, assessment) -> str:
    """Classify one already-bound review candidate without crossing layers.

    The web layer is allowed to consume the frozen 2A comparator for bounded
    read-side integrity checks. The framework-free workflow policy lives in
    domain/. Research-specific identity evidence is reduced to the single
    strong_sku_identity boolean before entering that policy.

    The caller must establish candidate-to-assessment binding first.
    """
    from product_intelligence.domain.working_quote_policy import (
        classify_working_quote_policy,
    )
    from product_intelligence.research.identity import compare_part_numbers

    sku_identity = compare_part_numbers(
        candidate.target_mpn,
        candidate.candidate_sku,
    )
    strong_sku_identity = (
        assessment.candidate_evidence_source.value == "SKU_FIELD"
        and sku_identity.is_established
    )

    return classify_working_quote_policy(
        review_state=candidate.review_state,
        semantic_confidence=candidate.semantic_confidence,
        strong_sku_identity=strong_sku_identity,
        conflicting_attributes=candidate.semantic_conflicting_attributes,
    ).value


def _redirect_to_report(run: ResearchRun, start_error: bool = False, retry_error: bool = False) -> HttpResponse:
    """Redirect to the report for *run*, optionally adding a transient flag."""
    if start_error:
        return redirect(f"/research/{run.id}?start_error=1")
    if retry_error:
        return redirect(f"/research/{run.id}?retry_error=1")
    return redirect("research-detail", run_id=run.id)





def _validate_confirmed_candidates(
    confirmed_candidates,
    assessments,
    logger,
) -> frozenset:
    """Validate confirmed candidates against the decoded snapshot assessments.

    Returns a frozenset of assessment indices for confirmed candidates whose
    binding is valid and whose effective Working Quote disposition remains
    CONFIRMED. Explicit hard identity conflicts stay out of Reviewed Price
    even if a historical review_state is CONFIRMED.
    """
    valid_indices = set()
    for candidate in confirmed_candidates:
        if (
            candidate.binding_valid
            and candidate.working_quote_disposition == "CONFIRMED"
        ):
            valid_indices.add(candidate.assessment_index)
    return frozenset(valid_indices)

def research_new(request: HttpRequest) -> HttpResponse:
    """Show the standalone intake form, and accept its submission.

    GET: Display the form. If query parameters ``mpn`` or ``description`` are
    present, prepopulate the form fields. GET is always a form display, never
    a run creation.

    POST: Create a ResearchRequest from the form, then create a ResearchRun
    in CREATED state, call the backend executor synchronously, and redirect
    to the run's detail page.

    If execution fails (ExecutionError), the run transitions to FAILED and
    the user is directed to the report with failure state.

    If execution cannot be started at all (e.g., server misconfiguration),
    the run is left in CREATED and the user is redirected with ?start_error=1.
    """
    logger = getLogger(__name__)
    if request.method == "POST":
        form = ResearchRequestForm(request.POST)
        if form.is_valid():
            run = ResearchRun.objects.create_from_request(form.research_request)
            try:
                execute_research_run(str(run.id))
            except ClaimExecutionFailed as exc:
                logger.warning(
                    "Execution claim failed for run %s: %s", run.id, exc
                )
                return _redirect_to_report(run)
            except ExecutionError:
                return _redirect_to_report(run)
            except Exception:
                logger.exception("Unexpected error during research execution for run %s", run.id)
                return _redirect_to_report(run, start_error=True)
            return _redirect_to_report(run)
        # Invalid form - re-render with errors
        return render(request, "web/research_new.html", {"form": form})
    else:
        # GET: Prepopulate form from query parameters if present
        form = ResearchRequestForm(
            initial={
                "manufacturer_part_number": request.GET.get("mpn", ""),
                "description": request.GET.get("description", ""),
            }
        )

    return render(request, "web/research_new.html", {"form": form})


def _select_comparable_child(
    run: ResearchRun,
) -> ComparableResearchExecution | None:
    """Select the one comparable child whose state should be presented.

    Deterministic precedence:
    1. Active child (PENDING / RUNNING) — newest created active child
    2. Otherwise COMPLETED child — newest completed child
    3. Otherwise FAILED child — newest failed child
    4. Otherwise None
    """
    children = ComparableResearchExecution.objects.filter(
        parent_run=run,
    )

    # 1. Active child (PENDING / RUNNING) — newest first
    active = children.filter(
        state__in=[ComparableResearchState.PENDING, ComparableResearchState.RUNNING],
    ).order_by("-created_at")
    for child in active:
        return child

    # 2. COMPLETED — newest first
    completed = children.filter(
        state=ComparableResearchState.COMPLETED,
    ).order_by("-created_at")
    for child in completed:
        return child

    # 3. FAILED — newest first
    failed = children.filter(
        state=ComparableResearchState.FAILED,
    ).order_by("-created_at")
    for child in failed:
        return child

    # 4. None
    return None


def research_detail(request: HttpRequest, run_id: uuid.UUID) -> HttpResponse:
    """The durable report for one run.

    Read-only in the strictest sense: loads rows and renders them. Starts
    nothing, transitions nothing, writes no timestamp.

    When a ``PriceIntelligenceSnapshot`` exists, the report decodes it and
    presents the price intelligence evidence. On decode failure, corrupt
    payload, unsupported schema version, or request-provenance mismatch, the
    report renders *zero* price numbers and shows a neutral unavailable
    notice.

    Query flags:
    - ?start_error=1  — transient: execution could not be started
    - ?retry_error=1  — transient: retry creation/start failed
    """
    run = get_object_or_404(ResearchRun, pk=run_id)

    # Read transient flags (do not persist them)
    start_error = request.GET.get("start_error") == "1"
    retry_error = request.GET.get("retry_error") == "1"

    # --- Attempt to load and decode the price snapshot ---
    decoded_result: "PriceAggregationResult | None" = None
    snapshot_error: "str | None" = None
    snapshot_created_at = None

    try:
        snapshot = run.price_intelligence_snapshot
    except PriceIntelligenceSnapshot.DoesNotExist:
        snapshot = None

    if snapshot is not None:
        snapshot_created_at = snapshot.created_at
        try:
            decoded = decode_price_aggregation_result(
                snapshot.payload,
                schema_version=snapshot.schema_version,
            )
        except PriceResultCodecError:
            snapshot_error = (
                "The stored price result is invalid or in an unsupported "
                "format."
            )
        else:
            # --- Request provenance check ---
            if decoded.request != run.to_research_request():
                snapshot_error = (
                    "The stored price result does not match this research "
                    "request."
                )
            else:
                decoded_result = decoded

    # --- Build presentation from decoded result ---
    report_presentation = None
    if decoded_result is not None:
        report_presentation = build_report_presentation(decoded_result)

    # --- AI-assisted review candidates ---
    candidates_qs = AiAssistedReviewCandidate.objects.filter(
        run=run
    ).order_by("assessment_index")
    raw_candidates = list(candidates_qs)

    # Build presentation objects from snapshot assessments + candidate
    # metadata. The snapshot is the authoritative source of listing
    # evidence.
    #
    # SV2-B2-B (B2-B4): policy-specific binding routing for the
    # presentation — a V2_PRIMARY run validates V2 candidates with the
    # V2 structural binding (the frozen FU3B triple does not apply: the
    # V2-admitted U4 / U5 shapes are precisely the assessments it
    # excludes — they must not be incorrectly blocked); every other
    # policy uses the frozen V1 binding (byte-identical — the
    # historical path is not weakened).
    run_is_v2_primary = (
        run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY
    )

    def _v2_presentation_binding_checker(candidate, assessment, log):
        if v2_candidate_structurally_binds(candidate, assessment):
            return True
        log.warning(
            "Candidate %s (assessment_index=%s) failed the V2 structural "
            "binding validation; binding invalid.",
            candidate.id, getattr(candidate, "assessment_index", None),
        )
        return False

    review_candidates = []
    if decoded_result is not None:
        from .presentation import _build_review_candidate_presentations
        review_candidates = _build_review_candidate_presentations(
            raw_candidates,
            decoded_result.assessments,
            logger,
            _classify_bound_candidate_for_working_quote,
            binding_checker=(
                _v2_presentation_binding_checker
                if run_is_v2_primary
                else None
            ),
        )
    else:
        # No snapshot: build minimal presentations with binding_valid=False
        from .presentation import ReviewCandidatePresentation
        for candidate in raw_candidates:
            review_candidates.append(ReviewCandidatePresentation(
                candidate_id=str(candidate.id),
                assessment_index=candidate.assessment_index,
                binding_valid=False,
                review_state=candidate.review_state,
                reviewed_at=candidate.reviewed_at,
                source_url=None,
                source_url_safe=False,
                seller_name=None,
                normalized_price=None,
                currency_code=None,
                condition=None,
                product_title=None,
                candidate_mpn_field=candidate.candidate_mpn_field,
                candidate_sku=candidate.candidate_sku,
                evidence_source=candidate.evidence_source,
                working_quote_disposition="UNAVAILABLE",
                quote_price_available=False,
                semantic_confidence=candidate.semantic_confidence,
                semantic_reason_code=candidate.semantic_reason_code,
                semantic_matched_attributes=list(candidate.semantic_matched_attributes),
                semantic_conflicting_attributes=list(candidate.semantic_conflicting_attributes),
                actual_provider=candidate.actual_provider,
                actual_model=candidate.actual_model,
                prompt_version=candidate.prompt_version,
                source_url_candidate=candidate.source_url,
                target_mpn=candidate.target_mpn,
                candidate_title=candidate.candidate_title,
            ))

    # SV2-B2-B (B2-B4) — the version-first policy-aware review surface.
    #
    # The run's PERSISTED review engine policy (this view loaded the run
    # fresh for this request) selects the review / price surface — the
    # same version-first dispatch the authorized and public replays
    # apply:
    #
    # * V1_FIRST: the frozen legacy behavior, byte-identical — including
    #   the B2-A mixed-policy isolation (an out-of-band non-NULL V2
    #   metadata candidate on a V1_FIRST run, and every candidate under
    #   an UNKNOWN persisted policy, stays isolated from ALL legacy
    #   price-authorizing presentation collections and renders only as
    #   the explicitly non-price-authorizing unavailable state).
    # * V2_PRIMARY: the policy-aware V2 surface — the trusted
    #   persisted-state partition (the runs-owned service over the run's
    #   own freshly verified persisted state) drives the Reviewed Price
    #   (the versioned reviewed-price/2 boundary), the separate labeled
    #   Variant Offers block (display evidence only), and the truthful
    #   distinction between the human review state and the actual
    #   price-contributing eligibility. The frozen legacy v1
    #   price-authority functions are NOT invoked on this path (N3 —
    #   no V2_PRIMARY authority path calls them; they are not a
    #   fallback). A V2 UNREVIEWED candidate is non-price-authorizing
    #   (no automatic Working Quote inclusion — qualification
    #   territory).
    run_legacy_price_eligible = (
        run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
    )
    v2_review_section = run_is_v2_primary

    isolated_positions = set()
    if not run_is_v2_primary:
        # V1_FIRST: isolate the out-of-band mixed-policy candidates
        # (non-NULL V2 metadata). UNKNOWN persisted policy: isolate
        # every candidate (fail closed — never interpreted).
        for position, candidate in enumerate(raw_candidates):
            if (not run_legacy_price_eligible) or (
                candidate.v2_review_admission is not None
            ):
                isolated_positions.add(position)
    if isolated_positions:
        review_candidates = [
            replace(
                presentation,
                working_quote_disposition="UNAVAILABLE",
                quote_price_available=False,
            )
            if position in isolated_positions
            else presentation
            for position, presentation in enumerate(review_candidates)
        ]

    # The CONFIRMED subset (the persisted review state, presentation-
    # level; the price authority is the partition's, computed below).
    confirmed_candidates = [
        c for c in review_candidates
        if c.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
    ]

    # --- SV2-B2-B: the trusted V2 partition (V2_PRIMARY runs) --------
    v2_class_by_candidate: dict = {}
    v2_description_by_candidate: dict = {}
    v2_price_note_by_candidate: dict = {}
    # SV2-F: the persisted admission metadata's display fields (the
    # view's recorded display decode — the semantic-evaluation display
    # surface cross-checks them against the verified ledger row; the
    # surface itself imports no admission-module symbol, preserving
    # the B1 classifier firewall).
    v2_admission_facts_by_candidate: dict = {}
    v2_partitions = None
    v2_reviewed_raw = None
    variant_offers = []
    authorized_by_candidate: dict = {}

    if run_is_v2_primary:
        # The persisted advisory class of each V2 candidate (display
        # routing + the truthful partition notes). A malformed
        # persisted field decodes to None — never a silent guess (it
        # renders as unavailable evidence).
        for candidate in raw_candidates:
            if candidate.v2_review_admission is None:
                continue
            cid = str(candidate.id)
            try:
                admission = decode_v2_review_admission_record(
                    candidate.v2_review_admission
                )
            except V2ReviewAdmissionDecodeError:
                v2_class_by_candidate[cid] = None
            else:
                v2_class_by_candidate[cid] = admission.advisory_class.value
                v2_admission_facts_by_candidate[cid] = {
                    "advisory_class": admission.advisory_class.value,
                    "ledger_row_id": admission.ledger_row_id,
                    "ledger_payload_digest": admission.ledger_payload_digest,
                }
            if decoded_result is not None:
                idx = candidate.assessment_index
                if 0 <= idx < len(decoded_result.assessments):
                    observation = (
                        decoded_result.assessments[idx]
                        .normalized_listing.observation
                    )
                    v2_description_by_candidate[cid] = (
                        observation.description_text
                    )

        if decoded_result is not None:
            try:
                # B2-B-FU1 F1: the view hands its own freshly loaded
                # snapshot in; the trusted service establishes the
                # COMPLETE EQUIVALENCE of this load with its own
                # verified load (row identity, raw payload, decoded
                # result equality, request identity) — any
                # disagreement fails the whole partition closed
                # (bounded unavailable state below, never a mixed
                # calculation over two different decodes).
                v2_partitions = derive_v2_review_price_partitions(
                    run,
                    consumer_snapshot=snapshot,
                    consumer_price_result=decoded_result,
                )
            except V2ReviewPriceAuthorityError as exc:
                # Bounded unavailable state (never a 500, never a
                # fall-through into the legacy derivation): the
                # partition's verified content is displayable only when
                # the run's persisted state verifies.
                logger.warning(
                    "V2 price partition unavailable for run %s: %s",
                    run.id, exc,
                )
                v2_partitions = None

    if run_is_v2_primary and v2_partitions is not None:
        authorized_by_candidate = {
            artifact.candidate_id: artifact.assessment_index
            for artifact in v2_partitions.same_product_authorizations
        }
        for refusal in v2_partitions.refusals:
            v2_price_note_by_candidate[refusal.candidate_id] = (
                "Confirmation is not price-verifiable against the "
                "persisted evidence — no price authority. "
                f"{refusal.detail}"
            )
        # The versioned reviewed-price boundary (reviewed-price/2) over
        # the verified same-product authorizations — the frozen bucket
        # arithmetic, the truthful exclusions. B2-B-FU1 F1: the
        # calculation runs over the partition's VERIFIED persisted
        # snapshot input (the same load the authorizations were minted
        # against — the view's own load was proven completely
        # equivalent to it by the trusted service).
        if v2_partitions.same_product_authorizations:
            verified_price = v2_partitions.verified_price_result
            if verified_price is None:
                # The trusted service always carries the verified load;
                # a partition without it cannot drive the calculation
                # (fail closed — bounded unavailable state).
                logger.warning(
                    "V2 partition carries no verified price result for "
                    "run %s; reviewed price unavailable (fail closed)",
                    run.id,
                )
            else:
                try:
                    v2_reviewed_raw = aggregate_reviewed_listing_prices_v2(
                        request=verified_price.request,
                        assessments=verified_price.assessments,
                        authorizations=(
                            v2_partitions.same_product_authorizations
                        ),
                    )
                except (ValueError, TypeError) as exc:
                    logger.warning(
                        "Reviewed price (v2) aggregation failed for run %s: %s",
                        run.id, exc,
                    )
                    v2_reviewed_raw = None
        # The truthful price-contribution notes: a confirmed candidate
        # is NEVER claimed to have contributed a usable price it did
        # not (price-level exclusions carry their bounded reason).
        if v2_reviewed_raw is not None:
            bucketed_indices: set = set()
            for bucket in v2_reviewed_raw.buckets:
                for entry in bucket.entries:
                    if entry.origin is ReviewedListingOrigin.HUMAN_CONFIRMED:
                        bucketed_indices.add(
                            v2_reviewed_raw.assessments.index(entry.assessment)
                        )
            price_excluded: dict = {}
            for exclusion in v2_reviewed_raw.exclusions:
                if (
                    exclusion.origin is not None
                    and exclusion.origin is ReviewedListingOrigin.HUMAN_CONFIRMED
                ):
                    price_excluded[exclusion.assessment] = exclusion.reason
            for cid, idx in authorized_by_candidate.items():
                assessment = decoded_result.assessments[idx]
                if idx in bucketed_indices:
                    v2_price_note_by_candidate[cid] = (
                        "Confirmed — contributing to the Reviewed Price "
                        "(human-confirmed offer)."
                    )
                elif assessment in price_excluded:
                    reason_text = {
                        "NO_NUMERIC_PRICE": "no persisted price evidence",
                        "NO_COMPARABLE_CURRENCY": (
                            "no persisted currency evidence"
                        ),
                        "UNKNOWN_CONDITION": "condition not stated",
                    }[price_excluded[assessment].value]
                    v2_price_note_by_candidate[cid] = (
                        "Confirmed — not price-eligible for the Reviewed "
                        f"Price: {reason_text}."
                    )
                else:
                    v2_price_note_by_candidate[cid] = (
                        "Confirmed — not in a Reviewed Price group."
                    )
        for offer in v2_partitions.variant_offers:
            v2_price_note_by_candidate[offer.candidate_id] = (
                "Confirmed — shown in the separate Variant Offers block "
                "only (never same-product price, never a quote row)."
            )
        variant_offers = build_variant_offer_presentations(
            v2_partitions.variant_offers
        )

    # --- The policy-aware V2 presentation enrichment (B2-B4) ----------
    if run_is_v2_primary:
        enriched = []
        for presentation in review_candidates:
            cid = presentation.candidate_id
            cls = v2_class_by_candidate.get(cid)
            if (
                presentation.review_state
                == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
                and cls == "V2_ADVISORY_SAME_PRODUCT"
                and cid in authorized_by_candidate
            ):
                # The compact-quote row reconciliation attaches the
                # review link on "CONFIRMED" dispositions (the verified
                # same-product authorization).
                disp = "CONFIRMED"
            elif not presentation.binding_valid:
                disp = "UNAVAILABLE"
            else:
                # The legacy workflow tier is not the V2 authority —
                # the V2 card branch keys on the persisted class + the
                # persisted review state.
                disp = "V2_PENDING"
            enriched.append(
                replace(
                    presentation,
                    working_quote_disposition=disp,
                    advisory_class=cls,
                    v2_price_note=v2_price_note_by_candidate.get(cid),
                    raw_description_evidence=v2_description_by_candidate.get(
                        cid
                    ),
                )
            )
        review_candidates = enriched

    if run_is_v2_primary:
        ai_working_quote_candidates = []
        ai_evidence_only_candidates = []
        ai_needs_review_candidates = []
        ai_low_confidence_candidates = []
        ai_hard_conflict_candidates = []
        ai_rejected_candidates = []
        ai_unavailable_candidates = []
        # The policy-aware V2 groupings (persisted class + persisted
        # review state + the presentation's binding validity — the AI
        # MATCH is a proposal, never a verified identity).
        v2_same_product_awaiting = []
        v2_same_product_confirmed = []
        v2_variant_awaiting = []
        v2_variant_confirmed = []
        v2_rejected = []
        v2_unavailable = []
        for presentation in review_candidates:
            cid = presentation.candidate_id
            cls = v2_class_by_candidate.get(cid)
            state = presentation.review_state
            if not presentation.binding_valid:
                v2_unavailable.append(presentation)
                continue
            is_same_product = cls == "V2_ADVISORY_SAME_PRODUCT"
            is_variant = cls == "V2_ADVISORY_VARIANT_SUSPECTED"
            if state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED:
                if is_same_product:
                    v2_same_product_confirmed.append(presentation)
                elif is_variant:
                    v2_variant_confirmed.append(presentation)
                else:
                    # A malformed / out-of-contract persisted class
                    # renders truthfully as unavailable evidence.
                    v2_unavailable.append(presentation)
            elif state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED:
                v2_rejected.append(presentation)
            else:  # UNREVIEWED — awaiting the human decision
                if is_same_product:
                    v2_same_product_awaiting.append(presentation)
                elif is_variant:
                    v2_variant_awaiting.append(presentation)
                else:
                    v2_unavailable.append(presentation)
    else:
        ai_working_quote_candidates = [
            c for c in review_candidates
            if c.quote_price_available
            and c.working_quote_disposition in (
                "AUTO_INCLUDE_UNVERIFIED",
                "CONFIRMED",
            )
        ]
        ai_evidence_only_candidates = [
            c for c in review_candidates
            if c.binding_valid
            and not c.quote_price_available
            and c.working_quote_disposition in (
                "AUTO_INCLUDE_UNVERIFIED",
                "CONFIRMED",
            )
        ]
        ai_needs_review_candidates = [
            c for c in review_candidates
            if c.working_quote_disposition == "NEEDS_REVIEW"
        ]
        ai_low_confidence_candidates = [
            c for c in review_candidates
            if c.working_quote_disposition == "LOW_CONFIDENCE"
        ]
        ai_hard_conflict_candidates = [
            c for c in review_candidates
            if c.working_quote_disposition == "HARD_CONFLICT"
        ]
        ai_rejected_candidates = [
            c for c in review_candidates
            if c.working_quote_disposition == "REJECTED"
        ]
        ai_unavailable_candidates = [
            c for c in review_candidates
            if c.working_quote_disposition == "UNAVAILABLE"
        ]
        v2_same_product_awaiting = []
        v2_same_product_confirmed = []
        v2_variant_awaiting = []
        v2_variant_confirmed = []
        v2_rejected = []
        v2_unavailable = []

    # Validate candidate -> snapshot binding before aggregation.
    # SV2-B2-B version-first dispatch: the legacy v1 confirmed-index
    # derivation runs for V1_FIRST runs ONLY (byte-identical — the
    # frozen FU3B guards, the frozen arithmetic). A V2_PRIMARY run's
    # Reviewed Price authority is the trusted partition's verified
    # same-product authorizations (the versioned reviewed-price/2
    # boundary below) — the legacy v1 function is NOT invoked on that
    # path (N3). An UNKNOWN persisted policy fails closed on the
    # legacy surface (confirmed_indices stays empty).
    confirmed_indices = frozenset()
    if run_is_v2_primary and v2_partitions is not None:
        confirmed_indices = frozenset(authorized_by_candidate.values())
    elif (
        not run_is_v2_primary
        and confirmed_candidates
        and decoded_result is not None
        and run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
    ):
        confirmed_indices = _validate_confirmed_candidates(
            confirmed_candidates,
            decoded_result.assessments,
            logger,
        )

    confirmed_count = len(confirmed_indices)

    reviewed_result = None
    reviewed_confirmed_price_count = 0
    reviewed_deterministic_price_count = 0
    if run_is_v2_primary:
        if v2_reviewed_raw is not None:
            from .presentation import build_reviewed_report_presentation

            reviewed_result = build_reviewed_report_presentation(v2_reviewed_raw)
            reviewed_confirmed_price_count = sum(
                bucket.human_confirmed_count for bucket in v2_reviewed_raw.buckets
            )
            reviewed_deterministic_price_count = sum(
                bucket.deterministic_count for bucket in v2_reviewed_raw.buckets
            )
    elif confirmed_indices and decoded_result is not None:
        from product_intelligence.research.aggregation import aggregate_reviewed_listing_prices
        try:
            reviewed_result_raw = aggregate_reviewed_listing_prices(
                request=decoded_result.request,
                assessments=decoded_result.assessments,
                confirmed_assessment_indices=confirmed_indices,
            )
            # FU1 presentation accuracy: the truthful PRICE-CONTRIBUTING
            # counts, derived from the reviewed buckets themselves.
            # confirmed_count (validated CONFIRMED candidates) can exceed
            # the number of confirmed listings that are actually in the
            # reviewed price buckets (e.g. UNKNOWN condition is not
            # price-eligible). The wording must never overclaim.
            reviewed_confirmed_price_count = sum(
                bucket.human_confirmed_count for bucket in reviewed_result_raw.buckets
            )
            reviewed_deterministic_price_count = sum(
                bucket.deterministic_count for bucket in reviewed_result_raw.buckets
            )
            from .presentation import build_reviewed_report_presentation
            reviewed_result = build_reviewed_report_presentation(reviewed_result_raw)
        except (ValueError, TypeError) as exc:
            # Expected: corrupt/stale persisted data or invalid mapping.
            # Surface as neutral "unavailable" rather than a 500.
            logger.warning(
                "Reviewed price aggregation failed for run %s: %s",
                run.id, exc,
            )
            reviewed_result = None
            reviewed_confirmed_price_count = 0
            reviewed_deterministic_price_count = 0

    # --- Transient comparable error flag ---
    comparable_start_error = request.GET.get("comparable_start_error") == "1"

    # --- PRODUCT-INTEL.4D-C: Compact quote summary (browser rendering) ---
    #
    # The security decision is made server-side BEFORE any vendor
    # supplemental artifact is read, decoded, or projected:
    #
    # * ALLOWED (vendor_commercial_access_allowed is True):
    #     the frozen 4D-C-A historical replay
    #     (replay_compact_quote_projection) builds the complete
    #     projection. It may read PriceIntelligenceSnapshot,
    #     ResearchFxSnapshot, and ResearchSupplementSnapshot, and it
    #     performs ZERO live provider/network/semantic work. Its
    #     fail-closed behavior remains binding: a malformed vendor
    #     supplemental artifact, a malformed FX artifact, or a
    #     projection authority defect produces no partial compact
    #     summary. There is NO silent fallback to public-only rows.
    # * DENIED (False):
    #     the new public-only replay
    #     (replay_public_compact_quote_projection) builds a
    #     vendor-free projection from THIS run's own persisted public and
    #     AI-review evidence; no vendor row can enter this branch
    #     PriceIntelligenceSnapshot (loaded, decoded, and
    #     request-provenance-verified by the replay itself — FU2
    #     authority ownership: no caller-supplied price result can
    #     substitute for the persisted snapshot) plus persisted FX
    #     evidence. It NEVER reads ResearchSupplementSnapshot and
    #     NEVER decodes the commercial supplement codec.
    #
    # PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A: the Vendor API status
    # notice (availability of the internal vendor lookup, bounded to the
    # persisted, codec-validated facts of THIS run) is built for the
    # ALLOWED branch ONLY. The DENIED branch never reads or decodes the
    # vendor supplemental artifact and its template context carries no
    # vendor status fact of any kind.
    #
    # The compact summary is constructed only when the existing price
    # snapshot decoded and passed the request-provenance check
    # (decoded_result is not None). Otherwise the existing report error
    # behavior is preserved and no compact table is rendered.
    vendor_commercial_access_allowed = vendor_price_access_allowed(request)

    compact_quote = None
    compact_quote_unavailable = False
    replay = None
    # PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A: the decoded (or absent)
    # vendor supplement evidence, captured from the ALLOWED replay only.
    # The DENIED (public) replay never reads the vendor supplemental
    # artifact, so this stays None there and no vendor status fact can
    # reach an unauthorized template context. No second read/decode of
    # the artifact happens: the replay boundary is the sole decoder.
    vendor_supplement_evidence = None
    vendor_api_status = None

    if decoded_result is not None:
        try:
            # FU1 authority ownership: the effective human-confirmed
            # Compact Quote selection is derived by the replay boundary
            # itself from persisted state (CONFIRMED run-scoped candidates
            # with still-valid full bindings). The view no longer passes
            # indices in: a bare caller-supplied integer can never mint
            # HUMAN_CONFIRMED authority.
            # FU2 authority ownership: the denied (public) replay loads
            # and decodes THIS run's persisted PriceIntelligenceSnapshot
            # itself and re-verifies its request provenance. The view no
            # longer passes a price result in: a caller-supplied
            # same-request PriceAggregationResult can never substitute
            # for the persisted snapshot, so a same-request cross-run
            # result cannot borrow price/currency/condition evidence.
            # Zero live work: everything the replays read is persisted
            # state. The view's own confirmed_indices (same shared
            # binding primitive) still feed the Reviewed Price and the
            # presentation link reconciliation.
            if vendor_commercial_access_allowed:
                replay = replay_compact_quote_projection(str(run.id))
                vendor_supplement_evidence = replay.supplemental_result
            else:
                replay = replay_public_compact_quote_projection(run=run)
            projection = replay.projection
            compact_quote = build_compact_quote_presentation(
                projection=projection,
                price_result=decoded_result,
                confirmed_assessment_indices=confirmed_indices or None,
                review_candidate_presentations=review_candidates,
            )
        except (
            CompactQuoteProjectionError,
            PriceResultCodecError,
            SupplementCodecError,
            FxCodecError,
            ObjectDoesNotExist,
        ) as exc:
            # Expected persisted-artifact / projection failures only.
            # Programming errors (e.g. RuntimeError) propagate and are
            # never converted into "unavailable".
            logger.warning(
                "Compact quote summary unavailable for run %s: %s",
                run.id,
                exc,
            )
            compact_quote = None
            compact_quote_unavailable = True

        # PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A: bounded, display-only
        # Vendor API status notice, ALLOWED connections only. It formats
        # facts already carried by the decoded, persisted supplement
        # result of THIS run (zero new reads, zero live work). When the
        # summary failed closed above (compact_quote is None) no status
        # notice is rendered: there is never a misleading success or
        # partial-public fallback. A DENIED connection never reaches
        # this line with vendor data: vendor_supplement_evidence is None
        # there and the template renders the neutral access notice only.
        if compact_quote is not None and vendor_commercial_access_allowed:
            vendor_api_status = build_vendor_api_status_presentation(
                vendor_supplement_evidence,
            )

    # --- VENDOR-REFRESH-WEB: latest vendor refresh record (ALLOWED,   ---
    # --- COMPLETED parents only) ---
    #
    # Displayed SEPARATELY from the original vendor snapshot (the
    # Quote & Market Summary vendor rows + the PILOT-VENDOR-STATUS-UX-A
    # status notice remain projections of the ORIGINAL persisted
    # artifacts, unchanged). Refresh records are historical evidence
    # as of their own recorded instants: a refresh result is never
    # merged, averaged, deduplicated, or backdated into the original
    # report, and nothing here enters Machine Price, Reviewed Price,
    # matching decisions, or any other authority path.
    #
    # DENIED zero-knowledge (the frozen D8 standard): this block runs
    # ONLY in the ALLOWED branch for a COMPLETED parent, so a DENIED
    # template context carries no refresh fact of any kind — not
    # existence, not state, not operator, not price, not error — and
    # the DENIED page queries no refresh row at all.
    vendor_refresh = None
    vendor_refresh_last_usable_quote = None
    vendor_refresh_notice = None
    vendor_refresh_section = False
    if vendor_commercial_access_allowed and run.state == "COMPLETED":
        # The section (and its action) exists for this connection +
        # parent shape; a DENIED context and a non-COMPLETED parent
        # carry no refresh fact of any kind.
        vendor_refresh_section = True

        # Persisted refresh state for this parent (the ONLY source of
        # every refresh fact rendered below). Deterministic ordering:
        # terminal rows by ``finished_at DESC, id DESC`` — the same
        # canonical latest-terminal-child order the shared decision
        # service's [c] step uses (VREF O7; refresh attempts are
        # serialized: at most one active child per parent). A later
        # attempt never erases an earlier record from the database
        # (append-only).
        active_row = (
            VendorRefreshExecution.objects.filter(
                parent_run=run,
                state__in=sorted(VendorRefreshState.ACTIVE_STATES),
            )
            .order_by("-created_at", "-id")
            .first()
        )
        terminal_rows = list(
            VendorRefreshExecution.objects.filter(
                parent_run=run,
                state__in=sorted(VendorRefreshState.TERMINAL_STATES),
            ).order_by("-finished_at", "-id")
        )
        latest_terminal_row = terminal_rows[0] if terminal_rows else None

        # The latest refresh attempt (displayed first): an active
        # child (PENDING/RUNNING — the in-progress state takes display
        # precedence) or, absent one, the latest terminal child (the
        # latest completed refresh result, or the latest bounded
        # failure).
        refresh_row = active_row or latest_terminal_row

        # One decode per persisted COMPLETED payload (the view's
        # ALLOWED branch is the sole decoder of refresh payloads for
        # this phase); unreadable payloads fail closed and are never
        # fabricated.
        _refresh_decode_cache: dict = {}

        def _decoded_refresh_row(row):
            if row.id not in _refresh_decode_cache:
                decoded, unreadable = _decode_refresh_payload(
                    row.result_payload
                )
                if unreadable:
                    # Fail-closed: the record exists but its payload
                    # did not pass the frozen codec — displayed as
                    # "recorded but unreadable"; the rest of the
                    # report is unaffected and no numeric fabrication
                    # occurs.
                    logger.warning(
                        "Vendor refresh payload unreadable for "
                        "run %s: codec error", run.id
                    )
                _refresh_decode_cache[row.id] = (decoded, unreadable)
            return _refresh_decode_cache[row.id]

        # FU1 (F2): the last usable vendor quote (design §8.3 concept
        # 3) — the newest codec-validated COMPLETED refresh with a
        # SUCCESS or PARTIAL lookup and at least one identity-bound
        # observation. A later FAILED / in-progress / no-quote attempt
        # never hides it; malformed or unreadable rows are skipped,
        # never fabricated. FU2 (F4): "identity-bound" is re-
        # established here against THIS parent with the frozen 2A
        # comparator (codec validity alone does not bind the payload
        # to the current ResearchRun): a row whose requested MPN
        # disagrees with the parent, or whose any observation is not
        # actually an established EXACT / NORMALIZED_EXACT match
        # consistent with its recorded type, is never selected.
        last_usable_row = None
        last_usable_decoded = None
        for row in terminal_rows:
            if row.state != VendorRefreshState.COMPLETED:
                continue
            decoded_candidate, unreadable_candidate = _decoded_refresh_row(row)
            if unreadable_candidate:
                continue
            if _decoded_result_has_usable_quote(
                decoded_candidate,
                parent_mpn=run.manufacturer_part_number,
                requested_mpn=row.requested_mpn,
            ):
                last_usable_row = row
                last_usable_decoded = decoded_candidate
                break

        if refresh_row is not None:
            decoded_refresh = None
            refresh_unreadable = False
            refresh_identity_unverified = False
            if refresh_row.state == VendorRefreshState.COMPLETED:
                decoded_refresh, refresh_unreadable = _decoded_refresh_row(
                    refresh_row
                )
                # FU2 (F4): the latest display is fail-closed over a
                # decoded payload whose identity binding could not be
                # re-established against THIS parent (requested MPN
                # disagreeing with the run, or any observation not an
                # actually established match consistent with its
                # recorded type): no payload fact — price, lookup
                # status, retrieval instant, or issue — is displayed.
                if not refresh_unreadable and not _refresh_payload_is_identity_bound(
                    parent_mpn=run.manufacturer_part_number,
                    requested_mpn=refresh_row.requested_mpn,
                    decoded=decoded_refresh,
                ):
                    logger.warning(
                        "Vendor refresh payload identity unverified "
                        "for run %s: no vendor result displayed", run.id
                    )
                    decoded_refresh = None
                    refresh_identity_unverified = True
            vendor_refresh = build_vendor_refresh_presentation(
                state=refresh_row.state,
                operator=refresh_row.operator,
                trigger_source=refresh_row.trigger_source,
                requested_mpn=refresh_row.requested_mpn,
                created_at=refresh_row.created_at,
                started_at=refresh_row.started_at,
                finished_at=refresh_row.finished_at,
                failure_reason=refresh_row.failure_reason,
                decoded=decoded_refresh,
                unreadable=refresh_unreadable,
                identity_unverified=refresh_identity_unverified,
            )

        # FU1 (F2): the last usable vendor quote is displayed
        # SEPARATELY, labeled historical, with its ORIGINAL retrieval
        # timestamp — but ONLY when the latest attempt is not itself
        # that quote (when it is, the first block already presents it
        # as the latest record, never as historical).
        if (
            last_usable_row is not None
            and (refresh_row is None or last_usable_row.id != refresh_row.id)
        ):
            vendor_refresh_last_usable_quote = (
                build_vendor_refresh_presentation(
                    state=last_usable_row.state,
                    operator=last_usable_row.operator,
                    trigger_source=last_usable_row.trigger_source,
                    requested_mpn=last_usable_row.requested_mpn,
                    created_at=last_usable_row.created_at,
                    started_at=last_usable_row.started_at,
                    finished_at=last_usable_row.finished_at,
                    failure_reason=last_usable_row.failure_reason,
                    decoded=last_usable_decoded,
                    unreadable=False,
                )
            )

        # FU1 (F1): bounded transient notice from the POST/Redirect/
        # GET flow. The client-supplied ?vendor_refresh= flag is a
        # CANDIDATE only: a success / failure / in-progress / cooldown
        # / not-eligible claim renders solely when the persisted
        # refresh state above backs it; a forged flag renders NO claim
        # (the section still shows the persisted truth: the latest
        # attempt, the last usable quote, or "no record yet"). The
        # error candidate renders its bounded line, which asserts no
        # recorded fact (FU1 F3); with NO persisted refresh attempt it
        # renders the neutral no-record line instead (FU2 F5: the flag
        # alone never asserts that an operation occurred). The success
        # claim requires the latest attempt to BE the identity-bound
        # last usable quote (FU2 F4: the binding is re-established
        # against this parent, not assumed from codec validity).
        flag = request.GET.get("vendor_refresh")
        if flag in _VENDOR_REFRESH_NOTICE_STATES:
            vendor_refresh_notice = _backed_vendor_refresh_notice(
                flag=flag,
                active_row=active_row,
                latest_terminal_row=latest_terminal_row,
                last_usable_row=last_usable_row,
                terminal_rows=terminal_rows,
                parent_has_snapshot=snapshot is not None,
                parent_mpn=run.manufacturer_part_number,
            )

    # --- PRODUCT-INTEL.8A-FX-A1: FX freshness display (additive) ---
    #
    # Makes FX evidence freshness auditable on the report, in clear
    # bounded form: the ECB observation date, the original provider
    # retrieval instant, and whether THIS run used LIVE or CACHE_HIT
    # acquisition. Both replay branches (ALLOWED and DENIED) already
    # decoded THIS run's own persisted ResearchFxSnapshot; the
    # acquisition label comes from the same row. Nothing here exposes
    # internal DB IDs, raw cache keys, exception text, or provider raw
    # bodies, and the cross-run observation store is NEVER read on this
    # GET path (the zero-live-work replay invariant is preserved).
    fx_evidence = None
    if replay is not None and replay.fx_snapshot is not None:
        try:
            fx_row = run.research_fx_snapshot
        except ObjectDoesNotExist:
            fx_row = None
        if fx_row is not None:
            fx_evidence = {
                "observation_date": replay.fx_snapshot.observation_date,
                "retrieved_at": _format_fx_retrieved_at(
                    replay.fx_snapshot.retrieved_at,
                ),
                "acquisition": fx_row.acquisition,
            }

    # --- PRODUCT-INTEL.4D-D: Micron packaging alias audit (historical) ---
    #
    # The historical report uses ONLY the persisted alias snapshot:
    # zero live Micron / search / vendor / FX / semantic / generic
    # network work. The alias section is display-only retrieval
    # provenance; its data never enters Machine Price, Reviewed Price,
    # Compact Quote, or Comparable presentation.
    #
    # Fail-closed: a malformed persisted alias artifact (codec error,
    # unsupported version, or request-provenance mismatch) renders NO
    # alias data at all — no partial rows, no live reacquisition — and
    # the existing main report remains usable. Programming defects
    # propagate (they are never converted into "unavailable").
    micron_alias = None
    micron_alias_unavailable = False

    try:
        alias_snapshot = run.research_micron_alias_snapshot
    except ResearchMicronAliasSnapshot.DoesNotExist:
        alias_snapshot = None

    if alias_snapshot is not None:
        try:
            alias_decoded = decode_micron_alias_snapshot(
                alias_snapshot.payload,
                schema_version=alias_snapshot.schema_version,
            )
        except MicronAliasCodecError as exc:
            logger.warning(
                "Micron alias snapshot unavailable for run %s: %s",
                run.id,
                exc,
            )
            micron_alias_unavailable = True
        else:
            # --- Request provenance check (mirrors the price snapshot) ---
            if alias_decoded.request != run.to_research_request():
                logger.warning(
                    "Micron alias snapshot does not match this research "
                    "request for run %s; rendering no alias data.",
                    run.id,
                )
                micron_alias_unavailable = True
            else:
                micron_alias = build_micron_alias_presentation(
                    alias_decoded,
                    decoded_result,
                )

    # --- Comparable research child + decoded result ---
    comparable_child = _select_comparable_child(run)
    comparable_presentation = None
    comparable_decode_error = None
    comparable_binding_error = False
    comparable_result = None

    if comparable_child is not None and comparable_child.state == ComparableResearchState.COMPLETED:
        try:
            comparable_result = decode_comparable_result(
                comparable_child.result_payload,
                schema_version=comparable_child.result_schema_version,
            )
        except ComparableResultCodecError:
            comparable_decode_error = (
                "The stored comparable result is invalid or in an unsupported format."
            )
        else:
            # Parent / result binding check
            if not _validate_comparable_result_parent_binding(
                comparable_result,
                run.manufacturer_part_number,
            ):
                comparable_binding_error = True
            else:
                comparable_presentation = build_comparable_result_presentation(
                    comparable_result,
                )

    # --- SV2-F: the trusted semantic-evaluation display surface ------
    #
    # The runs-owned READ-ONLY projection of the run's persisted
    # semantic-execution evidence (the ledger rows, digest-verified and
    # strictly decoded, bound to the run's own verified snapshot;
    # the persisted review candidates as the SEPARATE population). The
    # view hands in its OWN freshly loaded snapshot pair (the B2-B-FU1
    # F1 equivalence check — any disagreement fails the surface closed,
    # never a mixed decode). Bounded defects render the neutral
    # unavailable state (never a 500, never a fabricated decision).
    # Display only: it mints no authority, never activates a policy,
    # and performs zero live work.
    semantic_evaluation = None
    semantic_evaluation_unavailable = False
    try:
        surface = derive_semantic_evaluation_surface(
            run,
            consumer_snapshot=(
                snapshot if (snapshot is not None and decoded_result is not None) else None
            ),
            consumer_price_result=(
                decoded_result
                if (snapshot is not None and decoded_result is not None)
                else None
            ),
            candidate_admission_facts=v2_admission_facts_by_candidate,
        )
    except SemanticEvaluationSurfaceError as exc:
        logger.warning(
            "Semantic evaluation surface unavailable for run %s: %s",
            run.id, exc,
        )
        semantic_evaluation_unavailable = True
    else:
        semantic_evaluation = build_semantic_evaluation_presentation(surface)

    # SV2-F (F-UX-2): the bounded cross-references for the "Excluded
    # listings" entries — attached to the presentation's exclusion
    # objects (same order, one-to-one). A reference exists only when the
    # same underlying source evidence (the verified assessment at the
    # stable (run, assessment_index) binding — never title / MPN text
    # matching) also carries verified semantic records and/or a
    # persisted review candidate. It changes no exclusion, no count,
    # and no quote arithmetic.
    if report_presentation is not None and semantic_evaluation is not None:
        surface_rows_by_index = {
            row.assessment_index: row for row in semantic_evaluation.rows
        }
        updated_exclusions = []
        for exclusion in report_presentation.exclusions:
            index = exclusion.assessment.assessment_index
            row = (
                surface_rows_by_index.get(index) if index is not None else None
            )
            if row is not None and (
                row.record_verified or row.candidate_id is not None
            ):
                updated_exclusions.append(
                    _DisplayExclusion(
                        assessment=exclusion.assessment,
                        exclusion_reason=exclusion.exclusion_reason,
                        cross_reference=ExclusionCrossReference(
                            anchor_id=row.anchor_id,
                            candidate_anchor=(
                                f"ai-candidate-{row.candidate_id}"
                                if row.candidate_id is not None
                                else None
                            ),
                            has_recorded_evaluation=row.record_verified,
                        ),
                    )
                )
            else:
                updated_exclusions.append(exclusion)
        report_presentation.exclusions = updated_exclusions

    context = {
        "run": run,
        "report_presentation": report_presentation,
        "snapshot_error": snapshot_error,
        "snapshot_created_at": snapshot_created_at,
        "has_snapshot": snapshot is not None,
        "start_error": start_error,
        "retry_error": retry_error,
        "review_candidates": review_candidates,
        # SV2-F: the bounded Semantic Evaluation summary + per-source
        # rows (the F-UX-1 fix: visible even when zero candidates are
        # admitted to human review) and the F-UX-2 exclusion
        # cross-references (parallel to report_presentation.exclusions
        # when present).
        "semantic_evaluation": semantic_evaluation,
        "semantic_evaluation_unavailable": semantic_evaluation_unavailable,
        "ai_working_quote_candidates": ai_working_quote_candidates,
        "ai_evidence_only_candidates": ai_evidence_only_candidates,
        "ai_needs_review_candidates": ai_needs_review_candidates,
        "ai_low_confidence_candidates": ai_low_confidence_candidates,
        "ai_hard_conflict_candidates": ai_hard_conflict_candidates,
        "ai_rejected_candidates": ai_rejected_candidates,
        "ai_unavailable_candidates": ai_unavailable_candidates,
        "reviewed_result": reviewed_result,
        "confirmed_count": confirmed_count,
        # FU1 presentation accuracy: truthful price-contributing counts
        # (may be lower than confirmed_count when a confirmed listing is
        # not price-eligible, e.g. UNKNOWN condition).
        "reviewed_confirmed_price_count": reviewed_confirmed_price_count,
        "reviewed_deterministic_price_count": reviewed_deterministic_price_count,
        # SV2-B2-B (B2-B4): the policy-aware V2 review surface (V2
        # PRIMARY runs only — empty for V1_FIRST, whose frozen
        # presentation is byte-identical). The AI MATCH is a proposal
        # (the persisted advisory class), never a verified identity;
        # the variant offers are display evidence only (never
        # same-product price, never a quote row).
        "v2_review_section": v2_review_section,
        "v2_same_product_awaiting": v2_same_product_awaiting,
        "v2_same_product_confirmed": v2_same_product_confirmed,
        "v2_variant_awaiting": v2_variant_awaiting,
        "v2_variant_confirmed": v2_variant_confirmed,
        "v2_rejected": v2_rejected,
        "v2_unavailable": v2_unavailable,
        "variant_offers": variant_offers,
        "comparable_child": comparable_child,
        "comparable_presentation": comparable_presentation,
        "comparable_decode_error": comparable_decode_error,
        "comparable_binding_error": comparable_binding_error,
        "comparable_start_error": comparable_start_error,
        # PRODUCT-INTEL.4D-C: display-only compact quote rows assembled
        # server-side. On the DENIED branch the projection contains no
        # vendor rows at all — this context value never carries vendor
        # commercial data for an unauthorized connection.
        "compact_quote": compact_quote,
        "compact_quote_unavailable": compact_quote_unavailable,
        # PRODUCT-INTEL.8A-FX-A1: display-only FX freshness evidence for
        # THIS run's own persisted FX snapshot (observation date, original
        # provider retrieval instant, LIVE/CACHE_HIT acquisition label).
        # None when the run has no FX evidence or the replay produced no
        # projection. Never carries vendor data, store IDs, or cache keys.
        "fx_evidence": fx_evidence,
        # PRODUCT-INTEL.4D-C-SEC: server-side network access authorization
        # for vendor commercial price visibility.  Boolean only — no raw payload,
        # no vendor rows, no sensitive metadata projected into template context.
        # Used for neutral messaging only, never as the row-hiding mechanism.
        "vendor_commercial_access_allowed": vendor_commercial_access_allowed,
        # PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A: bounded display-only
        # Vendor API status notice (ALLOWED connections only; None for a
        # DENIED connection and on any fail-closed outcome). It carries
        # no prices, no raw payload, and no fact beyond the persisted,
        # codec-validated vendor supplement result of this run.
        "vendor_api_status": vendor_api_status,
        # VENDOR-REFRESH-WEB: bounded display payload for the LATEST
        # refresh attempt (ALLOWED + COMPLETED parents only; None on
        # every DENIED context and for non-COMPLETED parents — the
        # DENIED page renders no refresh section at all). Carries no
        # raw payload content, exception text, or untrusted input.
        "vendor_refresh": vendor_refresh,
        # VENDOR-REFRESH-WEB FU1 (F2): bounded display payload for the
        # LAST USABLE VENDOR QUOTE (design §8.3 concept 3: the newest
        # codec-validated COMPLETED refresh with a SUCCESS/PARTIAL
        # lookup and at least one identity-bound observation) —
        # displayed separately from the latest attempt, labeled
        # historical, with its ORIGINAL retrieval timestamp; only set
        # when the latest attempt is not itself that quote. None for
        # DENIED contexts, non-COMPLETED parents, and when no usable
        # quote exists (never fabricated).
        "vendor_refresh_last_usable_quote": vendor_refresh_last_usable_quote,
        # VENDOR-REFRESH-WEB FU1 (F1): the bounded transient notice
        # state, BACKED by the persisted refresh state above (one of
        # the fixed vocabulary members — including the derived
        # ``completed_no_quote`` line — or None when the client-
        # supplied flag is absent, outside the vocabulary, or not
        # backed by persisted state; a forged flag renders no claim).
        "vendor_refresh_notice": vendor_refresh_notice,
        # True only in the ALLOWED + COMPLETED context: the template
        # renders the bounded "Vendor refresh" section (latest record
        # + transient notice + the POST action) only under it.
        "vendor_refresh_section": vendor_refresh_section,
        # PRODUCT-INTEL.4D-D: display-only Micron packaging alias audit,
        # built exclusively from the persisted alias snapshot (zero live
        # work). None means "no alias snapshot for this run"; the
        # unavailable flag means "persisted artifact failed closed".
        "micron_alias": micron_alias,
        "micron_alias_unavailable": micron_alias_unavailable,
    }

    return render(request, "web/research_detail.html", context)


@require_POST
def research_retry(request: HttpRequest, run_id: uuid.UUID) -> HttpResponse:
    """Retry a failed research run.

    POST-only. Creates a new ResearchRun from the failed run's request,
    executes it, and redirects to the new run's report.

    The old run remains unchanged in FAILED state.

    If retry_run itself fails (unexpected), the old run is shown with
    ?retry_error=1 so the user knows the retry was not started.

    If the new run's execution fails to start (but new_run exists), the new
    run is shown with ?start_error=1.
    """
    logger = getLogger(__name__)
    run = get_object_or_404(ResearchRun, pk=run_id)

    # Only allow retry for FAILED runs
    if run.current_state.name != "FAILED":
        return redirect("research-detail", run_id=run_id)

    try:
        new_run = retry_run(run)
    except Exception:
        logger.exception("retry_run failed for run %s", run_id)
        return _redirect_to_report(run, retry_error=True)

    try:
        execute_research_run(str(new_run.id))
    except ClaimExecutionFailed as exc:
        logger.warning("Execution claim failed for new run %s: %s", new_run.id, exc)
        return _redirect_to_report(new_run)
    except ExecutionError:
        return _redirect_to_report(new_run)
    except Exception:
        logger.exception("Unexpected error during retry execution for run %s", new_run.id)
        return _redirect_to_report(new_run, start_error=True)

    return _redirect_to_report(new_run)


@require_POST
def research_review(
    request: HttpRequest,
    run_id: uuid.UUID,
    candidate_id: uuid.UUID,
) -> HttpResponse:
    """Handle a human review action for an AI-assisted candidate.

    POST-only with CSRF. Accepts confirm, reject, remove, or undo.

    Web-side fail-closed binding validation (Step C):
    1. run must exist and match run_id
    2. candidate must exist and belong to run
    3. snapshot must exist
    4. snapshot must decode successfully
    5. decoded.request must equal run.to_research_request()
    6. assessment_index must be in range
    7. mapped assessment must pass the same binding helper used by GET

    Only on ALL checks passing is the runs service called.
    On any failure: no mutation, redirect back to detail.
    """
    from product_intelligence.runs import (
        CandidateNotFoundError,
        CrossRunReviewError,
        InvalidCandidateError,
        ReviewConflictError,
        RunNotReviewableError,
        confirm_candidate,
        reject_candidate,
        remove_candidate_from_working_quote,
        undo_review,
    )
    from product_intelligence.web.presentation import _check_candidate_binding
    from product_intelligence.research.price_result_codec import (
        PriceResultCodecError,
        decode_price_aggregation_result,
    )
    action = request.POST.get("action", "").strip().lower()

    if action not in ("confirm", "reject", "remove", "undo"):
        return redirect("research-detail", run_id=run_id)

    # Step C-1: load run
    run = get_object_or_404(ResearchRun, pk=run_id)

    # Step C-2: load candidate
    try:
        candidate = AiAssistedReviewCandidate.objects.get(id=candidate_id)
    except AiAssistedReviewCandidate.DoesNotExist:
        logger.warning(
            "Review action %s failed: candidate %s does not exist.",
            action, candidate_id,
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-3: candidate must belong to this run
    if candidate.run_id != run.id:
        logger.warning(
            "Review action %s failed: candidate %s belongs to run %s, not %s.",
            action, candidate_id, candidate.run_id, run_id,
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-4: snapshot must exist
    try:
        snapshot = run.price_intelligence_snapshot
    except PriceIntelligenceSnapshot.DoesNotExist:
        logger.warning(
            "Review action %s failed for candidate %s: run %s has no snapshot.",
            action, candidate_id, run_id,
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-5: snapshot must decode successfully
    try:
        decoded = decode_price_aggregation_result(
            snapshot.payload,
            schema_version=snapshot.schema_version,
        )
    except PriceResultCodecError:
        logger.warning(
            "Review action %s failed for candidate %s: snapshot decode error.",
            action, candidate_id,
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-6: decoded request must match run's request
    if decoded.request != run.to_research_request():
        logger.warning(
            "Review action %s failed for candidate %s: request mismatch.",
            action, candidate_id,
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-7: assessment_index must be in range
    if not (0 <= candidate.assessment_index < len(decoded.assessments)):
        logger.warning(
            "Review action %s failed for candidate %s: index %d out of range [0, %d).",
            action, candidate_id, candidate.assessment_index, len(decoded.assessments),
        )
        return redirect("research-detail", run_id=run_id)

    # Step C-8: binding helper must pass (policy-specific routing —
    # SV2-B2-B B2-B4): a V2 candidate (persisted v2_review_admission
    # non-NULL) is validated with the V2 structural binding — the
    # frozen FU3B eligibility triple does NOT apply (the V2-admitted
    # assessments are precisely the ones it excludes; a legitimate
    # U4 / U5 candidate must not be incorrectly blocked). A V1
    # candidate is validated with the frozen V1 binding (byte-
    # identical — the historical path is not weakened). This remains a
    # SUPPLEMENTARY fail-closed pre-filter: the service-owned
    # verification (the policy-first guard + the trusted persisted-
    # state re-verification) is the authority for every caller.
    assessment = decoded.assessments[candidate.assessment_index]
    if candidate.v2_review_admission is not None:
        binding_holds = v2_candidate_structurally_binds(
            candidate, assessment
        )
    else:
        binding_holds = _check_candidate_binding(candidate, assessment, logger)
    if not binding_holds:
        logger.warning(
            "Review action %s failed for candidate %s: binding validation failed.",
            action, candidate_id,
        )
        return redirect("research-detail", run_id=run_id)

    # The legacy V1 HARD_CONFLICT confirm pre-check applies to V1
    # candidates only (policy-specific routing, SV2-B2-B B2-B4): for a
    # V2 candidate the class-appropriate rules are the service's and
    # the trusted partition's — a suspected-variant confirmation is a
    # legitimate human review decision (the offer is displayed, never
    # priced), and a same-product hard-conflict term is refused at the
    # partition (the frozen term check over the persisted dimensions),
    # exactly as the V1 legacy derivation refuses it.
    if action == "confirm" and candidate.v2_review_admission is None:
        disposition = _classify_bound_candidate_for_working_quote(
            candidate,
            assessment,
        )
        if disposition == "HARD_CONFLICT":
            logger.warning(
                "Review confirm blocked for candidate %s on run %s: "
                "explicit hard identity conflict.",
                candidate_id,
                run_id,
            )
            return redirect("research-detail", run_id=run_id)

    # All binding and policy checks passed — call the runs service
    fn = {
        "confirm": confirm_candidate,
        "reject": reject_candidate,
        "remove": remove_candidate_from_working_quote,
        "undo": undo_review,
    }[action]

    try:
        fn(candidate_id, run_id=run_id)
    except (
        CandidateNotFoundError,
        CrossRunReviewError,
        InvalidCandidateError,
        ReviewConflictError,
        RunNotReviewableError,
    ):
        logger.warning(
            "Review action %s failed for candidate %s on run %s",
            action, candidate_id, run_id,
        )
        return redirect("research-detail", run_id=run_id)
    except Exception:
        logger.exception(
            "Unexpected error during review action %s for candidate %s",
            action, candidate_id,
        )
        return redirect("research-detail", run_id=run_id)

    return redirect("research-detail", run_id=run_id)


@require_POST
def research_comparables(
    request: HttpRequest,
    run_id: uuid.UUID,
) -> HttpResponse:
    """Trigger (or re-trigger) comparable research for a completed run.

    POST-only. Redirects back to research-detail after every bounded outcome.

    Flow:
    1. Load the parent ResearchRun (404 if missing).
    2. Call frozen trigger_comparable_research(run.id).
    3. If trigger returns COMPLETED child -> redirect (idempotent).
    4. If trigger returns RUNNING child -> redirect (already executing).
    5. If trigger returns PENDING child -> execute synchronously with default
       providers -> redirect.
    6. On ComparableResearchTriggerError -> redirect with
       ?comparable_start_error=1.
    7. On ComparableResearchExecutionError or ComparableResearchClaimError
       -> redirect normally (child state is authoritative).
    8. On unexpected exception -> log + redirect with
       ?comparable_start_error=1.
    """
    logger = getLogger(__name__)
    run = get_object_or_404(ResearchRun, pk=run_id)

    # Trigger (idempotent)
    try:
        child = trigger_comparable_research(run.id)
    except ComparableResearchTriggerError:
        logger.warning(
            "Comparable research trigger failed for run %s", run.id
        )
        return redirect(
            f"/research/{run.id}?comparable_start_error=1"
        )

    # Already terminal (COMPLETED) or RUNNING
    if child.state in (
        ComparableResearchState.COMPLETED,
        ComparableResearchState.RUNNING,
    ):
        return redirect("research-detail", run_id=run.id)

    # PENDING — execute synchronously
    try:
        execute_comparable_research_with_default_providers(child.id)
    except ComparableResearchExecutionError:
        # Bounded failure: child already terminalised FAILED by 7C-B
        pass
    except ComparableResearchClaimError:
        # Race: another request claimed the child after trigger returned it.
        # Child state is authoritative; redirect normally.
        pass
    except Exception:
        logger.exception(
            "Unexpected error during comparable research execution "
            "for child %s (run %s)", child.id, run.id
        )
        return redirect(
            f"/research/{run.id}?comparable_start_error=1"
        )

    return redirect("research-detail", run_id=run_id)


@require_POST
def research_vendor_refresh(
    request: HttpRequest,
    run_id: uuid.UUID,
) -> HttpResponse:
    """Trigger one vendor-only commercial refresh for a COMPLETED run.

    VENDOR-REFRESH-WEB. POST-only, CSRF-protected (the standard Django
    CSRF middleware; there is no ``csrf_exempt`` anywhere on this
    path). Bounded flow:

    1. **Access gate first, fail-closed:** the existing frozen
       4D-C-SEC corporate Vendor Price access policy
       (``vendor_price_access_allowed`` over ``REMOTE_ADDR`` /
       ``PI_VENDOR_PRICE_ALLOWED_CIDRS``) authorizes the operation.
       A DENIED request is redirected to the report with ZERO database
       access and ZERO mutation (it learns nothing: no refresh fact of
       any kind — no existence, state, operator, price, or error).
    2. **One shared decision:** the serialized trigger + claim decision
       (``trigger_and_claim_vendor_refresh`` — the SAME service the
       management command uses; single-winner execution, the five-
       minute cooldown, the in-progress refusal, and the M3 Option A
       post-claim execution ownership are preserved verbatim). The
       web trigger records the bounded ``WEB_UI`` trigger source and
       the bounded web operator literal (never
       ``MANAGEMENT_COMMAND``; provenance, not authentication).
    3. **Post-commit execution, once:** only for the child THIS
       request created and claimed, through the public execution API
       (``execute_claimed_vendor_refresh_with_default_providers``) —
       the existing Vendor API adapter is queried at most once and
       never retried. No public market research is repeated: the
       parent run, its price snapshot, Machine Price, Reviewed Price,
       matching decisions, and every historical artifact are untouched.
    4. **Bounded outcome:** every path redirects to the report with
       one of the fixed ``?vendor_refresh=`` notice states
       (completed / failed / in_progress / cooldown / not_eligible /
       error) — never raw exception text, never untrusted input.

    GET alone is never enough for this action (405): it is a
    privileged mutation that spends Vendor API traffic and writes
    durable commercial-evidence rows, so it is POST-only.
    """
    logger = getLogger(__name__)

    # 1. Access gate BEFORE any database access (fail-closed; the
    # DENIED request mutates nothing and reads nothing).
    if not vendor_price_access_allowed(request):
        return redirect("research-detail", run_id=run_id)

    run = get_object_or_404(ResearchRun, pk=run_id)

    # 2. The one shared serialized decision (no force_repeat: the web
    # surface has no cooldown bypass — a cooldown refusal is reported
    # and left untouched, zero mutation, zero network).
    decision = trigger_and_claim_vendor_refresh(
        run.id,
        operator=_WEB_REFRESH_OPERATOR,
        trigger_source=VendorRefreshTriggerSource.WEB_UI,
    )

    if decision.kind in (
        VendorRefreshTriggerDecision.KIND_IN_PROGRESS,
        VendorRefreshTriggerDecision.KIND_IN_PROGRESS_ANOMALY,
    ):
        return redirect(f"/research/{run.id}?vendor_refresh=in_progress")
    if decision.kind == VendorRefreshTriggerDecision.KIND_COOLDOWN:
        return redirect(f"/research/{run.id}?vendor_refresh=cooldown")
    if decision.kind == VendorRefreshTriggerDecision.KIND_INELIGIBLE:
        return redirect(f"/research/{run.id}?vendor_refresh=not_eligible")
    if decision.kind == VendorRefreshTriggerDecision.KIND_DATABASE_BUSY:
        return redirect(f"/research/{run.id}?vendor_refresh=error")

    # 3. KIND_CREATED — post-commit execution through the public
    # execution API, exactly once, for the child THIS request created
    # and claimed (M3 Option A preserved: a pre-existing PENDING
    # child is never claimed or executed by this surface).
    claimed = decision.created_child
    flag = "error"
    try:
        row = execute_claimed_vendor_refresh_with_default_providers(claimed.id)
    except VendorRefreshExecutionError as err:
        # Bounded executor outcome: a persisted failure reason means
        # the child is durably FAILED (reported as such); every other
        # bounded reason (terminalization not recorded / outcome
        # unknown / state anomalies / contract defects) is a bounded
        # error — no raw text, no untrusted input.
        if err.reason in _VENDOR_REFRESH_PERSISTED_FAILURE_REASONS:
            flag = "failed"
        else:
            logger.warning(
                "Vendor refresh executor bounded outcome for run %s: %s",
                run_id,
                err.reason,
            )
            flag = "error"
    except Exception:
        # A non-bounded raise (the pilot_check non-zero class): log
        # server-side, redirect with the bounded notice. No raw text
        # reaches the browser.
        logger.exception(
            "Unexpected error during vendor refresh execution "
            "for run %s", run_id
        )
        flag = "error"
    else:
        # The executor returns the ACTUAL durable terminal row (T1, or
        # the T2/T4 reconciliation read) — reported verbatim, never
        # assumed.
        if row.state == VendorRefreshState.COMPLETED:
            flag = "completed"
        elif row.state == VendorRefreshState.FAILED:
            flag = "failed"
        else:
            flag = "error"

    # 4. Redirect (Post/Redirect/Get): the next GET renders the
    # latest refresh record + the bounded transient notice.
    return redirect(f"/research/{run.id}?vendor_refresh={flag}")
