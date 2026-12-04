"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — replay price isolation (contract
section 4.7 — the policy-isolation guard; mandatory negative check N3's
replay surfaces):

A V2 CONFIRMED row must not reach the legacy authorized/vendor replay
or public replay authority paths. Both replays derive their
human-confirmed (and AI-working-quote) rows through the shared
``derive_human_confirmed_assessment_indices`` /
``derive_ai_working_quote_unreviewed_indices`` — the frozen legacy
derivations that do not understand V2 classes. The narrowly scoped
policy-isolation guard refuses them fail-closed for a V2_PRIMARY run
(``V2PriceAuthorityUnavailableError``) BEFORE any candidate is read:
no index minted, no row projected, no fall-through into the legacy V1
confirmed-index derivation. Historical V1 paths remain unchanged
(byte-identical control: a V1_FIRST run with a V2-PERF evidence row
derives exactly its V1 candidate's index — the V2 row mints no
authority).

Isolated test database only; fake model transports (zero live model /
provider / network calls — the replays read persisted state only).
"""

from __future__ import annotations

import json

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.execution.compact_quote_public_replay import (
    replay_public_compact_quote_projection,
)
from product_intelligence.execution.compact_quote_replay import (
    V2PriceAuthorityUnavailableError,
    derive_ai_working_quote_unreviewed_indices,
    derive_human_confirmed_assessment_indices,
    replay_compact_quote_projection,
)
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
    decode_price_aggregation_result,
    encode_price_aggregation_result,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
)
from product_intelligence.runs import (
    confirm_candidate,
    create_v2_review_candidates,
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

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"


def _v2_response(
    decision: str = "MATCH",
    confidence: str = "HIGH",
    reason_code: str = "MATCH_DESCRIPTION_AND_ATTRIBUTES",
    matched_attributes: list[dict] | None = None,
    conflicting_attributes: list[dict] | None = None,
    conflict_classes: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "decision": decision,
            "confidence": confidence,
            "reason_code": reason_code,
            "matched_attributes": matched_attributes or [],
            "conflicting_attributes": conflicting_attributes or [],
            "missing_critical_attributes": [],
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


def _observation(**kw) -> ListingObservation:
    base = dict(
        source_url=URL,
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Generic drive",
        price_text="1500",
        currency_text="USD",
        availability_text="In stock",
        condition_text="New",
    )
    base.update(kw)
    return ListingObservation(**base)


# The worst-case isolation shape (FU3B-eligible U1 index — every legacy
# guard would pass for a confirmed candidate there).
OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")


def _encoded_payload(price_result) -> tuple[int, dict]:
    if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1:
        return (
            CURRENT_PRICE_RESULT_SCHEMA_VERSION,
            encode_price_aggregation_result(price_result),
        )
    return (
        CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        encode_price_aggregation_result_v2(price_result),
    )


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
    v2_response: str | None = None,
    create_v2_candidate: bool = False,
    create_v1_candidate: bool = False,
    confirm: bool = False,
) -> ResearchRun:
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    assessments = (
        assess_listing_identity(REQUEST, normalize_listing_observation(OBS_U1)),
    )
    price_result = aggregate_listing_prices(REQUEST, assessments)
    schema_version, payload = _encoded_payload(price_result)
    PriceIntelligenceSnapshot.objects.create(
        run=run, schema_version=schema_version, payload=payload
    )
    if v2_response is not None:
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(v2_response),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
    candidate = None
    if create_v2_candidate:
        candidate = create_v2_review_candidates(run)[0]
    elif create_v1_candidate:
        obs = OBS_U1
        candidate = AiAssistedReviewCandidate.objects.create(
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
    run.transition_to(ResearchRunState.COMPLETED)
    if confirm and candidate is not None:
        confirm_candidate(candidate.id, run_id=run.id)
    return run


def _assessments(run: ResearchRun) -> tuple:
    snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    return decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    ).assessments


def _human_confirmed_rows(run: ResearchRun) -> list:
    """The 'Human Confirmed' quote rows of the authorized replay
    projection (empty when the replay failed closed)."""
    try:
        result = replay_compact_quote_projection(str(run.id))
    except V2PriceAuthorityUnavailableError:
        return []
    return [
        row
        for row in result.projection.rows
        if row.source_type == "HUMAN_CONFIRMED"
    ]


# ===========================================================================
# 26. Zero V2 confirmed-row leakage into the authorized/vendor replay
# ===========================================================================


class TestVendorReplayIsolation:
    def test_a_confirmed_v2_candidate_leaks_nothing_into_vendor_replay(
        self,
    ) -> None:
        """Acceptance 26: the authorized replay of a V2_PRIMARY run with
        a CONFIRMED V2 SAME_PRODUCT candidate at the FU3B-eligible
        worst-case index fails closed — no legacy index minted, no
        'Human Confirmed' row projected, no fall-through into the
        legacy derivation."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        assert candidate.v2_review_admission is not None
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_compact_quote_projection(str(run.id))
        assert _human_confirmed_rows(run) == []

    def test_the_shared_legacy_derivation_is_refused_for_v2_primary(self) -> None:
        """The single shared derivation (ONE code path — the authorized
        and denied branches must not diverge) fails closed BEFORE any
        candidate is read: a confirmed V2 candidate at the index that
        every legacy guard would pass mints NO index."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_human_confirmed_assessment_indices(run, _assessments(run))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_ai_working_quote_unreviewed_indices(run, _assessments(run))

    def test_a_confirmed_v2_variant_candidate_leaks_nothing_either(self) -> None:
        """A confirmed SUSPECTED_VARIANT candidate (worst case: the
        FU3B-eligible index, a REVIEWABLE-conflict-grounded variant) —
        the replay fails closed; the variant is NEVER identity and
        mints no legacy row (the variant offer projection is a later,
        separately gated slice — B2-B / SV2-F)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(
                conflicting_attributes=[
                    {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
                ],
                conflict_classes=["REVISION_OR_SUFFIX"],
            ),
            create_v2_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.v2_review_admission["advisory_class"]
            == "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_compact_quote_projection(str(run.id))
        assert _human_confirmed_rows(run) == []

    def test_an_unconfirmed_v2_candidate_run_also_fails_closed(self) -> None:
        """The guard is policy-based (not confirmation-state-based): a
        V2_PRIMARY run whose V2 candidate is still UNREVIEWED also
        refuses the legacy derivation (no AI-working-quote auto-
        inclusion of a V2 candidate — display-only until the versioned
        boundaries exist)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=False,
        )
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_ai_working_quote_unreviewed_indices(run, _assessments(run))


# ===========================================================================
# 27. Zero V2 confirmed-row leakage into the public replay
# ===========================================================================


class TestPublicReplayIsolation:
    def test_a_confirmed_v2_candidate_leaks_nothing_into_public_replay(
        self,
    ) -> None:
        """Acceptance 27: the public (denied-branch) replay of the same
        V2_PRIMARY run fails closed through the SAME shared derivation
        (one code path — the two branches cannot diverge)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_public_compact_quote_projection(run=run)

    def test_public_replay_refuses_even_without_candidates(self) -> None:
        """A V2_PRIMARY run with no candidates at all still refuses the
        legacy derivation — the guard is on the run's persisted policy,
        not on the candidate population."""
        run = _build_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_public_compact_quote_projection(run=run)


# ===========================================================================
# 28. Existing V1 replay contracts preserved (byte-identical behavior)
# ===========================================================================


class TestV1ReplayControl:
    def test_v1_first_replay_derives_only_the_v1_candidate_index(self) -> None:
        """Acceptance 28 (control): a V1_FIRST run with a CONFIRMED V1
        candidate at the index — the legacy derivation returns exactly
        that index (the frozen behavior, unchanged)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        derived = derive_human_confirmed_assessment_indices(
            run, _assessments(run)
        )
        assert derived == frozenset({0})
        result = replay_compact_quote_projection(str(run.id))
        rows = _human_confirmed_rows_from(result)
        assert len(rows) == 1

    def test_v1_first_run_with_v2_evidence_row_mints_no_extra_authority(
        self,
    ) -> None:
        """P7(b) on the replay surface: a V1_FIRST run whose V2-PERF
        ledger row (evidence only) sits at the same index as the V1
        candidate — the derivation returns only the V1 candidate's
        index; the V2 row mints no authority."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
            confirm=True,
        )
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 1
        derived = derive_human_confirmed_assessment_indices(
            run, _assessments(run)
        )
        assert derived == frozenset({0})
        result = replay_compact_quote_projection(str(run.id))
        rows = _human_confirmed_rows_from(result)
        # Exactly the one V1-confirmed listing — nothing from the V2
        # evidence row.
        assert len(rows) == 1

    def test_public_replay_v1_first_control(self) -> None:
        """The public replay of the V1_FIRST control run projects the
        human-confirmed row (frozen behavior unchanged)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        result = replay_public_compact_quote_projection(run=run)
        rows = _human_confirmed_rows_from(result)
        assert len(rows) == 1


def _human_confirmed_rows_from(result) -> list:
    return [
        row
        for row in result.projection.rows
        if row.source_type == "HUMAN_CONFIRMED"
    ]


# ===========================================================================
# SEMANTIC-V2-B2-A-FU1 F2 — mixed-policy legacy price isolation
# (legacy price eligibility: FRESHLY ESTABLISHED persisted policy exactly
# V1_FIRST + candidate v2_review_admission exactly NULL + all frozen V1
# checks; unknown persisted policies and caller-modified in-memory
# policies fail closed on BOTH the CONFIRMED and the AUTO_INCLUDE_
# UNVERIFIED legacy paths)
# ===========================================================================


def _sku_worst_case_observation() -> ListingObservation:
    """The V1-compatible U2 worst case: the published SKU is the exact
    target (HIGH + exact SKU + no conflicts would be the legacy
    AUTO_INCLUDE_UNVERIFIED shape)."""
    return _observation(sku_text=REQUEST.manufacturer_part_number)


def _attach_coherent_v2_metadata(candidate: AiAssistedReviewCandidate) -> None:
    """Out-of-band mixed-policy tamper (the documented negative-test
    mechanism): give the candidate coherent persisted V2 admission
    metadata bound to the run's own V2-PERF ledger row."""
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


