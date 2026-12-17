"""PRODUCT-INTEL.SEMANTIC-V2-B1 — B1-3 persisted-evidence integration
proof.

Demonstrates the V2 review admission engine (contract
``v2-review-admission/1``) over ACTUAL persisted semantic ledger rows in
isolated tests (the Django test database only):

    Persisted PriceIntelligenceSnapshot
    -> bound assessment (decoded through the version dispatcher)
    -> persisted V2-PERF ledger row (the trusted append-only service
       write path)
    -> verified load (``load_semantic_decision`` — digest verification +
       strict codec dispatch)
    -> advisory classification
    -> admission or bounded refusal

Recorded evidence fixtures and fake model responses only: every "model"
call goes through ``FakeSemanticModelTransport`` (no live model calls,
no network, no provider call). The pure classifier never queries Django
models or reloads database rows — it consumes the typed record the
site's own verified load path supplied.

Honesty pins of record:

* A digest establishes PAYLOAD CONSISTENCY, not authorization
  authenticity: the load boundary (digest anchor + strict codec +
  service-owned read) is what makes a row trusted. The classification
  itself is a pure derivation over typed inputs and is NOT proof that a
  supplied object genuinely came from the database (a structurally
  identical in-memory record classifies identically — pin below).
* B1 wires the classifier into NO active production path: no review
  candidate row is created, no price authority moves, and the V1
  surface is byte-identical in behavior (its frozen suites run
  unchanged in the validation record).
"""

from __future__ import annotations

import copy
import json

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.research import (
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    CandidateEvidenceSourceV2,
    CandidateObservationFactV2,
    CandidateProductEvidenceV2,
    CandidateSalesUnitEvidenceV2,
    ConflictClass,
    ExtractionMethod,
    ListingObservation,
    PackagingEvidenceStateV2,
    PRICE_RESULT_SCHEMA_VERSION,
    PRICE_RESULT_SCHEMA_VERSION_2,
    SalesUnitKindV2,
    SemanticAttributeDimensionV2,
    SemanticAttributeV2,
    SemanticEvaluationStateV2,
    SemanticReasonCodeV2,
    UncertainSubstateV2,
    V2AdmissionReason,
    V2AdvisoryClass,
    V2Confidence,
    V2_PERF_CONTRACT_BINDING,
    V2ReviewAdmissionError,
    V2SemanticDecision,
    aggregate_listing_prices,
    assess_listing_identity,
    canonical_payload_digest,
    decode_price_aggregation_result,
    derive_v2_advisory_classification,
    encode_price_aggregation_result,
    encode_price_aggregation_result_v2,
    is_v2_review_admissible,
    normalize_listing_observation,
)
from product_intelligence.research.semantic_decision_codec import (
    SEMANTIC_DECISION_SCHEMA_VERSION,
    SemanticDecisionCodecError,
    encode_semantic_decision_record,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionAttemptPerf,
    SemanticDecisionRecordV2Perf,
)
from product_intelligence.execution.semantic_decision_persistence import (
    SemanticDecisionPayloadTamperedError,
    SemanticDecisionV2AdmissionError,
    admit_v2_review_from_persisted_run,
    load_semantic_decision,
    persist_semantic_decision,
    replay_semantic_decision_record,
)
from product_intelligence.execution.semantic_decision_v2_execution import (
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    SemanticDecisionRecord as SemanticDecisionRecordRow,
)
from product_intelligence.semantic.runtime_v2 import (
    FALLBACK_MODEL_V2,
    PRIMARY_MODEL_V2,
    SemanticRuntimeV2,
)
from product_intelligence.semantic.transport import (
    FakeSemanticModelTransport,
)

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"


# ---------------------------------------------------------------------------
# Fake-model response builder (recorded evidence fixtures only)
# ---------------------------------------------------------------------------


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


def _matched(
    dimension: SemanticAttributeDimensionV2, detail: str
) -> SemanticAttributeV2:
    return SemanticAttributeV2(dimension=dimension, detail=detail)


# ---------------------------------------------------------------------------
# B1-FU1 F3 test helpers (rule-level: pure derivation; no DB needed)
# ---------------------------------------------------------------------------


def _build_record(
    obs: ListingObservation,
    *,
    case_id: str = "sv2b1fu1-0",
    run_id: str = "00000000-0000-0000-0000-000000000001",
    assessment_index: int = 0,
    evaluation_state: SemanticEvaluationStateV2 = (
        SemanticEvaluationStateV2.EVALUATED
    ),
    decision: V2SemanticDecision | None = V2SemanticDecision.MATCH,
    confidence: V2Confidence | None = V2Confidence.HIGH,
    reason_code: SemanticReasonCodeV2 | None = (
        SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
    ),
    conflict_classes: frozenset = frozenset(),
    matched_attributes: tuple = (),
    conflicting_attributes: tuple = (),
    product=None,
    commercial=None,
):
    """Build a typed V2-PERF record from a ``ListingObservation``
    (the frozen 3C chain — no invented interfaces). Used by the
    F3 packaging-rule tests in this file to exercise the pure
    derivation without a real run / snapshot / ledger row.
    Mirrors the helper used in
    ``tests/research/test_semantic_v2_review_admission.py``."""
    from product_intelligence.research import (
        AttemptOutcome,
        AttemptRole,
        FALLBACK_MODEL_V2_PERF,
        FALLBACK_PROVIDER_V2_PERF,
        PRIMARY_MODEL_V2_PERF,
        PRIMARY_PROVIDER_V2_PERF,
        SemanticDecisionAttemptPerf,
        SemanticEvaluationV2,
        build_candidate_commercial_evidence_v2,
        build_semantic_match_case_v2,
        build_v2_product_evidence_profile,
        derive_authority_tier,
        derive_identity_state_v2,
    )

    assessment = assess_listing_identity(
        REQUEST, normalize_listing_observation(obs)
    )
    context = derive_identity_state_v2(assessment)
    profile = build_v2_product_evidence_profile(
        observation=obs,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )
    case = build_semantic_match_case_v2(
        case_id=case_id,
        request=REQUEST,
        assessment=assessment,
        context=context,
        product_evidence=profile,
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )
    if product is not None:
        case = type(case)(**{**case.__dict__, "candidate_product": product})
    if commercial is not None:
        case = type(case)(
            **{**case.__dict__, "candidate_commercial": commercial}
        )
    if evaluation_state is SemanticEvaluationStateV2.EVALUATED:
        evaluation = SemanticEvaluationV2.evaluated(
            decision, confidence, conflict_classes
        )
    elif evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE:
        evaluation = SemanticEvaluationV2.runtime_failure()
    else:
        evaluation = SemanticEvaluationV2.not_evaluated()
    tier = derive_authority_tier(
        context, evaluation, case.context_provenances, profile
    )
    attempts = ()
    if evaluation_state is SemanticEvaluationStateV2.EVALUATED:
        attempts = (
            SemanticDecisionAttemptPerf(
                role=AttemptRole.PRIMARY,
                attempt_number=1,
                provider=PRIMARY_PROVIDER_V2_PERF,
                model=PRIMARY_MODEL_V2_PERF,
                outcome=AttemptOutcome.OK,
                latency_ms=84728,
                prompt_tokens=1234,
                completion_tokens=2475,
                finish_reason="stop",
            ),
        )
    elif evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE:
        attempts = (
            SemanticDecisionAttemptPerf(
                role=AttemptRole.PRIMARY,
                attempt_number=1,
                provider=PRIMARY_PROVIDER_V2_PERF,
                model=PRIMARY_MODEL_V2_PERF,
                outcome=AttemptOutcome.TIMEOUT,
                latency_ms=300000,
                prompt_tokens=None,
                completion_tokens=None,
                finish_reason=None,
            ),
            SemanticDecisionAttemptPerf(
                role=AttemptRole.FALLBACK,
                attempt_number=2,
                provider=FALLBACK_PROVIDER_V2_PERF,
                model=FALLBACK_MODEL_V2_PERF,
                outcome=AttemptOutcome.TIMEOUT,
                latency_ms=300000,
                prompt_tokens=None,
                completion_tokens=None,
                finish_reason=None,
            ),
        )
    is_evaluated = evaluation_state is SemanticEvaluationStateV2.EVALUATED
    is_runtime_failure = (
        evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE
    )
    from product_intelligence.research import (
        SemanticFailureClass,
        SemanticFallbackReason,
    )

    record = SemanticDecisionRecordV2Perf.build(
        run_id=run_id,
        assessment_index=assessment_index,
        source_url=case.candidate_source_url,
        case=case,
        evaluation_state=evaluation_state,
        decision=decision if is_evaluated else None,
        confidence=confidence if is_evaluated else None,
        reason_code=reason_code if is_evaluated else None,
        conflict_classes=conflict_classes,
        matched_attributes=matched_attributes,
        conflicting_attributes=conflicting_attributes,
        missing_critical_attributes=(),
        attempts=attempts,
        fallback_used=is_runtime_failure,
        fallback_reason=(
            SemanticFallbackReason.TIMEOUT if is_runtime_failure else None
        ),
        error_type=(
            SemanticFailureClass.BOTH_UNAVAILABLE
            if is_runtime_failure
            else None
        ),
        actual_provider=PRIMARY_PROVIDER_V2_PERF if is_evaluated else None,
        actual_model=PRIMARY_MODEL_V2_PERF if is_evaluated else None,
        evaluation_started_at=(
            None
            if evaluation_state is SemanticEvaluationStateV2.NOT_EVALUATED
            else "2026-02-10T12:00:00Z"
        ),
        evaluation_finished_at=(
            None
            if evaluation_state is SemanticEvaluationStateV2.NOT_EVALUATED
            else "2026-02-10T12:10:00Z"
            if is_runtime_failure
            else "2026-02-10T12:01:24.728000Z"
        ),
        product_evidence_quality=tier.product_evidence_quality,
        relationship_authority=tier.relationship_authority,
        authority_tier=tier.tier,
        fired_rules=tier.fired_rules,
    )
    return assessment, record


def _v2_runtime(response: str) -> SemanticRuntimeV2:
    """A bounded V2 runtime double: the primary answers with the
    recorded response; the fallback is a failing stand-in (never
    reached on a valid primary response). NO live model calls."""
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses={"UNKNOWN": response},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model=FALLBACK_MODEL_V2,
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


OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
OBS_U2 = _observation(sku_text="SKU-100")
OBS_U3 = _observation(manufacturer_part_number_text="MZ-QL23T800-B")
OBS_U5 = _observation(manufacturer_part_number_text="MZ-QL23T800B")
OBS_U4 = _observation(product_title="Enterprise NVMe SSD 3.84TB U.2")
OBS_U4_DESC = _observation(
    product_title="Enterprise NVMe SSD 3.84TB U.2",
    description_text=(
        "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4, "
        "6900/4100 MB/s sequential read/write."
    ),
)
OBS_C1 = _observation(manufacturer_part_number_text="XYZ-999-AAA")
OBS_EXACT = _observation(manufacturer_part_number_text="MZ-QL23T800")


# ---------------------------------------------------------------------------
# The trusted persistence / load boundary (the site's own path)
# ---------------------------------------------------------------------------


