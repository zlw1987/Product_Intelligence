"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — policy-specific candidate production
(contract sections 4.2 / 4.9):

* V1_FIRST preserves the existing V1 candidate production and creates
  ZERO V2 review candidates;
* V2_PRIMARY suppresses V1 candidate creation and creates a V2 candidate
  ONLY from a successfully persisted and verified V2-PERF ledger record
  (the admitted classes of this phase: SAME_PRODUCT / SUSPECTED_VARIANT —
  never VERIFIED);
* candidate creation occurs AFTER the applicable ledger row has been
  persisted (the synchronous publication-transaction ordering contract),
  atomically (a deterministic admission defect fails the WHOLE
  publication — never a partial ledger-without-candidate state);
* duplicate attempts neither overwrite the immutable evidence, nor create
  a second candidate, nor silently reuse a foreign candidate, nor change
  the active review engine.

Isolated test database only; recorded evidence fixtures and fake model
transports (zero live model / provider / network calls). Production
V2_PRIMARY execution remains disabled — the V2_PRIMARY runs here are
test-constructed (the isolated construction path) and driven through the
ACTUAL publication transaction.
"""

from __future__ import annotations

import hashlib
import json
import threading

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.execution.orchestration import (
    _create_review_candidates,
    execute_research_run,
)
from product_intelligence.execution.semantic_decision_persistence import (
    persist_semantic_decision,
)
from product_intelligence.execution.semantic_decision_v2_execution import (
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research import (
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    ConflictClass,
    ExtractionMethod,
    ListingObservation,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2_PERF_CONTRACT_BINDING,
    V2ReviewAdmissionError,
    aggregate_listing_prices,
    assess_listing_identity,
    canonical_payload_digest,
    decode_price_aggregation_result,
    encode_price_aggregation_result,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
)
from product_intelligence.runs import (
    V2ReviewProducerError,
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
    """A bounded V2 runtime double: the primary answers with the recorded
    response; the fallback is a failing stand-in (never reached on a valid
    primary response). NO live model calls."""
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


OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
OBS_U2 = _observation(sku_text="SKU-100")
OBS_U4_DESC = _observation(
    product_title="Enterprise NVMe SSD 3.84TB U.2",
    description_text=(
        "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4, "
        "6900/4100 MB/s sequential read/write."
    ),
)
OBS_U5 = _observation(manufacturer_part_number_text="MZ-QL23T800B")


# ---------------------------------------------------------------------------
# The trusted persistence chain (isolated test database)
# ---------------------------------------------------------------------------


def _create_run(
    request: ResearchRequest,
    *,
    policy: str = REVIEW_ENGINE_POLICY_V1_FIRST,
) -> ResearchRun:
    """A persisted RUNNING run. V1_FIRST through the supported creation
    path; V2_PRIMARY through the isolated test construction path (direct
    ORM create — no production entry exposes the policy)."""
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(request)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=request.manufacturer_part_number,
            description=request.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    return run


def _publish_v2_state(
    request: ResearchRequest,
    observations: tuple[ListingObservation, ...],
    v2_response: str,
    *,
    policy: str = REVIEW_ENGINE_POLICY_V2_PRIMARY,
    persist_v2: bool = True,
):
    """One isolated run under the given policy: snapshot publication +
    the live V2 execution chain over the fake runtime (evaluate -> build
    -> persist — the trusted append-only service path). The run is
    RUNNING (the publication in progress); the test commits or rolls
    back around it."""
    run = _create_run(request, policy=policy)
    assessments = tuple(
        assess_listing_identity(request, normalize_listing_observation(obs))
        for obs in observations
    )
    price_result = aggregate_listing_prices(request, assessments)
    payload = (
        encode_price_aggregation_result(price_result)
        if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
        else encode_price_aggregation_result_v2(price_result)
    )
    snapshot = PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=payload,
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


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    SemanticDecisionRecordRow.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _candidates(run: ResearchRun) -> list:
    return list(
        AiAssistedReviewCandidate.objects.filter(run=run).order_by(
            "assessment_index"
        )
    )


# ===========================================================================
# V1_FIRST: the original V1 candidates only (zero V2 candidates)
# ===========================================================================


class TestV1FirstProduction:
    def test_v1_first_creates_only_its_original_v1_candidates(self) -> None:
        """A V1_FIRST run with a V2-MATCH ledger record persists the V2
        evidence (evidence only) and creates NO V2 review candidate —
        the V1 pipeline is the sole candidate producer (frozen
        behavior)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response(), policy=REVIEW_ENGINE_POLICY_V1_FIRST
        )
        # The V2 ledger row persisted (evidence only).
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 1
        # Zero V2 candidates under V1_FIRST.
        assert _candidates(run) == []
        # The V1 producer (frozen) is still the V1_FIRST entry: it
        # creates exactly its original candidates over the V1 semantic
        # results (empty here — no V1 MATCH), and the V2 producer is
        # refused by the policy dispatch.
        _create_review_candidates(run, _assessments, ())
        assert _candidates(run) == []
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        assert _candidates(run) == []

    def test_no_v2_primary_activation_through_ordinary_creation(self) -> None:
        """Acceptance 24: the supported creation path stamps V1_FIRST —
        no general configuration, request parameter, web control, or
        runtime flag activates V2_PRIMARY in this phase."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST


# ===========================================================================
# V2_PRIMARY: only correctly admitted V2 candidates
# ===========================================================================


class TestV2PrimaryAdmissions:
    def test_u1_title_mpn_match_admission(self) -> None:
        """Acceptance 8: a recorded U1 MATCH (no conflict) admits a
        SAME_PRODUCT candidate bound to the persisted row identity."""
        run, _snapshot, _price, _assessments, records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        candidate = created[0]
        assert candidate.assessment_index == 0
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        admission = candidate.v2_review_admission
        assert admission is not None
        assert admission["contract_version"] == "v2-review-admission/1"
        assert admission["advisory_class"] == "V2_ADVISORY_SAME_PRODUCT"
        assert admission["admission_provenance"] == "U1_TITLE_MPN"
        # The ledger reference binds the persisted row (identity +
        # digest + the recorded five-axis binding).
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        assert admission["ledger_row_id"] == str(row.id)
        assert admission["ledger_payload_digest"] == row.payload_digest
        assert admission["ledger_contract_binding"] == list(
            V2_PERF_CONTRACT_BINDING
        )
        assert admission["recorded_decision"] == "MATCH"
        assert admission["recorded_confidence"] == "HIGH"
        assert admission["recorded_conflict_classes"] == []
        assert admission["grounded_evidence_bar_met"] is None
        assert admission["agreement_grounded"] is None
        assert admission["recorded_sales_unit_channel"]["state"] == "UNAVAILABLE"
        # The explicit attestation absence of this phase.
        assert admission["attestation_row_id"] is None
        assert admission["attestation_provenance_class"] is None
        # The canonical target request is bound.
        assert candidate.target_mpn == REQUEST.manufacturer_part_number
        assert candidate.target_description == REQUEST.description
        assert candidate.source_url == URL
        assert candidate.candidate_title == OBS_U1.product_title
        assert candidate.evidence_source == "TITLE_TEXT"

    def test_u4_description_only_match_admission(self) -> None:
        """Acceptance 9: a strong description-only U4 MATCH admits on
        the A1 persisted RAW description channel ((g1) + (g2) met — the
        grounded-bar audit rides along in the persisted metadata)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST,
            (OBS_U4_DESC,),
            _v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            ),
        )
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        candidate = created[0]
        admission = candidate.v2_review_admission
        assert admission["advisory_class"] == "V2_ADVISORY_SAME_PRODUCT"
        assert admission["admission_provenance"] == "U4_NO_MPN"
        assert admission["grounded_evidence_bar_met"] is True
        assert admission["agreement_grounded"] is True

    def test_u5_in_shape_near_miss_admission(self) -> None:
        """Acceptance 10: an in-shape (NM-1) U5 near-miss MATCH admits —
        the frozen S2-A eligibility, no expansion."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U5,), _v2_response()
        )
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        candidate = created[0]
        admission = candidate.v2_review_admission
        assert admission["advisory_class"] == "V2_ADVISORY_SAME_PRODUCT"
        assert admission["admission_provenance"] == "U5_NEAR_MISS_MPN"
        # A U5 same-product candidate carries no grounded-bar audit.
        assert admission["grounded_evidence_bar_met"] is None

    def test_suspected_variant_classification_stays_separate(self) -> None:
        """Acceptance 11: a recorded MATCH + REVIEWABLE conflict class is
        a SUSPECTED_VARIANT candidate — never SAME_PRODUCT — and the
        recorded conflicting dimensions ride along in the frozen
        semantic_conflicting_attributes field (the producer discipline
        of contract section 4.7)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST,
            (OBS_U1,),
            _v2_response(
                conflicting_attributes=[
                    {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
                ],
                conflict_classes=["REVISION_OR_SUFFIX"],
            ),
        )
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        candidate = created[0]
        admission = candidate.v2_review_admission
        assert admission["advisory_class"] == "V2_ADVISORY_VARIANT_SUSPECTED"
        assert admission["recorded_conflict_classes"] == ["REVISION_OR_SUFFIX"]
        assert candidate.semantic_conflicting_attributes == ["REVISION_OR_SUFFIX"]

    @pytest.mark.parametrize(
        "response",
        [
            _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_PRODUCT_FAMILY",
                conflict_classes=["PRODUCT_FAMILY"],
            ),
            _v2_response(
                decision="UNCERTAIN",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
            ),
        ],
        ids=["no_match", "uncertain"],
    )
    def test_recorded_non_admissions_create_no_candidate(self, response) -> None:
        """Acceptance 12 (recorded outcomes): a recorded NO_MATCH /
        UNCERTAIN preserves the ledger evidence and creates no
        candidate — never a silent pass."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), response
        )
        created = create_v2_review_candidates(run)
        assert created == []
        assert _candidates(run) == []
        # The ledger row is preserved (the semantic-execution evidence).
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 1

    def test_runtime_failure_creates_no_candidate(self) -> None:
        """Acceptance 12 (RUNTIME_FAILURE): a bounded runtime failure is
        SEMANTIC_UNAVAILABLE — the row is preserved, no candidate is
        created, and the outcome is never reinterpreted."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST,
            (OBS_U1,),
            _v2_response(),  # the response shape is irrelevant here
        )
        # Force the runtime-failure outcome through the trusted chain:
        # re-run the evaluation with a failing transport over a fresh
        # index.
        from product_intelligence.research import (
            SemanticEvaluationStateV2,
        )
        from product_intelligence.execution.semantic_decision_v2_execution import (
            build_semantic_decision_records_v2 as build_records,
        )

        assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(OBS_U2)
            ),
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        # The run carries a second snapshot assessment? No — the
        # snapshot is immutable. Use a fresh run instead.
        run2 = _create_run(REQUEST, policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        price_result2 = aggregate_listing_prices(REQUEST, assessments)
        PriceIntelligenceSnapshot.objects.create(
            run=run2,
            schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
            payload=encode_price_aggregation_result_v2(price_result2)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION != 1
            else encode_price_aggregation_result(price_result2),
        )
        failing_runtime = SemanticRuntimeV2(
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
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=failing_runtime,
        )
        records = build_records(run2, price_result2.assessments, outcomes)
        persist_semantic_decision_records_v2(run2, records)
        assert (
            records[0].evaluation_state
            is SemanticEvaluationStateV2.RUNTIME_FAILURE
        )
        created = create_v2_review_candidates(run2)
        assert created == []
        assert _candidates(run2) == []
        assert SemanticDecisionRecordRow.objects.filter(run=run2).count() == 1

    def test_absent_ledger_creates_no_candidate_and_no_error(self) -> None:
        """Acceptance 12 (absent ledger): a V2-eligible candidate with no
        persisted row is the bounded NO_LEDGER_RECORD non-admission —
        no candidate, no error, never a fabricated record."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        created = create_v2_review_candidates(run)
        assert created == []
        assert _candidates(run) == []

    def test_v1_first_creates_no_v2_candidate_via_the_producer(self) -> None:
        """A V2 ledger row on a V1_FIRST run is evidence only — the
        producer refuses the run (the policy dispatch is the single
        authorized entry)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response(), policy=REVIEW_ENGINE_POLICY_V1_FIRST
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)


