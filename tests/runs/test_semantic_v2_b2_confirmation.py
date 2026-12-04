"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — service-owned human confirmation
(contract section 4.2 — the policy-first confirmation boundary, final
gate R1; mandatory negative checks N1 / N2):

* the four-way (policy, class) matrix, applied by the runs service for
  EVERY caller — these tests invoke ``confirm_candidate`` DIRECTLY
  (no web view, no 8-step POST pre-validation):
  - V1_FIRST + null V2 admission: the frozen V1 behavior;
  - V1_FIRST + non-null V2 admission: refused policy-first;
  - V2_PRIMARY + null V2 admission: refused policy-first;
  - V2_PRIMARY + non-null V2 admission: the mandatory V2
    re-verification (the persisted snapshot / assessment mapping, the
    bound ledger row and its digest anchor, the complete candidate
    provenance, the re-derived admission classification, and its
    equality with the candidate's immutable persisted classification);
* the verification occurs BEFORE the idempotent CONFIRMED early return;
* reject / undo preserve the immutable admission metadata;
* concurrent review-state transitions stay safe (the conditional-update
  safeguard is unchanged).

Isolated test database only; recorded evidence fixtures and fake model
transports (zero live model / provider / network calls). A
suspected-variant confirmation is a human review decision only — it
never implies same-product identity.
"""

from __future__ import annotations

import json
import threading

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.execution.semantic_decision_v2_execution import (
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research import (
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    V2AdvisoryClass,
    aggregate_listing_prices,
    assess_listing_identity,
    decode_price_aggregation_result,
    encode_price_aggregation_result,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
    ExtractionMethod,
    ListingObservation,
)
from product_intelligence.runs import (
    confirm_candidate,
    create_v2_review_candidates,
    reject_candidate,
    undo_review,
)
from product_intelligence.runs.ai_assisted_review import (
    InvalidCandidateError,
    ReviewConflictError,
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


OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")


def _create_run(*, policy: str) -> ResearchRun:
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    return run


def _publish_coherent_v2_run(
    *,
    policy: str = REVIEW_ENGINE_POLICY_V2_PRIMARY,
    response: str | None = None,
    create_candidate: bool = True,
) -> tuple[ResearchRun, AiAssistedReviewCandidate | None]:
    """A COMPLETED run with a coherent persisted V2 state (snapshot +
    ledger row) and, where admitted, the V2 candidate created through
    the ACTUAL producer (the runs-owned admission service over the
    trusted chain). The fake runtime answers with the recorded
    response (no live model calls)."""
    run = _create_run(policy=policy)
    assessments = (
        assess_listing_identity(REQUEST, normalize_listing_observation(OBS_U1)),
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
        runtime_v2=_v2_runtime(response or _v2_response()),
    )
    records = build_semantic_decision_records_v2(run, price_result.assessments, outcomes)
    persist_semantic_decision_records_v2(run, records)
    candidate = None
    if create_candidate:
        run.transition_to(ResearchRunState.COMPLETED)
        created = create_v2_review_candidates(run)
        candidate = created[0] if created else None
    else:
        run.transition_to(ResearchRunState.COMPLETED)
    return run, candidate


def _empty_v1_run() -> ResearchRun:
    """A COMPLETED V1_FIRST run with an empty snapshot — the frozen V1
    confirm shape (no ledger rows at all)."""
    run = _create_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=1,
        payload={
            "request": {
                "manufacturer_part_number": REQUEST.manufacturer_part_number,
                "description": REQUEST.description,
            },
            "assessments": [],
            "exclusions": [],
            "buckets": [],
            "verification_status": "UNKNOWN",
        },
    )
    run.transition_to(ResearchRunState.COMPLETED)
    return run


def _v1_candidate(run: ResearchRun) -> AiAssistedReviewCandidate:
    return AiAssistedReviewCandidate.objects.create(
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


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    SemanticDecisionRecordRow.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _admission(candidate: AiAssistedReviewCandidate) -> dict:
    candidate.refresh_from_db()
    return json.loads(json.dumps(candidate.v2_review_admission))


# ===========================================================================
# 15. The four-way (policy, class) matrix
# ===========================================================================


class TestPolicyClassMatrix:
    def test_v1_first_null_admission_is_the_frozen_v1_path(self) -> None:
        """V1_FIRST + null: the frozen V1 behavior — the confirm
        succeeds with NO ledger load (the run carries no ledger rows at
        all) and no verifier."""
        run = _empty_v1_run()
        candidate = _v1_candidate(run)
        assert SemanticDecisionRecordRow.objects.filter(run=run).count() == 0
        confirmed = confirm_candidate(candidate.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        assert confirmed.v2_review_admission is None

    def test_v1_first_non_null_admission_is_refused_policy_first(self) -> None:
        """V1_FIRST + non-null: out of contract (the V1 producer created
        no V2 candidates) — refused on the persisted policy + persisted
        class ALONE, before any state update and before any V2 load. The
        run carries a COHERENT V2 ledger row: the refusal is still
        policy-first (not a re-verification failure)."""
        run, _candidate = _publish_coherent_v2_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_candidate=False,
        )
        # A V2-shaped candidate on the V1_FIRST run (out-of-band — the
        # V1 producer would never create one).
        candidate = AiAssistedReviewCandidate.objects.create(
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
        # Give it the coherent persisted metadata (the row exists and
        # verifies — the refusal must be policy-first, not
        # re-verification).
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        from product_intelligence.research import (
            V2_REVIEW_ADMISSION_CONTRACT,
            V2_PERF_CONTRACT_BINDING,
        )
        from product_intelligence.research.semantic_v2_review_admission import (
            V2ReviewAdmissionRecord,
            encode_v2_review_admission_record,
        )
        from product_intelligence.research import (
            CandidateSalesUnitEvidenceV2,
            PackagingEvidenceStateV2,
            SemanticEvaluationStateV2,
            UncertainSubstateV2,
            V2Confidence,
            V2SemanticDecision,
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
        with pytest.raises(InvalidCandidateError) as excinfo:
            confirm_candidate(candidate.id)
        assert "V1_FIRST" in str(excinfo.value)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_v2_primary_null_admission_is_refused_policy_first(self) -> None:
        """V2_PRIMARY + null: out of contract (a V1 candidate cannot
        exist on a V2_PRIMARY run — the V1 producer is suppressed) —
        refused before any V2 load."""
        run = _create_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        PriceIntelligenceSnapshot.objects.create(
            run=run,
            schema_version=1,
            payload={
                "request": {
                    "manufacturer_part_number": REQUEST.manufacturer_part_number,
                    "description": REQUEST.description,
                },
                "assessments": [],
                "exclusions": [],
                "buckets": [],
                "verification_status": "UNKNOWN",
            },
        )
        run.transition_to(ResearchRunState.COMPLETED)
        candidate = _v1_candidate(run)
        with pytest.raises(InvalidCandidateError) as excinfo:
            confirm_candidate(candidate.id)
        assert "V2_PRIMARY" in str(excinfo.value)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_v2_primary_non_null_admission_is_the_mandatory_reverification(self) -> None:
        """V2_PRIMARY + non-null: the mandatory V2 re-verification runs
        (the coherent state confirms — the matrix cell is live)."""
        run, candidate = _publish_coherent_v2_run()
        assert candidate is not None
        confirmed = confirm_candidate(candidate.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        # The immutable admission metadata is untouched.
        assert _admission(confirmed) == _admission(candidate)

    def test_an_unknown_persisted_policy_is_refused(self) -> None:
        """A persisted policy outside the frozen two-member vocabulary
        (out-of-band raw write) is refused fail-closed by the guard."""
        run, candidate = _publish_coherent_v2_run()
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED


# ===========================================================================
# 16/17/18. Direct service confirmation (N1): successful same-product
# and suspected-variant confirmations
# ===========================================================================


class TestDirectServiceConfirmation:
    def test_direct_service_confirmation_of_a_same_product_proposal(self) -> None:
        """Acceptance 17: a properly bound SAME_PRODUCT proposal
        confirms through the DIRECT service (no web guard) — the human
        confirmation is the tier-2 decision; the assessment stays
        REJECTED (overlay only — no identity promotion), the snapshot
        is never mutated, and the admission metadata stays immutable."""
        run, candidate = _publish_coherent_v2_run()
        assert candidate is not None
        original_admission = _admission(candidate)
        original_snapshot_payload = json.loads(
            json.dumps(
                PriceIntelligenceSnapshot.objects.get(run=run).payload
            )
        )
        confirmed = confirm_candidate(candidate.id, run_id=run.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        assert confirmed.reviewed_at is not None
        # The persisted admission metadata is byte-identical.
        assert _admission(confirmed) == original_admission
        # The snapshot is never mutated — the assessment stays REJECTED.
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        assert decoded.assessments[0].decision.value == "REJECTED"
        assert json.loads(json.dumps(snapshot.payload)) == original_snapshot_payload

    def test_direct_service_confirmation_of_a_suspected_variant(
        self,
    ) -> None:
        """Acceptance 18: a properly bound SUSPECTED_VARIANT proposal
        confirms as a HUMAN REVIEW DECISION ONLY — no identity
        promotion (the assessment stays REJECTED; no ACCEPTED
        anywhere), the persisted class stays SUSPECTED (never silently
        upgraded to SAME_PRODUCT), and no price authority is created
        (the policy-isolation guards refuse the legacy derivations)."""
        run, candidate = _publish_coherent_v2_run(
            response=_v2_response(
                conflicting_attributes=[
                    {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
                ],
                conflict_classes=["REVISION_OR_SUFFIX"],
            )
        )
        assert candidate is not None
        admission = _admission(candidate)
        assert admission["advisory_class"] == "V2_ADVISORY_VARIANT_SUSPECTED"
        confirmed = confirm_candidate(candidate.id, run_id=run.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        # No identity promotion: the persisted class stays SUSPECTED.
        assert _admission(confirmed)["advisory_class"] == (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        # The snapshot is never mutated — the assessment stays REJECTED
        # (no ACCEPTED anywhere).
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        decisions = [a.decision.value for a in decoded.assessments]
        assert "ACCEPTED" not in decisions
        assert decisions[0] == "REJECTED"

    def test_cross_run_confirmation_still_fails_closed(self) -> None:
        """The frozen cross-run safeguard is preserved: a candidate
        from another run is refused for the given run_id."""
        from product_intelligence.runs.ai_assisted_review import (
            CrossRunReviewError,
        )

        run, candidate = _publish_coherent_v2_run()
        other_run = _create_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        other_run.transition_to(ResearchRunState.COMPLETED)
        with pytest.raises(CrossRunReviewError):
            confirm_candidate(candidate.id, run_id=other_run.id)


# ===========================================================================
# 19/20. Tampered provenance or classification; ledger / snapshot
# mismatch — refused
# ===========================================================================


class TestTamperedStateRefusals:
    def test_a_tampered_persisted_classification_is_refused(self) -> None:
        """Acceptance 19: a DB-level class tamper (the persisted field
        no longer equals the re-derived classification) is refused —
        the re-derivation from the persisted ledger evidence is the
        authority, never the cached field."""
        run, candidate = _publish_coherent_v2_run()
        tampered = json.loads(json.dumps(candidate.v2_review_admission))
        tampered["advisory_class"] = "V2_ADVISORY_VARIANT_SUSPECTED"
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            v2_review_admission=tampered
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_tampered_persisted_conflict_class_is_refused(self) -> None:
        """A DB-level tamper of the recorded conflict classes (the
        re-derivation names the persisted evidence, not the cached
        audit) is refused."""
        run, candidate = _publish_coherent_v2_run()
        tampered = json.loads(json.dumps(candidate.v2_review_admission))
        tampered["recorded_conflict_classes"] = ["REVISION_OR_SUFFIX"]
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            v2_review_admission=tampered
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_tampered_provenance_field_is_refused(self) -> None:
        """Acceptance 19: a DB-level provenance tamper (the candidate no
        longer binds the persisted assessment's observation) is
        refused."""
        run, candidate = _publish_coherent_v2_run()
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            candidate_title="A foreign title"
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_deleted_ledger_row_is_refused(self) -> None:
        """Acceptance 20: the ledger row the candidate binds is gone —
        a V2 candidate with no persisted, verified ledger row is never
        confirmable."""
        run, candidate = _publish_coherent_v2_run()
        SemanticDecisionRecordRow.objects.filter(run=run).delete()
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_tampered_ledger_digest_is_refused(self) -> None:
        """Acceptance 20: the bound row's digest anchor no longer
        verifies — the artifact was altered outside the service; the
        confirmation fails closed (the row is never repaired)."""
        run, candidate = _publish_coherent_v2_run()
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload_digest="00" * 32
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_foreign_run_record_is_refused(self) -> None:
        """Acceptance 20: a coherent record bound to a FOREIGN run
        (re-anchored out-of-band) at the candidate's index — the
        universal binding disagrees; refused."""
        from product_intelligence.research.semantic_decision_codec import (
            SEMANTIC_DECISION_SCHEMA_VERSION,
            encode_semantic_decision_record,
        )
        from product_intelligence.research import canonical_payload_digest

        run, candidate = _publish_coherent_v2_run()
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        foreign_run = _create_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        foreign_run.transition_to(ResearchRunState.COMPLETED)
        # Rebuild the coherent record bound to the foreign run.
        record = _decode_row(row)
        foreign_record = type(record).build(
            run_id=str(foreign_run.id),
            assessment_index=record.assessment_index,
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
        foreign_payload = encode_semantic_decision_record(foreign_record)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=foreign_payload,
            payload_digest=canonical_payload_digest(foreign_payload),
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_foreign_snapshot_request_is_refused(self) -> None:
        """Acceptance 20: the persisted snapshot's request identity no
        longer bridges the run's canonical request (an out-of-band
        snapshot payload swap) — the assessment mapping is refused
        fail-closed."""
        run, candidate = _publish_coherent_v2_run()
        foreign_request = ResearchRequest("OTHER-999", "a different product")
        foreign_assessments = (
            assess_listing_identity(
                foreign_request, normalize_listing_observation(OBS_U1)
            ),
        )
        foreign_price_result = aggregate_listing_prices(
            foreign_request, foreign_assessments
        )
        foreign_payload = (
            encode_price_aggregation_result(foreign_price_result)
            if CURRENT_PRICE_RESULT_SCHEMA_VERSION == 1
            else encode_price_aggregation_result_v2(foreign_price_result)
        )
        PriceIntelligenceSnapshot.objects.filter(run=run).update(
            payload=foreign_payload
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED

    def test_a_stale_assessment_index_is_refused(self) -> None:
        """A candidate whose assessment index no longer maps into the
        persisted snapshot (stale mapping) is refused."""
        run, candidate = _publish_coherent_v2_run()
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            assessment_index=99
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED


def _decode_row(row) -> object:
    from product_intelligence.research.semantic_decision_codec import (
        decode_semantic_decision_record,
    )

    return decode_semantic_decision_record(
        row.payload, schema_version=row.schema_version
    )


# ===========================================================================
# 21. Re-verification BEFORE the idempotent CONFIRMED early return
# ===========================================================================


class TestReverificationBeforeIdempotentReturn:
    def test_a_confirmed_candidate_is_reverified_on_reconfirm(self) -> None:
        """The verification runs BEFORE the idempotent CONFIRMED early
        return: a candidate that is ALREADY confirmed but whose ledger
        evidence was tampered afterwards is REFUSED (not returned as an
        idempotent no-op)."""
        run, candidate = _publish_coherent_v2_run()
        confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        # Out-of-band tamper AFTER the confirmation.
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload_digest="00" * 32
        )
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        # The state is unchanged (the conditional update never ran —
        # the refusal precedes it), and the metadata is untouched.
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED

    def test_a_clean_reconfirm_is_the_idempotent_no_op(self) -> None:
        """The positive mirror: a clean re-verification over an already
        CONFIRMED candidate returns idempotently (the frozen
        same-state no-op, with the verification run first)."""
        run, candidate = _publish_coherent_v2_run()
        confirm_candidate(candidate.id)
        again = confirm_candidate(candidate.id)
        assert again.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED


# ===========================================================================
# 22. Reject and undo preserve the immutable evidence
# ===========================================================================


class TestRejectUndoPreservation:
    def test_reject_and_undo_preserve_the_immutable_admission(self) -> None:
        """Reject / undo on a V2 candidate run the FROZEN state machine
        unchanged — the immutable admission metadata is byte-identical
        after every transition, and the ledger evidence is untouched."""
        run, candidate = _publish_coherent_v2_run()
        original = _admission(candidate)
        row = SemanticDecisionRecordRow.objects.get(run=run, assessment_index=0)
        original_digest = row.payload_digest
        reject_candidate(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED
        assert _admission(candidate) == original
        undo_review(candidate.id)
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        assert _admission(candidate) == original
        # The ledger row is untouched.
        row.refresh_from_db()
        assert row.payload_digest == original_digest
        # And the evidence still re-verifies after the round trip.
        confirmed = confirm_candidate(candidate.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        assert _admission(confirmed) == original


# ===========================================================================
# 23. Concurrent review-state transition safety
# ===========================================================================


class TestConcurrentTransitions:
    """The conditional-update race semantics, pinned deterministically.

    The service's concurrency protection is the conditional update
    (``UPDATE ... WHERE review_state = <expected prior state>``) — on
    SQLite ``select_for_update`` is a no-op, so the loser of a race is
    exactly the caller whose conditional update matches zero rows over
    the winner's committed state. The in-memory shared-cache suite
    database cannot demonstrate genuine cross-connection file-lock
    behavior (the documented suite limitation — the repo's C-class
    concurrency proofs run clean subprocesses over a file database), so
    the loser's code path is pinned here deterministically: the winner
    commits, then the loser's transition over the stale state is
    exercised (zero-row conditional update -> refreshed state ->
    bounded conflict / idempotent winner observation), exactly the
    interleaving the race produces.
    """

    def test_the_race_loser_fails_closed_and_the_winner_is_observed(self) -> None:
        """confirm commits (the winner); a concurrent reject over the
        stale UNREVIEWED state is the loser: its conditional update
        matches zero rows, the refreshed state is CONFIRMED, and the
        service fails closed with the bounded conflict — no lost update,
        no contradictory observation, the immutable metadata untouched.
        """
        run, candidate = _publish_coherent_v2_run()
        original = _admission(candidate)
        # The winner: the conditional update UNREVIEWED -> CONFIRMED
        # commits.
        confirmed = confirm_candidate(candidate.id)
        assert confirmed.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        # The loser: the reject's conditional update requires the prior
        # state UNREVIEWED — the row is CONFIRMED now, so it matches
        # zero rows and the service fails closed (the refreshed state
        # contradicts the requested action).
        with pytest.raises(ReviewConflictError):
            reject_candidate(candidate.id)
        candidate.refresh_from_db()
        # Final state consistent with the winner; metadata untouched.
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        assert _admission(candidate) == original

    def test_a_same_state_arrival_is_the_idempotent_winner_observation(self) -> None:
        """A concurrent arrival at the SAME target state after the winner
        committed is the idempotent no-op (the refreshed state matches
        the target — the documented race-loser semantics): no error, no
        second state write, the metadata untouched.
        """
        run, candidate = _publish_coherent_v2_run()
        original = _admission(candidate)
        confirm_candidate(candidate.id)
        # The second arrival (the race twin) sees CONFIRMED == target.
        again = confirm_candidate(candidate.id)
        assert again.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        candidate.refresh_from_db()
        assert _admission(candidate) == original

    def test_the_losing_undo_race_is_consistent(self) -> None:
        """reject commits (the winner); a concurrent undo over the stale
        UNREVIEWED state is the loser — but the undo's permitted prior
        states include REJECTED, so the loser's conditional update is
        the legal transition and the final state is UNREVIEWED (the
        documented same-state/conditional-update semantics: the loser
        either fails closed on a contradiction or applies its legal
        transition over the winner's state — never a lost update).
        """
        run, candidate = _publish_coherent_v2_run()
        original = _admission(candidate)
        rejected = reject_candidate(candidate.id)
        assert rejected.review_state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED
        # The undo (permitted prior states: CONFIRMED / REJECTED) applies
        # over the winner's committed state.
        undone = undo_review(candidate.id)
        assert undone.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        candidate.refresh_from_db()
        assert _admission(candidate) == original

    def test_a_conditional_update_over_a_changed_state_matches_zero_rows(self) -> None:
        """The database-level guarantee the service relies on: the
        conditional update is filtered on the persisted prior state —
        over a row that is no longer UNREVIEWED it matches ZERO rows
        (no lost update possible; the refresh + bounded error is the
        service's mapping of that zero-row outcome).
        """
        run, candidate = _publish_coherent_v2_run()
        confirm_candidate(candidate.id)
        rows = AiAssistedReviewCandidate.objects.filter(
            pk=candidate.id,
            review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
        ).update(
            review_state=AiAssistedReviewCandidate.REVIEW_STATE_REJECTED,
        )
        assert rows == 0
        candidate.refresh_from_db()
        assert candidate.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED


# ===========================================================================
# SEMANTIC-V2-B2-A-FU1 F3 — the confirmation binds to the actual
# persisted target request (the freshly loaded canonical
# ResearchRequest is the FINAL target binding: BOTH the candidate's and
# the ledger's persisted target descriptions are verified against it,
# never against each other alone)
# ===========================================================================


class TestF3ConfirmationTargetBinding:
    """F3: an internally consistent candidate/ledger pair carrying a
    FOREIGN target description (while the actual run and snapshot agree
    on the original request) is refused by the actual confirmation
    service without state mutation — the ledger row is rebuilt over the
    foreign description with its digest anchor recomputed (the row
    verifies itself), the candidate's target description and the
    admission metadata's recorded digest are updated to match (the pair
    is coherent and foreign); the out-of-band tamper is the documented
    negative-test mechanism."""

    FOREIGN_DESCRIPTION = "a foreign product description"

    def _attach_coherent_foreign_target(
        self, run: ResearchRun, candidate: AiAssistedReviewCandidate
    ) -> None:
        from dataclasses import replace as _dc_replace

        from product_intelligence.research import canonical_payload_digest
        from product_intelligence.research.semantic_decision_codec import (
            SEMANTIC_DECISION_SCHEMA_VERSION,
            encode_semantic_decision_record,
        )

        row = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=candidate.assessment_index
        )
        record = _decode_row(row)
        foreign_target = _dc_replace(
            record.case.target,
            description_raw_text=self.FOREIGN_DESCRIPTION,
        )
        foreign_case = _dc_replace(record.case, target=foreign_target)
        foreign_record = type(record).build(
            run_id=str(run.id),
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
        foreign_payload = encode_semantic_decision_record(foreign_record)
        foreign_digest = canonical_payload_digest(foreign_payload)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=foreign_payload,
            payload_digest=foreign_digest,
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        )
        # The candidate agrees with the ledger (target description) and
        # records the ledger's new digest (the metadata stays coherent).
        metadata = json.loads(json.dumps(candidate.v2_review_admission))
        metadata["ledger_payload_digest"] = foreign_digest
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            target_description=self.FOREIGN_DESCRIPTION,
            v2_review_admission=metadata,
        )

    def _assert_pair_is_coherent_and_foreign(
        self, run: ResearchRun, candidate: AiAssistedReviewCandidate
    ) -> None:
        """The pre-confirmation shape: candidate and ledger agree with
        EACH OTHER (and the ledger verifies itself), while the actual
        run and snapshot agree on the ORIGINAL request."""
        candidate.refresh_from_db()
        row = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=candidate.assessment_index
        )
        assert candidate.target_description == self.FOREIGN_DESCRIPTION
        metadata = json.loads(json.dumps(candidate.v2_review_admission))
        assert metadata["ledger_row_id"] == str(row.id)
        assert metadata["ledger_payload_digest"] == row.payload_digest
        from product_intelligence.research import canonical_payload_digest

        assert row.payload_digest == canonical_payload_digest(row.payload)
        # The run and the snapshot still agree on the original request.
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        assert decoded.request == run.to_research_request()
        assert decoded.request.description == REQUEST.description

    def test_a_foreign_target_description_is_refused_without_state_mutation(
        self,
    ) -> None:
        """F3: the actual confirmation service refuses the coherent
        foreign pair — the freshly loaded canonical ResearchRequest is
        the final target binding — and mutates nothing (the candidate
        stays UNREVIEWED; the state machine never ran)."""
        run, candidate = _publish_coherent_v2_run()
        self._attach_coherent_foreign_target(run, candidate)
        self._assert_pair_is_coherent_and_foreign(run, candidate)
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )
        assert candidate.reviewed_at is None
        # The persisted row / metadata are untouched by the refusal.
        self._assert_pair_is_coherent_and_foreign(run, candidate)

    def test_an_already_confirmed_foreign_target_description_is_refused_on_reconfirm(
        self,
    ) -> None:
        """F3 (the already-CONFIRMED case): the verification runs
        BEFORE the idempotent CONFIRMED early return — a lawfully
        confirmed candidate whose evidence was tampered afterwards into
        a coherent foreign pair is REFUSED on re-confirm (no silent
        idempotent no-op), and the state stays CONFIRMED."""
        run, candidate = _publish_coherent_v2_run()
        confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        self._attach_coherent_foreign_target(run, candidate)
        self._assert_pair_is_coherent_and_foreign(run, candidate)
        with pytest.raises(InvalidCandidateError):
            confirm_candidate(candidate.id)
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )

    def test_a_coherent_original_target_description_confirms(self) -> None:
        """F3 positive mirror (the empty-description behavior
        preserved): a candidate and ledger that agree with each other
        AND with the run's canonical request — an MPN-only request
        (no description: the absent request description binds the
        candidate's empty field and the ledger's absent target
        description) — confirms through the actual service."""
        mpn_only_request = ResearchRequest(REQUEST.manufacturer_part_number, "")
        run = ResearchRun.objects.create(
            manufacturer_part_number=mpn_only_request.manufacturer_part_number,
            description=mpn_only_request.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        run.transition_to(ResearchRunState.RUNNING)
        assessments = (
            assess_listing_identity(
                mpn_only_request, normalize_listing_observation(OBS_U1)
            ),
        )
        price_result = aggregate_listing_prices(mpn_only_request, assessments)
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
            mpn_only_request,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(_v2_response()),
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
        run.transition_to(ResearchRunState.COMPLETED)
        created = create_v2_review_candidates(run)
        assert len(created) == 1
        candidate = created[0]
        # The empty-description binding: the candidate's field is the
        # empty string; the ledger records the absent description.
        assert candidate.target_description == ""
        row = SemanticDecisionRecordRow.objects.get(
            run=run, assessment_index=0
        )
        record = _decode_row(row)
        assert record.case.target.description_raw_text is None
        confirmed = confirm_candidate(candidate.id)
        assert (
            confirmed.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
