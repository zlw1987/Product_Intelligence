"""PRODUCT-INTEL.SEMANTIC-V2-F — semantic result visibility and product
UX (rendered-page acceptance over the actual report views/templates).

ZERO new live model calls (FakeSemanticModelTransport recorded /
constructed responses only — the existing B2-B web isolation mechanism,
explicitly labeled RECORDED_RESPONSE_CONSTRUCTED); ZERO production
vendor calls; disposable test database only (the suite's in-memory
Django test DB — the documented isolation).

The thirteen mandated scenarios of the task of record (F-UX-1 / F-UX-2 /
F-UX-3 reproduction + resolution, the semantic evaluation summary, the
per-source recorded-decision presentation, the tamper / foreign /
unbound fail-closed controls, the V1_FIRST legacy + mixed-policy
isolation, and the authority invariance pins) are exercised over the
ACTUAL report view (``research_detail``) — real templates, real
context, positive AND negative rendered-content assertions.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from django.test import Client
from django.urls import reverse

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.execution.semantic_decision_v2_execution import (
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research import (
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    ExtractionMethod,
    ListingObservation,
    aggregate_listing_prices,
    assess_listing_identity,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
)
from product_intelligence.research.price_result_codec import (
    decode_price_aggregation_result,
)
from product_intelligence.runs import (
    confirm_candidate,
    create_v2_review_candidates,
    derive_semantic_evaluation_surface,
    SemanticEvaluationSurfaceError,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchRun,
    SemanticDecisionRecord as SemanticDecisionRecordRow,
)
from product_intelligence.semantic.runtime_v2 import (
    PRIMARY_MODEL_V2,
    SemanticRuntimeV2,
)
from product_intelligence.semantic.transport import FakeSemanticModelTransport
from product_intelligence.web.presentation import (
    PLACEHOLDER_SOURCE_URLS,
    SEMANTIC_REASON_DISPLAY,
    SOURCE_LINK_STATE_MISSING,
    SOURCE_LINK_STATE_PLACEHOLDER,
    SOURCE_LINK_STATE_SAFE,
    SOURCE_LINK_STATE_UNSAFE,
    source_link_state,
)

# ---------------------------------------------------------------------------
# Construction helpers (the existing isolated test-construction path of
# record: explicit run construction + the production V2 candidate
# producer + the fake model transport — zero live calls)
# ---------------------------------------------------------------------------

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"
#: The recorded F-UX-3 placeholder (the corpus-derived no-URL sentinel
#: of the REAL-PRODUCT-UAT construction of record).
PLACEHOLDER_URL = "https://recorded-in-repo/see-provenance"


def _v2_response(
    decision: str = "MATCH",
    confidence: str = "HIGH",
    reason_code: str = "MATCH_DESCRIPTION_AND_ATTRIBUTES",
    matched_attributes: list[dict] | None = None,
    conflicting_attributes: list[dict] | None = None,
    conflict_classes: list[str] | None = None,
    missing_critical: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "decision": decision,
            "confidence": confidence,
            "reason_code": reason_code,
            "matched_attributes": matched_attributes or [],
            "conflicting_attributes": conflicting_attributes or [],
            "missing_critical_attributes": missing_critical or [],
            "conflict_classes": conflict_classes or [],
        }
    )


def _v2_runtime(response: str) -> SemanticRuntimeV2:
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses={"UNKNOWN": response},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


def _runtime_all_fail() -> SemanticRuntimeV2:
    """Both attempts fail (the recorded runtime-failure shape)."""
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


def _observation(url: str = URL, **kw) -> ListingObservation:
    base = dict(
        source_url=url,
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Generic drive",
        price_text="1500",
        currency_text="USD",
        availability_text="In stock",
        condition_text="New",
    )
    base.update(kw)
    return ListingObservation(**base)


#: The U1 worst case (the requested MPN in the title only — V2-eligible,
#: deterministically rejected).
OBS_U1 = _observation(
    product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"
)
#: The U5 in-shape near miss (single substitution — V2-eligible).
OBS_U5 = _observation(manufacturer_part_number_text="MZ-QL23T800B")
#: The U4 no-MPN shape (usable title, no MPN evidence anywhere).
OBS_U4 = _observation(product_title="Enterprise NVMe SSD 3.84TB")
#: The deterministic exact (not V2-eligible).
OBS_EXACT = _observation(manufacturer_part_number_text="MZ-QL23T800")
#: The C1 explicit incompatible MPN (not V2-eligible).
OBS_C1 = _observation(
    manufacturer_part_number_text="ZZ-9999-DIFFERENT",
    product_title="ZZ 9999 Different product",
)


@pytest.fixture
def client() -> Client:
    return Client()


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    SemanticDecisionRecordRow.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _build_run(
    *,
    policy: str,
    observations: tuple[ListingObservation, ...] = (OBS_U1,),
    v2_response: str | None = None,
    runtime_factory=None,
    create_v2_candidate: bool = False,
    create_v1_candidate: bool = False,
    final_state: str = "COMPLETED",
) -> ResearchRun:
    """An explicitly constructed run with a persisted snapshot (+ the
    V2 ledger rows and the candidate shape requested). RECORDED /
    CONSTRUCTED evidence only (fake transport — zero live calls)."""
    if runtime_factory is None:
        runtime_factory = _v2_runtime
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    assessments = tuple(
        assess_listing_identity(REQUEST, normalize_listing_observation(o))
        for o in observations
    )
    price_result = aggregate_listing_prices(REQUEST, assessments)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=encode_price_aggregation_result_v2(price_result),
    )
    if v2_response is not None:
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=runtime_factory(v2_response),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
    if create_v2_candidate:
        create_v2_review_candidates(run)
    elif create_v1_candidate:
        obs = observations[0]
        AiAssistedReviewCandidate.objects.create(
            run=run,
            assessment_index=0,
            source_url=obs.source_url,
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title=obs.product_title or "",
            candidate_mpn_field=obs.manufacturer_part_number_text or "",
            candidate_sku=obs.sku_text or "",
            evidence_source="TITLE_TEXT",
            semantic_confidence="HIGH",
            semantic_reason_code="",
            semantic_matched_attributes=[],
            semantic_conflicting_attributes=[],
            actual_provider="amax",
            actual_model="qwen3.8-27b",
            prompt_version="1.0",
        )
    if final_state == "COMPLETED":
        run.transition_to(ResearchRunState.COMPLETED)
    elif final_state == "PARTIALLY_COMPLETED":
        run.transition_to(ResearchRunState.PARTIALLY_COMPLETED)
    return run


def _detail_url(run: ResearchRun) -> str:
    return reverse("research-detail", kwargs={"run_id": run.id})


def _get(client: Client, run: ResearchRun) -> Client:
    response = client.get(_detail_url(run))
    assert response.status_code == 200
    return response


def _confirm_via_web(client: Client, run: ResearchRun) -> str:
    """The EXISTING authorized human-review workflow (the POST of
    record) — never an out-of-band state write."""
    candidate = AiAssistedReviewCandidate.objects.get(run=run)
    response = client.post(
        reverse(
            "research-review",
            kwargs={"run_id": run.id, "candidate_id": candidate.id},
        ),
        {"action": "confirm"},
    )
    assert response.status_code == 302
    return str(candidate.id)


def _section(html: str) -> str:
    """The rendered Semantic evaluation section (bounded)."""
    i = html.index('<section id="semantic-evaluation">')
    j = html.index("</section>", i)
    return html[i : j + len("</section>")]


def _counts_block(section: str) -> str:
    """The rendered summary counts block (bounded)."""
    i = section.index('<dl class="pi-summary">')
    j = section.index("</dl>", i)
    return section[i : j + len("</dl>")]


def _decode_assessments(run: ResearchRun):
    """The run's persisted, decoded assessment tuple (the same
    read-side decode the report uses)."""
    snapshot = run.price_intelligence_snapshot
    result = decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    )
    return result.assessments


def _case_id_for(url: str, index: int) -> str:
    """The V2 case-id scheme (the existing execution-layer convention).
    """
    import hashlib

    return f"candidate-{hashlib.sha256(url.encode()).hexdigest()[:8]}-{index}"


class _MixedCaseRuntime:
    """A recorded-response runtime with PER-CASE responses (the
    constructed-evidence mechanism — zero live calls): the primary
    transport answers each case with its own recorded response, in
    dispatch order (the case_ids convention of the fake transport).
    """

    def __init__(self, by_url: dict, observations: tuple) -> None:
        case_ids = tuple(
            _case_id_for(o.source_url, i) for i, o in enumerate(observations)
        )
        responses = {
            cid: by_url[o.source_url] for cid, o in zip(case_ids, observations)
        }
        self.runtime = SemanticRuntimeV2(
            primary_transport=FakeSemanticModelTransport(
                responses=responses,
                case_ids=case_ids,
                provider_reported_model=PRIMARY_MODEL_V2,
            ),
            fallback_transport=FakeSemanticModelTransport(
                responses=None,
                failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
                provider_reported_model="fallback-model",
            ),
        )


# ===========================================================================
# Scenario 1 — MATCH with an admissible same-product proposal awaiting
# review (the summary is visible WITH the admitted candidate)
# ===========================================================================


class TestMatchAdmittedAwaitingReview:
    def test_the_summary_and_the_admitted_row_render(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB"}
                ]
            ),
            create_v2_candidate=True,
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # Positive: the completed state + the reconciled counts.
        assert "Semantic evaluation completed" in section
        assert "<dd>1</dd>" in _counts_block(section)
        assert "1 possible same product" in section
        # SV2-F-FU1 F3 (mandated population labeling): the persisted
        # candidate population is distinct from the verified V2
        # admission count.
        assert "Persisted review candidates (separate population)" in section
        assert "Verified V2 admissions" in section
        assert "1 awaiting review" in section
        # Positive: the per-source recorded decision (Workstream C).
        assert "possible same product (model proposal)" in section
        assert "(high confidence)" in section
        assert "The description and key attributes (capacity, interface, form factor, role) match." in section
        assert "Capacity: 3840GB" in section
        assert (
            "Review admission:</strong> admitted to human review as a "
            "same-product proposal" in section
        )
        assert "Human review:</strong> awaiting review" in section
        # The deterministic disposition is shown separately from the model.
        assert "Deterministic identity:</strong> deterministic identity not established" in section
        assert "the requested MPN appears in the listing title" in section
        # The candidate card (the existing review workflow) is linked.
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert "Review entry</a>" in section
        assert f"#ai-candidate-{candidate.id}" in html
        assert "Confirm proposal" in html
        # Negative: no Reviewed Price contribution before confirmation,
        # and the model MATCH is not claimed as verified identity (the
        # disclaimer is the only occurrence of that phrase).
        assert "contributing to the Reviewed Price" not in html
        assert "Confirmed same-product offers" not in html
        assert "never a verified identity" in html

    def test_unreviewed_candidate_carries_no_price_authority(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        html = _get(client, run).content.decode("utf-8")
        # The frozen B2-B behavior: an unreviewed V2 candidate is never
        # auto-included (no quote row, no reviewed price).
        assert "Quote only — AI-assisted" not in html
        assert "Reviewed comparable price group" not in html


# ===========================================================================
# Scenario 2 — MATCH refused by B1 (grounded bar not met): displayed as
# not admitted, with NO review action and NO candidate
# ===========================================================================


class TestMatchRefusedByB1:
    def test_refused_match_remains_visibly_non_admitted(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U4,),
            v2_response=_v2_response(),
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # Positive: the recorded MATCH is displayed ...
        assert "possible same product (model proposal)" in section
        # ... and the bounded refusal is displayed (the amendment's
        # "not admitted — <reason>" state; the U4 no-MPN grounded-bar
        # refusal in its recorded generic phrasing — the exact
        # sub-reason is classifier-only, the module's recorded display
        # limitation).
        assert (
            "Review admission:</strong> not admitted to human review — "
            "the recorded match did not meet the review-admission "
            "evidence bar for this no-MPN shape" in section
        )
        # Negative: no review candidate was (or could be) minted by the
        # display — no card, no action of any kind.
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        assert "Review entry</a>" not in section
        assert 'value="confirm"' not in html
        assert 'value="reject"' not in html
        assert "same-product proposals awaiting review" not in html
        # The summary stays visible with zero admitted (F-UX-1).
        assert "Semantic evaluation completed" in section
        assert "0 awaiting review" in section


# ===========================================================================
# Scenario 3 — all evaluations UNCERTAIN, zero admitted candidates
# (the F-UX-1 core: the summary MUST remain visible)
# ===========================================================================


class TestAllUncertainZeroAdmitted:
    def test_summary_visible_with_zero_admitted_candidates(
        self, client
    ) -> None:
        obs_a = _observation(url="https://e.com/a")
        obs_b = _observation(url="https://e.com/b", product_title="Generic enterprise SSD")
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_a, obs_b),
            v2_response=_v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # Positive: the evaluation is visible with its recorded outcome.
        assert "Semantic evaluation completed" in section
        assert "2 undetermined" in section
        assert "Key identity attributes are missing from the published evidence" in section
        assert "Packaging / sales unit" in section  # the missing dimension
        assert (
            "not admitted to human review — the recorded decision could "
            "not determine the product" in section
        )
        # The zero-admitted summary line (F-UX-1: candidate absence is
        # never rendered as "no semantic evidence"). SV2-F-FU1 F3:
        # the persisted population line is distinct from the verified
        # V2 admission count (zero here).
        assert "Persisted review candidates (separate population)" in section
        assert "Verified V2 admissions" in section
        assert "0 awaiting review" in section
        # Negative: no candidate cards, no review actions, no price.
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        assert 'value="confirm"' not in html
        assert 'value="reject"' not in html
        assert "no recorded evaluation" not in html.lower()
        assert "no semantic evidence" not in html.lower()


# ===========================================================================
# Scenario 4 — NO_MATCH with a concrete hard conflict
# ===========================================================================


class TestNoMatchHardConflict:
    def test_hard_conflict_rendered_with_its_dimension(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U5,),
            v2_response=_v2_response(
                decision="NO_MATCH",
                confidence="HIGH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # Positive: the recorded decision + the concrete conflict.
        assert "different product" in section
        assert "(high confidence)" in section
        assert "The storage capacity differs." in section
        assert "Capacity: 3840GB vs 1920GB" in section
        assert "Conflicting dimensions:</strong> Capacity: 3840GB vs 1920GB" in section
        assert "NO_MATCH_CAPACITY" in section  # the bounded code label
        assert (
            "not admitted to human review — the recorded decision is a "
            "different product" in section
        )
        # Negative: a NO_MATCH never carries a review action or a
        # candidate (display only).
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        assert 'value="confirm"' not in html
        assert "Review entry</a>" not in section




# ===========================================================================
# Scenario 5 — mixed MATCH / NO_MATCH / UNCERTAIN with reconciled counts
# ===========================================================================


class TestMixedReconciledCounts:
    def test_counts_reconcile_to_the_persisted_population(self, client) -> None:
        obs_match = _observation(
            url="https://e.com/m",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_nomatch = _observation(
            url="https://e.com/n",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_uncertain = _observation(
            url="https://e.com/u", product_title="Enterprise NVMe SSD 3.84TB"
        )
        observations = (obs_match, obs_nomatch, obs_uncertain)
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,  # ledger built explicitly below (per-case)
        )
        assessments = _decode_assessments(run)
        by_url = {
            "https://e.com/m": _v2_response(),
            "https://e.com/n": _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
            "https://e.com/u": _v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        }
        outcomes = evaluate_semantic_matches_v2(
            run.to_research_request(),
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_MixedCaseRuntime(by_url, observations).runtime,
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        # The production V2 candidate producer (the isolated test-
        # construction path of record) over the just-persisted rows.
        created = create_v2_review_candidates(run)
        assert len(created) == 1

        response = _get(client, run)
        html = response.content.decode("utf-8")
        section = _section(html)
        # The reconciled counts (each population counted exactly once).
        block = _counts_block(section)
        assert "1 possible same product" in section
        assert "1 different product" in section
        assert "1 undetermined" in section
        # eligible candidates = 3 (all V2-eligible shapes)
        assert "<dd>3</dd>" in block
        # The candidate: only the U1 MATCH was admitted (the NO_MATCH and
        # the U4-UNCERTAIN are refused by the frozen boundary).
        admitted = AiAssistedReviewCandidate.objects.filter(run=run)
        assert admitted.count() == 1
        assert admitted.first().assessment_index == 0
        surface = response.context["semantic_evaluation"]
        assert surface.evaluated_count == 3
        assert surface.match_count == 1
        assert surface.no_match_count == 1
        assert surface.uncertain_count == 1
        assert surface.eligible_candidate_count == 3
        assert surface.review_candidate_count == 1
        assert surface.assessments_without_recorded_evidence == 0
        assert surface.runtime_failure_count == 0
        assert surface.unverified_row_count == 0
        # A review candidate is never counted as an additional evaluation.
        assert surface.evaluated_count == 3  # not 4


# ===========================================================================
# Scenario 6 — evaluation unavailable, failed, or not invoked (no
# fabricated semantic decisions)
# ===========================================================================


class TestUnavailableFailedNotInvoked:
    def test_legacy_run_without_ledger_rows_shows_explicit_unavailable(
        self, client
    ) -> None:
        # A V2-eligible candidate with NO ledger row (the pre-S2-C /
        # legacy shape): absence is rendered as the explicit unavailable
        # state — never NO_MATCH, never UNCERTAIN, never "not invoked".
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=None,
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "no recorded evaluation evidence" in section.lower()
        assert "Applicable candidates (deterministically unresolved)</dt>" in section
        assert "<dd>1</dd>" in _counts_block(section)
        # Negative: no fabricated decision of any kind at the row level
        # (the summary's zero counts are the reconciled persisted
        # population, not a decision).
        assert "Model decision:" not in section
        assert "possible same product (model proposal)" not in section
        assert "not invoked" not in section.lower()

    def test_in_progress_run_shows_lifecycle_backed_state(
        self, client
    ) -> None:
        # The persisted lifecycle (RUNNING) supports the in-progress
        # claim — no snapshot, no counts, no decision.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            final_state="RUNNING",
            v2_response=None,
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "This run has not completed" in section
        # Negative: no evaluation claims while the run is in progress.
        assert "Semantic evaluation completed" not in section
        assert "<dl class=\"pi-summary\">" not in section

    def test_completed_run_without_price_result_shows_unavailable(
        self, client
    ) -> None:
        # A terminal run whose price result cannot be loaded (no
        # snapshot): the neutral unavailable line — never a decision.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            final_state="PARTIALLY_COMPLETED",
            v2_response=None,
        )
        PriceIntelligenceSnapshot.objects.filter(run=run).delete()
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "No recorded semantic evaluation evidence is available" in section
        assert "possible same product" not in section

    def test_runtime_failure_is_counted_separately_not_as_a_decision(
        self, client
    ) -> None:
        # The runtime-failure shape: build the ledger over the failed
        # evaluation (both attempts fail — the recorded shape).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        outcomes = evaluate_semantic_matches_v2(
            run.to_research_request(),
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_runtime_all_fail(),
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "evaluation failed at runtime" in section
        assert "Evaluation failures (separately)" in section
        assert "1</dd>" in _counts_block(section)
        # Negative: the failure is not a decision.
        assert "Model decision:" not in section
        assert "possible same product (model proposal)" not in section
        # And it carries no review action.
        assert 'value="confirm"' not in html


# ===========================================================================
# Scenario 7 — human-confirmed same product WITH a valid Reviewed Price
# contribution (the semantic row and the price surface agree)
# ===========================================================================


class TestConfirmedWithPriceContribution:
    def test_confirmed_same_product_contributes_and_displays(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        _confirm_via_web(client, run)
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # The semantic row: admitted + confirmed (the review state is
        # the persisted workflow fact).
        assert (
            "Review admission:</strong> admitted to human review as a "
            "same-product proposal" in section
        )
        assert "Human review:</strong> confirmed by the reviewer" in section
        # The price surface: the verified contribution (frozen B2-B).
        assert "<h2>Reviewed price</h2>" in html
        assert "1 human-confirmed AI-assisted listing" in " ".join(html.split())
        assert "contributing to the Reviewed Price" in html
        # The counts: 1 evaluated / 1 admitted / 1 confirmed.
        assert "1 confirmed" in section
        assert "0 awaiting review" in section

    def test_machine_price_snapshot_is_byte_invariant(
        self, client
    ) -> None:
        # The new presentation cannot change the Machine Price
        # snapshot: the persisted payload bytes are identical before
        # and after the semantic GETs and the confirm action.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        before = hashlib.sha256(
            json.dumps(snapshot.payload, sort_keys=True).encode()
        ).hexdigest()
        _confirm_via_web(client, run)
        _get(client, run)
        _get(client, run)
        snapshot.refresh_from_db()
        after = hashlib.sha256(
            json.dumps(snapshot.payload, sort_keys=True).encode()
        ).hexdigest()
        assert before == after


# ===========================================================================
# Scenario 8 — human-confirmed same product WITHOUT a Reviewed Price
# contribution (insufficient commercial evidence — displayed truthfully)
# ===========================================================================


class TestConfirmedWithoutPriceContribution:
    def test_confirmed_candidate_without_price_is_not_overclaimed(
        self, client
    ) -> None:
        obs_noprice = _observation(
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text=None,
            currency_text=None,
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_noprice,),
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        _confirm_via_web(client, run)
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # The review state is CONFIRMED (a persisted workflow fact) ...
        assert "Human review:</strong> confirmed by the reviewer" in section
        assert "1 confirmed" in section
        # ... but the price contribution is truthfully absent: the
        # candidate is NOT represented as having contributed a trusted
        # price (no persisted price evidence).
        assert "Reviewed comparable price group" not in html
        assert "not price-eligible for the Reviewed Price" in html
        assert "no persisted price evidence" in html
        assert "contributing to the Reviewed Price" not in html


# ===========================================================================
# Scenario 9 — suspected variant awaiting / confirmed for comparison,
# remaining OUTSIDE same-product price authority
# ===========================================================================


def _variant_response() -> str:
    return _v2_response(
        conflicting_attributes=[
            {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
        ],
        conflict_classes=["REVISION_OR_SUFFIX"],
    )


class TestSuspectedVariantOutsidePriceAuthority:
    def test_awaiting_variant_proposal_displays_as_variant(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_variant_response(),
            create_v2_candidate=True,
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert (
            "Review admission:</strong> admitted to human review as a "
            "suspected-variant proposal" in section
        )
        assert "Revision / suffix: B suffix" in section
        # No same-product price authority while awaiting.
        assert "Reviewed comparable price group" not in html

    def test_confirmed_variant_renders_only_the_variant_offers(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_variant_response(),
            create_v2_candidate=True,
        )
        _confirm_via_web(client, run)
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "confirmed by the reviewer" in section
        # The separate labeled Variant Offers block (frozen B2-B3).
        assert "Variant Offers" in html
        assert "Suspected variant — pending verification" in html
        # Zero same-product price leakage (the zero-leakage pin).
        assert "<h2>Reviewed price</h2>" not in html
        assert "Human Confirmed" not in html
        assert "contributing to the Reviewed Price" not in html


# ===========================================================================
# Scenario 10 — V1 Excluded and V2 Confirmed overlap (F-UX-2): truthful
# cross-section presentation, no implied reversal, no dedup
# ===========================================================================


class TestV1ExcludedV2ConfirmedOverlap:
    def test_both_sections_cross_reference_without_reversal(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        _confirm_via_web(client, run)
        html = _get(client, run).content.decode("utf-8")
        # (a) The excluded-listing entry (the V1 deterministic exclusion)
        # is still present with its V1 reason ...
        assert "<h3>Excluded listings</h3>" in html
        assert "3C rejection reason:</strong> NO_EXPLICIT_MPN_EVIDENCE" in html
        # ... and it cross-references the semantic section + the
        # human-review proposal (the same underlying evidence, the
        # stable (run, index) binding).
        assert "Cross-reference:</strong> This source also appears in" in html
        assert '<a href="#semantic-row-0">Semantic' in html
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert f'<a href="#ai-candidate-{candidate.id}">human-review' in html
        # The cross-reference states the two authorities explicitly
        # (whitespace-normalized: the template wraps the line).
        normalized = " ".join(html.split())
        assert (
            "A human-confirmed semantic review does not reverse this "
            "deterministic identity disposition" in normalized
        )
        # (b) The candidate card carries the deterministic disposition
        # note (the model proposal does not reverse the exclusion).
        assert "Deterministic identity: rejected" in html
        assert (
            "confirming a proposal does not reverse the deterministic "
            "exclusion" in html
        )
        # (c) The price partitions are preserved: the same-product
        # contribution exists (confirmed) and the deterministic
        # exclusion evidence is not removed / re-aggregated.
        assert "<h2>Reviewed price</h2>" in html
        assert "1 human-confirmed AI-assisted listing" in " ".join(html.split())
        # The excluded entry is still excluded (no dedup of the
        # evidence — both sections keep their own rows).
        assert html.count("MZ-QL23T800 Enterprise NVMe SSD 3.84TB") >= 2


# ===========================================================================
# Scenario 11 — missing, placeholder, unsafe and valid source URLs
# (F-UX-3): never rendered as a trustworthy source link
# ===========================================================================


class TestSourceLinkStates:
    def test_placeholder_url_is_never_hyperlinked(self, client) -> None:
        obs_placeholder = _observation(
            url=PLACEHOLDER_URL,
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_placeholder,),
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        # Explicit unavailable state ...
        assert "Source link unavailable" in section
        # ... the recorded URL stays visible as data (source identity
        # retained) ...
        assert PLACEHOLDER_URL in section
        # ... but is NEVER an href (the recorded F-UX-3 defect).
        assert f'href="{PLACEHOLDER_URL}"' not in html
        # The candidate card + excluded listing carry the same state.
        assert html.count("Source link unavailable") >= 2

    def test_unsafe_url_is_never_hyperlinked(self, client) -> None:
        obs_unsafe = _observation(
            url="javascript:alert(1)",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_unsafe,),
            v2_response=_v2_response(),
        )
        html = _get(client, run).content.decode("utf-8")
        assert 'href="javascript:alert(1)"' not in html
        assert "javascript:alert(1)" in html  # shown as data, escaped
        assert "Source link unavailable" in html

    def test_missing_url_helper_and_unbound_card_state(self, client) -> None:
        # The missing-URL display state is the bounded guard for a
        # falsy recorded URL (the persisted contract requires a source
        # URL on every listing observation, so the page-level missing
        # state is exercised through the helper + the unbound-card
        # unavailable state, which renders no source link at all).
        assert source_link_state(None) == SOURCE_LINK_STATE_MISSING
        assert source_link_state("") == SOURCE_LINK_STATE_MISSING
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
        )
        # The recorded corruption mechanism (the human-review suite):
        # the assessment index addresses no persisted assessment.
        AiAssistedReviewCandidate.objects.filter(run=run).update(
            assessment_index=999
        )
        html = _get(client, run).content.decode("utf-8")
        assert "Review evidence unavailable" in html
        assert "No review action is available" in html
        # No empty / bogus link target of any kind, no actions.
        assert 'href=""' not in html
        assert 'value="confirm"' not in html

    def test_valid_url_still_hyperlinked(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        html = _get(client, run).content.decode("utf-8")
        assert f'<a href="{URL}" target="_blank"' in html
        assert "Source link unavailable" not in _section(html)

    def test_quote_rows_carry_no_placeholder_link(self, client) -> None:
        # The compact-quote presentation layer (the four link guards):
        # a placeholder URL is never recorded as a link target.
        obs_placeholder = _observation(
            url=PLACEHOLDER_URL,
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            observations=(obs_placeholder,),
            create_v1_candidate=True,
        )
        confirm_candidate(
            AiAssistedReviewCandidate.objects.get(run=run).id, run_id=run.id
        )
        from product_intelligence.web.compact_quote_presentation import (
            build_compact_quote_presentation,
        )
        from product_intelligence.execution import (
            replay_public_compact_quote_projection,
        )
        from product_intelligence.research.price_result_codec import (
            decode_price_aggregation_result,
        )
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        replay = replay_public_compact_quote_projection(run=run)
        presentation = build_compact_quote_presentation(
            projection=replay.projection,
            price_result=decoded,
            confirmed_assessment_indices=frozenset({0}),
            review_candidate_presentations=None,
        )
        # The confirmed candidate produces at least one quote row ...
        assert len(presentation.rows) >= 1
        # ... and NO row carries the placeholder as a link target.
        for row in presentation.rows:
            assert row.source_url != PLACEHOLDER_URL
            if row.source_url_safe:
                assert row.source_url is not None
                assert row.source_url_safe is True

    def test_source_link_state_helper(self) -> None:
        assert source_link_state(None) == SOURCE_LINK_STATE_MISSING
        assert source_link_state("") == SOURCE_LINK_STATE_MISSING
        assert source_link_state("https://example.com/a") == SOURCE_LINK_STATE_SAFE
        assert source_link_state(PLACEHOLDER_URL) == SOURCE_LINK_STATE_PLACEHOLDER
        assert source_link_state("javascript:alert(1)") == SOURCE_LINK_STATE_UNSAFE
        assert source_link_state("not a url") == SOURCE_LINK_STATE_UNSAFE
        assert source_link_state("https://user:pw@example.com/") == (
            SOURCE_LINK_STATE_UNSAFE
        )
        assert PLACEHOLDER_SOURCE_URLS == frozenset({PLACEHOLDER_URL})


# ===========================================================================
# Scenario 12 — tampered, foreign or unbound semantic evidence (fail
# closed: no decision shown, no authority, no 500)
# ===========================================================================


def _tamper_payload(run, mutate) -> None:
    """Out-of-band rewrite of a persisted ledger payload (the recorded
    tamper mechanism — bypasses the service's append-only write path).
    ``mutate`` receives the decoded payload dict and mutates it in
    place; the stored digest is left stale on purpose."""
    row = SemanticDecisionRecordRow.objects.get(run=run)
    payload = json.loads(json.dumps(row.payload))
    mutate(payload)
    SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
        payload=payload
    )


def _recompute_digest(payload) -> str:
    from product_intelligence.research.semantic_decision_codec import (
        canonical_payload_digest,
    )

    return canonical_payload_digest(payload)


class TestTamperedForeignUnbound:
    def test_tampered_payload_fails_closed_without_decision(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
        )
        # Tamper: flip a NO_MATCH into a MATCH without recomputing the
        # digest anchor (the whole-artifact tamper backstop).
        _tamper_payload(
            run, lambda p: p["evaluation"].__setitem__("decision", "MATCH")
        )
        html = _get(client, run).content.decode("utf-8")
        assert html  # 200 (no 500)
        section = _section(html)
        # The row fails closed: no decision of any kind is displayed.
        assert "could not be verified" in section
        assert "Model decision:" not in section
        assert "no decision" in section.lower()
        # The summary counts it separately (unverified).
        assert "Recorded evidence not verifiable (separately" in section
        # No review action was minted or displayed.
        assert 'value="confirm"' not in html

    def test_consistently_tampered_foreign_carrier_fails_binding(
        self, client
    ) -> None:
        # A rewritten foreign carrier (the recorded source URL pointed
        # at another listing) with the ROW digest recomputed: the
        # record's own integrity anchor (the input digest covers the
        # binding section) detects the rewrite — internal consistency
        # of the row is not provenance (R3). The row fails closed.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        row = SemanticDecisionRecordRow.objects.get(run=run)
        payload = json.loads(json.dumps(row.payload))
        payload["binding"]["source_url"] = "https://foreign.example/x"
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=payload,
            payload_digest=_recompute_digest(payload),
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "could not be verified" in section
        assert "possible same product (model proposal)" not in section
        assert (
            "admitted to human review" not in section
        )

    def test_out_of_range_ledger_row_counts_unverified(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        row = SemanticDecisionRecordRow.objects.get(run=run)
        # A foreign (unbound) row at an index that addresses no
        # persisted assessment.
        SemanticDecisionRecordRow.objects.create(
            run=run,
            assessment_index=99,
            schema_version=row.schema_version,
            payload=json.loads(json.dumps(row.payload)),
            payload_digest=_recompute_digest(json.loads(json.dumps(row.payload))),
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "Recorded evidence not verifiable (separately" in section
        # The valid row still displays (the defect is bounded to the
        # foreign row).
        assert "possible same product (model proposal)" in section

    def test_stale_candidate_metadata_refuses_the_admission_claim(
        self, client
    ) -> None:
        # An admitted re-derivation WITHOUT its persisted, verified
        # candidate (the candidate row deleted out-of-band) must not
        # claim an admission: the row fails closed.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        AiAssistedReviewCandidate.objects.filter(run=run).delete()
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "possible same product (model proposal)" in section
        assert (
            "admission evidence unavailable" in section
        )
        assert "admitted to human review" not in section
        assert "Review entry</a>" not in section


# ===========================================================================
# Scenario 13 — legacy V1_FIRST behavior and mixed-policy isolation
# ===========================================================================


def _attach_coherent_v2_metadata(candidate) -> None:
    """Out-of-band mixed-policy tamper (the documented negative-test
    mechanism of the B2-B suite): give the candidate coherent persisted
    V2 admission metadata bound to the run's own V2-PERF ledger row."""
    from product_intelligence.research import (
        CandidateSalesUnitEvidenceV2,
        PackagingEvidenceStateV2,
        SemanticEvaluationStateV2,
        UncertainSubstateV2,
        V2AdvisoryClass,
        V2Confidence,
        V2SemanticDecision,
        V2_REVIEW_ADMISSION_CONTRACT,
        V2_PERF_CONTRACT_BINDING,
    )
    from product_intelligence.research.semantic_v2_review_admission import (
        V2ReviewAdmissionRecord,
        encode_v2_review_admission_record,
    )

    row = SemanticDecisionRecordRow.objects.get(
        run=candidate.run_id, assessment_index=candidate.assessment_index
    )
    metadata = encode_v2_review_admission_record(
        V2ReviewAdmissionRecord(
            contract_version=V2_REVIEW_ADMISSION_CONTRACT,
            advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
            ledger_row_id=str(row.id),
            ledger_payload_digest=row.payload_digest,
            ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
            recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            recorded_decision=V2SemanticDecision.MATCH,
            recorded_confidence=V2Confidence.HIGH,
            recorded_conflict_classes=frozenset(),
            grounded_evidence_bar_met=None,
            agreement_grounded=None,
            recorded_sales_unit_channel=CandidateSalesUnitEvidenceV2(
                state=PackagingEvidenceStateV2.UNAVAILABLE,
                kind=None,
                quantity=None,
                raw_detail=None,
                source=None,
            ),
            attestation_row_id=None,
            attestation_provenance_class=None,
        )
    )
    AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
        v2_review_admission=metadata
    )


