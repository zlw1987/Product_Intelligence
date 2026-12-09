"""Historical compact quote projection from persisted artifacts.

PRODUCT-INTEL.4D-C-A / BLOCKER 5 (FU2).

This module provides the server-side replay entry point for 4D-C web usage.
It reads persisted ResearchRun artifacts from the database and builds the
authority-safe CompactQuoteProjection WITHOUT any live provider calls.

**No browser HTML is rendered here.** The projection produces Python objects
containing display values. HTML rendering belongs to a later task after
the security gate is independently verified.

What this module does:
* Accept/load completed ResearchRun persisted artifacts
* Read PriceIntelligenceSnapshot
* Read ResearchSupplementSnapshot if present
* Read ResearchFxSnapshot if present
* Decode each through the canonical versioned codec
* Build the authority-safe CompactQuoteProjection
* Derive bounded UNREVIEWED AI Working Quote rows from persisted candidate
  state only (HIGH + exact target SKU + no conflicts + full binding)
* Expose the decoded (or absent) vendor supplement result on the replay
  result for display-only status presentation
  (PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A) — the replay remains the sole
  decoder of that artifact
* Perform NO live provider or semantic work

What this module does NOT do:
* Render HTML or any browser-visible format
* Call SearchProvider, PageFetcher, InternalVendorAdapter, EcbFxProvider
* Perform semantic evaluation
* Change Machine Price or Reviewed Price
* Affect any existing pipeline statistics
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from product_intelligence.research.commercial_supplement_codec import (
        ResearchSupplementResult,
    )

from product_intelligence.research.compact_quote import (
    CompactQuoteProjection,
    CompactQuoteProjectionError,
    CompactQuoteRow,
    project_ai_assisted_unreviewed_rows,
    project_condition_unknown_quote_rows,
    project_human_confirmed_rows,
    project_public_rows,
    project_vendor_api_row,
)
from product_intelligence.research.semantic_v2_price_authority import (
    V2VariantOffer,
    project_human_confirmed_rows_v2,
)
from product_intelligence.research.fx_codec import (
    FxObservationSnapshot,
    decode_fx_observation,
)
from product_intelligence.research.matching import is_review_candidate_binding_valid
from product_intelligence.research.working_quote_policy import (
    AiWorkingQuoteDisposition,
    classify_ai_match_for_working_quote,
)
from product_intelligence.research.price_result_codec import (
    decode_price_aggregation_result,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchFxSnapshot,
    ResearchSupplementSnapshot,
    ResearchRun,
)


from product_intelligence.runs import (
    derive_v2_review_price_partitions,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchFxSnapshot,
    ResearchSupplementSnapshot,
    ResearchRun,
)


class V2PriceAuthorityUnavailableError(CompactQuoteProjectionError):
    """SV2-B2-A5 + B2-B (contract section 4.7 — the version-first
    policy dispatch; mandatory negative check N3): the FROZEN LEGACY
    (v1) human-confirmed / AI-working-quote price derivation does not
    understand V2 classes and must never run for a run whose PERSISTED
    review engine policy is not exactly V1_FIRST: a V2_PRIMARY run is
    dispatched to the trusted versioned ``reviewed-price/2`` /
    ``compact-quote/2`` boundaries (B2-B) — the legacy derivation is
    NOT a fallback for it — and an UNKNOWN persisted policy (outside
    the frozen two-member vocabulary) fails closed everywhere. This
    error is raised by the legacy derivations (direct invocation) and
    by the dispatch on a missing / unknown persisted policy; a
    V2_PRIMARY run reaching a legacy derivation directly is refused
    rather than falling through (no index minted, no row projected).
    V1_FIRST runs (every historical row and every newly created
    ordinary run) are unaffected — their behavior is byte-identical,
    subject to the candidate-level legacy price eligibility contract
    (a candidate whose ``v2_review_admission`` is not exactly NULL
    carries no legacy price authority either — an out-of-band
    mixed-policy row is refused fail-closed).
    """


def _persisted_policy_or_refuse(run: ResearchRun) -> str:
    """The FRESHLY ESTABLISHED persisted review engine policy — the
    version-first dispatch axis (B2-B).

    * the persisted column is read from the row by identifier, never
      from the caller's in-memory instance value — a caller-modified
      in-memory policy can never bypass or falsely block the dispatch;
    * a missing / unsaved run identity is refused fail-closed;
    * an UNKNOWN persisted policy (outside the frozen two-member
      vocabulary — an out-of-band raw write) is refused fail-closed
      (never interpreted, never treated as V1_FIRST);
    * V1_FIRST and V2_PRIMARY are returned as-is (the dispatch is the
      caller's: V1_FIRST → the frozen legacy behavior; V2_PRIMARY →
      the trusted versioned boundaries — never the legacy derivation).
    """
    if run.pk is None:
        raise V2PriceAuthorityUnavailableError(
            "the price-authority dispatch requires the run's freshly "
            "established PERSISTED review engine policy; an unsaved run "
            "identity carries no persisted policy (fail closed)"
        )
    persisted_policy = (
        ResearchRun.objects.filter(pk=run.pk)
        .values_list("review_engine_policy", flat=True)
        .first()
    )
    if persisted_policy is None:
        raise V2PriceAuthorityUnavailableError(
            "the price-authority dispatch requires the run's freshly "
            "established PERSISTED review engine policy; the persisted "
            f"run row {run.pk} is missing (fail closed)"
        )
    if persisted_policy not in (
        REVIEW_ENGINE_POLICY_V1_FIRST,
        REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ):
        raise V2PriceAuthorityUnavailableError(
            f"the run's persisted review engine policy {persisted_policy!r} "
            "is outside the frozen two-member vocabulary (V1_FIRST / "
            "V2_PRIMARY); the dispatch interprets the persisted policy "
            "fail-closed and mints no authority for an unknown policy "
            "(no index minted, no row projected)"
        )
    return persisted_policy


def _require_v1_first_for_legacy_derivation(run: ResearchRun) -> None:
    """The narrowly scoped policy guard of the FROZEN LEGACY
    confirmed-index derivations (ONE code path — the authorized and
    denied replays must not diverge).

    SEMANTIC-V2-B2-A-FU1 F2 (preserved): legacy price eligibility
    requires the run's FRESHLY ESTABLISHED PERSISTED policy to be
    exactly V1_FIRST (read by identifier — a caller-modified
    in-memory policy cannot bypass the guard, and cannot falsely
    block a V1_FIRST row either); a V2_PRIMARY persisted policy is
    refused fail-closed; an UNKNOWN persisted policy is refused
    fail-closed (never interpreted, never treated as V1_FIRST); a
    missing / unsaved run identity is refused fail-closed.

    SV2-B2-B: a V2_PRIMARY run is NOT routed into the legacy
    derivation — the version-first dispatch sends it to the trusted
    ``reviewed-price/2`` / ``compact-quote/2`` boundaries (the legacy
    derivation is not a fallback). The candidate-level
    NULL-metadata eligibility is applied by the derivation loops.
    """
    persisted_policy = _persisted_policy_or_refuse(run)
    if persisted_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY:
        raise V2PriceAuthorityUnavailableError(
            "legacy human-confirmed / AI-working-quote price authority "
            "is unavailable for a V2_PRIMARY run: the version-first "
            "dispatch routes V2_PRIMARY runs through the trusted "
            "versioned reviewed-price/2 + compact-quote/2 boundaries "
            "(B2-B); the frozen v1 confirmed-index derivation does not "
            "understand V2 classes and is not a fallback for it (no "
            "index minted, no row projected)"
        )


@dataclass(frozen=True)
class CompactQuoteReplayResult:
    """The result of a historical compact quote replay.

    Attributes:
        projection: The complete compact quote projection with all rows.
        fx_snapshot: Decoded FX observation snapshot, or None if no FX evidence.
        run: The ResearchRun this replay is for.
        warnings: List of warnings encountered during replay.
        supplemental_result: The decoded persisted vendor supplement
            result, or None when the run has no ResearchSupplementSnapshot
            row. Exposed for display-only status presentation
            (PRODUCT-INTEL.PILOT-VENDOR-STATUS-UX-A): the replay is the
            sole decoder of the vendor supplemental artifact, so the
            presentation never re-reads or re-decodes it. This field
            carries no new authority — the same decoded result already
            drove the vendor row projection, and the public (denied)
            replay never reads the artifact at all.
    """

    projection: CompactQuoteProjection
    fx_snapshot: FxObservationSnapshot | None
    run: ResearchRun
    warnings: tuple[str, ...]
    supplemental_result: "ResearchSupplementResult | None" = None
    # SV2-B2-B: the separate bounded suspected-variant offers of a
    # V2_PRIMARY run (display evidence only — never a quote row, never
    # same-product arithmetic; empty for V1_FIRST runs and for V2
    # runs with no confirmed variant candidates). Additive field — the
    # frozen fields above are unchanged.
    variant_offers: tuple[V2VariantOffer, ...] = ()


def derive_human_confirmed_assessment_indices(
    run: ResearchRun,
    assessments: tuple,
) -> frozenset[int]:
    """Prove, from PERSISTED STATE, the human-confirmed Compact Quote indices.

    FU1 authority ownership: the replay boundary — not the caller — decides
    which assessment indices carry human-confirmation authority. A bare
    integer index supplied by any caller is NEVER treated as proof of
    confirmation. For each index returned here, this function proves from
    persisted state that:

    1. an ``AiAssistedReviewCandidate`` exists for THIS run (the query is
       run-scoped — a candidate from another run cannot enter);
    2. its ``review_state`` is CONFIRMED (UNREVIEWED / REJECTED / undone
       candidates never qualify);
    3. it is mapped to the assessment index (in range of the persisted
       snapshot assessments — a stale out-of-range index never qualifies);
    4. its full candidate-to-assessment provenance binding is still valid
       (the single pure binding primitive shared with the web path — a
       tampered candidate never qualifies);
    5. the mapped assessment is still human-review eligible (part of the
       shared binding check);
    6. persisted semantic provenance has no explicit hard identity conflict;
       a stale/historical CONFIRMED state cannot override that exclusion;
    7. persisted price/currency existence is enforced downstream by
       ``project_human_confirmed_rows`` (a confirmed listing without
       persisted price evidence produces no row).

    Zero live I/O: this reads persisted review state only (database).
    Candidates that fail any check are dropped (fail closed — the row
    simply does not exist); they never raise and never enter the quote.

    SV2-B2-A5 + SEMANTIC-V2-B2-A-FU1 F2: the run's PERSISTED review
    engine policy is checked FIRST (freshly established — the persisted
    column by identifier, never the caller's in-memory value) — a
    V2_PRIMARY or UNKNOWN persisted policy fails closed
    (``V2PriceAuthorityUnavailableError``) before any candidate is
    read; a V1_FIRST run proceeds byte-identically. A persisted
    CONFIRMED state is NOT treated as proof of prior lawful service
    verification: a candidate whose ``v2_review_admission`` is not
    exactly NULL carries no legacy price authority and is excluded
    (fail closed — no index minted).
    """
    _require_v1_first_for_legacy_derivation(run)
    confirmed_candidates = AiAssistedReviewCandidate.objects.filter(
        run=run,
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
    )
    valid_indices: set[int] = set()
    for candidate in confirmed_candidates:
        # F2 legacy price eligibility (2): the candidate's V2 admission
        # metadata must be exactly NULL — a non-NULL (out-of-band mixed-
        # policy) candidate carries no legacy price authority.
        if candidate.v2_review_admission is not None:
            continue  # non-null V2 admission: no legacy authority
        idx = candidate.assessment_index
        if not isinstance(idx, int) or isinstance(idx, bool):
            continue  # contract-invalid persisted row: fail closed
        if idx < 0 or idx >= len(assessments):
            continue  # stale mapping: fail closed
        assessment = assessments[idx]
        if not is_review_candidate_binding_valid(candidate, assessment):
            continue  # tampered / foreign / non-eligible binding: fail closed
        disposition = classify_ai_match_for_working_quote(
            assessment,
            review_state=candidate.review_state,
            semantic_confidence=candidate.semantic_confidence,
            candidate_sku=candidate.candidate_sku,
            target_mpn=candidate.target_mpn,
            conflicting_attributes=candidate.semantic_conflicting_attributes,
        )
        if disposition is not AiWorkingQuoteDisposition.CONFIRMED:
            continue  # hard-conflict policy overrides stale confirmation
        valid_indices.add(idx)
    return frozenset(valid_indices)


def derive_ai_working_quote_unreviewed_indices(
    run: ResearchRun,
    assessments: tuple,
) -> frozenset[int]:
    """Derive auto-included UNREVIEWED AI Working Quote assessment indices.

    Every candidate is run-scoped and must pass the same full binding used by
    human review. The pure policy then requires HIGH confidence, exact target
    SKU evidence, and no conflicts. Anything else fails closed out of the
    Working Quote.

    SV2-B2-A5 + SEMANTIC-V2-B2-A-FU1 F2: the run's PERSISTED policy is
    checked first (freshly established — the persisted column by
    identifier, never the caller's in-memory value); a V2_PRIMARY or
    UNKNOWN persisted policy fails closed before any candidate is read
    (contract section 4.9 — under V2_PRIMARY a v2 UNREVIEWED candidate
    is display-only: no working-quote auto-inclusion, which remains
    qualification territory; the legacy derivation does not understand
    V2 classes and must never fall through). A candidate whose
    ``v2_review_admission`` is not exactly NULL carries no legacy
    price authority and is excluded (fail closed — no index minted).
    """
    _require_v1_first_for_legacy_derivation(run)
    candidates = AiAssistedReviewCandidate.objects.filter(
        run=run,
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
    )
    valid_indices: set[int] = set()
    for candidate in candidates:
        # F2 legacy price eligibility (2): the candidate's V2 admission
        # metadata must be exactly NULL — a non-NULL (out-of-band mixed-
        # policy) candidate carries no legacy price authority.
        if candidate.v2_review_admission is not None:
            continue  # non-null V2 admission: no legacy authority
        idx = candidate.assessment_index
        if type(idx) is not int or idx < 0 or idx >= len(assessments):
            continue
        assessment = assessments[idx]
        if not is_review_candidate_binding_valid(candidate, assessment):
            continue
        norm = assessment.normalized_listing
        if norm.price_amount is None or norm.currency_code is None:
            continue
        disposition = classify_ai_match_for_working_quote(
            assessment,
            review_state=candidate.review_state,
            semantic_confidence=candidate.semantic_confidence,
            candidate_sku=candidate.candidate_sku,
            target_mpn=candidate.target_mpn,
            conflicting_attributes=candidate.semantic_conflicting_attributes,
        )
        if disposition is AiWorkingQuoteDisposition.AUTO_INCLUDE_UNVERIFIED:
            valid_indices.add(idx)
    return frozenset(valid_indices)


def replay_compact_quote_projection(
    run_id: str,
) -> CompactQuoteReplayResult:
    """Build the compact quote projection from persisted artifacts.

    BLOCKER 5 (FU2): Historical replay entry point.

    This function reads persisted artifacts from a completed ResearchRun
    and builds the authority-safe CompactQuoteProjection WITHOUT any
    live provider calls.

    This is the approved server-side replay entry point for 4D-C web usage.
    It does NOT render HTML.

    Authority rules:
    * Public market rows: only from frozen 4A bucket membership
      (via project_public_rows which reads PriceAggregationResult.buckets)
    * Public quote-only rows: only from frozen 4A UNKNOWN_CONDITION
      exclusions; they never become market buckets or statistics
    * Vendor rows: only from actual SupplementSourceObservation instances
      with EXACT/NORMALIZED_EXACT match type and brand_new=True/VENDOR_API_POLICY
    * Unreviewed AI Working Quote rows: derived only from run-scoped
      UNREVIEWED candidates with full provenance binding and the pure
      bounded policy (HIGH + exact target SKU + no conflicts). They remain
      AI-assisted display evidence and never enter frozen 4A market buckets.
    * Human-confirmed rows (PROD-FIX1, FU1 authority ownership): derived
      EXCLUSIVELY from persisted state by
      ``derive_human_confirmed_assessment_indices`` — a CONFIRMED
      run-scoped candidate whose full candidate-to-assessment binding is
      still valid. This entry point accepts NO caller-supplied indices: a
      bare integer can never mint HUMAN_CONFIRMED authority. The
      projection re-validates each derived index against the persisted
      snapshot (range, semantic eligibility, persisted price/currency).
      Human confirmation establishes identity authority only — it never
      alters the frozen Machine Price snapshot.
    * FX: from persisted ResearchFxSnapshot only (never live ECB call)

    Parameters
    ----------
    run_id : str
        The UUID of the completed ResearchRun.

    Returns
    -------
    CompactQuoteReplayResult
        The complete replay result with projection, FX evidence, and warnings.

    Raises
    ------
    ResearchRun.DoesNotExist
        If no run exists with the given ID.
    PriceIntelligenceSnapshot.DoesNotExist
        If the run has no price intelligence snapshot.
    """
    warnings: list[str] = []

    # Get the run
    run = ResearchRun.objects.get(id=run_id)

    # Read and decode price intelligence snapshot
    price_snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    decoded_price = decode_price_aggregation_result(
        price_snapshot.payload,
        schema_version=price_snapshot.schema_version,
    )

    # Read and decode FX snapshot (optional)
    fx_snapshot: FxObservationSnapshot | None = None
    try:
        fx_row = ResearchFxSnapshot.objects.get(run=run)
        fx_snapshot = decode_fx_observation(fx_row.payload)
    except ResearchFxSnapshot.DoesNotExist:
        pass  # No FX evidence — USD-only run

    # Read and decode supplemental snapshot (optional, for vendor rows)
    supplemental_result = None
    try:
        supplement_row = ResearchSupplementSnapshot.objects.get(run=run)
        from product_intelligence.research.commercial_supplement_codec import (
            decode_research_supplement_result,
        )
        supplemental_result = decode_research_supplement_result(supplement_row.payload)
    except ResearchSupplementSnapshot.DoesNotExist:
        pass  # No supplemental evidence

    # Build public listing rows from frozen 4A buckets
    # BLOCKER 1 (FU2): Authority flows through actual bucket membership.
    # project_public_rows reads price_result.buckets[*].assessments as the
    # frozen 4A authority source. An assessment not in any bucket cannot
    # be projected.
    # BLOCKER 1 (FU3): Fail-closed — any projection failure propagates.
    # Optional artifact absence (no FX, no supplemental) is valid.
    # But codec failure, authority-contract failure, projection failure,
    # programming error, or unexpected exception from project_public_rows
    # MUST propagate — the replay does NOT silently return a partial
    # projection.
    public_rows = project_public_rows(
        decoded_price,
        fx_snapshot=fx_snapshot,
    )

    # Exact-identity listings with persisted price/currency but UNKNOWN
    # condition remain outside frozen 4A market arithmetic. Surface them
    # only as explicit quote-only evidence.
    quote_only_rows = project_condition_unknown_quote_rows(
        decoded_price,
        fx_snapshot=fx_snapshot,
    )

    # Project vendor API rows from supplemental result
    # Only usable observations (EXACT/NORMALIZED_EXACT, brand_new=True)
    # can become rows
    # BLOCKER 1 (FU3): Fail-closed — any vendor row projection failure
    # propagates. A decoded SupplementSourceObservation that violates the
    # reportability policy fails the replay rather than disappearing into
    # warnings.
    vendor_rows: list[CompactQuoteRow] = []
    if supplemental_result is not None:
        for obs in supplemental_result.vendor_commercial_result.observations:
            row = project_vendor_api_row(
                obs,
                fx_snapshot=fx_snapshot,
            )
            vendor_rows.append(row)

    # Human-confirmed rows (FU1 authority ownership) + the bounded
    # UNREVIEWED AI Working Quote rows: SV2-B2-B VERSION-FIRST
    # DISPATCH — the run's FRESHLY ESTABLISHED PERSISTED review engine
    # policy selects the price-authority path:
    #
    # * V1_FIRST: the frozen legacy behavior, byte-identical (the
    #   shared derivations over the persisted CONFIRMED / UNREVIEWED
    #   candidates with the NULL-metadata eligibility).
    # * V2_PRIMARY: the trusted versioned ``reviewed-price/2`` /
    #   ``compact-quote/2`` boundaries (the runs-owned partition over
    #   the run's own freshly verified persisted state — one verified
    #   same-product authorization per admitted confirmation, the
    #   separate suspected-variant offers, the bounded refusals). The
    #   frozen legacy v1 derivations are NOT invoked on this path
    #   (N3 — no V2_PRIMARY authority path calls them; they are not a
    #   fallback). No automatic V2 Working Quote inclusion (a V2
    #   UNREVIEWED candidate is display-only — qualification
    #   territory). A V2 confirmation contributes ONLY through the
    #   verified same-product partition (identity authority — the
    #   frozen persisted price / currency / condition evidence as-is);
    #   it never alters the frozen Machine Price artifact.
    human_confirmed_rows: tuple[CompactQuoteRow, ...] = ()
    ai_unreviewed_rows: tuple[CompactQuoteRow, ...] = ()
    variant_offers: tuple[V2VariantOffer, ...] = ()
    persisted_policy = _persisted_policy_or_refuse(run)
    if persisted_policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        # The legacy selection is derived from PERSISTED state —
        # CONFIRMED run-scoped candidates with still-valid full
        # bindings. A caller cannot inject indices: this entry point
        # does not accept them.
        human_confirmed_indices = derive_human_confirmed_assessment_indices(
            run, decoded_price.assessments
        )
        if human_confirmed_indices:
            human_confirmed_rows = project_human_confirmed_rows(
                decoded_price,
                human_confirmed_indices,
                fx_snapshot=fx_snapshot,
            )

        ai_unreviewed_indices = derive_ai_working_quote_unreviewed_indices(
            run, decoded_price.assessments
        )
        if ai_unreviewed_indices:
            ai_unreviewed_rows = project_ai_assisted_unreviewed_rows(
                decoded_price,
                ai_unreviewed_indices,
                fx_snapshot=fx_snapshot,
            )
    else:
        # V2_PRIMARY — the trusted versioned boundary (B2-B).
        # B2-B-FU1 F1: the consumer hands its own freshly loaded
        # snapshot in; the trusted service establishes the COMPLETE
        # EQUIVALENCE of this load with its own verified load (row
        # identity, raw payload, decoded result equality, request
        # identity) and the v2 calculation runs over the verified
        # persisted snapshot input (partitions.verified_price_result),
        # never over an unverified second decode.
        partitions = derive_v2_review_price_partitions(
            run,
            consumer_snapshot=price_snapshot,
            consumer_price_result=decoded_price,
        )
        variant_offers = partitions.variant_offers
        verified_price = partitions.verified_price_result
        if verified_price is None:
            raise V2PriceAuthorityUnavailableError(
                "the trusted V2 partition did not carry the verified "
                "persisted snapshot input (the calculation must run "
                "over the verified load — fail closed)"
            )
        if partitions.same_product_authorizations:
            human_confirmed_rows = project_human_confirmed_rows_v2(
                verified_price,
                partitions.same_product_authorizations,
                fx_snapshot=fx_snapshot,
            )

    # Combine: vendor rows first, then human-confirmed rows, then public
    # rows (deterministic order; frozen 4D-C vendor-first rule preserved)
    projection = CompactQuoteProjection(
        rows=(
            tuple(vendor_rows)
            + human_confirmed_rows
            + ai_unreviewed_rows
            + public_rows
            + quote_only_rows
        )
    )

    return CompactQuoteReplayResult(
        projection=projection,
        fx_snapshot=fx_snapshot,
        run=run,
        warnings=tuple(warnings),
        supplemental_result=supplemental_result,
        variant_offers=variant_offers,
    )