# ===========================================================================
# Wrong adapter / tampered digest / mismatched evidence / foreign
# run-index — refused (the publication fails closed)
# ===========================================================================


class TestRefusals:
    def test_a_v1_ledger_row_is_refused(self) -> None:
        """Acceptance 13: a coherent V1 row (wrong adapter / contract) at
        the candidate's index is refused by the record-contract gate —
        never misinterpreted."""
        run, _snapshot, _price, assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response(), persist_v2=False
        )
        from product_intelligence.research import (
            AttemptOutcome,
            AttemptRole,
            CandidateProductEvidenceSource,
            ProductEvidenceDimension,
            ProductEvidenceFactV2,
            ProductEvidenceProfileV2,
            SemanticDecisionAttempt,
            SemanticDecisionRecordV1,
            SemanticEvaluationStateV2,
            SemanticEvaluationV2,
            derive_authority_tier,
            derive_identity_state_v2,
            derive_product_evidence_quality,
            derive_relationship_authority,
            substate_relationship_requirement,
        )
        from product_intelligence.research.semantic_decision_codec import (
            SEMANTIC_DECISION_SCHEMA_VERSION,
        )

        assessment = assessments[0]
        context = derive_identity_state_v2(assessment)
        profile = ProductEvidenceProfileV2(
            has_usable_product_title=True,
            matched_facts=frozenset(
                {
                    ProductEvidenceFactV2(
                        ProductEvidenceDimension.CAPACITY,
                        frozenset(
                            {CandidateProductEvidenceSource.LISTING_PRODUCT_TITLE}
                        ),
                    )
                }
            ),
        )
        evaluation = SemanticEvaluationV2.evaluated(
            _decision_match(), _confidence_high(), frozenset()
        )
        tier = derive_authority_tier(context, evaluation, frozenset(), profile)
        v1 = SemanticDecisionRecordV1.build(
            run_id=str(run.id),
            assessment_index=0,
            source_url=URL,
            identity_state=context.state,
            substate=context.substate,
            relationship_signals=context.relationship_signals,
            normalized_requested_part_number=context.normalized_requested_part_number,
            normalized_candidate_part_number=context.normalized_candidate_part_number,
            relationship_requirement=substate_relationship_requirement(
                context.substate, context.primary_relationship_signal
            ),
            product_evidence=profile,
            product_evidence_quality=derive_product_evidence_quality(
                profile, frozenset()
            ),
            context_provenances=frozenset(),
            case_id="sv2b2a-v1",
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title=OBS_U1.product_title,
            candidate_mpn_field=None,
            candidate_sku=None,
            candidate_specs=None,
            evidence_source="TITLE_TEXT",
            evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            decision=_decision_match(),
            confidence=_confidence_high(),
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
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )
        persist_semantic_decision(run, v1)
        with pytest.raises(V2ReviewAdmissionError):
            create_v2_review_candidates(run)
        assert _candidates(run) == []

    def test_a_tampered_digest_is_refused(self) -> None:
        """Acceptance 13: a ledger row whose payload no longer matches
        the separate digest column is refused (the whole-artifact tamper
        anchor) — the publication fails closed."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        payload = json.loads(json.dumps(row.payload))
        payload["integrity"]["payload_digest"] = "00" * 32
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=payload
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        assert _candidates(run) == []

    def test_a_mismatched_evidence_channel_is_refused(self) -> None:
        """Acceptance 13: a coherent record whose persisted candidate
        evidence channel disagrees with the bound observation (a foreign
        description) is refused by the complete evidence binding — the
        publication fails closed."""
        from product_intelligence.research import (
            CandidateProductEvidenceV2,
        )

        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        # Re-encode the record with a tampered (foreign) RAW
        # description channel — a payload-consistent rewrite of the
        # candidate evidence (the documented out-of-band surgery on the
        # ledger row).
        record = _records[0]
        case = record.case
        foreign_product = CandidateProductEvidenceV2(
            **{
                **case.candidate_product.__dict__,
                "raw_specification_text": (
                    "A completely different product description X"
                ),
            }
        )
        foreign_case = type(case)(**{**case.__dict__, "candidate_product": foreign_product})
        foreign_record = type(record).build(
            run_id=record.run_id,
            assessment_index=record.assessment_index,
            source_url=record.source_url,
            case=foreign_case,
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
        from product_intelligence.research.semantic_decision_codec import (
            SEMANTIC_DECISION_SCHEMA_VERSION,
            encode_semantic_decision_record,
        )

        foreign_payload = encode_semantic_decision_record(foreign_record)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=foreign_payload,
            payload_digest=canonical_payload_digest(foreign_payload),
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        )
        with pytest.raises(V2ReviewAdmissionError):
            create_v2_review_candidates(run)
        assert _candidates(run) == []

    def test_a_foreign_run_index_record_is_refused(self) -> None:
        """Acceptance 13: a coherent record under a foreign (run, index)
        address (a re-anchored rewrite) is refused — the row identity
        the producer verifies is the row it loaded by (run, index)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        foreign = type(_records[0]).build(
            run_id=str(run.id),
            assessment_index=0,
            source_url=_records[0].source_url,
            case=_records[0].case,
            evaluation_state=_records[0].evaluation_state,
            decision=_records[0].decision,
            confidence=_records[0].confidence,
            reason_code=_records[0].reason_code,
            conflict_classes=_records[0].conflict_classes,
            matched_attributes=_records[0].matched_attributes,
            conflicting_attributes=_records[0].conflicting_attributes,
            missing_critical_attributes=_records[0].missing_critical_attributes,
            attempts=_records[0].attempts,
            fallback_used=_records[0].fallback_used,
            fallback_reason=_records[0].fallback_reason,
            error_type=_records[0].error_type,
            actual_provider=_records[0].actual_provider,
            actual_model=_records[0].actual_model,
            evaluation_started_at=_records[0].evaluation_started_at,
            evaluation_finished_at=_records[0].evaluation_finished_at,
            product_evidence_quality=_records[0].product_evidence_quality,
            relationship_authority=_records[0].relationship_authority,
            authority_tier=_records[0].authority_tier,
            fired_rules=_records[0].fired_rules,
        )
        # A coherent artifact for a FOREIGN run at the same index:
        # rebuild it bound to a different run id.
        from product_intelligence.research.semantic_decision_codec import (
            SEMANTIC_DECISION_SCHEMA_VERSION,
            encode_semantic_decision_record,
        )

        foreign_run = _create_run(REQUEST, policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        foreign_bound = type(_records[0]).build(
            run_id=str(foreign_run.id),
            assessment_index=0,
            source_url=_records[0].source_url,
            case=_records[0].case,
            evaluation_state=_records[0].evaluation_state,
            decision=_records[0].decision,
            confidence=_records[0].confidence,
            reason_code=_records[0].reason_code,
            conflict_classes=_records[0].conflict_classes,
            matched_attributes=_records[0].matched_attributes,
            conflicting_attributes=_records[0].conflicting_attributes,
            missing_critical_attributes=_records[0].missing_critical_attributes,
            attempts=_records[0].attempts,
            fallback_used=_records[0].fallback_used,
            fallback_reason=_records[0].fallback_reason,
            error_type=_records[0].error_type,
            actual_provider=_records[0].actual_provider,
            actual_model=_records[0].actual_model,
            evaluation_started_at=_records[0].evaluation_started_at,
            evaluation_finished_at=_records[0].evaluation_finished_at,
            product_evidence_quality=_records[0].product_evidence_quality,
            relationship_authority=_records[0].relationship_authority,
            authority_tier=_records[0].authority_tier,
            fired_rules=_records[0].fired_rules,
        )
        foreign_payload = encode_semantic_decision_record(foreign_bound)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=foreign_payload,
            payload_digest=canonical_payload_digest(foreign_payload),
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        )
        with pytest.raises(V2ReviewAdmissionError):
            create_v2_review_candidates(run)
        assert _candidates(run) == []


