"""PRODUCT-INTEL.SEMANTIC-V2-B2-B — replay price authority and isolation
(contract section 4.7 as amended by B2-B; the temporary B2-A
unavailable expectation is REPLACED by the stronger verified-price
behavior — the zero-leakage assertions are preserved and the
mixed-policy negatives strengthened):
The authorized/vendor replay and the public (vendor-denied) replay of a
V2_PRIMARY run dispatch version-first on the run's FRESHLY ESTABLISHED
PERSISTED policy: a CONFIRMED V2 SAME_PRODUCT candidate whose persisted
evidence verifies contributes through the trusted persisted-state
partition + the versioned compact-quote/2 boundary (never the frozen
legacy derivation — mandatory negative N3's replay surfaces); a
CONFIRMED V2 SUSPECTED_VARIANT candidate leaks ONLY the labeled variant
offer; a V2_PRIMARY run reaching the legacy derivation directly is
refused; an UNKNOWN persisted policy fails closed on both paths.
The public replay keeps the frozen zero-knowledge contract: zero vendor
rows, zero ResearchSupplementSnapshot access, the review-derived
business result reproduced identically to the authorized replay.
Historical V1 paths remain unchanged (byte-identical control: a
V1_FIRST run with a V2-PERF evidence row derives exactly its V1
candidate's index — the V2 row mints no authority; the mixed-policy row
and the caller-mutated in-memory policy both fail closed / stay
byte-identical respectively).
Isolated test database only; fake model transports (zero live model /
provider / network calls — the replays read persisted state only).
"""
from __future__ import annotations
import json
from decimal import Decimal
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
    observation: ListingObservation = OBS_U1,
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
        assess_listing_identity(REQUEST, normalize_listing_observation(observation)),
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
        obs = observation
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
# 26. The authorized/vendor replay over a V2_PRIMARY run (B2-B: the
# temporary B2-A "pricing unavailable" expectation is replaced by the
# stronger verified-price behavior; the zero-leakage assertions are
# preserved and strengthened)
# ===========================================================================

