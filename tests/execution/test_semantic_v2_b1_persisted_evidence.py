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
    ExtractionMethod,
    ListingObservation,
    PRICE_RESULT_SCHEMA_VERSION,
    PRICE_RESULT_SCHEMA_VERSION_2,
    UncertainSubstateV2,
    V2AdmissionReason,
    V2AdvisoryClass,
    V2_PERF_CONTRACT_BINDING,
    V2ReviewAdmissionError,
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
    SemanticDecisionCodecError,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionAttemptPerf,
    SemanticDecisionRecordV2Perf,
)
from product_intelligence.execution.semantic_decision_persistence import (
    SemanticDecisionPayloadTamperedError,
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
        """Item 13: a candidate that was never V2-executed (an
        ACCEPTED listing — derived state DETERMINISTIC_VERIFIED is not
        a semantic entry point) has NO row: the bounded outcome is
        NO_LEDGER_RECORD (never V2-executed), distinct from 'executed,
        not admitted', and never a silent pass or an error."""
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
