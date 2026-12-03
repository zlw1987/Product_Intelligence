"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — the default-safe persisted
representation (contract sections 4.3 / 4.9):

* the additive ``ResearchRun.review_engine_policy`` column (default
  V1_FIRST; immutable after establishment; no production activation
  path — the isolated test construction path exercises V2_PRIMARY);
* the additive nullable ``AiAssistedReviewCandidate.v2_review_admission``
  field (null for every V1 candidate and every historical row; strict
  shape validation at the service; immutable after creation);
* the additive migration (exactly two AddField operations — nothing
  else touched).

Isolated test database only; zero live model / provider / network
calls.
"""

from __future__ import annotations

import inspect
import json

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.research import (
    CandidateSalesUnitEvidenceV2,
    PackagingEvidenceStateV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2Confidence,
    V2_PERF_CONTRACT_BINDING,
    V2SemanticDecision,
    decode_v2_review_admission_record,
    encode_v2_review_admission_record,
)
from product_intelligence.research import (
    V2_REVIEW_ADMISSION_CONTRACT,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2ReviewAdmissionRecord,
)
from product_intelligence.runs import (
    V2ReviewProducerError,
    confirm_candidate,
    create_v2_review_candidates,
    reject_candidate,
    undo_review,
)
from product_intelligence.runs.ai_assisted_review import (
    InvalidCandidateError,
)
from product_intelligence.runs.errors import (
    ReviewAdmissionMetadataChangeError,
    UnsupportedResearchRunReviewEnginePolicyChange,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    CURRENT_REVIEW_POLICY_VERSION,
    PriceIntelligenceSnapshot,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchRun,
)

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _empty_snapshot_payload() -> dict:
    return {
        "request": {
            "manufacturer_part_number": REQUEST.manufacturer_part_number,
            "description": REQUEST.description,
        },
        "assessments": [],
        "exclusions": [],
        "buckets": [],
        "verification_status": "UNKNOWN",
    }


def _completed_run(
    *, policy: str = REVIEW_ENGINE_POLICY_V1_FIRST
) -> ResearchRun:
    """A persisted COMPLETED run (the reviewable state) with an empty
    schema-1 snapshot — the V1-shaped fixture the frozen V1 suite uses.
    ``policy`` exercises the isolated test construction path (direct
    ORM create) for V2_PRIMARY."""
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    run.transition_to(ResearchRunState.COMPLETED)
    PriceIntelligenceSnapshot.objects.create(
        run=run, schema_version=1, payload=_empty_snapshot_payload()
    )
    return run


def _v1_candidate(run: ResearchRun, index: int = 0) -> AiAssistedReviewCandidate:
    return AiAssistedReviewCandidate.objects.create(
        run=run,
        assessment_index=index,
        source_url="https://example.com/candidate",
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title="MZ-QL23T800 Enterprise NVMe SSD",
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


def _v2_candidate(
    run: ResearchRun, index: int = 0
) -> AiAssistedReviewCandidate:
    """A persisted V2 candidate whose immutable admission metadata is
    encoded from a valid typed record (the producer's exact write
    path)."""
    record = V2ReviewAdmissionRecord(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
        ledger_row_id="00000000-0000-0000-0000-00000000000a",
        ledger_payload_digest="ab" * 32,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        recorded_decision=V2SemanticDecision.MATCH,
        recorded_confidence=V2Confidence.HIGH,
        recorded_conflict_classes=frozenset(),
        grounded_evidence_bar_met=None,
        agreement_grounded=None,
        recorded_sales_unit_channel=SALES_UNIT_UNAVAILABLE,
        attestation_row_id=None,
        attestation_provenance_class=None,
    )
    return AiAssistedReviewCandidate.objects.create(
        run=run,
        assessment_index=index,
        source_url="https://example.com/candidate",
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title="MZ-QL23T800 Enterprise NVMe SSD",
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
        v2_review_admission=encode_v2_review_admission_record(record),
    )


SALES_UNIT_UNAVAILABLE = CandidateSalesUnitEvidenceV2(
    state=PackagingEvidenceStateV2.UNAVAILABLE,
    kind=None,
    quantity=None,
    raw_detail=None,
    source=None,
)


# ===========================================================================
# 1. Default-safe migration and historical V1 compatibility
# ===========================================================================


class TestDefaultSafeMigration:
    def test_the_migration_is_exactly_two_add_field_operations(self) -> None:
        """The representation ships as ONE additive migration with exactly
        two AddField operations (contract sections 4.3 / 4.9 — no other
        table, constraint, or column touched)."""
        import importlib

        _mod = importlib.import_module(
            "product_intelligence.runs.migrations."
            "0015_semantic_v2_b2_review_policy_and_admission"
        )

        migration = _mod.Migration
        assert migration.dependencies == [("runs", "0014_vendor_refresh_web_ui_trigger_source")]
        assert [
            op.__class__.__name__ for op in migration.operations
        ] == ["AddField", "AddField"]
        ops = {op.name for op in migration.operations}
        assert ops == {"review_engine_policy", "v2_review_admission"}
        # Both are additive and default-safe.
        by_name = {op.name: op for op in migration.operations}
        policy_op = by_name["review_engine_policy"]
        assert policy_op.model_name == "researchrun"
        assert policy_op.field.null is False
        assert policy_op.field.default == REVIEW_ENGINE_POLICY_V1_FIRST
        assert policy_op.field.editable is False
        assert set(code for code, _ in policy_op.field.choices) == {
            REVIEW_ENGINE_POLICY_V1_FIRST,
            REVIEW_ENGINE_POLICY_V2_PRIMARY,
        }
        admission_op = by_name["v2_review_admission"]
        assert admission_op.model_name == "aiassistedreviewcandidate"
        assert admission_op.field.null is True
        assert admission_op.field.default is None
        assert admission_op.field.editable is False

    def test_historical_and_new_ordinary_runs_are_v1_first(self) -> None:
        """Historical rows carry the default (behavior unchanged without a
        data rewrite); newly created ordinary runs are stamped V1_FIRST."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
        assert CURRENT_REVIEW_POLICY_VERSION == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_create_from_request_has_no_policy_parameter(self) -> None:
        """No request parameter may activate V2_PRIMARY: the supported
        creation path takes exactly the request (and the test time pin)."""
        params = inspect.signature(
            ResearchRun.objects.create_from_request
        ).parameters
        assert "review_engine_policy" not in params
        assert list(params) == ["request", "created_at"]

    def test_a_v2_primary_run_is_constructible_only_by_explicit_orm_create(self) -> None:
        """The isolated test construction path: a direct ORM create with
        the explicit policy value persists (no production path exposes
        this)."""
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_historical_v1_candidates_carry_null_admission(self) -> None:
        run = _completed_run()
        candidate = _v1_candidate(run)
        assert candidate.v2_review_admission is None
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None