def _force_confirmed_out_of_band(candidate: AiAssistedReviewCandidate) -> None:
    """Out-of-band persisted CONFIRMED state (the tamper mechanism — a
    persisted CONFIRMED state is NOT proof of prior lawful service
    verification; the legacy derivation must not treat it as such)."""
    from django.utils import timezone

    AiAssistedReviewCandidate.objects.filter(
        pk=candidate.pk,
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
    ).update(
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
        reviewed_at=timezone.now(),
    )


def _build_sku_worst_case_run() -> tuple[ResearchRun, AiAssistedReviewCandidate]:
    """A V1_FIRST COMPLETED run over the U2 SKU worst case with the
    matching V1-shaped candidate (UNREVIEWED)."""
    run = ResearchRun.objects.create_from_request(REQUEST)
    run.transition_to(ResearchRunState.RUNNING)
    obs = _sku_worst_case_observation()
    assessments = (
        assess_listing_identity(REQUEST, normalize_listing_observation(obs)),
    )
    price_result = aggregate_listing_prices(REQUEST, assessments)
    schema_version, payload = _encoded_payload(price_result)
    PriceIntelligenceSnapshot.objects.create(
        run=run, schema_version=schema_version, payload=payload
    )
    candidate = AiAssistedReviewCandidate.objects.create(
        run=run,
        assessment_index=0,
        source_url=obs.source_url,
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=obs.product_title or "",
        candidate_mpn_field=obs.manufacturer_part_number_text or "",
        candidate_sku=obs.sku_text or "",
        evidence_source="SKU_FIELD",
        semantic_confidence="HIGH",
        semantic_reason_code="",
        semantic_matched_attributes=[],
        semantic_conflicting_attributes=[],
        actual_provider="amax",
        actual_model="qwen3.8-27b",
        prompt_version="1.0",
    )
    run.transition_to(ResearchRunState.COMPLETED)
    return run, candidate