class TestVendorReplayIsolation:
    def test_a_confirmed_v2_candidate_contributes_through_the_versioned_boundary(
        self,
    ) -> None:
        """B2-B replacement of the temporary B2-A unavailable
        expectation (acceptance 26, strengthened; the zero-leakage
        assertion preserved): the authorized replay of a V2_PRIMARY run
        with a CONFIRMED V2 SAME_PRODUCT candidate at the FU3B-eligible
        worst-case index (the shape where EVERY legacy guard would
        pass) derives the verified price through the trusted
        persisted-state partition + the versioned compact-quote/2
        boundary: exactly ONE 'Human Confirmed' row at that index, zero
        rows of any other review kind (no variant leakage, no AI auto-
        inclusion, no fall-through into the legacy derivation — N3),
        and the frozen Machine Price snapshot byte-identical (the
        confirmation + replay are read-only over it)."""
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
        original_payload = json.loads(
            json.dumps(PriceIntelligenceSnapshot.objects.get(run=run).payload)
        )
        result = replay_compact_quote_projection(str(run.id))
        rows = [
            row
            for row in result.projection.rows
            if row.source_type == "HUMAN_CONFIRMED"
        ]
        assert len(rows) == 1
        row = rows[0]
        assert row.price_amount == Decimal("1500")
        assert row.price_currency == "USD"
        assert row.note == "Human Confirmed"
        # Zero review-derived rows of any other kind (no variant
        # leakage into same-product rows, no auto-inclusion).
        assert not [
            r
            for r in result.projection.rows
            if r.source_type == "AI_ASSISTED_UNVERIFIED"
        ]
        assert result.variant_offers == ()
        # The Machine Price snapshot is untouched (read-only authority).
        after_payload = json.loads(
            json.dumps(PriceIntelligenceSnapshot.objects.get(run=run).payload)
        )
        assert after_payload == original_payload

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

    def test_a_confirmed_v2_variant_candidate_leaks_only_the_labeled_variant_offer(
        self,
    ) -> None:
        """B2-B replacement (acceptance 26b; P8 / N3 zero-leakage
        preserved and strengthened): a confirmed SUSPECTED_VARIANT
        candidate (worst case: the FU3B-eligible index, a REVIEWABLE-
        conflict-grounded variant — every legacy guard would pass)
        produces NO 'Human Confirmed' row, NO AI row, and NO same-
        product authority of any kind — only the separate labeled
        variant offer on the replay result: the published price exactly
        as persisted (never recomputed, never unit-normalized), the
        explicit sales-unit state (unknown stays unknown), the recorded
        conflict dimensions, and the human review state. The assessment
        stays REJECTED — a variant is NEVER identity."""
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
        result = replay_compact_quote_projection(str(run.id))
        assert _human_confirmed_rows(run) == []
        assert not [
            r
            for r in result.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        assert len(result.variant_offers) == 1
        offer = result.variant_offers[0]
        assert offer.label == "Suspected variant — pending verification"
        assert offer.price_amount == Decimal("1500")
        assert offer.price_currency == "USD"
        assert offer.conflict_dimensions == ("REVISION_OR_SUFFIX",)
        assert offer.sales_unit_display == "Sales unit unknown — not normalized"
        assert offer.sales_unit_quantity is None
        assert offer.review_state == "CONFIRMED"
        # The assessment stays REJECTED (no identity promotion).
        from product_intelligence.domain.enums import EvidenceDecision
        assert _assessments(run)[0].decision is EvidenceDecision.REJECTED

    def test_an_unconfirmed_v2_candidate_run_derives_no_review_authority(
        self,
    ) -> None:
        """B2-B (acceptance 11 — an UNREVIEWED V2 candidate with HIGH
        confidence never auto-includes): the legacy derivation guard is
        preserved policy-based (a DIRECT invocation on a V2_PRIMARY run
        still fails closed — the version-first dispatch is the single
        authorized entry, never a fall-through), and the ACTUAL replay
        derives zero review rows of any kind for a run whose V2
        candidate is still UNREVIEWED — no AI-working-quote auto-
        inclusion (display-only; automatic V2 inclusion remains
        qualification territory), no confirmed row, no variant offer."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=False,
        )
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_ai_working_quote_unreviewed_indices(run, _assessments(run))
        with pytest.raises(V2PriceAuthorityUnavailableError):
            derive_human_confirmed_assessment_indices(run, _assessments(run))
        result = replay_compact_quote_projection(str(run.id))
        assert not [
            r
            for r in result.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        assert result.variant_offers == ()
# ===========================================================================
# 27. Zero V2 confirmed-row leakage into the public replay
# ===========================================================================

class TestPublicReplayIsolation:

    def test_a_confirmed_v2_candidate_reproduces_the_same_review_derived_result(
        self,
    ) -> None:
        """B2-B replacement (acceptance 27 + 10 — three-surface
        equivalence; the zero-knowledge contract preserved): the public
        (denied-branch) replay of the SAME V2_PRIMARY run reproduces
        the identical review-derived business result through the SAME
        trusted partition (one derivation — the two branches cannot
        diverge): exactly ONE 'Human Confirmed' row matching the
        authorized replay's row on the business values, ZERO vendor
        rows (the public replay never reads the vendor supplement —
        the confirmed row + variant offers are public listing evidence
        of this run's own persisted snapshot), and zero variant
        leakage into the same-product rows."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        result = replay_public_compact_quote_projection(run=run)
        hc = [
            r
            for r in result.projection.rows
            if r.source_type == "HUMAN_CONFIRMED"
        ]
        assert len(hc) == 1
        assert not [
            r for r in result.projection.rows if r.source_type == "VENDOR_API"
        ]
        authorized = replay_compact_quote_projection(str(run.id))
        ahc = [
            r
            for r in authorized.projection.rows
            if r.source_type == "HUMAN_CONFIRMED"
        ]
        assert len(ahc) == 1
        assert (
            ahc[0].price_amount,
            ahc[0].price_currency,
            ahc[0].source,
            ahc[0].inventory,
            ahc[0].brand_new,
        ) == (
            hc[0].price_amount,
            hc[0].price_currency,
            hc[0].source,
            hc[0].inventory,
            hc[0].brand_new,
        )
        assert result.variant_offers == authorized.variant_offers == ()

    def test_public_replay_of_a_candidate_free_v2_run_derives_nothing(
        self,
    ) -> None:
        """B2-B replacement: a V2_PRIMARY run with no candidates at all
        replays successfully through the version-first dispatch with
        zero review-derived rows and zero variant offers — the
        dispatch is on the run's PERSISTED policy (an UNKNOWN persisted
        policy still fails closed — the F2 node below), not on the
        candidate population."""
        run = _build_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        result = replay_public_compact_quote_projection(run=run)
        assert not [
            r
            for r in result.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        assert result.variant_offers == ()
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

# ===========================================================================
# B2-B partition refusals (the trusted persisted-state service over the
# run's own freshly verified state — bounded unavailable/refusal behavior
# for invalid persisted evidence; no fallback into any alternative
# authority engine)
# ===========================================================================


class TestB2BPartitionRefusals:
    """The trusted V2 partition's bounded refusals (B2-B1): an invalid
    or non-admitted classification confers NO authority; a malformed
    candidate never falls back to an alternative authority engine (the
    legacy v1 derivation is a different policy path, refused for this
    run's persisted policy by its own guard — not a fallback)."""

    def test_a_v2_primary_confirmed_null_metadata_candidate_is_refused(self) -> None:
        """B2-B (acceptance 14 — V2_PRIMARY + null metadata refused):
        a CONFIRMED candidate on a V2_PRIMARY run whose persisted V2
        admission metadata was nulled out-of-band is out of contract
        (the V1 producer is suppressed under this policy) — the trusted
        partition refuses it with the bounded reason and mints no
        authority of either kind; BOTH replays derive zero
        review-derived rows for it (no fall-through into the legacy
        derivation — N3)."""
        from django.utils import timezone

        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )

        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=False,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        # Out-of-band tamper: null the metadata + force CONFIRMED (the
        # documented negative-test mechanism — a persisted CONFIRMED
        # state is not proof of prior lawful service verification).
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            v2_review_admission=None,
            review_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
            reviewed_at=timezone.now(),
        )
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is None
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )

        partitions = derive_v2_review_price_partitions(run)
        assert partitions.same_product_authorizations == ()
        assert partitions.variant_offers == ()
        assert len(partitions.refusals) == 1
        refusal = partitions.refusals[0]
        assert refusal.candidate_id == str(candidate.id)
        assert (
            refusal.reason
            is type(refusal.reason)("OUT_OF_CONTRACT_NULL_CLASS")
        )

        # Both replays: zero review-derived rows, zero variant
        # leakage — the run's public listing evidence still replays,
        # but nothing review-derived.
        authorized = replay_compact_quote_projection(str(run.id))
        assert not [
            r for r in authorized.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        assert authorized.variant_offers == ()
        public = replay_public_compact_quote_projection(run=run)
        assert not [
            r for r in public.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        assert public.variant_offers == ()

    def test_a_confirmed_candidate_with_a_hard_conflict_term_is_refused_from_price_authority(
        self,
    ) -> None:
        """B2-B (acceptance 19 — actual hard identity conflicts remain
        excluded): a CONFIRMED V2 SAME_PRODUCT candidate whose persisted
        conflicting dimensions match the frozen hard-identity conflict
        terms (an out-of-band tamper over the persisted field — the
        defense-in-depth layer the partition applies over the re-
        verified evidence) is refused from same-product price authority
        with the bounded reason: no authorization, no quote row on
        EITHER replay, no variant offer (the confirmation is a
        review-state fact only — it does not override the exclusion).
        The genuine ALWAYS_HARD shape is already refused at admission
        (no candidate is ever created over it — the B1 rule-level
        pin); this is the partition-level protection."""
        from django.utils import timezone

        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )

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
        # Out-of-band tamper of the persisted conflicting dimensions
        # with a frozen hard-identity term (capacity).
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            semantic_conflicting_attributes=["Capacity mismatch"],
        )
        candidate.refresh_from_db()

        partitions = derive_v2_review_price_partitions(run)
        assert partitions.same_product_authorizations == ()
        assert partitions.variant_offers == ()
        assert len(partitions.refusals) == 1
        assert (
            partitions.refusals[0].reason
            is type(partitions.refusals[0].reason)("HARD_IDENTITY_CONFLICT")
        )

        # The confirmation still persists (review state is a fact) —
        # but it carries no price authority on either replay surface.
        assert (
            AiAssistedReviewCandidate.objects.get(pk=candidate.pk).review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        authorized = replay_compact_quote_projection(str(run.id))
        assert not [
            r for r in authorized.projection.rows
            if r.source_type == "HUMAN_CONFIRMED"
        ]
        assert authorized.variant_offers == ()
        public = replay_public_compact_quote_projection(run=run)
        assert not [
            r for r in public.projection.rows
            if r.source_type == "HUMAN_CONFIRMED"
        ]
        assert public.variant_offers == ()

    def test_the_partition_service_refuses_caller_state_and_unsaved_runs(self) -> None:
        """B2-B (acceptance 20 — caller-supplied state cannot bypass the
        persisted-state service): the trusted partition reads ONLY the
        run's own persisted state (the caller instance contributes its
        identifier): an unsaved run identity is refused; a persisted
        V1_FIRST run whose in-memory policy was mutated to V2_PRIMARY
        (unsaved) is refused on the PERSISTED policy; a persisted
        UNKNOWN policy (out-of-band raw write) is refused — the
        version-first dispatch fails closed and mints no authority."""
        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )
        from product_intelligence.runs.semantic_v2_price_authority import (
            V2ReviewPriceAuthorityError,
        )

        # (a) An unsaved run instance carries no persisted state.
        unsaved = ResearchRun(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        )
        with pytest.raises(V2ReviewPriceAuthorityError):
            derive_v2_review_price_partitions(unsaved)

        # (b) A persisted V1_FIRST run, in-memory mutated to
        # V2_PRIMARY (unsaved): the service re-reads the persisted
        # policy and refuses the caller's V2_PRIMARY claim.
        run = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST)
        run.review_engine_policy = REVIEW_ENGINE_POLICY_V2_PRIMARY
        with pytest.raises(V2ReviewPriceAuthorityError, match="V2_PRIMARY"):
            derive_v2_review_price_partitions(run)
        run.refresh_from_db()
        assert run.review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

        # (c) A persisted UNKNOWN policy (out-of-band raw write):
        # refused fail-closed (never interpreted).
        unknown_run = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST)
        ResearchRun.objects.filter(pk=unknown_run.pk).update(
            review_engine_policy="V9_UNKNOWN",
        )
        unknown_run.refresh_from_db()
        assert unknown_run.review_engine_policy == "V9_UNKNOWN"
        with pytest.raises(V2ReviewPriceAuthorityError, match="V9_UNKNOWN"):
            derive_v2_review_price_partitions(unknown_run)