class TestV1FirstLegacyAndMixedPolicy:
    def test_v1_first_run_renders_v2_evidence_only_label(
        self, client
    ) -> None:
        # V1_FIRST: the V2 ledger row (evidence only) is displayed with
        # the truthful policy label — no admission claim; the V1
        # candidate's review state is referenced for association.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        confirm_candidate(
            AiAssistedReviewCandidate.objects.get(run=run).id, run_id=run.id
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "V1_FIRST" in section
        assert (
            "display evidence only" in section
            and "not wired to the review workflow" in section
        )
        assert "possible same product (model proposal)" in section
        # No V2 admission claim of any kind.
        assert "admitted to human review" not in section
        assert (
            "not admitted to human review" not in section
        )
        # The candidate is referenced (the V1 engine's review proposal).
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert f"#ai-candidate-{candidate.id}" in html
        # The legacy price authority is unchanged (the frozen v1
        # derivation consumed the confirmed V1 candidate).
        assert "<h2>Reviewed price</h2>" in html
        assert "1 human-confirmed AI-assisted listing" in " ".join(
            html.split()
        )

    def test_mixed_policy_out_of_band_metadata_stays_isolated(
        self, client
    ) -> None:
        # The B2-A mixed-policy isolation (an out-of-band non-NULL V2
        # metadata candidate on a V1_FIRST run): isolated from ALL
        # legacy price-authorizing collections, rendered as the
        # non-price-authorizing unavailable state; the semantic surface
        # claims no admission for it.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        _attach_coherent_v2_metadata(candidate)
        html = _get(client, run).content.decode("utf-8")
        # The legacy candidate presentation is isolated (the frozen
        # B2-A behavior): the explicitly non-price-authorizing
        # unavailable state, no legacy price-authorizing population.
        assert "AI review evidence unavailable" in html
        assert "AI-assisted quote evidence" not in html
        assert "<h2>Reviewed price</h2>" not in html
        assert "Human Confirmed" not in html
        assert "contributing to the Reviewed Price" not in html
        # The semantic surface: no admission claim (EVIDENCE_ONLY under
        # V1_FIRST regardless of the out-of-band metadata).
        section = _section(html)
        assert "admitted to human review" not in section
        assert "display evidence only" in section

    def test_unknown_persisted_policy_claims_no_review_authority(
        self, client
    ) -> None:
        # An UNKNOWN persisted policy (out-of-band raw write): the
        # surface's policy fact is uninterpretable — no review authority
        # claim; the legacy surface fails closed (the frozen behavior).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        html = _get(client, run).content.decode("utf-8")
        section = _section(html)
        assert "not interpretable" in section
        assert "admitted to human review" not in section
        assert "Quote & Market Summary unavailable." in html


