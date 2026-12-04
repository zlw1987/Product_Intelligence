"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — the persisted admission record codec,
the shared verified-admission-evidence entry, and the pure confirmation
verifier (contract ``v2-review-admission/1``, sections 4.2 / 4.3).

Pure rule-level coverage (no database): the strict encode / decode of the
additive immutable ``v2_review_admission`` field shape, the shared
verified-evidence entry over typed inputs, and the pure confirmation
verifier's (policy, class) contract, binding, and re-derivation rules.

Recorded evidence fixtures and synthetic typed records only: zero live
model / provider / network calls (the persisted-boundary coverage lives in
the execution / runs test files over the isolated test database).
"""

from __future__ import annotations

import dataclasses

from product_intelligence.domain import ResearchRequest
from product_intelligence.research import (
    ALWAYS_HARD_CONFLICT_CLASSES,
    V2_REVIEW_ADMISSION_CONTRACT,
    V2_PERF_CONTRACT_BINDING,
    CandidateEvidenceSourceV2,
    CandidateSalesUnitEvidenceV2,
    ConflictClass,
    ExtractionMethod,
    ListingObservation,
    PackagingEvidenceStateV2,
    SalesUnitKindV2,
    SemanticEvaluationStateV2,
    SemanticReasonCodeV2,
    UncertainSubstateV2,
    V2AdmissionReason,
    V2AdvisoryClass,
    V2Confidence,
    V2ReviewAdmissionDecodeError,
    V2ReviewAdmissionError,
    V2ReviewAdmissionRecord,
    V2ReviewCandidateIdentity,
    V2SemanticDecision,
    aggregate_listing_prices,  # noqa: F401  (kept for parity with the B1 module)
    assess_listing_identity,
    decode_v2_review_admission_record,
    derive_v2_advisory_classification,
    encode_v2_review_admission_record,
    is_v2_review_admissible,  # noqa: F401  (firewall pin)
    normalize_listing_observation,
    verify_v2_admission_evidence,
    verify_v2_review_confirmation,
    V2ConfirmationResult,
    V2VerifiedAdmissionEvidence,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionRecordV2Perf,
)

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"
ROW_ID = "00000000-0000-0000-0000-00000000000a"
RUN_ID = "00000000-0000-0000-0000-000000000001"
DIGEST = "ab" * 32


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
OBS_U4_DESC = _observation(
    product_title="Enterprise NVMe SSD 3.84TB U.2",
    description_text=(
        "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4, "
        "6900/4100 MB/s sequential read/write."
    ),
)


def _sales_unit_unavailable() -> CandidateSalesUnitEvidenceV2:
    return CandidateSalesUnitEvidenceV2(
        state=PackagingEvidenceStateV2.UNAVAILABLE,
        kind=None,
        quantity=None,
        raw_detail=None,
        source=None,
    )


def _build_record(
    obs: ListingObservation,
    *,
    run_id: str = RUN_ID,
    assessment_index: int = 0,
    decision: V2SemanticDecision | None = V2SemanticDecision.MATCH,
    confidence: V2Confidence | None = V2Confidence.HIGH,
    reason_code: SemanticReasonCodeV2 | None = None,
    conflict_classes: frozenset = frozenset(),
    matched_attributes: tuple = (),
    conflicting_attributes: tuple = (),
    evaluation_state: SemanticEvaluationStateV2 = (
        SemanticEvaluationStateV2.EVALUATED
    ),
) -> tuple:
    """A typed V2-PERF record built from the frozen 3C chain over the
    observation (mirrors the B1 rule-level helper — no invented
    interfaces)."""
    from product_intelligence.research import (
        AttemptOutcome,
        AttemptRole,
        PRIMARY_MODEL_V2_PERF,
        PRIMARY_PROVIDER_V2_PERF,
        SemanticDecisionAttemptPerf,
        SemanticEvaluationV2,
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
        case_id="sv2b2a-0",
        request=REQUEST,
        assessment=assessment,
        context=context,
        product_evidence=profile,
        context_provenances=frozenset(),
        reviewed_target_context=None,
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
        from product_intelligence.research import (
            FALLBACK_MODEL_V2_PERF,
            FALLBACK_PROVIDER_V2_PERF,
        )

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
    if reason_code is None and is_evaluated:
        # The frozen response coherence rule: the reason code must serve
        # the recorded decision.
        if decision is V2SemanticDecision.NO_MATCH:
            reason_code = SemanticReasonCodeV2.NO_MATCH_PRODUCT_FAMILY
        elif decision is V2SemanticDecision.UNCERTAIN:
            reason_code = (
                SemanticReasonCodeV2.UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES
            )
        else:
            reason_code = SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
    is_runtime_failure = (
        evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE
    )
    if is_runtime_failure:
        from product_intelligence.research import (
            SemanticFallbackReason,
            SemanticFailureClass,
        )
        fallback_used = True
        fallback_reason = SemanticFallbackReason.TIMEOUT
        error_type = SemanticFailureClass.BOTH_UNAVAILABLE
    else:
        fallback_used = False
        fallback_reason = None
        error_type = None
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
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
        error_type=error_type,
        actual_provider=PRIMARY_PROVIDER_V2_PERF if is_evaluated else None,
        actual_model=PRIMARY_MODEL_V2_PERF if is_evaluated else None,
        evaluation_started_at="2026-02-10T12:00:00Z",
        evaluation_finished_at="2026-02-10T12:01:24.728000Z",
        product_evidence_quality=tier.product_evidence_quality,
        relationship_authority=tier.relationship_authority,
        authority_tier=tier.tier,
        fired_rules=tier.fired_rules,
    )
    return assessment, record


def _valid_record() -> V2ReviewAdmissionRecord:
    """A valid U1 same-product persisted admission record."""
    return V2ReviewAdmissionRecord(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
        ledger_row_id=ROW_ID,
        ledger_payload_digest=DIGEST,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        recorded_decision=V2SemanticDecision.MATCH,
        recorded_confidence=V2Confidence.HIGH,
        recorded_conflict_classes=frozenset(),
        grounded_evidence_bar_met=None,
        agreement_grounded=None,
        recorded_sales_unit_channel=_sales_unit_unavailable(),
        attestation_row_id=None,
        attestation_provenance_class=None,
    )


def _suspected_record() -> V2ReviewAdmissionRecord:
    """A valid U1 suspected-variant persisted admission record."""
    return V2ReviewAdmissionRecord(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
        admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
        ledger_row_id=ROW_ID,
        ledger_payload_digest=DIGEST,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        recorded_decision=V2SemanticDecision.MATCH,
        recorded_confidence=V2Confidence.HIGH,
        recorded_conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
        grounded_evidence_bar_met=None,
        agreement_grounded=None,
        recorded_sales_unit_channel=_sales_unit_unavailable(),
        attestation_row_id=None,
        attestation_provenance_class=None,
    )


def _u4_same_product_record() -> V2ReviewAdmissionRecord:
    """A valid U4 same-product persisted admission record (the
    grounded-bar audit present and met)."""
    return V2ReviewAdmissionRecord(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        admission_provenance=UncertainSubstateV2.U4_NO_MPN,
        ledger_row_id=ROW_ID,
        ledger_payload_digest=DIGEST,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        recorded_decision=V2SemanticDecision.MATCH,
        recorded_confidence=V2Confidence.HIGH,
        recorded_conflict_classes=frozenset(),
        grounded_evidence_bar_met=True,
        agreement_grounded=True,
        recorded_sales_unit_channel=_sales_unit_unavailable(),
        attestation_row_id=None,
        attestation_provenance_class=None,
    )


def _identity(admission: V2ReviewAdmissionRecord) -> V2ReviewCandidateIdentity:
    obs = OBS_U1
    return V2ReviewCandidateIdentity(
        run_id=RUN_ID,
        assessment_index=0,
        source_url=URL,
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=obs.product_title or "",
        candidate_mpn_field=obs.manufacturer_part_number_text or "",
        candidate_sku=obs.sku_text or "",
        evidence_source="TITLE_TEXT",
        review_state="UNREVIEWED",
        v2_review_admission=admission,
    )


def _coherent_v1_record(assessment: object) -> object:
    """A COHERENT V1 ledger record (the wrong adapter / contract for
    the V2 boundary): its universal binding agrees with the candidate
    identity under test (run / index / source URL), so a verifier that
    interpreted the record's binding fields before the V2-PERF gate
    would misread it (a five-axis mismatch over a V2-shaped row) or,
    over a record lacking the fields, fail with an attribute-access
    error — instead of the gate's bounded refusal (B2-A-FU2 F2).
    Mirrors the construction of
    ``test_a_wrong_record_contract_is_refused_before_access``."""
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
                        {CandidateProductEvidenceSource.LISTING_PRODUCT_TITLE}
                    ),
                )
            }
        ),
    )
    evaluation = SemanticEvaluationV2.evaluated(
        V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
    )
    tier = derive_authority_tier(context, evaluation, frozenset(), profile)
    return SemanticDecisionRecordV1.build(
        run_id=RUN_ID,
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
        case_id="sv2b2a-fu2-v1",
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
                AttemptRole.PRIMARY, 1, "amax", "qwen3.8-27b", AttemptOutcome.OK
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


# ===========================================================================
# 1. The persisted admission record codec (strict)
# ===========================================================================


class TestAdmissionRecordCodec:
    def test_round_trip_u1_same_product(self) -> None:
        record = _valid_record()
        payload = encode_v2_review_admission_record(record)
        assert isinstance(payload, dict)
        assert payload["contract_version"] == V2_REVIEW_ADMISSION_CONTRACT
        assert payload["advisory_class"] == "V2_ADVISORY_SAME_PRODUCT"
        assert payload["admission_provenance"] == "U1_TITLE_MPN"
        assert payload["ledger_row_id"] == ROW_ID
        assert payload["ledger_payload_digest"] == DIGEST
        assert payload["ledger_contract_binding"] == list(
            V2_PERF_CONTRACT_BINDING
        )
        assert payload["recorded_decision"] == "MATCH"
        assert payload["recorded_evaluation_state"] == "EVALUATED"
        assert payload["recorded_confidence"] == "HIGH"
        assert payload["recorded_conflict_classes"] == []
        assert payload["grounded_evidence_bar_met"] is None
        assert payload["agreement_grounded"] is None
        assert payload["recorded_sales_unit_channel"]["state"] == "UNAVAILABLE"
        assert payload["attestation_row_id"] is None
        assert payload["attestation_provenance_class"] is None
        decoded = decode_v2_review_admission_record(payload)
        assert decoded == record

    def test_round_trip_u4_same_product_carries_the_grounded_audit(self) -> None:
        record = _u4_same_product_record()
        decoded = decode_v2_review_admission_record(
            encode_v2_review_admission_record(record)
        )
        assert decoded == record
        assert decoded.grounded_evidence_bar_met is True
        assert decoded.agreement_grounded is True

    def test_round_trip_suspected_variant_carries_the_reviewable_class(self) -> None:
        record = _suspected_record()
        decoded = decode_v2_review_admission_record(
            encode_v2_review_admission_record(record)
        )
        assert decoded == record
        assert decoded.advisory_class is V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        assert decoded.recorded_conflict_classes == frozenset(
            {ConflictClass.REVISION_OR_SUFFIX}
        )

    def test_the_json_shape_is_exact(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        assert set(payload) == {
            "contract_version",
            "advisory_class",
            "admission_provenance",
            "ledger_row_id",
            "ledger_payload_digest",
            "ledger_contract_binding",
            "recorded_evaluation_state",
            "recorded_decision",
            "recorded_confidence",
            "recorded_conflict_classes",
            "grounded_evidence_bar_met",
            "agreement_grounded",
            "recorded_sales_unit_channel",
            "attestation_row_id",
            "attestation_provenance_class",
        }

    def test_a_missing_key_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        del payload["ledger_row_id"]
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the decode must fail closed on a missing key"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_an_extra_key_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["advisory_override"] = "true"
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the decode must fail closed on an extra key"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_non_object_payload_fails_closed(self) -> None:
        for payload in (None, "v2-review-admission/1", [], 42):
            try:
                decode_v2_review_admission_record(payload)
                assert False, "the decode must fail closed"
            except V2ReviewAdmissionDecodeError:
                pass

    def test_a_foreign_contract_version_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["contract_version"] = "v2-review-admission/2"
        try:
            decode_v2_review_admission_record(payload)
            assert False, "a future contract version is a new version, not a read"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_the_verified_class_fails_closed_in_this_phase(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["advisory_class"] = "V2_ADVISORY_VARIANT_VERIFIED"
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the VERIFIED tier is unconstructible before SV2-C"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_any_attestation_reference_fails_closed_in_this_phase(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["attestation_row_id"] = ROW_ID
        try:
            decode_v2_review_admission_record(payload)
            assert False, "no attestation may be fabricated"
        except V2ReviewAdmissionDecodeError:
            pass
        payload = encode_v2_review_admission_record(_valid_record())
        payload["attestation_provenance_class"] = "MANUFACTURER_SOURCE"
        try:
            decode_v2_review_admission_record(payload)
            assert False, "no attestation may be fabricated"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_non_canonical_row_uuid_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        for bad in (
            "not-a-uuid",
            ROW_ID.upper(),  # non-canonical (uppercase) form
            "00000000-0000-0000-0000-00000000000a-",
        ):
            payload["ledger_row_id"] = bad
            try:
                decode_v2_review_admission_record(payload)
                assert False, f"a malformed row id must fail closed: {bad!r}"
            except V2ReviewAdmissionDecodeError:
                pass

    def test_a_malformed_digest_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        for bad in ("ab" * 28, "AB" * 32, "ab" * 31 + "z"):
            payload["ledger_payload_digest"] = bad
            try:
                decode_v2_review_admission_record(payload)
                assert False, f"a malformed digest must fail closed: {bad!r}"
            except V2ReviewAdmissionDecodeError:
                pass

    def test_a_wrong_five_axis_binding_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        wrong = list(V2_PERF_CONTRACT_BINDING)
        wrong[3] = 1  # the V2 output schema 1 (a foreign contract)
        payload["ledger_contract_binding"] = wrong
        try:
            decode_v2_review_admission_record(payload)
            assert False, "a foreign five-axis binding must fail closed"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_non_match_recorded_decision_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["recorded_decision"] = "NO_MATCH"
        try:
            decode_v2_review_admission_record(payload)
            assert False, "an admitted record is a recorded MATCH"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_an_always_hard_recorded_class_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        hard = sorted(ALWAYS_HARD_CONFLICT_CLASSES)[0]
        payload["recorded_conflict_classes"] = [hard.value]
        try:
            decode_v2_review_admission_record(payload)
            assert False, "a hard conflict is a structured NO_MATCH"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_suspected_class_without_a_reviewable_class_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_suspected_record())
        payload["recorded_conflict_classes"] = []
        try:
            decode_v2_review_admission_record(payload)
            assert False, "suspected requires the recorded REVIEWABLE class"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_u4_same_product_without_the_grounded_audit_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_u4_same_product_record())
        payload["grounded_evidence_bar_met"] = False
        try:
            decode_v2_review_admission_record(payload)
            assert False, "U4 same-product requires (g1) + (g2) met"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_non_u4_same_product_with_a_grounded_audit_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        payload["grounded_evidence_bar_met"] = True
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the grounded audit applies to U4 same-product only"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_a_malformed_sales_unit_channel_fails_closed(self) -> None:
        payload = encode_v2_review_admission_record(_valid_record())
        # A PACK_QUANTITY without its bounded count (contract-impossible).
        payload["recorded_sales_unit_channel"] = {
            "state": "OBSERVED",
            "kind": "PACK_QUANTITY",
            "quantity": None,
            "raw_detail": "3 pack",
            "source": "PUBLISHED_STRUCTURED_FIELD",
        }
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the channel invariants must fail closed"
        except V2ReviewAdmissionDecodeError:
            pass
        # An extra key on the channel.
        payload = encode_v2_review_admission_record(_valid_record())
        payload["recorded_sales_unit_channel"] = {
            **payload["recorded_sales_unit_channel"],
            "unit_price": 123,
        }
        try:
            decode_v2_review_admission_record(payload)
            assert False, "the channel key set is bounded"
        except V2ReviewAdmissionDecodeError:
            pass

    def test_an_observed_sales_unit_channel_round_trips(self) -> None:
        channel = CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.OBSERVED,
            kind=SalesUnitKindV2.PACK_QUANTITY,
            quantity=3,
            raw_detail="3 pack",
            source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
        )
        record = V2ReviewAdmissionRecord(
            **{
                **_valid_record().__dict__,
                "recorded_sales_unit_channel": channel,
            }
        )
        decoded = decode_v2_review_admission_record(
            encode_v2_review_admission_record(record)
        )
        assert decoded.recorded_sales_unit_channel.canonical() == channel.canonical()

    def test_the_record_is_immutable(self) -> None:
        record = _valid_record()
        try:
            record.advisory_class = V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED  # type: ignore[misc]
            assert False, "the persisted record is immutable"
        except dataclasses.FrozenInstanceError:
            pass


class TestVerifiedAdmissionEvidence:
    """The shared pure verified-evidence entry over typed inputs: the
    classification label is never the whole — the verified row identity
    and provenance ride along, and the recorded-outcome / missing-ledger
    distinction is preserved."""

    def test_a_coherent_u1_record_verifies_with_identity(self) -> None:
        assessment, record = _build_record(OBS_U1)
        evidence = verify_v2_admission_evidence(
            assessment,
            record,
            ledger_row_id=ROW_ID,
            ledger_payload_digest=DIGEST,
            run_id=RUN_ID,
            assessment_index=0,
            request_description=REQUEST.description,
        )
        assert isinstance(evidence, V2VerifiedAdmissionEvidence)
        assert evidence.classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert evidence.ledger_row_id == ROW_ID
        assert evidence.ledger_payload_digest == DIGEST
        assert evidence.ledger_contract_binding == V2_PERF_CONTRACT_BINDING
        assert evidence.run_id == RUN_ID
        assert evidence.assessment_index == 0
        assert evidence.source_url == URL

    def test_an_absent_record_never_yields_verified_evidence(self) -> None:
        assessment, _record = _build_record(OBS_U1)
        try:
            verify_v2_admission_evidence(
                assessment,
                None,  # type: ignore[arg-type]
                ledger_row_id=ROW_ID,
                ledger_payload_digest=DIGEST,
                run_id=RUN_ID,
                assessment_index=0,
                request_description=REQUEST.description,
            )
            assert False, "an absent row is NO_LEDGER_RECORD, never evidence"
        except V2ReviewAdmissionError:
            pass

    def test_the_recorded_outcome_distinction_is_preserved(self) -> None:
        """A present row with a recorded NO_MATCH is a bounded
        non-admission (the evidence verifies; the classification is the
        recorded outcome) — never an error, never an admission."""
        assessment, record = _build_record(
            OBS_U1,
            decision=V2SemanticDecision.NO_MATCH,
            conflict_classes=frozenset({ConflictClass.PRODUCT_FAMILY}),
        )
        evidence = verify_v2_admission_evidence(
            assessment,
            record,
            ledger_row_id=ROW_ID,
            ledger_payload_digest=DIGEST,
            run_id=RUN_ID,
            assessment_index=0,
            request_description=REQUEST.description,
        )
        assert evidence.classification.advisory_class is None
        assert evidence.classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_NO_MATCH
        )

    def test_a_foreign_run_address_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1)
        try:
            verify_v2_admission_evidence(
                assessment,
                record,
                ledger_row_id=ROW_ID,
                ledger_payload_digest=DIGEST,
                run_id="00000000-0000-0000-0000-000000000002",
                assessment_index=0,
                request_description=REQUEST.description,
            )
            assert False, "a foreign run address must fail closed"
        except V2ReviewAdmissionError:
            pass

    def test_a_foreign_index_address_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1)
        try:
            verify_v2_admission_evidence(
                assessment,
                record,
                ledger_row_id=ROW_ID,
                ledger_payload_digest=DIGEST,
                run_id=RUN_ID,
                assessment_index=1,
                request_description=REQUEST.description,
            )
            assert False, "a foreign index address must fail closed"
        except V2ReviewAdmissionError:
            pass

    def test_a_malformed_row_identity_fact_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1)
        for bad_row, bad_digest in (
            ("not-a-uuid", DIGEST),
            (ROW_ID, "ab" * 28),
        ):
            try:
                verify_v2_admission_evidence(
                    assessment,
                    record,
                    ledger_row_id=bad_row,
                    ledger_payload_digest=bad_digest,
                    run_id=RUN_ID,
                    assessment_index=0,
                    request_description=REQUEST.description,
                )
                assert False, "malformed identity facts must fail closed"
            except V2ReviewAdmissionError:
                pass

    def test_a_wrong_record_contract_is_refused_before_access(self) -> None:
        """A coherent V1 record (wrong adapter / contract) is refused by
        the gate — never misinterpreted."""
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

        assessment = assess_listing_identity(
            REQUEST, normalize_listing_observation(OBS_U1)
        )
        context = derive_identity_state_v2(assessment)
        profile = ProductEvidenceProfileV2(
            has_usable_product_title=True,
            matched_facts=frozenset(
                {
                    ProductEvidenceFactV2(
                        ProductEvidenceDimension.CAPACITY,
                        frozenset({CandidateProductEvidenceSource.LISTING_PRODUCT_TITLE}),
                    )
                }
            ),
        )
        evaluation = SemanticEvaluationV2.evaluated(
            V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
        )
        tier = derive_authority_tier(context, evaluation, frozenset(), profile)
        v1 = SemanticDecisionRecordV1.build(
            run_id=RUN_ID,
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
            decision=V2SemanticDecision.MATCH,
            confidence=V2Confidence.HIGH,
            conflict_classes=frozenset(),
            reason_code="exact_mpn_match",
            matched_attributes=("mpn", "capacity"),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(
                SemanticDecisionAttempt(
                    AttemptRole.PRIMARY, 1, "amax", "qwen3.8-27b", AttemptOutcome.OK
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
        try:
            verify_v2_admission_evidence(
                assessment,
                v1,  # type: ignore[arg-type]
                ledger_row_id=ROW_ID,
                ledger_payload_digest=DIGEST,
                run_id=RUN_ID,
                assessment_index=0,
                request_description=REQUEST.description,
            )
            assert False, "a wrong record contract must be refused"
        except V2ReviewAdmissionError:
            pass


# ===========================================================================
# 3. The pure confirmation verifier (the four-way matrix + re-derivation)
# ===========================================================================


class TestConfirmationVerifier:
    def test_v2_primary_over_a_coherent_same_product_record_is_ok(self) -> None:
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert isinstance(result, V2ConfirmationResult)
        assert result.ok is True
        assert result.reason is None
        assert result.rederived_advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_v2_primary_over_a_coherent_suspected_record_is_ok(self) -> None:
        from product_intelligence.research import (
            SemanticAttributeDimensionV2,
            SemanticAttributeV2,
        )

        assessment, record = _build_record(
            OBS_U1,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
            conflicting_attributes=(
                SemanticAttributeV2(
                    SemanticAttributeDimensionV2.REVISION_OR_SUFFIX, "B suffix"
                ),
            ),
        )
        identity = _identity(_suspected_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is True
        assert result.rederived_advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        )

    def test_v1_first_is_refused_policy_first(self) -> None:
        """N2 re-affirmed in the pure layer: the V1_FIRST confirm is the
        frozen V1 path — the V2 verifier is not that path."""
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V1_FIRST"
        )
        assert result.ok is False
        assert result.reason is not None
        assert "V1_FIRST" in result.reason

    def test_an_unknown_policy_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_SECONDARY"
        )
        assert result.ok is False
        assert "unknown persisted review engine policy" in result.reason

    def test_any_attestation_input_is_refused_in_this_phase(self) -> None:
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, object(), "V2_PRIMARY"
        )
        assert result.ok is False
        assert "explicit None" in result.reason

    def test_an_absent_ledger_record_is_never_confirmable(self) -> None:
        assessment, _record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, None, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "no persisted, verified ledger row" in result.reason

    def test_a_foreign_run_binding_is_refused(self) -> None:
        assessment, record = _build_record(
            OBS_U1, run_id="00000000-0000-0000-0000-000000000002"
        )
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "universal binding" in result.reason

    def test_a_foreign_index_binding_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1, assessment_index=1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "universal binding" in result.reason

    def test_a_tampered_provenance_field_is_refused(self) -> None:
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        tampered = V2ReviewCandidateIdentity(
            **{**identity.__dict__, "candidate_title": "A foreign title"}
        )
        result = verify_v2_review_confirmation(
            tampered, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "provenance fields" in result.reason

    def test_a_drifted_persisted_classification_is_refused(self) -> None:
        """The persisted field is a cache of a verifiable derivation: a
        record that re-derives to SAME_PRODUCT cannot carry a persisted
        SUSPECTED classification (drift ⇒ fail closed)."""
        assessment, record = _build_record(OBS_U1)
        identity = _identity(_suspected_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "disagrees with the candidate's immutable persisted" in result.reason

    def test_a_forged_same_product_over_a_recorded_no_match_is_refused(self) -> None:
        """P4 negative (a) at the verifier: a forged SAME_PRODUCT
        candidate over a NO_MATCH ledger record fails closed (the
        re-derivation names the recorded outcome)."""
        assessment, record = _build_record(
            OBS_U1,
            decision=V2SemanticDecision.NO_MATCH,
            conflict_classes=frozenset({ConflictClass.PRODUCT_FAMILY}),
        )
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "RECORDED_NO_MATCH" in result.reason

    def test_a_forged_same_product_over_a_runtime_failure_is_refused(self) -> None:
        assessment, record = _build_record(
            OBS_U1, evaluation_state=SemanticEvaluationStateV2.RUNTIME_FAILURE
        )
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "RECORDED_RUNTIME_FAILURE" in result.reason

    def test_a_mismatched_sales_unit_channel_is_refused(self) -> None:
        """The persisted channel must equal the re-derived channel (a
        tampered UNAVAILABLE -> OBSERVED transition is drift)."""
        assessment, record = _build_record(OBS_U1)
        observed = CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.OBSERVED,
            kind=SalesUnitKindV2.PACK_QUANTITY,
            quantity=3,
            raw_detail="3 pack",
            source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
        )
        record2 = V2ReviewAdmissionRecord(
            **{**_valid_record().__dict__, "recorded_sales_unit_channel": observed}
        )
        identity = _identity(record2)
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert "disagrees with the candidate's immutable persisted" in result.reason

    def test_a_record_binding_defect_fails_closed(self) -> None:
        """A record that does not bind the assessment's observation
        (a foreign candidate evidence channel) is refused — the
        complete evidence binding is part of the re-verification."""
        assessment, record = _build_record(OBS_U1)
        foreign = _build_record(
            _observation(product_title="Some other drive title X")
        )[1]
        # The foreign record agrees on the universal binding but not on
        # the observed evidence: re-derivation over THIS assessment must
        # fail closed.
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, foreign, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert result.reason is not None

    def test_the_result_shape_is_bounded(self) -> None:
        try:
            V2ConfirmationResult(ok=True, reason="x", rederived_advisory_class=None)
            assert False, "an ok result carries no reason"
        except ValueError:
            pass
        try:
            V2ConfirmationResult(ok=False, reason=None, rederived_advisory_class=None)
            assert False, "a failed result carries the reason"
        except ValueError:
            pass

    def test_the_rederived_classification_never_trusts_the_persisted_one(self) -> None:
        """The verifier re-derives from the persisted inputs: the same
        identity over a record that re-derives to a SUSPECTED class is
        refused when the persisted metadata claims SAME_PRODUCT — a
        caller-supplied classification cannot bypass verification."""
        from product_intelligence.research import (
            SemanticAttributeDimensionV2,
            SemanticAttributeV2,
        )

        assessment, record = _build_record(
            OBS_U1,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
            conflicting_attributes=(
                SemanticAttributeV2(
                    SemanticAttributeDimensionV2.REVISION_OR_SUFFIX, "B suffix"
                ),
            ),
        )
        identity = _identity(_valid_record())  # persisted: SAME_PRODUCT
        result = verify_v2_review_confirmation(
            identity, assessment, record, None, "V2_PRIMARY"
        )
        assert result.ok is False
        assert result.rederived_advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        )

    # -- B2-A-FU2 F2: the record-contract gate applies BEFORE any of the
    # record's binding fields are interpreted --

    def test_a_wrong_record_contract_is_refused_before_any_binding_interpretation(self) -> None:
        """B2-A-FU2 F2: a COHERENT V1 record (the wrong ledger adapter /
        contract, agreeing on the universal binding) is refused by the
        V2-PERF gate BEFORE any of the record's binding fields are
        interpreted — the existing bounded gate refusal, never a
        misread binding (the pre-fix order compared the five-axis
        binding first) and never an exception."""
        assessment, _record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        v1 = _coherent_v1_record(assessment)
        result = verify_v2_review_confirmation(
            identity, assessment, v1, None, "V2_PRIMARY"  # type: ignore[arg-type]
        )
        assert isinstance(result, V2ConfirmationResult)
        assert result.ok is False
        assert "must be the decoded V2-PERF record" in result.reason
        assert "SemanticDecisionRecordV1" in result.reason
        # Not interpreted as a binding mismatch of any kind.
        assert "universal binding" not in result.reason
        assert "five-axis contract binding does not equal" not in result.reason

    def test_a_record_without_the_binding_fields_is_refused_bounded_not_by_attribute_failure(self) -> None:
        """B2-A-FU2 F2: a record of an unknown / future contract (here
        an attribute-free stand-in carrying none of the record's
        binding fields) is refused by the gate with the existing
        bounded refusal — the pre-fix order raised AttributeError at
        the first binding-field access; the verifier never does."""
        assessment, _record = _build_record(OBS_U1)
        identity = _identity(_valid_record())
        result = verify_v2_review_confirmation(
            identity, assessment, object(), None, "V2_PRIMARY"  # type: ignore[arg-type]
        )
        assert isinstance(result, V2ConfirmationResult)
        assert result.ok is False
        assert "must be the decoded V2-PERF record" in result.reason
        assert "got object" in result.reason