# ===========================================================================
# B2-B-FU1 F2 — the incomplete variant commercial evidence (real DB):
# the normalizer legitimately supports a price without a currency and a
# currency without a valid numeric price; the trusted variant projection
# preserves the independently recorded channel (no fabricated pair) and
# neither replay (and the live report — the web suite) crashes on it.
# ===========================================================================


def _variant_v2_response() -> str:
    return _v2_response(
        conflicting_attributes=[
            {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
        ],
        conflict_classes=["REVISION_OR_SUFFIX"],
    )


class TestVariantIncompleteCommercialEvidence:
    def _build_confirmed_variant_run(self, observation) -> ResearchRun:
        return _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observation=observation,
            v2_response=_variant_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )

    def test_a_confirmed_variant_with_a_price_and_no_currency_preserves_the_offer(
        self,
    ) -> None:
        """The reproduced F2 shape (real persisted CONFIRMED
        suspected-variant candidate): the published price is recorded
        with NO currency. The variant offer preserves the recorded
        amount and the explicit currency absence — no fabricated
        currency, no normalized unit price — and neither replay
        crashes; the variant still contributes nothing to same-product
        pricing and the Machine Price snapshot stays byte-identical."""
        obs = _observation(
            product_title=OBS_U1.product_title, currency_text=None
        )
        run = self._build_confirmed_variant_run(obs)
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.v2_review_admission["advisory_class"]
            == "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        original_payload = json.loads(
            json.dumps(PriceIntelligenceSnapshot.objects.get(run=run).payload)
        )
        # The authorized (vendor-allowed) replay — no crash.
        authorized = replay_compact_quote_projection(str(run.id))
        assert len(authorized.variant_offers) == 1
        offer = authorized.variant_offers[0]
        assert offer.price_amount == Decimal("1500")
        assert offer.price_currency is None
        assert offer.label == "Suspected variant — pending verification"
        assert offer.conflict_dimensions == ("REVISION_OR_SUFFIX",)
        assert offer.review_state == "CONFIRMED"
        # Zero same-product contribution (no confirmed / AI rows).
        assert not [
            r
            for r in authorized.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        # The public (vendor-denied) replay — no crash, the same
        # truthfully preserved offer (three-surface consistency).
        public = replay_public_compact_quote_projection(run=run)
        assert len(public.variant_offers) == 1
        assert public.variant_offers[0].price_amount == Decimal("1500")
        assert public.variant_offers[0].price_currency is None
        assert not [
            r
            for r in public.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        # The Machine Price snapshot is untouched (read-only).
        after_payload = json.loads(
            json.dumps(PriceIntelligenceSnapshot.objects.get(run=run).payload)
        )
        assert after_payload == original_payload

    def test_a_confirmed_variant_with_a_currency_and_no_valid_price_preserves_the_offer(
        self,
    ) -> None:
        """The independently missing amount: the published currency is
        recorded but the price text is not a valid numeric amount (the
        normalizer records the currency and an explicit price absence
        with its bounded normalization issue). The offer preserves the
        recorded currency and the explicit amount absence — no
        fabricated amount — and neither replay crashes; the variant
        still contributes nothing to same-product pricing."""
        obs = _observation(
            product_title=OBS_U1.product_title, price_text="on request"
        )
        run = self._build_confirmed_variant_run(obs)
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.v2_review_admission["advisory_class"]
            == "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        authorized = replay_compact_quote_projection(str(run.id))
        assert len(authorized.variant_offers) == 1
        offer = authorized.variant_offers[0]
        assert offer.price_amount is None
        assert offer.price_currency == "USD"
        assert offer.label == "Suspected variant — pending verification"
        assert not [
            r
            for r in authorized.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]
        public = replay_public_compact_quote_projection(run=run)
        assert len(public.variant_offers) == 1
        assert public.variant_offers[0].price_amount is None
        assert public.variant_offers[0].price_currency == "USD"
        assert not [
            r
            for r in public.projection.rows
            if r.source_type in ("HUMAN_CONFIRMED", "AI_ASSISTED_UNVERIFIED")
        ]

# ===========================================================================
# B2-B-FU1 F1 — the calculation inputs are the verified persisted
# snapshot inputs (the consumer's own load is proven COMPLETELY
# EQUIVALENT by the trusted service — row identity, raw payload, decoded
# result equality, request identity — or the invocation fails closed).
# ===========================================================================


class TestConsumerSnapshotEquivalence:
    def _confirmed_same_product_run(self) -> ResearchRun:
        return _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )

    def test_the_consumer_load_is_proven_equivalent_and_carried(self) -> None:
        """Positive: the consumer's own freshly loaded snapshot +
        decoded result, handed to the trusted partition service, is
        proven completely equivalent to the service's verified load and
        the partition carries the verified result (the calculation
        input)."""
        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )

        run = self._confirmed_same_product_run()
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        partitions = derive_v2_review_price_partitions(
            run,
            consumer_snapshot=snapshot,
            consumer_price_result=decoded,
        )
        assert len(partitions.same_product_authorizations) == 1
        assert partitions.verified_price_result is not None
        assert partitions.verified_price_result == decoded

    def test_a_partial_consumer_load_pair_is_refused(self) -> None:
        """One side of the consumer pair without the other is not
        interpretable — fail closed."""
        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )
        from product_intelligence.runs.semantic_v2_price_authority import (
            V2ReviewPriceAuthorityError,
        )

        run = self._confirmed_same_product_run()
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        with pytest.raises(V2ReviewPriceAuthorityError, match="pair"):
            derive_v2_review_price_partitions(
                run, consumer_snapshot=snapshot
            )
        decoded = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        with pytest.raises(V2ReviewPriceAuthorityError, match="pair"):
            derive_v2_review_price_partitions(
                run, consumer_price_result=decoded
            )

    def test_a_foreign_consumer_row_is_refused(self) -> None:
        """A consumer load over a DIFFERENT persisted snapshot row (a
        foreign run's row) is refused — the row identity check fails
        closed before any content comparison."""
        from product_intelligence.runs import (
            derive_v2_review_price_partitions,
        )
        from product_intelligence.runs.semantic_v2_price_authority import (
            V2ReviewPriceAuthorityError,
        )

        run = self._confirmed_same_product_run()
        foreign_run = _build_run(policy=REVIEW_ENGINE_POLICY_V2_PRIMARY)
        foreign_snapshot = PriceIntelligenceSnapshot.objects.get(run=foreign_run)
        with pytest.raises(V2ReviewPriceAuthorityError, match="different run"):
            derive_v2_review_price_partitions(
                run,
                consumer_snapshot=foreign_snapshot,
                consumer_price_result=decode_price_aggregation_result(
                    foreign_snapshot.payload,
                    schema_version=foreign_snapshot.schema_version,
                ),
            )

    def test_a_stale_consumer_decode_is_refused_on_the_authorized_replay(
        self,
    ) -> None:
        """The demonstrated F1 defect, closed: the authorized replay's
        OWN decode is a stale / foreign one (same request, different
        assessment price) while the trusted service's verified load is
        the persisted row. The replay must fail closed (bounded
        error) — never a mixed calculation over two different decodes,
        never a verified row projected from the unverified input."""
        from unittest.mock import patch

        run = self._confirmed_same_product_run()
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        stale_observation = _observation(
            product_title=OBS_U1.product_title, price_text="1900"
        )
        stale_assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(stale_observation)
            ),
        )
        stale_result = aggregate_listing_prices(REQUEST, stale_assessments)
        # Same request (the view / replay request checks pass), different
        # content (the decode equivalence must catch it).
        assert stale_result.request == run.to_research_request()
        assert stale_result != decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
        from product_intelligence.runs.semantic_v2_price_authority import (
            V2ReviewPriceAuthorityError,
        )

        with patch(
            "product_intelligence.execution.compact_quote_replay."
            "decode_price_aggregation_result",
            return_value=stale_result,
        ):
            with pytest.raises(V2ReviewPriceAuthorityError):
                replay_compact_quote_projection(str(run.id))

    def test_a_stale_consumer_decode_is_refused_on_the_public_replay(
        self,
    ) -> None:
        """The same stale-consumer-load refusal on the public
        (vendor-denied) replay surface — the two DENIED/ALLOWED
        branches must not diverge."""
        from unittest.mock import patch
        from product_intelligence.research.compact_quote import (
            CompactQuoteProjectionError,
        )

        run = self._confirmed_same_product_run()
        snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
        stale_observation = _observation(
            product_title=OBS_U1.product_title, price_text="1900"
        )
        stale_assessments = (
            assess_listing_identity(
                REQUEST, normalize_listing_observation(stale_observation)
            ),
        )
        stale_result = aggregate_listing_prices(REQUEST, stale_assessments)
        with patch(
            "product_intelligence.execution.compact_quote_public_replay."
            "decode_price_aggregation_result",
            return_value=stale_result,
        ):
            with pytest.raises(CompactQuoteProjectionError):
                replay_public_compact_quote_projection(run=run)