# ===========================================================================
# The trusted surface service — reconciliation and fail-closed units
# ===========================================================================


class TestSurfaceService:
    def test_reconciliation_identities_hold(self) -> None:
        obs_match = _observation(
            url="https://e.com/m",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_nomatch = _observation(
            url="https://e.com/n",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_uncertain = _observation(
            url="https://e.com/u", product_title="Enterprise NVMe SSD 3.84TB"
        )
        observations = (obs_match, obs_nomatch, obs_uncertain)
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        by_url = {
            "https://e.com/m": _v2_response(),
            "https://e.com/n": _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
            "https://e.com/u": _v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        }
        outcomes = evaluate_semantic_matches_v2(
            run.to_research_request(),
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_MixedCaseRuntime(by_url, observations).runtime,
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        create_v2_review_candidates(run)
        s = derive_semantic_evaluation_surface(run)
        # The reconciliation identities (persisted populations).
        assert s.recorded_row_count == s.verified_v2_row_count + s.unverified_row_count
        assert s.evaluated_count == s.match_count + s.no_match_count + s.uncertain_count
        assert s.eligible_candidate_count == (
            s.verified_v2_row_count  # all three rows verified + eligible
            + s.assessments_without_recorded_evidence
        )
        assert s.review_candidate_count == 1  # only the MATCH admitted
        # Each assessment counted once; candidates not counted as rows.
        assert len(s.rows) == 3
        assert s.match_count == 1 and s.no_match_count == 1 and s.uncertain_count == 1

    def test_consumer_equivalence_refuses_a_stale_decode(self) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        good = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        # A foreign consumer decode (a different request identity is
        # unconstructable here — use a structurally different result):
        from product_intelligence.research.aggregation import (
            PriceAggregationResult,
        )

        foreign = PriceAggregationResult(
            request=run.to_research_request(),
            assessments=(),
            exclusions=(),
            buckets=(),
            verification_status=good.verification_status,
        )
        with pytest.raises(SemanticEvaluationSurfaceError):
            derive_semantic_evaluation_surface(
                run,
                consumer_snapshot=snapshot,
                consumer_price_result=foreign,
            )
        # The good pair verifies (the view's own load).
        surface = derive_semantic_evaluation_surface(
            run,
            consumer_snapshot=snapshot,
            consumer_price_result=good,
        )
        assert surface.overall_state == "COMPLETED"

    def test_partial_consumer_evidence_is_refused(self) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        with pytest.raises(SemanticEvaluationSurfaceError):
            derive_semantic_evaluation_surface(
                run, consumer_snapshot=snapshot
            )

    def test_unsaved_run_is_refused(self) -> None:
        run = ResearchRun(
            manufacturer_part_number="X",
            description="d",
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        with pytest.raises(SemanticEvaluationSurfaceError):
            derive_semantic_evaluation_surface(run)


# ===========================================================================
# Display vocabulary exhaustiveness (the frozen enums are fully
# translated — a new member can never render as an unbounded surprise)
# ===========================================================================


class TestDisplayVocabularyExhaustiveness:
    def test_reason_codes_fully_translated(self) -> None:
        from product_intelligence.research.semantic_v2 import (
            SemanticReasonCodeV2,
        )

        for code in SemanticReasonCodeV2:
            assert code.value in SEMANTIC_REASON_DISPLAY, (
                f"the frozen reason code {code.value} has no bounded "
                "user-facing display translation"
            )

    def test_dimensions_fully_labeled(self) -> None:
        from product_intelligence.web.presentation import (
            CONFLICT_CLASS_DISPLAY,
            SEMANTIC_DIMENSION_DISPLAY,
        )
        from product_intelligence.research.semantic_authority_v2 import (
            ConflictClass,
        )
        from product_intelligence.research.semantic_v2 import (
            SemanticAttributeDimensionV2,
        )

        for dimension in SemanticAttributeDimensionV2:
            assert dimension.value in SEMANTIC_DIMENSION_DISPLAY
        for conflict in ConflictClass:
            assert conflict.value in CONFLICT_CLASS_DISPLAY

    def test_admission_reasons_fully_translated(self) -> None:
        from product_intelligence.web.presentation import (
            ADMISSION_REFUSAL_REASON_DISPLAY,
        )
        from product_intelligence.research import V2AdmissionReason

        for reason in V2AdmissionReason:
            assert reason.value in ADMISSION_REFUSAL_REASON_DISPLAY, (
                f"the frozen admission reason {reason.value} has no "
                "bounded display translation"
            )

    def test_decision_confidence_state_vocabulary_fully_labeled(self) -> None:
        from product_intelligence.research import (
            SemanticEvaluationStateV2,
            V2Confidence,
            V2SemanticDecision,
        )
        from product_intelligence.web.presentation import (
            CONFIDENCE_DISPLAY,
            DECISION_DISPLAY,
            EVALUATION_STATE_DISPLAY,
        )

        for member in V2SemanticDecision:
            assert member.value in DECISION_DISPLAY
        for member in V2Confidence:
            assert member.value in CONFIDENCE_DISPLAY
        for member in SemanticEvaluationStateV2:
            assert member.value in EVALUATION_STATE_DISPLAY


# ===========================================================================
# Workstream E — authority invariance of the new presentation
# ===========================================================================


class TestAuthorityInvariance:
    def test_semantic_section_never_adds_a_quote_row(self, client) -> None:
        # A run whose only V2 evidence is an unadmitted MATCH (U4
        # grounded bar not met): the semantic section renders the
        # recorded decision, and the compact quote carries NO AI row of
        # any kind (the presentation mints no quote authority).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U4,),
            v2_response=_v2_response(),
        )
        html = _get(client, run).content.decode("utf-8")
        assert "possible same product (model proposal)" in _section(html)
        assert "Quote only — AI-assisted" not in html
        assert "AI High — Not human verified" not in html
        assert "AI-assisted — Human confirmed" not in html

    def test_semantic_section_never_changes_machine_price(self, client) -> None:
        # Machine Price invariance: the deterministic bucket
        # presentation (the Machine Price surface) is identical with
        # and without the semantic evidence on the run.
        run_with = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U1, OBS_EXACT),
            v2_response=_v2_response(),
        )
        html_with = _get(client, run_with).content.decode("utf-8")
        AiAssistedReviewCandidate.objects.all().delete()
        SemanticDecisionRecordRow.objects.all().delete()
        PriceIntelligenceSnapshot.objects.all().delete()
        ResearchRun.objects.all().delete()
        run_without = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U1, OBS_EXACT),
            v2_response=None,
        )
        html_without = _get(client, run_without).content.decode("utf-8")

        def machine_price_block(html: str) -> str:
            # The deterministic machine-price presentation ONLY (the
            # status + the buckets) — the exclusion entries (which may
            # carry the F-UX-2 cross-reference) are outside this block.
            i = html.index("<h2>Price intelligence</h2>")
            end = html.index("</details>", i)
            try:
                excl = html.index("<h3>Excluded listings</h3>", i)
                if excl < end:
                    end = excl
            except ValueError:
                pass
            return html[i:end]

        # The deterministic machine-price presentation (the VERIFIED
        # bucket over the exact listing) is byte-identical across the
        # two pages — the semantic section adds no price fact.
        assert machine_price_block(html_with) == machine_price_block(
            html_without
        )
        # The exact listing renders its machine bucket in both.
        assert "Comparable price group" in html_with

    def test_the_production_flags_are_unchanged(self) -> None:
        from product_intelligence.research.semantic_decision_v2 import (
            V2_AUTHORITY_QUALIFIED,
        )
        from product_intelligence.runs.models import (
            CURRENT_REVIEW_POLICY_VERSION,
        )

        assert V2_AUTHORITY_QUALIFIED is False
        assert CURRENT_REVIEW_POLICY_VERSION == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_the_intake_still_creates_v1_first_runs(self, client) -> None:
        # No web parameter, hidden control, API input, or configuration
        # option activates V2_PRIMARY: the ordinary intake creates a
        # V1_FIRST run (the frozen behavior).
        response = client.post(
            reverse("research-new"),
            {
                "manufacturer_part_number": "MZ-INTAKE-1",
                "description": "intake control",
            },
        )
        assert response.status_code == 302
        run = ResearchRun.objects.filter(
            manufacturer_part_number="MZ-INTAKE-1"
        ).latest("id")
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