class TestF2MixedPolicyLegacyIsolation:
    def test_v1_first_confirmed_candidate_with_non_null_metadata_mints_no_index(
        self,
    ) -> None:
        """F2 (CONFIRMED path): a V1_FIRST run whose CONFIRMED candidate
        passes every legacy V1 check (the FU3B-eligible U1 worst case)
        but carries non-NULL V2 admission metadata (out-of-band mixed
        policy) mints NO legacy confirmed index — the persisted
        CONFIRMED state is not proof of prior lawful service
        verification."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
            confirm=False,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        _attach_coherent_v2_metadata(candidate)
        _force_confirmed_out_of_band(candidate)
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        assert candidate.v2_review_admission is not None
        derived = derive_human_confirmed_assessment_indices(
            run, _assessments(run)
        )
        assert derived == frozenset()
        result = replay_compact_quote_projection(str(run.id))
        assert _human_confirmed_rows_from(result) == []

    def test_v1_first_unreviewed_candidate_with_non_null_metadata_mints_no_auto_index(
        self,
    ) -> None:
        """F2 (AUTO_INCLUDE_UNVERIFIED path): the V1-compatible U2
        worst case (HIGH + exact target SKU + no conflicts — the shape
        the legacy auto-inclusion would mint) with out-of-band non-NULL
        V2 metadata carries no legacy working-quote authority."""
        run, candidate = _build_sku_worst_case_run()
        # Control: the same coherent V1 shape mints the index today
        # (the historical V1 behavior is preserved).
        assert (
            derive_ai_working_quote_unreviewed_indices(
                run, _assessments(run)
            )
            == frozenset({0})
        )
        # The mixed-policy tamper: non-NULL metadata on the candidate.
        v2_response = _v2_response()
        assessments = _assessments(run)
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(v2_response),
        )
        records = build_semantic_decision_records_v2(
            run, assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
        _attach_coherent_v2_metadata(candidate)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is not None
        assert (
            derive_ai_working_quote_unreviewed_indices(
                run, _assessments(run)
            )
            == frozenset()
        )

    def test_an_unknown_persisted_policy_fails_closed_on_both_paths(self) -> None:
        """F2: a persisted policy outside the frozen two-member
        vocabulary (an out-of-band raw write) fails closed on BOTH the
        CONFIRMED and the AUTO_INCLUDE_UNVERIFIED legacy derivations and
        both replay surfaces — never interpreted, never treated as
        V1_FIRST."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        run.refresh_from_db()
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_human_confirmed_assessment_indices(run, _assessments(run))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_ai_working_quote_unreviewed_indices(run, _assessments(run))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_compact_quote_projection(str(run.id))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            replay_public_compact_quote_projection(run=run)

    def test_a_caller_mutated_in_memory_policy_cannot_bypass_the_guard(self) -> None:
        """F2: the authority helpers read the FRESHLY ESTABLISHED
        persisted policy — a caller-modified in-memory instance value
        (V1_FIRST claimed over a persisted V2_PRIMARY row, unsaved)
        cannot bypass the guard."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V1_FIRST
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_human_confirmed_assessment_indices(run, _assessments(run))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_ai_working_quote_unreviewed_indices(run, _assessments(run))
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_a_caller_mutated_in_memory_policy_cannot_falsely_block_v1(self) -> None:
        """F2 mirror: a V1_FIRST PERSISTED run whose in-memory instance
        was modified to V2_PRIMARY (unsaved) still derives its legacy
        authority — the guard reads the persisted policy, never the
        caller's in-memory value."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V2_PRIMARY
        assert (
            derive_human_confirmed_assessment_indices(run, _assessments(run))
            == frozenset({0})
        )
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