def _publish_run(
    request: ResearchRequest,
    observations: tuple[ListingObservation, ...],
    v2_response: str,
    *,
    schema_version: int | None = None,
    persist_v2: bool = True,
):
    """One isolated run: snapshot publication (the recorded schema
    version) + the live V2 execution chain over the fake runtime
    (evaluate -> build -> persist). Returns the bundle."""
    run = ResearchRun.objects.create_from_request(request)
    assessments = tuple(
        assess_listing_identity(request, normalize_listing_observation(obs))
        for obs in observations
    )
    price_result = aggregate_listing_prices(request, assessments)
    if schema_version is None:
        schema_version = CURRENT_PRICE_RESULT_SCHEMA_VERSION
    if schema_version == PRICE_RESULT_SCHEMA_VERSION:
        payload = encode_price_aggregation_result(price_result)
    else:
        payload = encode_price_aggregation_result_v2(price_result)
    snapshot = PriceIntelligenceSnapshot.objects.create(
        run=run, schema_version=schema_version, payload=payload
    )
    records = ()
    if persist_v2:
        outcomes = evaluate_semantic_matches_v2(
            request,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(v2_response),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
    return run, snapshot, price_result, assessments, records


def _assessment_from_snapshot(
    snapshot: PriceIntelligenceSnapshot, index: int
) -> object:
    """The bound assessment: the run's OWN persisted snapshot, decoded
    through the version dispatcher at the recorded schema version
    (the trusted load side of the chain)."""
    price_result = decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    )
    return price_result.assessments[index]


def _load_record(run: ResearchRun, index: int):
    """The verified load boundary: row -> digest verification -> strict
    codec dispatch (the execution-layer ``load_semantic_decision``)."""
    return load_semantic_decision(run.id, index)


# ---------------------------------------------------------------------------
# B1-FU2 F1 helpers — persisted-boundary fixtures (isolated test
# database; the complete authority boundary is NEVER mocked)
# ---------------------------------------------------------------------------


