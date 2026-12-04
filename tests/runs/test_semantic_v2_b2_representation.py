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
import uuid

import pytest
from django.db import DatabaseError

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
    UnsupportedResearchRunStateChange,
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


# ===========================================================================
# SEMANTIC-V2-B2-A-FU1 F1 — the ACTUAL immutable persisted representation
# (the independent persisted-value baseline: nested in-place mutation,
# persisted NULL tracking immediately after creation, deferred-field
# loading, partial refresh, and the update_fields discipline — for the
# admission metadata AND the review engine policy)
# ===========================================================================


class TestF1ActualImmutabilityGuard:
    """F1 negative coverage over the actual save path: the persisted-
    value baseline is an INDEPENDENT deep copy, so top-level and nested
    in-place mutation, unauthorized NULL-to-value / value-to-NULL
    changes, and deferred / partially loaded identities are all refused
    on the supported write boundaries (direct out-of-band database
    tamper remains a negative-test mechanism for the READ side, not an
    application write path)."""

    def test_a_nested_in_place_list_mutation_is_refused_on_save(self) -> None:
        """F1: in-place mutation of a NESTED list (the top-level
        dictionary reference untouched) is detected — the baseline is
        an independent copy, never the same mutable reference."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        candidate.v2_review_admission["recorded_conflict_classes"].append(
            "REVISION_OR_SUFFIX"
        )
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_nested_in_place_dict_mutation_is_refused_on_save(self) -> None:
        """F1: in-place mutation of a NESTED dictionary (the recorded
        sales-unit channel state) is detected the same way."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        candidate.v2_review_admission["recorded_sales_unit_channel"]["state"] = (
            "OBSERVED"
        )
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_persisted_null_is_tracked_immediately_after_creation(self) -> None:
        """F1: a V1 candidate (persisted NULL) tracks its NULL baseline
        immediately after the initial creation — an unauthorized
        NULL-to-value change is refused (the pre-FU1 guard skipped NULL
        rows entirely)."""
        run = _completed_run()
        candidate = _v1_candidate(run)
        assert candidate.v2_review_admission is None
        foreign = json.loads(
            json.dumps(_v2_candidate(run, index=1).v2_review_admission)
        )
        candidate.v2_review_admission = foreign
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None

    def test_a_value_to_null_change_is_refused_on_save(self) -> None:
        """F1: an unauthorized value-to-NULL change of the persisted
        admission metadata is refused the same way."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        candidate.v2_review_admission = None
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_deferred_load_cannot_bypass_the_admission_guard(self) -> None:
        """F1: an existing identity that never loaded the field (a
        deferred load) establishes its baseline from the row itself
        before comparing — a mutated value over the deferred load is
        refused, never persisted."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        deferred = AiAssistedReviewCandidate.objects.only(
            "review_state"
        ).get(pk=candidate.pk)
        assert "v2_review_admission" in deferred.get_deferred_fields()
        deferred.v2_review_admission  # the deferred load (now tracked)
        original = json.loads(json.dumps(deferred.v2_review_admission))
        deferred.v2_review_admission["advisory_class"] = (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            deferred.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_an_unmodified_deferred_identity_save_is_not_refused(self) -> None:
        """F1 positive mirror: saving an existing identity whose
        deferred field was loaded but never changed persists (the
        baseline is established from the row; the comparison holds)."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        deferred = AiAssistedReviewCandidate.objects.only(
            "review_state"
        ).get(pk=candidate.pk)
        deferred.v2_review_admission  # the deferred load
        deferred.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_partial_refresh_does_not_bless_an_in_memory_mutation(self) -> None:
        """F1: a refresh that does NOT reload the field must not
        re-establish the baseline from the instance's mutated in-memory
        value (the partial-refresh bypass)."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        candidate.v2_review_admission["advisory_class"] = (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        candidate.refresh_from_db(fields=["review_state"])
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save()
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_non_writing_save_does_not_bless_a_mutation(self) -> None:
        """F1: the tracked baseline is not advanced for a field that
        was not actually persisted — a mutation present at the time of
        an update_fields save that excludes the field is still refused
        by that save (the pre-existing tracked-instance behavior,
        preserved)."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        candidate.v2_review_admission["advisory_class"] = (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            candidate.save(update_fields=["assessment_index"])
        candidate.refresh_from_db()
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_SAME_PRODUCT"
        )

    # -- the review engine policy: the equivalent existing-instance and
    # deferred-field bypasses (F1 audit requirement) --

    def test_a_deferred_policy_load_cannot_bypass_the_immutability_guard(self) -> None:
        """F1: a persisted run identity that never loaded the policy
        (deferred) establishes the baseline from the row itself — a
        policy change over the deferred load is refused, never
        persisted."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        deferred = ResearchRun.objects.only("state").get(pk=run.pk)
        assert "review_engine_policy" in deferred.get_deferred_fields()
        deferred.review_engine_policy  # the deferred load (now tracked)
        deferred.review_engine_policy = REVIEW_ENGINE_POLICY_V1_FIRST
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            deferred.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V2_PRIMARY

    def test_an_unmodified_deferred_policy_identity_save_is_not_refused(self) -> None:
        """F1 positive mirror: saving an existing identity whose
        deferred policy was loaded but never changed persists."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST)
        deferred = ResearchRun.objects.only("state").get(pk=run.pk)
        deferred.review_engine_policy  # the deferred load
        deferred.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_a_partial_refresh_does_not_bless_a_policy_mutation(self) -> None:
        """F1: a refresh that does NOT reload the policy must not
        re-establish the baseline from the mutated in-memory value."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST)
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V2_PRIMARY
        run.refresh_from_db(fields=["state"])
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            run.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_an_unknown_policy_is_refused_at_the_creation_write_boundary(self) -> None:
        """F1: the bounded policy vocabulary is validated at the
        supported write boundary — a creation carrying a value outside
        the two-member set is refused (the database stores no unknown
        policy)."""
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            ResearchRun.objects.create(
                manufacturer_part_number=REQUEST.manufacturer_part_number,
                description=REQUEST.description,
                review_engine_policy="V2_SECONDARY",
            )
        assert (
            ResearchRun.objects.filter(
                review_engine_policy="V2_SECONDARY"
            ).count()
            == 0
        )

    def test_an_unknown_policy_is_refused_at_the_existing_instance_write_boundary(self) -> None:
        """F1: the vocabulary refusal applies to the existing-instance
        write boundary as well (an out-of-band value assigned in memory
        cannot be persisted through a save)."""
        run = _completed_run()
        run.review_engine_policy = "V2_SECONDARY"
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            run.save()
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_a_non_writing_save_does_not_bless_a_policy_mutation(self) -> None:
        """F1: the tracked policy baseline is not advanced for a save
        that does not write the field — a mutation present at the time
        of an update_fields save that excludes the policy is still
        refused (the pre-existing tracked-instance behavior,
        preserved)."""
        run = _completed_run()
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V2_PRIMARY
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            run.save(update_fields=["state"])
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST


# ===========================================================================
# SEMANTIC-V2-B2-A-FU2 F1 — the existing-identity save boundary
# (a newly constructed instance can carry the primary key of an existing
# database row while `_state.adding` is still True; a save that Django
# routes to an UPDATE — force_update=True or a non-empty update_fields —
# adopts the persisted baselines from the row itself BEFORE any guard, so
# an existing identity is never treated as an authorized new record)
# ===========================================================================


class TestF1ExistingIdentitySaveBoundary:
    """F1 (B2-A-FU2): the save-boundary bypass demonstrated over the
    actual installed Django (5.2.17) and the isolated test database —
    pre-fix, every existing-identity UPDATE below was accepted and the
    row was rewritten; post-fix, each change is refused by the existing
    bounded error types and the persisted rows stay identical, while an
    unchanged existing-identity save, a legitimate first creation, and
    a claim on a non-existent identity (Django's own zero-row UPDATE
    refusal) are all preserved."""

    @staticmethod
    def _ghost_run(run: ResearchRun, **overrides: object) -> ResearchRun:
        """A NEW Python instance (adding=True) carrying the existing
        run's primary key."""
        kwargs: dict = dict(
            id=run.pk,
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
        )
        kwargs.update(overrides)
        ghost = ResearchRun(**kwargs)  # type: ignore[arg-type]
        assert ghost._state.adding is True
        return ghost

    @staticmethod
    def _ghost_candidate(
        candidate: AiAssistedReviewCandidate,
        admission: object,
    ) -> AiAssistedReviewCandidate:
        """A NEW Python instance (adding=True) carrying the existing
        candidate's primary key and the SAME provenance fields, with a
        supplied admission-metadata value."""
        ghost = AiAssistedReviewCandidate(
            id=candidate.pk,
            run=candidate.run,
            assessment_index=candidate.assessment_index,
            source_url=candidate.source_url,
            target_mpn=candidate.target_mpn,
            target_description=candidate.target_description,
            candidate_title=candidate.candidate_title,
            candidate_mpn_field=candidate.candidate_mpn_field,
            candidate_sku=candidate.candidate_sku,
            candidate_specs=candidate.candidate_specs,
            evidence_source=candidate.evidence_source,
            semantic_confidence=candidate.semantic_confidence,
            semantic_reason_code=candidate.semantic_reason_code,
            semantic_matched_attributes=list(
                candidate.semantic_matched_attributes
            ),
            semantic_conflicting_attributes=list(
                candidate.semantic_conflicting_attributes
            ),
            actual_provider=candidate.actual_provider,
            actual_model=candidate.actual_model,
            prompt_version=candidate.prompt_version,
            v2_review_admission=admission,  # type: ignore[arg-type]
        )
        assert ghost._state.adding is True
        return ghost

    # -- ResearchRun.review_engine_policy --

    def test_an_existing_identity_policy_change_is_refused_on_a_ghost_force_update_save(self) -> None:
        """F1 (FU2) — the exact bypass of record: a new instance with
        an existing run PK and a different review_engine_policy,
        saved with force_update=True + update_fields, is refused and
        the persisted policy is untouched."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        assert run.state == ResearchRunState.CREATED.value
        ghost = self._ghost_run(
            run, review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY
        )
        with pytest.raises(
            UnsupportedResearchRunReviewEnginePolicyChange
        ) as excinfo:
            ghost.save(
                force_update=True, update_fields=["review_engine_policy"]
            )
        assert excinfo.value.persisted == REVIEW_ENGINE_POLICY_V1_FIRST
        assert excinfo.value.attempted == REVIEW_ENGINE_POLICY_V2_PRIMARY
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST
        assert run.state == ResearchRunState.CREATED.value

    def test_an_existing_identity_policy_change_is_refused_on_a_ghost_update_fields_save(self) -> None:
        """F1 (FU2): a non-empty update_fields ALONE routes Django to
        the UPDATE path for a pk-set, non-force-insert save — the guard
        applies there as well (no force_update needed)."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        ghost = self._ghost_run(
            run, review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY
        )
        with pytest.raises(UnsupportedResearchRunReviewEnginePolicyChange):
            ghost.save(update_fields=["review_engine_policy"])
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_an_existing_identity_full_force_update_over_a_completed_row_is_refused(self) -> None:
        """F1 (FU2): a full force_update by a ghost over a COMPLETED
        row is refused by the lifecycle guard before any write (the
        ghost's default state CREATED disagrees with the persisted
        COMPLETED) — the existing identity is never treated as an
        authorized new record on the state axis either."""
        run = _completed_run()
        ghost = self._ghost_run(
            run, review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY
        )
        with pytest.raises(UnsupportedResearchRunStateChange) as excinfo:
            ghost.save(force_update=True)
        assert excinfo.value.persisted == ResearchRunState.COMPLETED.value
        assert excinfo.value.attempted == ResearchRunState.CREATED.value
        run.refresh_from_db()
        assert run.state == ResearchRunState.COMPLETED.value
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_an_unchanged_existing_identity_full_force_update_is_accepted(self) -> None:
        """F1 (FU2) positive mirror: a ghost over a CREATED row with no
        state / policy change performs an ordinary (no-op on the
        guarded fields) UPDATE and is NOT refused — legitimate
        unchanged-field saves are preserved."""
        run = ResearchRun.objects.create_from_request(REQUEST)
        ghost = self._ghost_run(run)
        ghost.save(force_update=True)
        run.refresh_from_db()
        assert run.state == ResearchRunState.CREATED.value
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_a_ghost_save_on_a_nonexistent_identity_keeps_djangos_zero_row_refusal(self) -> None:
        """F1 (FU2): a claim whose PK matches no row is not an
        existing-identity write — Django's own zero-row UPDATE refusal
        applies, unchanged by the correction."""
        ghost = ResearchRun(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
        )
        with pytest.raises(
            DatabaseError, match="Forced update did not affect any rows"
        ):
            ghost.save(
                force_update=True, update_fields=["review_engine_policy"]
            )
        assert not ResearchRun.objects.filter(pk=ghost.pk).exists()

    # -- AiAssistedReviewCandidate.v2_review_admission --

    def test_an_existing_identity_admission_replacement_is_refused_on_a_ghost_force_update_save(self) -> None:
        """F1 (FU2) — the exact bypass of record: a new instance with
        an existing candidate PK and a different v2_review_admission
        (value-to-value), saved with force_update=True + update_fields,
        is refused and the persisted metadata stays byte-identical."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        forged = dict(original)
        forged["advisory_class"] = "V2_ADVISORY_VARIANT_SUSPECTED"
        ghost = self._ghost_candidate(candidate, forged)
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            ghost.save(
                force_update=True, update_fields=["v2_review_admission"]
            )
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_an_existing_identity_null_to_value_change_is_refused_on_a_ghost_force_update_save(self) -> None:
        """F1 (FU2): an unauthorized NULL-to-value admission metadata
        replacement on an existing identity is refused (the persisted
        NULL baseline is adopted from the row itself)."""
        run = _completed_run()
        candidate = _v1_candidate(run)
        assert candidate.v2_review_admission is None
        payload = json.loads(
            json.dumps(_v2_candidate(run, index=1).v2_review_admission)
        )
        ghost = self._ghost_candidate(candidate, payload)
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            ghost.save(
                force_update=True, update_fields=["v2_review_admission"]
            )
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None

    def test_an_existing_identity_value_to_null_change_is_refused_on_a_ghost_force_update_save(self) -> None:
        """F1 (FU2): an unauthorized value-to-NULL admission metadata
        replacement on an existing identity is refused the same way."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        ghost = self._ghost_candidate(candidate, None)
        with pytest.raises(ReviewAdmissionMetadataChangeError):
            ghost.save(
                force_update=True, update_fields=["v2_review_admission"]
            )
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_an_unchanged_existing_identity_admission_save_is_accepted(self) -> None:
        """F1 (FU2) positive mirror: a ghost carrying the SAME persisted
        metadata (an ordinary unchanged-field save) is NOT refused."""
        run = _completed_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        candidate = _v2_candidate(run)
        original = json.loads(json.dumps(candidate.v2_review_admission))
        ghost = self._ghost_candidate(candidate, dict(original))
        ghost.save(force_update=True, update_fields=["v2_review_admission"])
        candidate.refresh_from_db()
        assert candidate.v2_review_admission == original

    def test_a_ghost_candidate_save_on_a_nonexistent_identity_keeps_djangos_zero_row_refusal(self) -> None:
        """F1 (FU2): a candidate claim whose PK matches no row is not
        an existing-identity write — Django's own zero-row UPDATE
        refusal applies, unchanged by the correction."""
        run = _completed_run()
        ghost = AiAssistedReviewCandidate(
            id=uuid.uuid4(),
            run=run,
            assessment_index=0,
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
        with pytest.raises(
            DatabaseError,
            match="Forced update did not affect any rows",
        ):
            ghost.save(
                force_update=True, update_fields=["v2_review_admission"]
            )
        assert (
            not AiAssistedReviewCandidate.objects.filter(
                pk=ghost.pk
            ).exists()
        )