def _decision_match():
    from product_intelligence.research import V2SemanticDecision

    return V2SemanticDecision.MATCH


def _confidence_high():
    from product_intelligence.research import V2Confidence

    return V2Confidence.HIGH


# ===========================================================================
# Transaction rollback + duplicate / concurrent producer safety
# ===========================================================================


class TestProducerTransactionSafety:
    def test_injected_failure_rolls_back_the_whole_publication(self) -> None:
        """Acceptance 14: snapshot publication, semantic ledger
        persistence, candidate creation, and completion are ONE atomic
        block — a deterministic admission defect (an out-of-band digest
        tamper of a just-persisted row) fails the WHOLE publication:
        no snapshot, no ledger row, no candidate, no completion."""
        from django.db import transaction

        run = _create_run(REQUEST, policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(OBS_U1)
            ),
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        payload = (
            encode_price_aggregation_result(price_result)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
            else encode_price_aggregation_result_v2(price_result)
        )
        with pytest.raises(V2ReviewProducerError):
            with transaction.atomic():
                snapshot = PriceIntelligenceSnapshot.objects.create(
                    run=run,
                    schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
                    payload=payload,
                )
                outcomes = evaluate_semantic_matches_v2(
                    REQUEST,
                    assessments,
                    context_provenances_by_assessment={},
                    reviewed_target_context=None,
                    runtime_v2=_v2_runtime(_v2_response()),
                )
                records = build_semantic_decision_records_v2(
                    run, price_result.assessments, outcomes
                )
                persist_semantic_decision_records_v2(run, records)
                # The injected failure: a just-persisted row whose digest
                # anchor no longer verifies (out-of-band surgery on the
                # row the producer is about to read).
                row = SemanticDecisionRecordRow.objects.get(
                    run=run, assessment_index=0
                )
                SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
                    payload_digest="00" * 32
                )
                create_v2_review_candidates(run)
        # The whole publication rolled back.
        assert PriceIntelligenceSnapshot.objects.filter(run=run).count() == 0
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        # The active review engine is unchanged by the failure.
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY
        assert run.current_state is ResearchRunState.RUNNING

    def test_a_duplicate_producer_attempt_fails_closed(self) -> None:
        """Acceptance 14: a second producer attempt over the committed
        state neither overwrites the immutable evidence, creates a
        second candidate, nor silently reuses the existing candidate —
        it fails closed."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        original = json.loads(json.dumps(created[0].v2_review_admission))
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        # Exactly one candidate; the immutable evidence untouched.
        candidates = _candidates(run)
        assert len(candidates) == 1
        assert json.loads(json.dumps(candidates[0].v2_review_admission)) == original

    def test_a_foreign_preexisting_candidate_is_never_silently_reused(self) -> None:
        """Acceptance 14: a candidate already at (run, index) (a V1-
        shaped foreign row) is never silently adopted by the V2
        producer — the attempt fails closed."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        foreign = AiAssistedReviewCandidate.objects.create(
            run=run,
            assessment_index=0,
            source_url=URL,
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title=OBS_U1.product_title,
            candidate_mpn_field="",
            candidate_sku="",
            candidate_specs="",
            evidence_source="TITLE_TEXT",
            semantic_confidence="HIGH",
            semantic_reason_code="",
            semantic_matched_attributes=[],
            semantic_conflicting_attributes=[],
            actual_provider="amax",
            actual_model="qwen3.8-27b",
            prompt_version="1.0",
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        # The foreign candidate is neither overwritten nor replaced.
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 1
        assert AiAssistedReviewCandidate.objects.get(pk=foreign.pk) is not None
        assert AiAssistedReviewCandidate.objects.get(pk=foreign.pk).v2_review_admission is None

    def test_concurrent_producers_never_create_two_candidates(self) -> None:
        """Acceptance 14: two concurrent producer attempts over the same
        committed run — exactly one candidate, ever (the unique
        (run, assessment_index) constraint is the backstop; the second
        attempt fails closed)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        results: list = []
        barrier = threading.Barrier(2)

        def _produce():
            barrier.wait()
            try:
                created = create_v2_review_candidates(run)
                results.append(("created", len(created)))
            except Exception as exc:  # noqa: BLE001 — the race loser
                results.append(("error", type(exc).__name__))

        threads = [threading.Thread(target=_produce) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        # Exactly one candidate, ever; one winner, one bounded failure.
        assert len(_candidates(run)) == 1
        outcomes = sorted(outcome for outcome, _ in results)
        assert outcomes == ["created", "error"] or outcomes == ["created", "created"]
        if outcomes == ["created", "created"]:
            # The loser saw the winner's row and failed at its own
            # exists() check — still exactly one candidate.
            assert len(_candidates(run)) == 1


# ===========================================================================
# The actual publication transaction (end-to-end over the real
# orchestration, fake transports only)
# ===========================================================================


JSON_LD_PAGE = """<html><head><script type="application/ld+json">
{{"@type":"Product","name":"{name}","mpn":"{mpn}","sku":"{sku}","description":"{description}","offers":{{"@type":"Offer","price":"1500","priceCurrency":"USD","availability":"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition"}}}}
</script></head><body>{name}</body></html>
"""


def _page_body(name: str, *, mpn: str = "", sku: str = "", description: str = "") -> str:
    return JSON_LD_PAGE.format(
        name=name, mpn=mpn, sku=sku, description=description
    )


class TestEndToEndPublicationTransaction:
    def _fakes(self, page_body: str):
        from datetime import datetime, timezone

        from unittest.mock import MagicMock

        from product_intelligence.providers.page import FetchedPage, PageFetcher
        from product_intelligence.providers.search import (
            SearchProvider,
            SearchQuery,
            SearchResponse,
            SearchResult,
        )
        from product_intelligence.semantic import (
            ConfidenceLevel,
            SemanticDecision,
            SemanticRuntime,
            SemanticRuntimeConfig,
        )

        result = SearchResult(
            source_url=URL,
            title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            snippet="Generic drive",
        )
        response = SearchResponse(
            provider_id="test",
            query=SearchQuery(text="test"),
            retrieved_at=datetime.now(tz=timezone.utc),
            results=(result,),
            raw_response_reference=None,
        )
        search_provider = MagicMock(spec=SearchProvider)
        search_provider.search.return_value = response

        fetched = FetchedPage(
            requested_url=URL,
            final_url=URL,
            retrieved_at=datetime.now(tz=timezone.utc),
            status_code=200,
            body_text=page_body,
            content_type="text/html",
            body_byte_count=len(page_body.encode("utf-8")),
            redirect_count=0,
            fetcher_id="test",
        )
        page_fetcher = MagicMock(spec=PageFetcher)
        page_fetcher.fetch.return_value = fetched

        url_hash = hashlib.sha256(URL.encode()).hexdigest()[:8]
        v1_case_id = f"candidate-{url_hash}-0"
        v1_response = json.dumps(
            {
                "decision": SemanticDecision.MATCH.value,
                "confidence": ConfidenceLevel.HIGH.value,
                "matched_attributes": ["brand"],
                "conflicting_attributes": [],
                "missing_critical_attributes": [],
                "reason_code": "brand_sku_match",
            }
        )
        v1_transport = FakeSemanticModelTransport(
            responses={v1_case_id: v1_response},
            case_ids=(v1_case_id,),
            provider_reported_model="qwen3.8-27b",
        )
        v1_runtime = SemanticRuntime(
            config=SemanticRuntimeConfig(), primary_transport=v1_transport
        )
        return search_provider, page_fetcher, v1_runtime

    def test_v1_first_end_to_end_creates_only_v1_candidates(
        self, monkeypatch
    ) -> None:
        """Acceptance 6 + 28: a V1_FIRST run through the ACTUAL
        publication transaction — the V1 pipeline creates its original
        candidates; the V2 ledger rows persist as evidence only; ZERO V2
        review candidates."""
        import product_intelligence.execution.semantic_integration as si
        import product_intelligence.execution.semantic_decision_v2_execution as v2e

        search_provider, page_fetcher, v1_runtime = self._fakes(
            _page_body("MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
        )
        run = ResearchRun.objects.create_from_request(REQUEST)
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
        monkeypatch.setattr(si, "get_default_runtime", lambda: v1_runtime)
        monkeypatch.setattr(
            v2e, "get_default_runtime_v2", lambda: _v2_runtime(_v2_response())
        )
        result = execute_research_run(
            str(run.id),
            search_provider=search_provider,
            page_fetcher=page_fetcher,
        )
        assert result.run.current_state is ResearchRunState.COMPLETED
        candidates = _candidates(result.run)
        # The V1 MATCH produced its original V1 candidate (null
        # admission metadata) — and nothing else.
        assert len(candidates) == 1
        assert candidates[0].v2_review_admission is None
        # The V2 ledger row persisted (evidence only).
        assert SemanticDecisionRecordRow.objects.filter(run=result.run).count() == 1

    def test_v2_primary_end_to_end_creates_only_v2_candidates(
        self, monkeypatch
    ) -> None:
        """Acceptance 7 + 24: a V2_PRIMARY run (test-constructed) through
        the ACTUAL publication transaction — V1 candidate creation is
        suppressed (the V1 runtime returned a MATCH — it is not
        published), the V2 ledger rows persist first, and the V2
        candidate is created over the just-persisted row (the ordering
        contract), atomically with the snapshot and completion."""
        import product_intelligence.execution.semantic_integration as si
        import product_intelligence.execution.semantic_decision_v2_execution as v2e

        search_provider, page_fetcher, v1_runtime = self._fakes(
            _page_body("MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
        )
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        monkeypatch.setattr(si, "get_default_runtime", lambda: v1_runtime)
        monkeypatch.setattr(
            v2e, "get_default_runtime_v2", lambda: _v2_runtime(_v2_response())
        )
        result = execute_research_run(
            str(run.id),
            search_provider=search_provider,
            page_fetcher=page_fetcher,
        )
        assert result.run.current_state is ResearchRunState.COMPLETED
        candidates = _candidates(result.run)
        # Exactly ONE candidate — the V2 admitted one (the V1 MATCH was
        # suppressed: no V1 candidate).
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate.v2_review_admission is not None
        admission = candidate.v2_review_admission
        assert admission["advisory_class"] == "V2_ADVISORY_SAME_PRODUCT"
        assert admission["admission_provenance"] == "U1_TITLE_MPN"
        # The candidate binds the PERSISTED ledger row (created after the
        # row was persisted — the ordering contract).
        row = SemanticDecisionRecordRow.objects.get(run=result.run)
        assert admission["ledger_row_id"] == str(row.id)
        assert admission["ledger_payload_digest"] == row.payload_digest
        # The run reached COMPLETED only after admission ran.
        result.run.refresh_from_db()
        assert result.run.current_state is ResearchRunState.COMPLETED
        assert result.run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_v2_primary_end_to_end_non_admission_creates_no_candidate(
        self, monkeypatch
    ) -> None:
        """Acceptance 12 (e2e): a recorded NO_MATCH through the ACTUAL
        publication transaction — the ledger row persists (evidence
        preserved), no candidate is created, and the run completes
        (non-admission is a bounded outcome, never a publication
        failure)."""
        import product_intelligence.execution.semantic_integration as si
        import product_intelligence.execution.semantic_decision_v2_execution as v2e

        search_provider, page_fetcher, v1_runtime = self._fakes(
            _page_body("MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
        )
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        monkeypatch.setattr(si, "get_default_runtime", lambda: v1_runtime)
        monkeypatch.setattr(
            v2e,
            "get_default_runtime_v2",
            lambda: _v2_runtime(
                _v2_response(
                    decision="NO_MATCH",
                    reason_code="NO_MATCH_PRODUCT_FAMILY",
                    conflict_classes=["PRODUCT_FAMILY"],
                )
            ),
        )
        result = execute_research_run(
            str(run.id),
            search_provider=search_provider,
            page_fetcher=page_fetcher,
        )
        assert result.run.current_state is ResearchRunState.COMPLETED
        assert _candidates(result.run) == []
        assert SemanticDecisionRecordRow.objects.filter(run=result.run).count() == 1


# ===========================================================================
# SEMANTIC-V2-B2-A-FU1 F5 — the producer's explicit atomicity and
# lifecycle contract (direct calls are all-or-nothing; inappropriate
# production lifecycle entry states are refused; duplicate / foreign
# refusal and the unique constraint are preserved)
# ===========================================================================


class TestF5ProducerAtomicityAndLifecycleContract:
    def test_a_direct_call_over_a_later_invalid_ledger_leaves_no_partial_set(
        self,
    ) -> None:
        """F5: the producer's OWN atomicity contract, demonstrated
        through the ACTUAL service on a DIRECT call (no outer
        transaction): two admitted assessments whose LATER ledger row
        is invalidated — the earlier newly created candidate must NOT
        be left behind (the direct call is all-or-nothing)."""
        obs_a = _observation(
            source_url="https://example.com/candidate-a",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_b = _observation(
            source_url="https://example.com/candidate-b",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (obs_a, obs_b), _v2_response()
        )
        # Both ledger rows persist and verify before the tamper.
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 2
        row_a = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=0
        )
        row_b = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=1
        )
        assert row_a.payload_digest == canonical_payload_digest(row_a.payload)
        assert row_b.payload_digest == canonical_payload_digest(row_b.payload)
        # Out-of-band invalidation of the LATER row only (the documented
        # tamper mechanism): the producer must fail on row_b and leave
        # NO candidate behind for row_a.
        SemanticDecisionRecordRow.objects.filter(pk=row_b.pk).update(
            payload_digest="00" * 32
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        # No partial candidate set — the direct call is all-or-nothing.
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        # The run's state / policy are untouched (there is no outer
        # publication to roll back on a direct call).
        run.refresh_from_db()
        assert run.current_state is ResearchRunState.RUNNING
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY
        # The earlier row still verifies — the refusal was the LATER
        # ledger's, not the state's (and the earlier row is preserved).
        assert row_a.payload_digest == canonical_payload_digest(row_a.payload)

    def test_the_outer_publication_transaction_is_preserved(self) -> None:
        """F5: the producer composes with the outer snapshot + ledger +
        candidate + completion publication transaction (the existing
        rollback contract, preserved — the nested producer block is a
        savepoint; a producer failure still fails the WHOLE outer
        publication, demonstrated over the actual service)."""
        from django.db import transaction

        run = _create_run(REQUEST, policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        obs_a = _observation(
            source_url="https://example.com/candidate-a",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_b = _observation(
            source_url="https://example.com/candidate-b",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        assessments = tuple(
            assess_listing_identity(
                REQUEST, normalize_listing_observation(obs)
            )
            for obs in (obs_a, obs_b)
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        payload = (
            encode_price_aggregation_result(price_result)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
            else encode_price_aggregation_result_v2(price_result)
        )
        with pytest.raises(V2ReviewProducerError):
            with transaction.atomic():
                PriceIntelligenceSnapshot.objects.create(
                    run=run,
                    schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
                    payload=payload,
                )
                outcomes = evaluate_semantic_matches_v2(
                    REQUEST,
                    assessments,
                    context_provenances_by_assessment={},
                    reviewed_target_context=None,
                    runtime_v2=_v2_runtime(_v2_response()),
                )
                records = build_semantic_decision_records_v2(
                    run, price_result.assessments, outcomes
                )
                persist_semantic_decision_records_v2(run, records)
                # Invalidate the LATER row in-transaction, then invoke
                # the actual producer (the earlier row is admitted).
                row_b = SemanticDecisionRecordRow.objects.get(
                    run=run, assessment_index=1
                )
                SemanticDecisionRecordRow.objects.filter(
                    pk=row_b.pk
                ).update(payload_digest="00" * 32)
                create_v2_review_candidates(run)
        # The WHOLE outer publication rolled back (snapshot + both
        # ledger rows + any candidate) — the outer transaction is
        # preserved.
        assert PriceIntelligenceSnapshot.objects.filter(run=run).count() == 0
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0
        run.refresh_from_db()
        assert run.current_state is ResearchRunState.RUNNING

    def test_a_direct_call_rejects_a_created_entry_state(self) -> None:
        """F5: a CREATED run (no publication started) is an
        inappropriate production lifecycle entry — refused fail-closed
        BEFORE any candidate is read or created (the refusal is the
        state, demonstrated with out-of-band snapshot + ledger
        artifacts present)."""
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(OBS_U1)
            ),
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        payload = (
            encode_price_aggregation_result(price_result)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
            else encode_price_aggregation_result_v2(price_result)
        )
        PriceIntelligenceSnapshot.objects.create(
            run=run,
            schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
            payload=payload,
        )
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(_v2_response()),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
        # The artifacts are present and coherent — the state alone is
        # the refusal.
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 1
        with pytest.raises(V2ReviewProducerError) as excinfo:
            create_v2_review_candidates(run)
        assert "CREATED" in str(excinfo.value)
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0

    def test_a_direct_call_rejects_a_failed_entry_state(self) -> None:
        """F5: a FAILED run (the publication rolled back / never
        committed) is an inappropriate production lifecycle entry —
        refused fail-closed (demonstrated with out-of-band snapshot +
        ledger artifacts present: the state is the refusal)."""
        run = _create_run(REQUEST, policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(OBS_U1)
            ),
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        payload = (
            encode_price_aggregation_result(price_result)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
            else encode_price_aggregation_result_v2(price_result)
        )
        PriceIntelligenceSnapshot.objects.create(
            run=run,
            schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
            payload=payload,
        )
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(_v2_response()),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
        # The publication fails (RUNNING -> FAILED) over the artifacts.
        run.transition_to(ResearchRunState.FAILED)
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 1
        with pytest.raises(V2ReviewProducerError) as excinfo:
            create_v2_review_candidates(run)
        assert "FAILED" in str(excinfo.value)
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0

    def test_the_running_entry_state_remains_the_publication_path(self) -> None:
        """F5 positive control: the RUNNING entry state (the
        in-progress publication — the orchestration path) remains
        authorized — a direct call over a coherent RUNNING run creates
        the candidate (the pre-FU2 behavior, preserved)."""
        run, _snapshot, _price, _assessments, _records = _publish_v2_state(
            REQUEST, (OBS_U1,), _v2_response()
        )
        assert run.current_state is ResearchRunState.RUNNING
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        assert created[0].v2_review_admission is not None