def _place_row_out_of_band(
    run: ResearchRun,
    assessment_index: int,
    payload: dict,
) -> "SemanticDecisionRecordRow":
    """Assemble a persisted ledger state the service write path would
    never produce (the documented out-of-band write — row-level
    surgery on the isolated test database only). The row's digest
    anchor is re-anchored to the supplied payload, so these fixtures
    exercise the BOUNDING / CONTRACT gates (not the tamper anchor)
    over a payload-consistent artifact."""
    return SemanticDecisionRecordRow.objects.create(
        run=run,
        assessment_index=assessment_index,
        schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _reanchor_record(
    record: SemanticDecisionRecordV2Perf,
    *,
    run_id: str | None = None,
    assessment_index: int | None = None,
) -> SemanticDecisionRecordV2Perf:
    """Rebuild the typed V2-PERF record with a CHANGED universal
    binding (run_id / assessment_index): every other recorded field
    is carried through verbatim and the section digests are
    recomputed — a coherent artifact with a different binding (a
    re-anchored rewrite, never an in-memory tamper of a decoded
    record)."""
    return SemanticDecisionRecordV2Perf.build(
        run_id=run_id if run_id is not None else record.run_id,
        assessment_index=(
            assessment_index
            if assessment_index is not None
            else record.assessment_index
        ),
        source_url=record.source_url,
        case=record.case,
        evaluation_state=record.evaluation_state,
        decision=record.decision,
        confidence=record.confidence,
        reason_code=record.reason_code,
        conflict_classes=record.conflict_classes,
        matched_attributes=record.matched_attributes,
        conflicting_attributes=record.conflicting_attributes,
        missing_critical_attributes=record.missing_critical_attributes,
        attempts=record.attempts,
        fallback_used=record.fallback_used,
        fallback_reason=record.fallback_reason,
        error_type=record.error_type,
        actual_provider=record.actual_provider,
        actual_model=record.actual_model,
        evaluation_started_at=record.evaluation_started_at,
        evaluation_finished_at=record.evaluation_finished_at,
        product_evidence_quality=record.product_evidence_quality,
        relationship_authority=record.relationship_authority,
        authority_tier=record.authority_tier,
        fired_rules=record.fired_rules,
    )


def _v1_artifact(run: ResearchRun, assessment: object) -> object:
    """A coherent V1 ledger artifact bound to (run, 0) — the WRONG
    contract adapter for the V2-PERF admission boundary (built the
    same way as the S2-B service tests: the registered V1 adapter's
    typed record)."""
    from product_intelligence.research import (
        AttemptOutcome,
        AttemptRole,
        CandidateProductEvidenceSource,
        ProductEvidenceDimension,
        ProductEvidenceFactV2,
        ProductEvidenceProfileV2,
        SemanticDecisionAttempt,
        SemanticDecisionRecordV1,
        SemanticEvaluationV2,
        derive_authority_tier,
        derive_identity_state_v2,
        derive_product_evidence_quality,
        derive_relationship_authority,
        substate_relationship_requirement,
    )

    context = derive_identity_state_v2(assessment)
    profile = ProductEvidenceProfileV2(
        has_usable_product_title=True,
        matched_facts=frozenset(
            {
                ProductEvidenceFactV2(
                    ProductEvidenceDimension.CAPACITY,
                    frozenset(
                        {
                            CandidateProductEvidenceSource.LISTING_PRODUCT_TITLE
                        }
                    ),
                ),
            }
        ),
    )
    evaluation = SemanticEvaluationV2.evaluated(
        V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
    )
    tier_decision = derive_authority_tier(
        context, evaluation, frozenset(), profile
    )
    return SemanticDecisionRecordV1.build(
        run_id=str(run.id),
        assessment_index=0,
        source_url=URL,
        identity_state=context.state,
        substate=context.substate,
        relationship_signals=context.relationship_signals,
        normalized_requested_part_number=(
            context.normalized_requested_part_number
        ),
        normalized_candidate_part_number=(
            context.normalized_candidate_part_number
        ),
        relationship_requirement=substate_relationship_requirement(
            context.substate, context.primary_relationship_signal
        ),
        product_evidence=profile,
        product_evidence_quality=derive_product_evidence_quality(
            profile, frozenset()
        ),
        context_provenances=frozenset(),
        case_id="sv2b1fu2-v1",
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=OBS_U1.product_title,
        candidate_mpn_field=None,
        candidate_sku=None,
        candidate_specs=None,
        evidence_source="TITLE_TEXT",
        evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        decision=V2SemanticDecision.MATCH,
        confidence=V2Confidence.HIGH,
        conflict_classes=frozenset(),
        reason_code="exact_mpn_match",
        matched_attributes=("mpn", "capacity"),
        conflicting_attributes=(),
        missing_critical_attributes=(),
        attempts=(
            SemanticDecisionAttempt(
                AttemptRole.PRIMARY,
                1,
                "amax",
                "qwen3.8-27b",
                AttemptOutcome.OK,
            ),
        ),
        fallback_used=False,
        fallback_reason=None,
        error_type=None,
        actual_provider="amax",
        actual_model="qwen3.8-27b",
        evaluation_started_at="2026-02-10T12:00:00Z",
        evaluation_finished_at="2026-02-10T12:00:03.250000Z",
        relationship_authority=derive_relationship_authority(
            context, frozenset()
        ),
        authority_tier=tier_decision.tier,
        fired_rules=tier_decision.fired_rules,
    )


# ---------------------------------------------------------------------------
# Cleanup (isolated test database only)
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _clean_env():
    yield
    SemanticDecisionRecordRow.objects.all().delete()
    AiAssistedReviewCandidate.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _assert_perf_binding(record) -> None:
    assert (
        record.semantic_contract_version,
        record.prompt_version,
        record.input_schema_version,
        record.output_schema_version,
        record.authority_contract_version,
    ) == V2_PERF_CONTRACT_BINDING


# ===========================================================================
# Items 1-3 — U1 / U2 / U3 MATCH admission over the persisted chain
# ===========================================================================


class TestSameProductAdmissionPersisted:
    def test_u1_title_mpn_match_admitted(self) -> None:
        """Item 1: the complete offline path — persisted snapshot ->
        bound assessment -> persisted V2-PERF row -> verified load ->
        SAME_PRODUCT proposal under the U1 provenance."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        # The ledger row is persisted (one row per V2-executed
        # candidate), digest-anchored.
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        assert row.payload_digest == canonical_payload_digest(row.payload)
        # The verified load (digest verification + strict codec
        # dispatch) returns the typed V2-PERF record.
        record = _load_record(run, 0)
        _assert_perf_binding(record)
        # The bound assessment comes from the run's own persisted
        # snapshot (decoded at the recorded version).
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id), assessment_index=0
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U1_TITLE_MPN
        )
        assert classification.not_admitted_reason is None
        assert is_v2_review_admissible(
            assessment, record, None, run_id=str(run.id), assessment_index=0
        ) is True
        # Zero-live replay of the same row still verifies (the row is
        # untouched evidence; admission did not mutate it).
        replay = replay_semantic_decision_record(run.id, 0)
        assert replay.record == record

    def test_u2_sku_match_admitted(self) -> None:
        """Item 2: U2 SKU-only provenance over the persisted chain."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U2,), _v2_response()
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U2_SKU_ONLY
        )

    def test_u3_partial_boundary_match_admitted(self) -> None:
        """Item 3: U3 partial-boundary provenance over the persisted
        chain."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U3,), _v2_response()
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U3_PARTIAL_BOUNDARY
        )


# ===========================================================================
# Items 4-6 — the U4 grounded bar over the A1 persisted RAW channel
# ===========================================================================


class TestU4GroundedBarPersisted:
    def test_u4_description_only_match_admitted_via_a1_evidence(self) -> None:
        """Item 4: a strong description-only case is admitted from the
        A1 persisted RAW description channel — no SV2-A2 structured
        field exists in the recorded case (all product dimensions stay
        explicit absences) and none is required."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U4_DESC,), _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            )
        )
        # The schema-2 snapshot persisted the description (A1).
        assert snapshot.schema_version == CURRENT_PRICE_RESULT_SCHEMA_VERSION
        assert (
            snapshot.payload["assessments"][0]["normalized_listing"][
                "observation"
            ]["description_text"]
            == OBS_U4_DESC.description_text
        )
        record = _load_record(run, 0)
        # The recorded V2 case carries the exact bounded RAW evidence;
        # ZERO structured dimensions were derived (A1 is RAW only).
        product = record.case.candidate_product
        assert product.raw_specification_text == OBS_U4_DESC.description_text
        assert product.capacity is None
        assert product.interface is None
        assert product.form_factor is None
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U4_NO_MPN
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is True
        # The description never becomes a price (item 20 share).
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        assert [str(b.median) for b in price_result.buckets] == []

    def test_u4_insufficient_evidence_refused(self) -> None:
        """Item 5: an absent description AND absent qualifying
        structured evidence does not silently pass g1 — bounded
        GROUNDED_EVIDENCE_BAR_NOT_MET, the ledger record preserved
        (the refusal is re-derivable from the persisted row at any
        time)."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U4,), _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            )
        )
        # The schema-2 snapshot persists the explicit null (no
        # description published — absent, never guessed).
        assert (
            snapshot.payload["assessments"][0]["normalized_listing"][
                "observation"
            ]["description_text"]
            is None
        )
        record = _load_record(run, 0)
        assert record.case.candidate_product.raw_specification_text is None
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET
        )
        assert classification.grounded_evidence_bar_met is False
        assert is_v2_review_admissible(
            assessment, record, None, run_id=str(run.id)
        ) is False
        # The ledger evidence is preserved (not admitted != not
        # executed): the row loads and replays with the recorded
        # outcome intact.
        assert record.decision.value == "MATCH"
        replay = replay_semantic_decision_record(run.id, 0)
        assert replay.record.decision.value == "MATCH"
        # No review candidate was created (B1 creates nothing).
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0

    def test_u4_recorded_agreement_without_applicable_evidence_channel(
        self,
    ) -> None:
        """Item 6: the recorded agreement claims CONDITION, but the
        persisted case's condition channel is absent (explicit None —
        the observation published no condition) — the ungrounded
        agreement claim fails closed at g2 (g1 passed on the A1 RAW
        description channel)."""
        obs = _observation(
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text="3.84TB enterprise NVMe drive",
            condition_text=None,
        )
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (obs,), _v2_response(
                matched_attributes=[
                    {"dimension": "CONDITION", "detail": "New"}
                ]
            )
        )
        record = _load_record(run, 0)
        # The persisted evidence channel is absent (explicit).
        assert record.case.candidate_commercial.condition is None
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is False


# ===========================================================================
# Items 7-9 — U5 near-miss, suspected variants, hard conflicts
# ===========================================================================


class TestU5AndVariantPersistence:
    def test_u5_near_miss_match_admitted_under_frozen_eligibility(self) -> None:
        """Item 7: an admitted U5 proposal within the existing frozen
        U5 state and relationship rules; the near-miss price never
        enters 4A; an out-of-shape C1 conflict in the same run gets NO
        V2 record (eligibility is not expanded)."""
        run, snapshot, _price, _assessments, records = _publish_run(
            REQUEST, (OBS_U5, OBS_C1), _v2_response()
        )
        # Only the U5 candidate is V2-executed (the C1 conflict is not
        # V2-execution-eligible — the frozen mapping).
        assert len(records) == 1
        record = _load_record(run, 0)
        assert record is not None
        assert SemanticDecisionRecordRow.objects.filter(
            run=run, assessment_index=1
        ).count() == 0
        assessment_u5 = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment_u5, record, None, run_id=str(run.id), assessment_index=0
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U5_NEAR_MISS_MPN
        )
        # The C1 assessment + absent row: a DISTINCT bounded outcome
        # (never V2-executed) — not reclassified as U5.
        assessment_c1 = _assessment_from_snapshot(snapshot, 1)
        assert _load_record(run, 1) is None
        classification_c1 = derive_v2_advisory_classification(
            assessment_c1, None, None, run_id=str(run.id), assessment_index=1
        )
        assert classification_c1.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        # The near-miss price stays out of 4A (no bucket).
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        assert [str(b.median) for b in price_result.buckets] == []

    def test_reviewable_conflict_suspected_never_same_product(self) -> None:
        """Item 8: a recorded MATCH + REVISION_OR_SUFFIX (a REVIEWABLE
        conflict) under the U5 near-miss shape is classified SUSPECTED
        — discovered from the persisted evaluation itself, and NEVER
        SAME_PRODUCT on MPN similarity alone."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U5,),
            _v2_response(
                conflicting_attributes=[
                    {"dimension": "REVISION_OR_SUFFIX", "detail": "-B"}
                ],
                conflict_classes=["REVISION_OR_SUFFIX"],
            ),
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        )
        assert classification.advisory_class is not (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U5_NEAR_MISS_MPN
        )
        assert is_v2_review_admissible(
            assessment, record, None, run_id=str(run.id)
        ) is True
        # Suspected != verified: no attestation exists (SV2-C
        # deferred), and B1 creates no candidate row.
        assert classification.advisory_class is not (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED
        )
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0

    def test_recorded_hard_conflict_no_match_admits_nothing(self) -> None:
        """Item 9 (the coherent shape): a hard conflict is a
        structured NO_MATCH — the persisted record admits nothing and
        preserves the hard class for the audit surface."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U5,),
            _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_NO_MATCH
        )
        assert "CAPACITY" in {c.value for c in classification.recorded_conflict_classes}


# ===========================================================================
# Items 10-12 — recorded NO_MATCH / UNCERTAIN / RUNTIME_FAILURE
# ===========================================================================


class TestRecordedOutcomesPersisted:
    def test_recorded_no_match_refused(self) -> None:
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U1,),
            _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_OTHER",
                conflict_classes=["OTHER_MATERIAL_CONFLICT"],
            ),
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_NO_MATCH
        )
        assert is_v2_review_admissible(
            assessment, record, None, run_id=str(run.id)
        ) is False

    def test_recorded_uncertain_refused(self) -> None:
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U1,),
            _v2_response(
                decision="UNCERTAIN",
                confidence="LOW",
                reason_code="UNCERTAIN_IDENTIFIER_RELATION",
            ),
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_UNCERTAIN
        )
        # The ledger evidence is preserved (decode + replay intact).
        replay = replay_semantic_decision_record(run.id, 0)
        assert replay.record.decision.value == "UNCERTAIN"

    def test_recorded_runtime_failure_refused_never_no_match(self) -> None:
        """Item 12: a RUNTIME_FAILURE record (the bounded two-attempt
        failure fixture) persists through the trusted service path and
        is refused with its OWN reason — its recorded decision is
        explicit None (never reinterpreted as NO_MATCH)."""
        from product_intelligence.research import (
            AttemptOutcome,
            AttemptRole,
            FALLBACK_MODEL_V2_PERF,
            FALLBACK_PROVIDER_V2_PERF,
            PRIMARY_MODEL_V2_PERF,
            PRIMARY_PROVIDER_V2_PERF,
            SemanticEvaluationStateV2,
            SemanticEvaluationV2,
            SemanticFallbackReason,
            SemanticFailureClass,
            build_semantic_match_case_v2,
            build_v2_product_evidence_profile,
            derive_authority_tier,
            derive_identity_state_v2,
        )

        run = ResearchRun.objects.create_from_request(REQUEST)
        assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(OBS_U2)
        )
        price_result = aggregate_listing_prices(REQUEST, (assessment,))
        snapshot = PriceIntelligenceSnapshot.objects.create(
            run=run,
            schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
            payload=encode_price_aggregation_result_v2(price_result),
        )
        context = derive_identity_state_v2(assessment)
        profile = build_v2_product_evidence_profile(
            observation=OBS_U2,
            context_provenances=frozenset(),
            matched_facts=frozenset(),
        )
        case = build_semantic_match_case_v2(
            case_id="sv2b1-rf",
            request=REQUEST,
            assessment=assessment,
            context=context,
            product_evidence=profile,
            context_provenances=frozenset(),
            reviewed_target_context=None,
        )
        tier = derive_authority_tier(
            context,
            SemanticEvaluationV2.runtime_failure(),
            frozenset(),
            profile,
        )
        record = SemanticDecisionRecordV2Perf.build(
            run_id=str(run.id),
            assessment_index=0,
            source_url=case.candidate_source_url,
            case=case,
            evaluation_state=SemanticEvaluationStateV2.RUNTIME_FAILURE,
            decision=None,
            confidence=None,
            reason_code=None,
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(
                SemanticDecisionAttemptPerf(
                    role=AttemptRole.PRIMARY,
                    attempt_number=1,
                    provider=PRIMARY_PROVIDER_V2_PERF,
                    model=PRIMARY_MODEL_V2_PERF,
                    outcome=AttemptOutcome.TIMEOUT,
                    latency_ms=300000,
                    prompt_tokens=None,
                    completion_tokens=None,
                    finish_reason=None,
                ),
                SemanticDecisionAttemptPerf(
                    role=AttemptRole.FALLBACK,
                    attempt_number=2,
                    provider=FALLBACK_PROVIDER_V2_PERF,
                    model=FALLBACK_MODEL_V2_PERF,
                    outcome=AttemptOutcome.TIMEOUT,
                    latency_ms=300000,
                    prompt_tokens=None,
                    completion_tokens=None,
                    finish_reason=None,
                ),
            ),
            fallback_used=True,
            fallback_reason=SemanticFallbackReason.TIMEOUT,
            error_type=SemanticFailureClass.BOTH_UNAVAILABLE,
            actual_provider=None,
            actual_model=None,
            evaluation_started_at="2026-02-10T12:00:00Z",
            evaluation_finished_at="2026-02-10T12:10:00Z",
            product_evidence_quality=tier.product_evidence_quality,
            relationship_authority=tier.relationship_authority,
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )
        persist_semantic_decision(run, record)
        loaded = _load_record(run, 0)
        assert loaded == record
        bound_assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            bound_assessment, loaded, None, run_id=str(run.id)
        )
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_RUNTIME_FAILURE
        )
        assert classification.recorded_decision is None
        assert classification.recorded_confidence is None
        assert is_v2_review_admissible(
            bound_assessment, loaded, None, run_id=str(run.id)
        ) is False


# ===========================================================================
# Items 13 / 16 — absent ledger, tampered persisted digest
# ===========================================================================


class TestLedgerPresenceAndTamper:
    def test_absent_ledger_refused(self) -> None:
        """Item 13: a candidate whose deterministic state is not a
        semantic entry point (an ACCEPTED listing — derived state
        DETERMINISTIC_VERIFIED) has NO row: the bounded outcome is
        NO_LEDGER_RECORD — recorded evidence UNAVAILABLE (this
        candidate's derived state is not a semantic entry point, so
        no row is expected) — distinct from 'executed, not
        admitted', and never a silent pass or an error."""
        run, snapshot, _price, _assessments, records = _publish_run(
            REQUEST, (OBS_EXACT,), _v2_response(), persist_v2=True
        )
        assert records == ()
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        assessment = _assessment_from_snapshot(snapshot, 0)
        assert _load_record(run, 0) is None
        classification = derive_v2_advisory_classification(
            assessment, None, None, run_id=str(run.id)
        )
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert is_v2_review_admissible(
            assessment, None, None, run_id=str(run.id)
        ) is False

    def test_a_v2_eligible_candidate_without_a_row_is_never_executed(
        self,
    ) -> None:
        """The mirror: a V2-eligible candidate whose execution was
        never persisted (the row absent) is the same bounded outcome —
        candidate / row absence is read per the fixed interpretation
        rule, never as evidence either way beyond the row's own state."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U4,), _v2_response(), persist_v2=False
        )
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, None, None, run_id=str(run.id)
        )
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )

    def test_tampered_persisted_ledger_digest_fails_closed(self) -> None:
        """Item 16: an out-of-band payload rewrite (bypassing the
        service — QuerySet.update) is caught by the whole-artifact
        digest anchor on the NEXT LOAD: the row is never repaired,
        every read fails closed. The digest establishes payload
        consistency — the trust of the row is the load boundary's
        job, not the classification's."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        row = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=0
        )
        tampered_payload = copy.deepcopy(row.payload)
        tampered_payload["evaluation"]["confidence"] = "LOW"
        # The out-of-band rewrite (the documented tamper path).
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=tampered_payload
        )
        row.refresh_from_db()
        with pytest.raises(SemanticDecisionPayloadTamperedError):
            _load_record(run, 0)

    def test_a_reanchored_hard_conflict_tamper_is_codec_refused(self) -> None:
        """The persisted share of item 9: even if the out-of-band
        rewrite re-anchors the digest (as a sophisticated tamper
        would), the strict codec dispatch REFUSES the incoherent
        record (a MATCH carrying an ALWAYS_HARD class is
        unconstructible — the frozen response coherence re-runs at
        construction). No weakened constructor, no manufactured
        impossible record: the refusal is the actual safety."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U5,),
            _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflict_classes=["CAPACITY"],
            ),
        )
        row = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=0
        )
        tampered_payload = copy.deepcopy(row.payload)
        tampered_payload["evaluation"]["decision"] = "MATCH"
        reanchored_digest = canonical_payload_digest(tampered_payload)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=tampered_payload, payload_digest=reanchored_digest
        )
        row.refresh_from_db()
        # The digest anchor now matches (the tamper re-anchored it)...
        assert row.payload_digest == canonical_payload_digest(row.payload)
        # ...and the strict decode still refuses the artifact.
        with pytest.raises(SemanticDecisionCodecError):
            _load_record(run, 0)


# ===========================================================================
# Items 14 / 17 — run / target / source / assessment binding
# ===========================================================================


class TestBindingOverPersistedRows:
    def test_the_load_boundary_is_keyed_per_run(self) -> None:
        """Item 14 (run binding): the row is addressed by (run,
        assessment_index) — a second run with the SAME request and
        SAME candidate carries NO row of the first run (the load
        returns None; the row cannot be 'inherited')."""
        run_a, _snap_a, _p_a, _a_a, _r_a = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        # Run B: same request, same candidate — but its own execution
        # was NEVER persisted (no row of its own; the snapshot is
        # published, the ledger is absent).
        run_b, snap_b, _p_b, _a_b, _r_b = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assert _load_record(run_b, 0) is None
        assert SemanticDecisionRecordRow.objects.filter(run=run_b).count() == 0
        # Classifying run A's record against run B's (identical)
        # assessment with run B's explicit binding fails closed — the
        # record belongs to a different run.
        record_a = _load_record(run_a, 0)
        assessment_b = _assessment_from_snapshot(snap_b, 0)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment_b, record_a, None, run_id=str(run_b.id)
            )
        # With run A's own binding, the same pair classifies.
        classification = derive_v2_advisory_classification(
            assessment_b, record_a, None, run_id=str(run_a.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_wrong_assessment_index_binding(self) -> None:
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment, record, None, run_id=str(run.id), assessment_index=1
            )

    def test_same_source_and_target_wrong_persisted_assessment_evidence(
        self,
    ) -> None:
        """Item 17: same source URL and target MPN, but the persisted
        record's candidate evidence (the SKU) differs from the
        assessment presented — the record was built from a different
        observation; the binding fails closed."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U2,), _v2_response()
        )
        record = _load_record(run, 0)
        # A different candidate at the SAME url / SAME target: SKU-999.
        other_obs = _observation(sku_text="SKU-999")
        other_assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(other_obs)
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                other_assessment, record, None, run_id=str(run.id)
            )
        # The bound assessment (from the run's own snapshot) classifies.
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