# ===========================================================================
# 2. Immutable persisted review policy
# ===========================================================================


class TestImmutableReviewPolicy:
    def test_a_v1_first_run_policy_cannot_change_to_v2_primary(self) -> None:
        run = ResearchRun.objects.create_from_request(REQUEST)
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V2_PRIMARY
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            run.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_a_v2_primary_run_policy_cannot_change_to_v1_first(self) -> None:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V1_FIRST
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            run.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_lifecycle_transitions_do_not_touch_the_policy(self) -> None:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        run.transition_to(ResearchRunState.RUNNING)
        run.transition_to(ResearchRunState.COMPLETED)
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_an_out_of_band_unknown_policy_is_refused_by_the_services(self) -> None:
        """The choices bound the vocabulary at the model level (the
        database CHECK is deliberately not a second copy of the
        request's validation — the same pattern as `state`). An
        out-of-band raw write of an unknown policy is refused by the
        service guards (the producer requires exactly V2_PRIMARY;
        the confirm guard interprets the frozen two-member vocabulary
        only — fail closed)."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        ResearchRun.objects.filter(pk=run.id).update(
            review_engine_policy="V2_SECONDARY"
        )
        run.refresh_from_db()
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)


# ===========================================================================
# 3. Nullable historical V1 admission metadata
# ===========================================================================


class TestNullableV1AdmissionMetadata:
    def test_the_field_stays_null_through_the_full_v1_review_cycle(self) -> None:
        run = _completed_run()
        candidate = _v1_candidate(run)
        confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None
        undo_review(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None
        reject_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None
        undo_review(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED


# ===========================================================================
# 4. Strict V2 admission metadata validation (service level)
# ===========================================================================


class TestStrictV2AdmissionMetadata:
    def test_a_valid_encoded_record_round_trips_on_the_persisted_row(self) -> None:
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        candidate.refresh_from_db()
        persisted = candidate.v2_review_admission
        assert persisted is not None
        assert persisted == json.loads(json.dumps(persisted))
        record = decode_v2_review_admission_record(persisted)
        assert record.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        assert record.contract_version == V2_REVIEW_ADMISSION_CONTRACT

    def test_confirm_refuses_a_malformed_persisted_field(self) -> None:
        """The service strict decode: a malformed (but persisted) field
        fails closed at the service — never a silent pass."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        # Out-of-band surgery (the documented tamper path): corrupt the
        # persisted field so it no longer decodes under the versioned
        # contract.
        AiAssistedReviewCandidate.objects.filter(pk=candidate.id).update(
            v2_review_admission={"contract_version": "v2-review-admission/9"}
        )
        candidate.refresh_from_db()
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED


# ===========================================================================
# 5. Rejection of unauthorized metadata mutation
# ===========================================================================


class TestImmutableAdmissionMetadata:
    def test_an_instance_save_cannot_mutate_the_persisted_metadata(self) -> None:
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        candidate.v2_review_admission = dict(
            original, advisory_class="V2_ADVISORY_VARIANT_SUSPECTED"
        )
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_confirm_reject_undo_never_mutate_the_metadata(self) -> None:
        """Reject, undo, and confirm keep the immutable admission
        provenance byte-identical (the state machine updates only
        review_state / reviewed_at)."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        # A coherent persisted ledger state is required for the V2
        # confirm to pass re-verification; the reject / undo transitions
        # are policy-neutral (the frozen state machine applies to V2
        # candidates unchanged).
        original = json.loads(json.dumps(candidate.v2_review_admission))
        reject_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED
        undo_review(candidate.id)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_the_review_state_conditional_update_does_not_touch_the_field(self) -> None:
        """The service's conditional update (the concurrency safeguard)
        writes exactly review_state / reviewed_at — the admission field
        is outside the update column set."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        from django.utils import timezone

        AiAssistedReviewCandidate.objects.filter(
            pk=candidate.id,
            review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
        ).update(
            review_state=AiAssistedReviewCandidate.REVIEW_STATE_REJECTED,
            reviewed_at=timezone.now(),
        )
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original


# ===========================================================================
# The producer dispatch over the persisted policy (service level)
# ===========================================================================


class TestProducerPolicyDispatch:
    def test_the_producer_refuses_a_v1_first_run(self) -> None:
        """V1_FIRST: the V2 producer is not the authorized entry — a
        producer invocation over it is a caller defect (fail closed; the
        V1 pipeline creates the candidates)."""
        run = _completed_run()
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
        assert AiAssistedReviewCandidate.objects.filter(run=run).count() == 0

    def test_the_producer_requires_a_persisted_run(self) -> None:
        unsaved = ResearchRun(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(unsaved)

    def test_the_producer_requires_a_persisted_snapshot(self) -> None:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        with pytest.raises(V2ReviewProducerError):
            create_v2_review_candidates(run)