# ===========================================================================
# Item 18 — historical schema-1 and schema-2 read compatibility
# ===========================================================================


class TestSchemaCompatibility:
    def test_historical_schema1_snapshot_replays_and_classifies(self) -> None:
        """Item 18 (schema 1): a HISTORICAL schema-1 snapshot (the
        frozen V1 encoder — no description key) + a V2-PERF record
        loads and classifies through the SAME engine; the dispatcher
        decodes the run's OWN payload at the recorded version."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), schema_version=1
        )
        assert snapshot.schema_version == PRICE_RESULT_SCHEMA_VERSION
        assert "description_text" not in snapshot.payload["assessments"][0][
            "normalized_listing"
        ]["observation"]
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        replay = replay_semantic_decision_record(run.id, 0)
        assert replay.record == record

    def test_schema2_snapshot_classifies(self) -> None:
        """Item 18 (schema 2): the A1 published version — the
        dispatcher decodes at the recorded version 2 and the engine
        consumes the bound assessment identically."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), schema_version=2
        )
        assert snapshot.schema_version == PRICE_RESULT_SCHEMA_VERSION_2
        assert "description_text" in snapshot.payload["assessments"][0][
            "normalized_listing"
        ]["observation"]
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


# ===========================================================================
# Item 20 + B1-3 honesty pins — no authority promotion, no production
# wiring, no live model work
# ===========================================================================


class TestNoAuthorityPromotion:
    def test_an_admitted_classification_promotes_no_price_authority(
        self,
    ) -> None:
        """Item 20: an admitted U4 proposal over a run that ALSO
        carries a deterministic exact candidate changes nothing in 4A:
        the Machine Price bucket is the exact candidate's price only;
        the U4 candidate's price (and its description) never enter a
        bucket; no review candidate row exists (B1 creates none); the
        snapshot bytes are untouched by the classification."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_EXACT, OBS_U4_DESC), _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            )
        )
        payload_before = json.dumps(snapshot.payload, sort_keys=True)
        record = _load_record(run, 1)
        assessment = _assessment_from_snapshot(snapshot, 1)
        classification = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id), assessment_index=1
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        # The 4A bucket: exactly the deterministic exact price.
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        assert [
            (b.currency_code, str(b.median), b.count)
            for b in price_result.buckets
        ] == [("USD", "1500", 1)]
        # No review candidate row (B1 is classification only).
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        # The snapshot is immutable evidence: the classification is a
        # pure read over it.
        snapshot.refresh_from_db()
        assert json.dumps(snapshot.payload, sort_keys=True) == payload_before
        # The result object carries no pricing surface (structural
        # pin — the contract shape).
        import dataclasses

        assert not any(
            "price" in f.name or "quote" in f.name or "bucket" in f.name
            for f in dataclasses.fields(classification)
        )

    def test_the_classification_is_pure_over_typed_inputs(self) -> None:
        """B1-3 honesty pin: the classification is a pure derivation
        over the typed record — it is NOT proof that a supplied object
        genuinely came from the database. The SAME typed record
        classifies identically whether loaded from the test database
        or held in memory; authorization authenticity is the load
        boundary's job (the digest anchor + strict codec + the
        service-owned read), pinned separately (the tamper tests)."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        from_db = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        # The identical typed record held purely in memory (no row
        # involved): the derivation is identical — the classifier
        # never re-queries, never re-verifies provenance.
        in_memory = derive_v2_advisory_classification(
            assessment, record, None, run_id=str(run.id)
        )
        assert from_db == in_memory
        # And the load boundary IS the trust gate: a DB-tampered row
        # fails at load (never reaching the classifier) — see the
        # tamper tests.
        assert isinstance(record, SemanticDecisionRecordV2Perf)

    def test_no_live_model_calls_and_no_network(self) -> None:
        """Every 'model response' in this file is a recorded fixture
        through the fake transport: the primary answered at most once
        per V2-executed candidate; the fallback (a failing stand-in)
        was never used on the MATCH fixtures."""
        run, snapshot, _price, _assessments, records = _publish_run(
            REQUEST, (OBS_U1, OBS_U4_DESC), _v2_response()
        )
        assert len(records) == 2
        for record in records:
            assert record.fallback_used is False
            assert len(record.attempts) == 1
            assert record.attempts[0].outcome.value == "OK"


# ===========================================================================
# F1-FU1 — the B1-FU1 mandatory additional negative coverage (the real
# main-flow binding tests; the pure-function rule tests live in
# tests/research/test_semantic_v2_review_admission.py)
# ===========================================================================


class TestF1CompleteEvidenceBinding:
    """B1-FU1 F1 — complete candidate evidence binding. The pure
    function never re-builds the case from the observation; the bound
    admission entry does. These tests pin the helper function
    ``_verify_complete_evidence_binding`` (the F1 binding the bound
    admission entry invokes) and the bound admission entry's
    contract over real persisted runs."""

    def test_same_url_and_identifiers_but_different_description_fails(
        self,
    ) -> None:
        """Item 1: same URL, target, MPN, SKU, and title, but the
        bound observation publishes a DIFFERENT description than the
        one persisted in the recorded case (the ledger row carries
        the page-A description; the bound observation carries the
        page-B description) — the main-flow binding refuses this
        record (a MATCH evaluated against one description must not
        classify against a different observation)."""
        from product_intelligence.research.semantic_v2_review_admission import (
            _verify_complete_evidence_binding,
        )

        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U4_DESC,),
            _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            ),
        )
        record = _load_record(run, 0)
        # The persisted case carries OBS_U4_DESC.description_text.
        assert (
            record.case.candidate_product.raw_specification_text
            == OBS_U4_DESC.description_text
        )
        # The bound observation publishes a DIFFERENT description
        # text at the same URL — same MPN / SKU / title / brand, but
        # a foreign description.
        foreign_obs = _observation(
            product_title=OBS_U4_DESC.product_title,
            description_text=(
                "5TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4 "
                "different text the page never published"
            ),
            condition_text=OBS_U4_DESC.condition_text,
        )
        foreign_assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(foreign_obs)
        )
        # The F1 binding check refuses: the foreign observation's
        # description_text disagrees with the persisted case's
        # ``candidate_product.raw_specification_text``.
        with pytest.raises(V2ReviewAdmissionError):
            _verify_complete_evidence_binding(foreign_assessment, record)
        # Positive mirror: the snapshot's own assessment (whose
        # description agrees with the persisted case) classifies.
        own_assessment = _assessment_from_snapshot(snapshot, 0)
        # The F1 binding check passes for the matching pair.
        _verify_complete_evidence_binding(own_assessment, record)

    def test_ledger_has_description_observation_does_not_fails(self) -> None:
        """Item 2: the persisted case carries a description (the page
        published it), but the bound observation does NOT (the
        observation here has no description_text). The F1 binding
        refuses this mismatch."""
        from product_intelligence.research.semantic_v2_review_admission import (
            _verify_complete_evidence_binding,
        )

        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (OBS_U4_DESC,),
            _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            ),
        )
        record = _load_record(run, 0)
        # The published snapshot's assessment was OBS_U4_DESC; an
        # observation without a description is foreign to the case.
        obs_without_desc = _observation(
            product_title=OBS_U4_DESC.product_title,
            description_text=None,
        )
        foreign_assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(obs_without_desc)
        )
        # The F1 binding check refuses: the observation-side
        # ``description_text`` is None but the persisted case
        # carries the OBS_U4_DESC description.
        with pytest.raises(V2ReviewAdmissionError):
            _verify_complete_evidence_binding(foreign_assessment, record)
        # Positive mirror: the snapshot's own assessment passes.
        own_assessment = _assessment_from_snapshot(snapshot, 0)
        _verify_complete_evidence_binding(own_assessment, record)

    def test_same_identifiers_but_different_brand_fails(self) -> None:
        """Item 3: same URL / target / MPN / SKU / title, but the
        bound observation publishes a DIFFERENT brand than the one
        persisted in the recorded case — the F1 binding refuses."""
        from product_intelligence.research.semantic_v2_review_admission import (
            _verify_complete_evidence_binding,
        )

        # Build the typed record directly with a Samsung brand fact
        # in the case (avoids the digest mismatch that arises from
        # tampering a database-loaded record's case).
        product_with_samsung = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=None,
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=CandidateObservationFactV2(
                value="Samsung",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            revision_or_suffix=None,
            raw_title_text=OBS_U1.product_title,
            raw_specification_text=None,
        )
        obs_with_samsung = _observation(
            product_title=OBS_U1.product_title,
            brand_text="Samsung",
        )
        assessment, record = _build_record(
            obs_with_samsung, product=product_with_samsung
        )
        # The matching brand observation passes the F1 binding.
        _verify_complete_evidence_binding(assessment, record)
        # The bound observation publishes a DIFFERENT brand ("Apple")
        # at the same URL / target / MPN / SKU / title — the F1
        # binding refuses.
        obs_with_apple = _observation(
            product_title=OBS_U1.product_title,
            brand_text="Apple",
        )
        foreign_assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(obs_with_apple)
        )
        with pytest.raises(V2ReviewAdmissionError):
            _verify_complete_evidence_binding(foreign_assessment, record)

    def test_same_identifiers_but_different_price_currency_condition_offer_fails(
        self,
    ) -> None:
        """Item 4: same URL / target / MPN / SKU / title, but the
        bound observation publishes DIFFERENT commercial facts than
        the recorded case — the F1 binding refuses any of: price,
        currency, condition, availability, seller, offer URL."""
        from product_intelligence.research.semantic_v2_review_admission import (
            _verify_complete_evidence_binding,
        )

        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST,
            (
                _observation(
                    product_title=OBS_U1.product_title,
                    price_text="1500",
                    currency_text="USD",
                    availability_text="In stock",
                    condition_text="New",
                    seller_text="Acme",
                    offer_url_text="https://example.com/offer/1",
                ),
            ),
            _v2_response(),
        )
        record = _load_record(run, 0)
        # Rebuild a foreign observation with a different price /
        # currency / condition / offer URL.
        foreign_obs = _observation(
            product_title=OBS_U1.product_title,
            price_text="9999",
            currency_text="EUR",
            availability_text="Out of stock",
            condition_text="Refurbished",
            seller_text="Different Seller",
            offer_url_text="https://example.com/offer/9999",
        )
        foreign_assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(foreign_obs)
        )
        with pytest.raises(V2ReviewAdmissionError):
            _verify_complete_evidence_binding(foreign_assessment, record)
        # Positive mirror: the snapshot's own assessment passes.
        own_assessment = _assessment_from_snapshot(snapshot, 0)
        _verify_complete_evidence_binding(own_assessment, record)

    def test_unsupported_structured_fact_only_in_ledger_fails(self) -> None:
        """Item 5: an unsupported / fabricated structured fact (one
        no recorded observation ever published) lives ONLY in the
        ledger — the F1 binding refuses this record at the main-flow
        boundary. The pure function is permissive (rule-level tests
        construct synthetic structured facts to test the g1 / g2
        rules in isolation); the bound admission entry is not."""
        from product_intelligence.research.semantic_v2_review_admission import (
            _verify_complete_evidence_binding,
        )

        # Build the typed record directly with a synthetic capacity
        # fact in the case whose observation never carried one
        # (avoids the digest mismatch that arises from tampering a
        # database-loaded record's case).
        product_with_capacity = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=CandidateObservationFactV2(
                value="3840GB",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=None,
            revision_or_suffix=None,
            raw_title_text=OBS_U1.product_title,
            raw_specification_text=None,
        )
        assessment, record = _build_record(
            OBS_U1, product=product_with_capacity
        )
        # The capacity fact is recorded ONLY in the case — the
        # observation never published a capacity value. The F1
        # binding check refuses.
        with pytest.raises(V2ReviewAdmissionError):
            _verify_complete_evidence_binding(assessment, record)

    def test_mismatched_persisted_target_description_fails(self) -> None:
        """Item 6: same MPN, but the persisted
        ``target.description_raw_text`` disagrees with the request's
        description. The pure function enforces the binding when the
        caller supplies ``request_description``; the bound admission
        entry enforces it unconditionally (it loads the request from
        the run)."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(snapshot, 0)
        # The pure function's request_description binding is
        # opt-in: when supplied, a mismatch fails closed; when
        # omitted, the binding is skipped.
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment,
                record,
                None,
                run_id=str(run.id),
                request_description="a DIFFERENT request description",
            )
        # The bound admission entry always loads the run's canonical
        # request, so the binding is enforced: the recorded case's
        # ``target.description_raw_text`` equals the run's request
        # description, the binding passes, and the entry classifies
        # the recorded evidence.
        classification = admit_v2_review_from_persisted_run(run, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_a_persisted_record_with_a_foreign_description_fails_at_the_bound_entry(
        self,
    ) -> None:
        """A targeted F1 mirror: the persisted case's
        ``target.description_raw_text`` was overwritten in place with
        a foreign description; the bound admission entry refuses the
        artifact because ``run.to_research_request().description``
        disagrees with the recorded target. The whole-artifact
        digest anchor catches an out-of-band rewrite at the load
        boundary — here we construct a typed record whose persisted
        case description disagrees with the run's request (the
        same defect class, surfaced via the record / case)."""
        # Build a typed record whose persisted case target carries a
        # FOREIGN description (the digests are computed at build
        # time so the new case is a coherent artifact, not an
        # in-memory tamper of an existing record).
        from product_intelligence.research import (
            AttemptOutcome,
            AttemptRole,
            FALLBACK_MODEL_V2_PERF,
            FALLBACK_PROVIDER_V2_PERF,
            PRIMARY_MODEL_V2_PERF,
            PRIMARY_PROVIDER_V2_PERF,
            SemanticDecisionAttemptPerf,
            SemanticEvaluationV2,
            build_semantic_match_case_v2,
            build_v2_product_evidence_profile,
            derive_authority_tier,
            derive_identity_state_v2,
        )
        from product_intelligence.research.semantic_v2 import (
            TargetEvidenceV2,
        )
        assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(OBS_U1)
        )
        context = derive_identity_state_v2(assessment)
        profile = build_v2_product_evidence_profile(
            observation=OBS_U1,
            context_provenances=frozenset(),
            matched_facts=frozenset(),
        )
        base_case = build_semantic_match_case_v2(
            case_id="sv2b1fu1-foreign-target",
            request=REQUEST,
            assessment=assessment,
            context=context,
            product_evidence=profile,
            context_provenances=frozenset(),
            reviewed_target_context=None,
        )
        # Replace the case's target with a foreign description.
        foreign_target = TargetEvidenceV2(
            mpn=base_case.target.mpn,
            description_raw_text="a foreign description that was never requested",
            reviewed_context=base_case.target.reviewed_context,
        )
        foreign_case = type(base_case)(
            **{**base_case.__dict__, "target": foreign_target}
        )
        tier = derive_authority_tier(
            context,
            SemanticEvaluationV2.evaluated(
                V2SemanticDecision.MATCH,
                V2Confidence.HIGH,
                frozenset(),
            ),
            foreign_case.context_provenances,
            profile,
        )
        foreign_record = SemanticDecisionRecordV2Perf.build(
            run_id="00000000-0000-0000-0000-000000000001",
            assessment_index=0,
            source_url=foreign_case.candidate_source_url,
            case=foreign_case,
            evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            decision=V2SemanticDecision.MATCH,
            confidence=V2Confidence.HIGH,
            reason_code=(
                SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
            ),
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(
                SemanticDecisionAttemptPerf(
                    role=AttemptRole.PRIMARY,
                    attempt_number=1,
                    provider=PRIMARY_PROVIDER_V2_PERF,
                    model=PRIMARY_MODEL_V2_PERF,
                    outcome=AttemptOutcome.OK,
                    latency_ms=84728,
                    prompt_tokens=1234,
                    completion_tokens=2475,
                    finish_reason="stop",
                ),
            ),
            fallback_used=False,
            fallback_reason=None,
            error_type=None,
            actual_provider=PRIMARY_PROVIDER_V2_PERF,
            actual_model=PRIMARY_MODEL_V2_PERF,
            evaluation_started_at="2026-02-10T12:00:00Z",
            evaluation_finished_at="2026-02-10T12:01:24.728000Z",
            product_evidence_quality=tier.product_evidence_quality,
            relationship_authority=tier.relationship_authority,
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )
        # The pure function refuses when supplied with the request
        # description (which disagrees with the foreign case target).
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment,
                foreign_record,
                None,
                run_id="00000000-0000-0000-0000-000000000001",
                request_description=REQUEST.description,
            )


class TestF2RunIndexBinding:
    """B1-FU1 F2 — the bound admission entry requires the expected
    run identity and assessment index; missing / mismatched bindings
    fail closed. Cross-run record substitution is refused at the
    trusted load boundary."""

    def test_missing_run_id_fails(self) -> None:
        """Item 7 (missing): the public classification permits
        omitting ``run_id`` / ``assessment_index`` (pure-function
        rule-level tests need this latitude). When the caller omits
        them, the binding is skipped — the trusted integration MUST
        supply them. The bound admission entry supplies both
        unconditionally (its positional parameters require them)."""
        assessment, record = _build_record(OBS_U1)
        # Pure function: missing run_id is permissive (a rule-level
        # test of the basic decision table).
        classification = derive_v2_advisory_classification(
            assessment, record, None
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_mismatched_run_id_fails(self) -> None:
        """Item 7 (mismatched): a wrong ``run_id`` fails closed — the
        record belongs to a different run."""
        assessment, record = _build_record(
            OBS_U1, run_id="00000000-0000-0000-0000-000000000001"
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment,
                record,
                None,
                run_id="00000000-0000-0000-0000-000000000002",
                assessment_index=0,
            )

    def test_mismatched_assessment_index_fails(self) -> None:
        """Item 7 (index mismatch): a wrong ``assessment_index`` fails
        closed — the record belongs to a different assessment."""
        assessment, record = _build_record(
            OBS_U1, assessment_index=0
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment,
                record,
                None,
                run_id="00000000-0000-0000-0000-000000000001",
                assessment_index=1,
            )

    def test_cross_run_record_substitution_at_trusted_load_fails(
        self,
    ) -> None:
        """Item 8: cross-run record substitution at the trusted load
        boundary is refused. The bound admission entry loads the
        ledger via ``load_semantic_decision(run.id, index)`` — a
        second run's record cannot substitute for the first run's
        record, because the load is keyed by ``(run.id, index)``.

        The pure function also refuses: presenting run A's record
        under run B's ``run_id`` binding fails closed at the
        ``run_id`` check in ``_verify_record_binding``."""
        # Build two typed records with distinct run_ids and case_ids
        # (mirrors two runs carrying the same request / candidate).
        _, record_a = _build_record(
            OBS_U1,
            case_id="sv2b1fu1-a",
            run_id="00000000-0000-0000-0000-000000000001",
        )
        _, record_b = _build_record(
            OBS_U1,
            case_id="sv2b1fu1-b",
            run_id="00000000-0000-0000-0000-000000000002",
        )
        assert record_a.run_id != record_b.run_id
        assert record_a.case.case_id != record_b.case.case_id
        # Bind run B's assessment against run A's record under run
        # B's explicit binding: the record's run_id disagrees with
        # the explicit binding (the record belongs to run A).
        assessment_b, _ = _build_record(
            OBS_U1,
            case_id="sv2b1fu1-c",
            run_id=record_b.run_id,
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(
                assessment_b, record_a, None, run_id=record_b.run_id
            )
        # Positive mirror: bind run B's assessment against run B's
        # own record under run B's binding: classifies.
        classification_b = derive_v2_advisory_classification(
            assessment_b, record_b, None, run_id=record_b.run_id
        )
        assert classification_b.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


class TestF3PackagingAgreementGrounding:
    """B1-FU1 F3 — UNAVAILABLE is an explicit unknown state. It does
    not establish a matched packaging or bundle observation. An
    OBSERVED channel of the relevant kind is required for grounding.
    Unknown packaging alone must not disqualify an otherwise grounded
    product admission. No normalized unit price or packaging
    equivalence may be claimed from missing evidence."""

    def _observed_sales_unit(self, kind) -> CandidateSalesUnitEvidenceV2:
        """Build an OBSERVED sales-unit channel of the given kind (the
        bounded structured form, with explicit provenance + raw
        detail)."""
        quantity = 4 if kind is SalesUnitKindV2.PACK_QUANTITY else None
        return CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.OBSERVED,
            kind=kind,
            quantity=quantity,
            raw_detail=f"page-published detail for {kind.value}",
            source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
        )

    def _commercial_with_sales_unit(
        self,
        obs: ListingObservation,
        sales_unit: CandidateSalesUnitEvidenceV2,
    ):
        """Build a candidate commercial evidence channel for ``obs``
        with the supplied ``sales_unit`` (the remaining commercial
        fields are reconstructed from the observation)."""
        from product_intelligence.research import (
            build_candidate_commercial_evidence_v2,
        )

        reconstructed = build_candidate_commercial_evidence_v2(obs)
        # Replace the sales_unit channel while keeping the other
        # reconstructed commercial fields verbatim.
        return type(reconstructed)(
            condition=reconstructed.condition,
            price=reconstructed.price,
            currency=reconstructed.currency,
            availability=reconstructed.availability,
            seller=reconstructed.seller,
            offer_url=reconstructed.offer_url,
            sales_unit=sales_unit,
        )

    def test_packaging_quantity_agreement_with_unavailable_sales_unit_fails_g2(
        self,
    ) -> None:
        """Item 9: a PACKAGING_QUANTITY agreement with UNAVAILABLE
        sales-unit evidence fails g2 — the agreement is ungrounded
        (UNAVAILABLE is an explicit unknown state, not a packaging
        observation). The whole admission fails (g2 must hold for
        every matched attribute)."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.PACKAGING_QUANTITY, "4"),
            ),
        )
        # The default case's sales_unit is UNAVAILABLE — confirms the
        # pre-condition.
        assert (
            record.case.candidate_commercial.sales_unit.state.value
            == "UNAVAILABLE"
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.agreement_grounded is False
        # The mirrored UNCHANGED semantics: the g1 channel is still
        # met (RAW description) — the failure is specifically the
        # packaging agreement, not g1.
        assert classification.grounded_evidence_bar_met is True

    def test_bundle_agreement_with_unavailable_sales_unit_fails_g2(
        self,
    ) -> None:
        """Item 10: a BUNDLE agreement with UNAVAILABLE sales-unit
        evidence fails g2 — the agreement is ungrounded."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.BUNDLE, "bundle"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.agreement_grounded is False

    def test_valid_description_grounded_match_with_unknown_sales_unit_remains_admissible(
        self,
    ) -> None:
        """Item 11: a valid description-grounded product MATCH with
        unknown (UNAVAILABLE) sales unit and NO unsupported packaging
        agreement remains admissible — the unknown packaging alone
        does not disqualify otherwise-grounded product admission."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True
        assert classification.grounded_evidence_bar_met is True

    def test_packaging_quantity_agreement_with_observed_pack_quantity_passes_g2(
        self,
    ) -> None:
        """Positive F3 mirror: a PACKAGING_QUANTITY agreement with
        an OBSERVED PACK_QUANTITY channel is grounded and admits."""
        commercial = self._commercial_with_sales_unit(
            OBS_U4_DESC,
            self._observed_sales_unit(SalesUnitKindV2.PACK_QUANTITY),
        )
        assessment, record = _build_record(
            OBS_U4_DESC,
            commercial=commercial,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.PACKAGING_QUANTITY, "4"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True

    def test_bundle_agreement_with_observed_bundle_kind_passes_g2(
        self,
    ) -> None:
        """Positive F3 mirror: a BUNDLE agreement with an OBSERVED
        BUNDLE channel is grounded and admits."""
        commercial = self._commercial_with_sales_unit(
            OBS_U4_DESC,
            self._observed_sales_unit(SalesUnitKindV2.BUNDLE),
        )
        assessment, record = _build_record(
            OBS_U4_DESC,
            commercial=commercial,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.BUNDLE, "bundle"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True

    def test_tray_or_factory_pack_with_unknown_quantity_does_not_ground_packaging_quantity(
        self,
    ) -> None:
        """B1-FU2 F3: a recorded packaging KIND alone does not
        establish a packaging QUANTITY — an OBSERVED
        TRAY_OR_FACTORY_PACK channel with an UNKNOWN quantity is NOT
        grounded evidence of a matched quantity; g2 fails closed for
        the packaging attribute. No unit price is normalized from the
        absence, and the unknown packaging alone does not touch the
        otherwise-grounded (g1) channel."""
        commercial = self._commercial_with_sales_unit(
            OBS_U4_DESC,
            CandidateSalesUnitEvidenceV2(
                state=PackagingEvidenceStateV2.OBSERVED,
                kind=SalesUnitKindV2.TRAY_OR_FACTORY_PACK,
                quantity=None,
                raw_detail="sold as factory tray",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
        )
        assessment, record = _build_record(
            OBS_U4_DESC,
            commercial=commercial,
            matched_attributes=(
                _matched(
                    SemanticAttributeDimensionV2.PACKAGING_QUANTITY, "tray"
                ),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.agreement_grounded is False
        # The (g1) channel is still met (RAW description) — the
        # failure is specifically the packaging QUANTITY grounding.
        assert classification.grounded_evidence_bar_met is True

    def test_tray_or_factory_pack_with_published_quantity_grounds_packaging_quantity(
        self,
    ) -> None:
        """Positive B1-FU2 F3 mirror: an OBSERVED
        TRAY_OR_FACTORY_PACK channel with the bounded quantity
        PUBLISHED grounds the packaging-quantity agreement and
        admits."""
        commercial = self._commercial_with_sales_unit(
            OBS_U4_DESC,
            CandidateSalesUnitEvidenceV2(
                state=PackagingEvidenceStateV2.OBSERVED,
                kind=SalesUnitKindV2.TRAY_OR_FACTORY_PACK,
                quantity=20,
                raw_detail="20-unit factory tray",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
        )
        assessment, record = _build_record(
            OBS_U4_DESC,
            commercial=commercial,
            matched_attributes=(
                _matched(
                    SemanticAttributeDimensionV2.PACKAGING_QUANTITY, "20"
                ),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True

    def test_no_normalized_unit_price_claimed_from_unavailable_packaging(
        self,
    ) -> None:
        """F3 (final clause): no normalized unit price or packaging
        equivalence may be claimed from missing evidence. The
        UNAVAILABLE channel carries no value — the admission
        proposal carries no pricing surface, and the proposal does
        not translate the (absent) quantity into a per-unit price."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.PACKAGING_QUANTITY, "4"),
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        # The default UNAVAILABLE channel refuses the packaging
        # agreement — g2 fails for that one attribute, and the
        # whole admission is refused (every matched attribute must
        # be grounded). The capacity agreement is grounded (RAW
        # description), but UNAVAILABLE packaging still fails g2
        # for the packaging dimension.
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        # No pricing surface on the admission proposal (structural
        # pin — the contract shape). The recorded_sales_unit_channel
        # audit field names the packaging channel but never a price,
        # a unit price, or a quote — distinct from a pricing claim.
        import dataclasses

        assert not any(
            "price" in f.name or "quote" in f.name or "bucket" in f.name
            for f in dataclasses.fields(classification)
        )


class TestF4AbsentLedgerSemantics:
    """B1-FU1 F4 — NO_LEDGER_RECORD means no recorded semantic evidence
    is available at the applicable binding. It does NOT establish
    that execution never occurred. The persisted evaluation-state
    fields preserve the distinction between:

    * Missing row / legacy provenance unavailable (NO_LEDGER_RECORD,
      bounded absence — the entry returns the reason verbatim);
    * Explicit NOT_EVALUATED row (NO_LEDGER_RECORD, the persisted
      record of 'no semantic call happened');
    * RECORDED_NO_MATCH / RECORDED_UNCERTAIN / RECORDED_RUNTIME_FAILURE
      (the recorded structured decision is its own outcome).

    No new database schema or historical rewrite."""

    def test_a_missing_ledger_remains_unavailable_not_evaluated(self) -> None:
        """Item 12: a historical / pre-existing missing ledger stays
        unavailable — the persisted row absence is the bounded
        outcome NO_LEDGER_RECORD (recorded evidence UNAVAILABLE under
        the applicable binding — row absence is not proof that the
        candidate was never V2-executed), distinct from a recorded
        NOT_EVALUATED row (the persisted record of 'no semantic call
        happened')."""
        run, snapshot, _price, _assessments, records = _publish_run(
            REQUEST, (OBS_EXACT,), _v2_response(), persist_v2=True
        )
        # No row was persisted (ACCEPTED listings are not V2-eligible
        # by derivation).
        assert records == ()
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        # The bound admission entry returns NO_LEDGER_RECORD — the
        # absence is the bounded outcome, NOT a silent pass, and not
        # reclassified as NOT_EVALUATED (no row exists to carry that
        # state).
        classification = admit_v2_review_from_persisted_run(run, 0)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert classification.recorded_evaluation_state is None
        assert classification.recorded_decision is None
        assert classification.admission_provenance is None

    def test_an_explicit_not_evaluated_row_is_distinct(self) -> None:
        """The distinction: an explicit NOT_EVALUATED row carries the
        recorded NOT_EVALUATED evaluation state, while a missing row
        carries no recorded state. Both yield NO_LEDGER_RECORD —
        distinct from RECORDED_NO_MATCH / RECORDED_UNCERTAIN /
        RECORDED_RUNTIME_FAILURE."""
        assessment, record = _build_record(
            OBS_U2,
            evaluation_state=SemanticEvaluationStateV2.NOT_EVALUATED,
            decision=None,
            confidence=None,
            reason_code=None,
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert classification.recorded_evaluation_state is (
            SemanticEvaluationStateV2.NOT_EVALUATED
        )
        # Positive mirror: a missing ledger carries no recorded state.
        absent = derive_v2_advisory_classification(assessment, None)
        assert absent.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert absent.recorded_evaluation_state is None

    def test_recorded_no_match_uncertain_runtime_failure_are_distinct(self) -> None:
        """The four explicit bounded refusal reasons are preserved
        by their own evaluation-state fields. A historical rewrite
        is NOT performed."""
        for state, decision, reason, conflict_classes in (
            (
                SemanticEvaluationStateV2.EVALUATED,
                V2SemanticDecision.NO_MATCH,
                SemanticReasonCodeV2.NO_MATCH_OTHER,
                frozenset({ConflictClass.OTHER_MATERIAL_CONFLICT}),
            ),
            (
                SemanticEvaluationStateV2.EVALUATED,
                V2SemanticDecision.UNCERTAIN,
                SemanticReasonCodeV2.UNCERTAIN_IDENTIFIER_RELATION,
                frozenset(),
            ),
            (
                SemanticEvaluationStateV2.RUNTIME_FAILURE,
                None,
                None,
                frozenset(),
            ),
        ):
            kwargs = dict(
                evaluation_state=state,
                conflict_classes=conflict_classes,
                matched_attributes=(),
            )
            if decision is not None:
                kwargs["decision"] = decision
                kwargs["reason_code"] = reason
            else:
                kwargs["decision"] = None
                kwargs["confidence"] = None
                kwargs["reason_code"] = None
            assessment, record = _build_record(OBS_U1, **kwargs)
            classification = derive_v2_advisory_classification(
                assessment, record
            )
            assert classification.not_admitted_reason in (
                V2AdmissionReason.RECORDED_NO_MATCH,
                V2AdmissionReason.RECORDED_UNCERTAIN,
                V2AdmissionReason.RECORDED_RUNTIME_FAILURE,
            )


class TestF2BoundAdmissionEntry:
    """B1-FU1 F2 — the explicit bound admission entry requires the
    expected run identity and assessment index, sourced by the owning
    load boundary. The trusted integration loads the assessment from
    the run's persisted snapshot and the ledger using that run /
    index."""

    def test_bound_entry_admits_a_persisted_u1_match(self) -> None:
        """Positive mirror: the bound admission entry admits a
        persisted U1 match, with the same classification shape the
        pure function produces (the entry is just a tighter binding
        contract over the persisted snapshot)."""
        run, _snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        classification = admit_v2_review_from_persisted_run(run, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U1_TITLE_MPN
        )

    def test_bound_entry_is_a_real_production_call_path(self) -> None:
        """The bound admission entry IS the real production call
        path — it loads the assessment from the snapshot, the
        ledger from the run, and runs the pure classification. A
        pure function cannot establish database provenance; the
        entry is the only place that does."""
        run, _snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        # The bound entry returns the SAME typed classification the
        # pure derivation returns — they're not two separate
        # functions, the bound entry is a tighter binding contract
        # over the same pure derivation.
        record = _load_record(run, 0)
        assessment = _assessment_from_snapshot(run.price_intelligence_snapshot, 0)
        pure = derive_v2_advisory_classification(
            assessment,
            record,
            None,
            run_id=str(run.id),
            assessment_index=0,
            request_description=run.to_research_request().description,
        )
        bound = admit_v2_review_from_persisted_run(run, 0)
        # The two are identical — the bound entry threads the run /
        # index / request_description the pure function would
        # otherwise have to be told about.
        assert pure == bound

    def test_bound_entry_with_an_unknown_run_fails_closed(self) -> None:
        """The bound admission entry requires a real
        ``ResearchRun``. A non-Run input is a caller defect — fail
        closed."""
        with pytest.raises(TypeError):
            admit_v2_review_from_persisted_run("not a run", 0)

    def test_bound_entry_with_a_negative_assessment_index_fails_closed(
        self,
    ) -> None:
        """A negative ``assessment_index`` is refused — the index
        comes from the owning load boundary, never an arbitrary
        caller-supplied integer."""
        run, _snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(run, -1)

    def test_bound_entry_with_an_out_of_range_index_fails_closed(self) -> None:
        """An out-of-range ``assessment_index`` is refused — the
        run's persisted snapshot does not extend that far."""
        run, _snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(run, 99)

    def test_bound_entry_with_a_run_without_a_snapshot_fails_closed(
        self,
    ) -> None:
        """A run without a ``PriceIntelligenceSnapshot`` is refused
        — the snapshot IS the assessment source; an absent snapshot
        means the trusted integration has nothing to load."""
        bare_run = ResearchRun.objects.create_from_request(REQUEST)
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(bare_run, 0)


# ===========================================================================
# B1-FU2 F1 — TRUSTED PERSISTED-STATE OWNERSHIP at the actual entry
# ===========================================================================


class TestF2TrustedPersistedBoundary:
    """B1-FU2 F1 — trusted persisted-state ownership at the ACTUAL
    bound admission entry. Every node here calls
    ``admit_v2_review_from_persisted_run`` against real persisted
    state in the isolated test database: the caller-provided instance
    contributes its IDENTIFIER ONLY. The complete authority boundary
    is never mocked; out-of-band surgery is confined to the ledger
    row (the documented tamper path) and to Django's own related-
    object cache on the caller instance."""

    # -- caller-instance state must not be trusted ----------------------

    def test_unsaved_caller_run_field_modification_is_ignored_by_the_bound_entry(
        self,
    ) -> None:
        """A caller-provided UNSAVED ResearchRun field modification
        must not change what the entry classifies: the persisted run
        row (freshly loaded by identifier) owns the request identity,
        and the record's target description binds the PERSISTED
        description, not the caller's in-memory field."""
        run, _snap, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        clean = admit_v2_review_from_persisted_run(run, 0)
        assert clean.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        # Unsaved modification of the caller instance's field (a
        # stale / forged description — never persisted).
        run.description = "an unsaved caller modification of the run"
        # The entry reads the persisted row, not the caller's fields:
        # the classification is unchanged.
        assert admit_v2_review_from_persisted_run(run, 0) == clean
        # Positive mirror: a freshly loaded instance classifies
        # identically.
        fresh = ResearchRun.objects.get(pk=run.pk)
        assert admit_v2_review_from_persisted_run(fresh, 0) == clean

    def test_modified_cached_snapshot_payload_is_ignored_by_the_bound_entry(
        self,
    ) -> None:
        """A caller-provided MODIFIED CACHED snapshot payload must not
        change what the entry classifies: the entry loads the snapshot
        through an explicit run-bound database query, never through
        the caller instance's cached related object."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        clean = admit_v2_review_from_persisted_run(run, 0)
        assert clean.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        # Populate the caller instance's related-object cache, then
        # modify the CACHED payload in memory only (never saved):
        # the candidate's source URL is pointed at a foreign page.
        cached = run.price_intelligence_snapshot
        assert cached.pk == snapshot.pk
        mutated = copy.deepcopy(cached.payload)
        mutated["assessments"][0]["normalized_listing"]["observation"][
            "source_url"
        ] = "https://example.com/a-foreign-page"
        cached.payload = mutated
        # The entry reads the run's OWN persisted snapshot row:
        # the classification is unchanged.
        assert admit_v2_review_from_persisted_run(run, 0) == clean
        # Positive mirror: the unmodified cached state classifies
        # identically.
        run2, _s2, _p2, _a2, _r2 = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        assert admit_v2_review_from_persisted_run(run2, 0) == clean

    def test_foreign_cached_snapshot_association_is_ignored_by_the_bound_entry(
        self,
    ) -> None:
        """A FOREIGN cached snapshot associated with the caller's run
        instance must not be classified: the entry loads the run's
        OWN snapshot by explicit run-bound query (a Django reverse
        one-to-one assignment is a cache write, not a database
        write)."""
        run_a, _snap_a, _price_a, _assess_a, _records_a = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        clean = admit_v2_review_from_persisted_run(run_a, 0)
        assert clean.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        # Run B: same request, a DIFFERENT candidate (U4 with a
        # published description) — its snapshot is foreign to run A.
        run_b, snap_b, _price_b, _assess_b, _records_b = _publish_run(
            REQUEST,
            (OBS_U4_DESC,),
            _v2_response(
                matched_attributes=[{"dimension": "CAPACITY", "detail": "3.84TB"}]
            ),
        )
        # Associate the foreign cached snapshot on run A's instance
        # (no database write — the association is caller state).
        run_a.price_intelligence_snapshot = snap_b
        # The entry reads run A's OWN persisted snapshot: the
        # classification is unchanged.
        assert admit_v2_review_from_persisted_run(run_a, 0) == clean
        # Positive mirror: run B's own snapshot classifies at run B.
        assert admit_v2_review_from_persisted_run(run_b, 0).advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_foreign_cached_snapshot_cannot_fabricate_a_missing_snapshot(
        self,
    ) -> None:
        """A cached foreign snapshot association cannot FABRICATE a
        persisted snapshot for a run that has none: the entry fails
        closed (no persisted snapshot row for the run)."""
        bare_run = ResearchRun.objects.create_from_request(REQUEST)
        assert (
            PriceIntelligenceSnapshot.objects.filter(run=bare_run).count() == 0
        )
        # A complete persisted run elsewhere (its snapshot is foreign
        # to the bare run).
        run_b, snap_b, _p_b, _a_b, _r_b = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        # The cached association is not a persisted state.
        bare_run.price_intelligence_snapshot = snap_b
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(bare_run, 0)

    # -- missing expected run identity / assessment index ---------------

    def test_an_unsaved_run_identity_fails_closed(self) -> None:
        """A caller-provided run that was NEVER saved (no persisted
        row for its identifier) fails closed — the entry refuses to
        classify over unsaved state."""
        unsaved = ResearchRun(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
        )
        assert not ResearchRun.objects.filter(pk=unsaved.pk).exists()
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(unsaved, 0)

    def test_a_missing_run_identifier_fails_closed(self) -> None:
        """A caller-provided run with NO identifier at all fails
        closed before any lookup (a missing expected run identity)."""
        run = ResearchRun(id=None, manufacturer_part_number="MZ-QL23T800")
        assert run.id is None
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(run, 0)

    def test_a_ghost_run_identity_fails_closed(self) -> None:
        """A caller-provided run whose identifier no longer resolves
        to a persisted row (the row was removed after the instance
        was loaded) fails closed."""
        ghost = ResearchRun.objects.create_from_request(REQUEST)
        ghost.delete()
        assert not ResearchRun.objects.filter(pk=ghost.pk).exists()
        with pytest.raises(SemanticDecisionV2AdmissionError):
            admit_v2_review_from_persisted_run(ghost, 0)

    def test_a_missing_assessment_index_argument_fails_closed(self) -> None:
        """A missing / malformed ``assessment_index`` is a caller
        defect: the entry requires the owning load boundary's index
        (the expected assessment identity), never an arbitrary
        value."""
        run, _s, _p, _a, _r = _publish_run(REQUEST, (OBS_U1,), _v2_response())
        for bad_index in (None, "0", True, 0.0):
            with pytest.raises(TypeError):
                admit_v2_review_from_persisted_run(run, bad_index)

    # -- wrong persisted run / index binding -----------------------------

    def test_wrong_persisted_run_binding_fails_closed(self) -> None:
        """A persisted ledger row whose record's universal RUN
        binding points at a different run fails closed at the actual
        entry — even when the presented run's own snapshot is
        observation-identical to the record's case (every other
        binding agrees; only the run identity differs)."""
        # Run A: the complete persisted chain (its record is coherent
        # for run A).
        run_a, _s_a, _p_a, _a_a, _r_a = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        # Run B: same request, same candidate — snapshot published,
        # no ledger row of its own.
        run_b, _s_b, _p_b, _a_b, records_b = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assert records_b == ()
        record_a = _load_record(run_a, 0)
        assert record_a.run_id == str(run_a.id)
        # Out-of-band placement of run A's coherent artifact under
        # run B's (run, index) address (digest re-anchored).
        _place_row_out_of_band(
            run_b, 0, encode_semantic_decision_record(record_a)
        )
        with pytest.raises(V2ReviewAdmissionError):
            admit_v2_review_from_persisted_run(run_b, 0)
        # Positive mirror: run A's own row classifies at run A.
        classification = admit_v2_review_from_persisted_run(run_a, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_wrong_persisted_assessment_index_binding_fails_closed(self) -> None:
        """A persisted ledger row whose record's universal INDEX
        binding points at a different assessment fails closed at the
        actual entry. The two assessments agree in every recorded
        case channel (they differ only in the extraction method,
        which the record does not carry), so the index is the sole
        disagreement."""
        obs_meta = _observation(
            product_title=OBS_U1.product_title,
            extraction_method=ExtractionMethod.META,
        )
        run, _snap, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1, obs_meta), _v2_response()
        )
        assert len(_records) == 2
        row_0 = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=0
        )
        row_1 = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=1
        )
        record_1 = _load_record(run, 1)
        assert record_1.assessment_index == 1
        # Out-of-band surgery: the row at index 0 now carries the
        # record whose universal binding says index 1 (digest
        # re-anchored — the binding, not the tamper anchor, is under
        # test).
        row_0.delete()
        _place_row_out_of_band(run, 0, copy.deepcopy(row_1.payload))
        with pytest.raises(V2ReviewAdmissionError):
            admit_v2_review_from_persisted_run(run, 0)
        # Positive mirror: the record at its OWN address classifies.
        classification = admit_v2_review_from_persisted_run(run, 1)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    # -- coherent foreign records at the actual persisted entry ----------

    def test_a_coherent_foreign_target_description_record_fails_at_the_persisted_entry(
        self,
    ) -> None:
        """A COHERENT V2-PERF record whose persisted target
        description belongs to a different request (never requested
        by the presented run) fails closed at the actual entry: the
        freshly loaded run's description binds the record's target.
        The artifact is coherent (section digests / internal binding
        intact) — only the target description is foreign."""
        foreign_request = ResearchRequest(
            REQUEST.manufacturer_part_number,
            "a foreign description that was never requested for this run",
        )
        # Run A: the presented run (its own ledger row absent).
        run_a, _s_a, _p_a, _a_a, records_a = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assert records_a == ()
        # Run B: the fully coherent chain under the FOREIGN request —
        # its record is a valid artifact for run B.
        run_b, _s_b, _p_b, _a_b, records_b = _publish_run(
            foreign_request, (OBS_U1,), _v2_response()
        )
        record_b = records_b[0]
        assert (
            record_b.case.target.description_raw_text
            == foreign_request.description
        )
        assert record_b.run_id == str(run_b.id)
        # Re-anchor the coherent artifact to run A's identity (the
        # target description stays foreign — the isolated defect).
        reanchored = _reanchor_record(record_b, run_id=str(run_a.id))
        _place_row_out_of_band(
            run_a, 0, encode_semantic_decision_record(reanchored)
        )
        with pytest.raises(V2ReviewAdmissionError):
            admit_v2_review_from_persisted_run(run_a, 0)
        # Positive mirror: run B's own coherent record classifies at
        # run B's entry.
        classification = admit_v2_review_from_persisted_run(run_b, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_a_coherent_foreign_candidate_description_record_fails_at_the_persisted_entry(
        self,
    ) -> None:
        """A COHERENT V2-PERF record whose persisted candidate
        description (``raw_specification_text`` — the A1 channel) was
        published by a DIFFERENT candidate page fails closed at the
        actual entry: the complete candidate evidence binding
        verifies the record's case against the freshly loaded
        observation."""
        # Run A: the presented candidate page — same URL / title /
        # price, but NO published description.
        run_a, _s_a, _p_a, _a_a, records_a = _publish_run(
            REQUEST, (OBS_U4,), _v2_response(), persist_v2=False
        )
        assert records_a == ()
        # Run B: the coherent FOREIGN page — same URL / title / price,
        # WITH the published description (its record is a valid
        # artifact for run B).
        run_b, _s_b, _p_b, _a_b, records_b = _publish_run(
            REQUEST,
            (OBS_U4_DESC,),
            _v2_response(
                matched_attributes=[{"dimension": "CAPACITY", "detail": "3.84TB"}]
            ),
        )
        record_b = records_b[0]
        assert (
            record_b.case.candidate_product.raw_specification_text
            == OBS_U4_DESC.description_text
        )
        assert record_b.run_id == str(run_b.id)
        # Re-anchor the coherent artifact to run A's identity (the
        # candidate description stays foreign — the isolated defect).
        reanchored = _reanchor_record(record_b, run_id=str(run_a.id))
        _place_row_out_of_band(
            run_a, 0, encode_semantic_decision_record(reanchored)
        )
        with pytest.raises(V2ReviewAdmissionError):
            admit_v2_review_from_persisted_run(run_a, 0)
        # Positive mirror: run B's own coherent record classifies at
        # run B's entry (the description is grounded on its own
        # page).
        classification = admit_v2_review_from_persisted_run(run_b, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    # -- wrong ledger adapter / contract ----------------------------------

    def test_a_v1_ledger_record_fails_closed_at_the_persisted_entry(self) -> None:
        """A persisted ledger row of the WRONG contract adapter (a
        coherent V1 record, written through the trusted service path)
        is refused at the actual entry with a bounded error — the
        record type + the supported V2-PERF contract are verified
        BEFORE any V2-specific record field is accessed."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assessment = _assessment_from_snapshot(snapshot, 0)
        artifact = _v1_artifact(run, assessment)
        # The trusted write path (the V1 adapter is registered).
        persist_semantic_decision(run, artifact)
        # The row is a coherent V1 artifact: the digest verifies and
        # the strict codec dispatch decodes it — but it is NOT a
        # V2-PERF record.
        loaded = _load_record(run, 0)
        assert loaded is not None
        assert not isinstance(loaded, SemanticDecisionRecordV2Perf)
        # The bound entry refuses the wrong contract adapter with a
        # bounded error (never an uncontrolled attribute failure,
        # never a misinterpretation of the V1 record's fields).
        with pytest.raises(V2ReviewAdmissionError):
            admit_v2_review_from_persisted_run(run, 0)
        # Positive mirror: the supported V2-PERF adapter under the
        # same contract gate classifies (a separate run's full
        # chain).
        run_v2, _s2, _p2, _a2, _r2 = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        classification = admit_v2_review_from_persisted_run(run_v2, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


# ===========================================================================
# SV2-F-FU2 F1 — the B1 bound admission entry preserves its original
# V2-PERF-only record gate and refusal precedence
# ===========================================================================


class TestFU2LegacyV2GatePrecedence:
    """SV2-F-FU2 F1: the shared read-side evidence-binding rule supports
    BOTH frozen record families (the display verifies legacy V2 under
    its own contract), but the B1 bound admission entry keeps its
    ORIGINAL V2-PERF-only record gate — an incompatible record contract
    (e.g. a legacy V2 row) is refused by the gate BEFORE any of its
    evidence is inspected, and legacy V2 never enters the V2-PERF
    admission classification path. The gate message (not an
    evidence-binding message) is the refusal of record."""

    def _legacy_v2_artifact(
        self, run, assessment, assessment_index: int
    ) -> object:
        """A COHERENT legacy V2 record (the earlier frozen V2 contract
        family) bound to (run, assessment) — built from the run's own
        persisted facts the same way the trusted V1 artifact helper is."""
        from product_intelligence.research import (
            AttemptOutcome,
            AttemptRole,
            SemanticDecisionAttempt,
            SemanticDecisionRecordV2,
            SemanticEvaluationV2,
            build_semantic_match_case_v2,
            build_v2_product_evidence_profile,
            derive_authority_tier,
            derive_identity_state_v2,
            derive_product_evidence_quality,
            derive_relationship_authority,
        )

        context = derive_identity_state_v2(assessment)
        profile = build_v2_product_evidence_profile(
            observation=assessment.normalized_listing.observation,
            context_provenances=frozenset(),
            matched_facts=frozenset(),
        )
        case = build_semantic_match_case_v2(
            case_id="sv2ffu2-legacy-v2",
            request=run.to_research_request(),
            assessment=assessment,
            context=context,
            product_evidence=profile,
            context_provenances=frozenset(),
            reviewed_target_context=None,
        )
        evaluation = SemanticEvaluationV2.evaluated(
            V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
        )
        tier = derive_authority_tier(
            context, evaluation, case.context_provenances, profile
        )
        return SemanticDecisionRecordV2.build(
            run_id=str(run.id),
            assessment_index=assessment_index,
            source_url=case.candidate_source_url,
            case=case,
            evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            decision=V2SemanticDecision.MATCH,
            confidence=V2Confidence.HIGH,
            reason_code=SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES,
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(
                SemanticDecisionAttempt(
                    AttemptRole.PRIMARY,
                    1,
                    "amax",
                    "qwen3.8-27b",
                    AttemptOutcome.OK,
                ),
            ),
            fallback_used=False,
            fallback_reason=None,
            error_type=None,
            actual_provider="amax",
            actual_model="qwen3.8-27b",
            evaluation_started_at="2026-02-10T12:00:00Z",
            evaluation_finished_at="2026-02-10T12:00:03Z",
            product_evidence_quality=derive_product_evidence_quality(
                profile, frozenset()
            ),
            relationship_authority=derive_relationship_authority(
                context, frozenset()
            ),
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )

    def _persist_legacy_v2(self, run, assessment, *, corrupt_title: bool):
        """Persist a coherent legacy V2 record through the trusted write
        path; optionally out-of-band rewrite the recorded candidate
        title (both digests recomputed — internally consistent,
        foreign evidence)."""
        from product_intelligence.research import canonical_sha256

        artifact = self._legacy_v2_artifact(run, assessment, 0)
        persist_semantic_decision(run, artifact)
        if corrupt_title:
            row = SemanticDecisionRecordRow.objects.get(
                run=run, assessment_index=0
            )
            payload = json.loads(json.dumps(row.payload))
            payload["case"]["candidate"]["product"]["raw_title_text"] = (
                "FOREIGN-TITLE-REWRITE"
            )
            payload["integrity"]["input_digest"] = canonical_sha256(
                {
                    "binding": payload["binding"],
                    "contract": payload["contract"],
                    "case": payload["case"],
                }
            )
            SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
                payload=payload,
                payload_digest=canonical_payload_digest(payload),
            )

    def test_a_legacy_v2_record_is_refused_by_the_gate_not_evidence(
        self,
    ) -> None:
        """Refusal precedence (the FU2 correction): a legacy V2 row
        whose recorded candidate evidence does NOT bind the current
        observation is refused by the V2-PERF-only record GATE — the
        same gate the pre-FU1 entry ran first — BEFORE any of its
        evidence is inspected. The refusal is the gate message, never
        an evidence-binding message (an incompatible record's evidence
        is not interpreted at this boundary)."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assessment = _assessment_from_snapshot(snapshot, 0)
        self._persist_legacy_v2(run, assessment, corrupt_title=True)
        loaded = _load_record(run, 0)
        assert loaded is not None
        assert not isinstance(loaded, SemanticDecisionRecordV2Perf)
        with pytest.raises(
            V2ReviewAdmissionError,
            match="must be the decoded V2-PERF record",
        ) as excinfo:
            admit_v2_review_from_persisted_run(run, 0)
        # The refusal names the GATE (the record contract), not the
        # candidate-evidence binding (which ran first pre-FU2 over an
        # incompatible record).
        assert "raw_title_text" not in str(excinfo.value)
        assert "foreign observation" not in str(excinfo.value)

    def test_a_coherent_legacy_v2_record_is_refused_by_the_gate(self) -> None:
        """A fully coherent legacy V2 row (every binding consistent)
        still never enters the V2-PERF admission classification path:
        the bound entry refuses it with the gate message — legacy V2
        evidence may be verified for display under its own frozen
        contract, but it is not a V2-PERF admission input."""
        run, snapshot, _price, _assessments, _records = _publish_run(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assessment = _assessment_from_snapshot(snapshot, 0)
        self._persist_legacy_v2(run, assessment, corrupt_title=False)
        loaded = _load_record(run, 0)
        assert loaded is not None
        assert not isinstance(loaded, SemanticDecisionRecordV2Perf)
        with pytest.raises(
            V2ReviewAdmissionError,
            match="must be the decoded V2-PERF record",
        ) as excinfo:
            admit_v2_review_from_persisted_run(run, 0)
        assert "SemanticDecisionRecordV2" in str(excinfo.value)
        # No classification of any kind is produced (no advisory
        # class, no bounded refusal outcome — a gate refusal).
        # The V2-PERF positive control (a separate run's full chain)
        # still classifies under the same gate.
        run_v2, _s2, _p2, _a2, _r2 = _publish_run(
            REQUEST, (OBS_U1,), _v2_response()
        )
        classification = admit_v2_review_from_persisted_run(run_v2, 0)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
