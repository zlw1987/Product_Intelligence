"""PRODUCT-INTEL.SEMANTIC-V2-B2-B — live-report price authority and
isolation (contract section 4.7 as amended by B2-B; the temporary
B2-A unavailable expectation is REPLACED by the stronger verified-price
behavior — the zero-leakage assertions are preserved and the
mixed-policy negatives strengthened):
The live report of an EXPLICITLY CONSTRUCTED V2_PRIMARY run dispatches
version-first: a CONFIRMED V2 SAME_PRODUCT candidate whose persisted
evidence verifies contributes through the trusted partition + the
versioned reviewed-price/2 boundary (never the frozen v1
confirmed-index derivation — mandatory negative N3's live-report
surface); a CONFIRMED V2 SUSPECTED_VARIANT candidate renders ONLY in
the separate labeled Variant Offers block; an UNREVIEWED V2 candidate
is never auto-included; rejected / refused / malformed persisted
evidence carries no price authority and renders truthfully. The three
read surfaces (live report, authorized/vendor replay, public replay)
are the price-authority surfaces; the vendor / public replay
isolation is pinned in
tests/execution/test_semantic_v2_b2_price_isolation.py. Historical V1
FIRST paths remain unchanged (byte-identical controls); an out-of-band
mixed-policy row (V1_FIRST + non-NULL V2 metadata) and an UNKNOWN
persisted policy stay isolated / fail closed.
Isolated test database only; fake model transports (zero live model /
provider / network calls).
"""
from __future__ import annotations
import pytest
from django.test import Client
from django.urls import reverse
from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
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
)
from product_intelligence.semantic.runtime_v2 import (
    PRIMARY_MODEL_V2,
    SemanticRuntimeV2,
)
from product_intelligence.semantic.transport import FakeSemanticModelTransport
import json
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
# The worst-case isolation shape: the requested MPN appears in the title
# (U1_TITLE_MPN) — an assessment that IS in the frozen FU3B triple, so
# every legacy same-product guard would pass for a confirmed candidate
# at this index (V1 binding valid, disposition CONFIRMED at HIGH
# confidence with no conflicts).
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

@pytest.fixture

def client() -> Client:
    return Client()

@pytest.fixture(autouse=True)

def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    from product_intelligence.runs.models import (
        SemanticDecisionRecord as SemanticDecisionRecordRow,
    )
    SemanticDecisionRecordRow.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()

def _build_run(
    *,
    policy: str,
    observations: tuple[ListingObservation, ...] = (OBS_U1,),
    v2_response: str | None = None,
    create_v2_candidate: bool = False,
    create_v1_candidate: bool = False,
    confirm: bool = False,
) -> ResearchRun:
    """An explicitly constructed COMPLETED run with a persisted U1
    snapshot (+ the V2 ledger row and the candidate shape requested)."""
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    assessments = tuple(
        assess_listing_identity(REQUEST, normalize_listing_observation(obs))
        for obs in observations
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
    if create_v2_candidate:
        created = create_v2_review_candidates(run)
        candidate = created[0]
    elif create_v1_candidate:
        obs = observations[0]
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
    else:
        candidate = None
    run.transition_to(ResearchRunState.COMPLETED)
    if confirm and candidate is not None:
        confirm_candidate(candidate.id, run_id=run.id)
    return run

def _detail_url(run: ResearchRun) -> str:
    return reverse("research-detail", kwargs={"run_id": run.id})

def _sku_worst_case_observation() -> ListingObservation:
    """The V1-compatible U2 worst case: the published SKU is the exact
    target (HIGH + exact SKU + no conflicts would be the legacy
    AUTO_INCLUDE_UNVERIFIED shape)."""
    return _observation(sku_text=REQUEST.manufacturer_part_number)

def _attach_coherent_v2_metadata(candidate) -> None:
    """Out-of-band mixed-policy tamper (the documented negative-test
    mechanism): give the candidate coherent persisted V2 admission
    metadata bound to the run's own V2-PERF ledger row."""
    from product_intelligence.runs.models import (
        SemanticDecisionRecord as SemanticDecisionRecordRow,
    )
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

def _force_confirmed_out_of_band(candidate) -> None:
    """Out-of-band persisted CONFIRMED state (the tamper mechanism —
    NOT proof of prior lawful service verification)."""
    from django.utils import timezone
    AiAssistedReviewCandidate.objects.filter(
        pk=candidate.pk,
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
    ).update(
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
        reviewed_at=timezone.now(),
    )
# ===========================================================================
# 25. Zero V2 confirmed-row leakage into legacy live-report pricing
# ===========================================================================

class TestLiveReportV2Isolation:

    def test_confirmed_v2_candidate_contributes_through_the_versioned_boundary(
        self, client
    ) -> None:
        """B2-B replacement of the temporary B2-A unavailable
        expectation (acceptance 25, strengthened; the zero-leakage
        assertion preserved): the live report of a V2_PRIMARY run with
        a CONFIRMED V2 SAME_PRODUCT candidate at the FU3B-eligible
        worst-case index renders the verified price through the trusted
        persisted-state partition + the versioned reviewed-price/2
        boundary: the Reviewed Price block is present with exactly the
        human-confirmed contribution, and the candidate card carries
        the truthful price-contribution note. The frozen legacy v1
        confirmed-index derivation is NOT invoked on this path (N3)."""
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
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        # The verified price: the Reviewed Price block with the
        # human-confirmed contribution (the versioned boundary).
        assert "<h2>Reviewed price</h2>" in content
        assert "1 human-confirmed AI-assisted listing" in " ".join(content.split())
        assert "contributing to the Reviewed Price" in content
        # The AI MATCH is displayed as a proposal, not a verified
        # identity (B2-B4).
        assert "PROPOSAL" in content
        # The legacy collections carry no V2 candidate (the V2 surface
        # is separate — no fall-through into the legacy derivation).
        ctx = response.context
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []

    def test_the_compact_quote_summary_carries_the_verified_row(self, client) -> None:
        """B2-B replacement (acceptance 25b): the compact-quote
        summary of the same V2_PRIMARY run no longer fails closed —
        it renders the verified 'Human Confirmed' row through the
        version-first dispatch (the trusted partition + the
        compact-quote/2 boundary), with no legacy row of any other
        review kind (no AI auto-inclusion, no variant leakage)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Quote & Market Summary unavailable." not in content
        assert "Human Confirmed" in content
        # No AI-assisted auto-inclusion row of any kind.
        assert "AI High — Not human verified" not in content

    def test_confirmed_v2_variant_candidate_renders_only_the_variant_offers(
        self, client
    ) -> None:
        """B2-B replacement (acceptance 25c; P8 / N3 zero-leakage
        preserved and strengthened): a CONFIRMED V2 SUSPECTED_VARIANT
        candidate (human review decision only — never identity) leaks
        NOTHING into the legacy live-report pricing — the Reviewed
        Price block is absent, no 'Human Confirmed' quote row exists —
        and renders ONLY in the separate labeled Variant Offers block
        (the published price as recorded, the explicit sales-unit
        state, the recorded conflict dimensions)."""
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
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        # Zero same-product leakage (the zero-leakage assertion,
        # preserved).
        assert "<h2>Reviewed price</h2>" not in content
        assert "Human Confirmed" not in content
        # The separate labeled variant offer (the strengthened
        # behavior).
        assert "Variant Offers" in content
        assert "Suspected variant — pending verification" in content
        assert "Sales unit unknown — not normalized" in content
        assert "REVISION_OR_SUFFIX" in content

class TestV1LiveReportControl:

    def test_v1_first_report_renders_reviewed_price_unchanged(
        self, client
    ) -> None:
        """The frozen V1 path is byte-identical in behavior: a V1_FIRST
        run with a CONFIRMED V1 candidate at the same worst-case index
        renders the Reviewed Price block with the human-confirmed
        contribution (the legacy derivation runs, as today)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission is None
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "<h2>Reviewed price</h2>" in content
        assert "human-confirmed" in content.lower()

    def test_v1_first_run_with_v2_ledger_evidence_renders_only_v1_authority(
        self, client
    ) -> None:
        """P7(b) on the live surface: a V1_FIRST run whose V2-PERF
        ledger row (evidence only) sits at the same index as the V1
        candidate — the legacy derivation consumes only the V1
        candidate's index (the V2 row mints no authority)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
            confirm=True,
        )
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        normalized = " ".join(content.split())
        assert "<h2>Reviewed price</h2>" in content
        # Exactly the one V1-confirmed listing contributes.
        assert "1 human-confirmed AI-assisted listing" in normalized
# ===========================================================================
# 24. No V2_PRIMARY activation through ordinary production entry points
# ===========================================================================

class TestNoOrdinaryActivation:

    def test_the_web_intake_creates_v1_first_runs(self, client) -> None:
        """The standalone web form (the ordinary production intake path)
        creates V1_FIRST runs — no web control activates V2_PRIMARY."""
        response = client.post(
            reverse("research-new"),
            {
                "manufacturer_part_number": "MZ-QL23T800",
                "description": "enterprise NVMe SSD",
            },
        )
        assert response.status_code in (302,)
        runs = ResearchRun.objects.filter(
            manufacturer_part_number="MZ-QL23T800",
            description="enterprise NVMe SSD",
        )
        assert runs.count() == 1
        assert runs.first().review_engine_policy == REVIEW_ENGINE_POLICY_V1_FIRST

    def test_the_web_review_post_confirms_a_u4_candidate_through_the_service(
        self, client
    ) -> None:
        """B2-B replacement (acceptance 4 — the actual Web confirm
        POST lifecycle): the policy-specific web routing must NOT
        incorrectly block a legitimate U4 (description-only, outside
        the FU3B triple) V2 candidate — the structural V2 binding
        pre-filter passes it, and the service-owned policy-first guard
        performs the mandatory V2 re-verification over the persisted
        state: the confirmation succeeds, and the live report renders
        the verified price contribution (the reviewed-price/2
        boundary), with the RAW published description displayed as
        untrusted evidence."""
        obs_u4 = _observation(
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text=(
                "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4."
            ),
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_u4,),
            v2_response=_v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            ),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.v2_review_admission["admission_provenance"]
            == "U4_NO_MPN"
        )
        response = client.post(
            reverse(
                "research-review",
                kwargs={"run_id": run.id, "candidate_id": candidate.id},
            ),
            {"action": "confirm"},
        )
        assert response.status_code == 302
        candidate.refresh_from_db()
        # The service-owned verification confirmed it (the web
        # pre-filter did not block the U4 shape).
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        report = client.get(_detail_url(run))
        assert report.status_code == 200
        content = report.content.decode("utf-8")
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content
        # The RAW published description is displayed (untrusted
        # display content — the review evidence).
        assert "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4." in content

    def test_the_web_review_post_refuses_an_unbound_v2_candidate(
        self, client
    ) -> None:
        """B2-B negative mirror (the pre-filter is not weakened — a
        structurally UNBOUND V2 candidate is still refused by the web
        pre-filter with NO state change, and the service would refuse
        it too): the candidate's persisted title is tampered out-of-
        band (the binding no longer holds)."""
        obs_u4 = _observation(
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text=(
                "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4."
            ),
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_u4,),
            v2_response=_v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"}
                ]
            ),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        # Out-of-band tamper: the persisted title no longer binds the
        # assessment's observation.
        AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
            candidate_title="Foreign title"
        )
        candidate.refresh_from_db()
        response = client.post(
            reverse(
                "research-review",
                kwargs={"run_id": run.id, "candidate_id": candidate.id},
            ),
            {"action": "confirm"},
        )
        assert response.status_code == 302
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )

    def test_the_web_review_post_over_a_u1_v2_candidate_contributes_verified_price(
        self, client
    ) -> None:
        """B2-B (acceptance 1 — the actual Web confirm POST lifecycle
        on the FU3B-eligible U1 worst case): the U1 V2 candidate
        passes the supplementary web pre-filter and reaches the
        service, where the policy-first guard performs the mandatory
        V2 re-verification and the confirmation succeeds — and the
        live report renders the VERIFIED Reviewed Price contribution
        (the B2-A "leaks nothing" expectation is replaced by the
        stronger verified-price behavior: the same listing that every
        legacy guard would have passed now contributes exactly once,
        through the versioned boundary)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.v2_review_admission["admission_provenance"]
            == "U1_TITLE_MPN"
        )
        response = client.post(
            reverse(
                "research-review",
                kwargs={"run_id": run.id, "candidate_id": candidate.id},
            ),
            {"action": "confirm"},
        )
        assert response.status_code == 302
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        report = client.get(_detail_url(run))
        assert report.status_code == 200
        content = report.content.decode("utf-8")
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content
        assert "Human Confirmed" in content

    def test_undo_and_reject_remove_the_price_contribution(self, client) -> None:
        """B2-B (acceptance 7 — the actual Web POST lifecycle): undo
        and reject each remove the confirmation's price authority from
        the live report and from both replays (the existing state
        machine — no new transitions); a re-confirm restores it. No
        residual authority survives."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        review_url = reverse(
            "research-review",
            kwargs={"run_id": run.id, "candidate_id": candidate.id},
        )
        def reviewed_present() -> bool:
            content = client.get(_detail_url(run)).content.decode("utf-8")
            return "<h2>Reviewed price</h2>" in content and (
                "contributing to the Reviewed Price" in content
            )
        def replay_rows() -> int:
            from product_intelligence.execution.compact_quote_replay import (
                replay_compact_quote_projection,
            )
            result = replay_compact_quote_projection(str(run.id))
            return len(
                [
                    r
                    for r in result.projection.rows
                    if r.source_type == "HUMAN_CONFIRMED"
                ]
            )
        assert reviewed_present()
        assert replay_rows() == 1
        # Undo removes the contribution (live + replay).
        client.post(review_url, {"action": "undo"})
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )
        assert not reviewed_present()
        assert replay_rows() == 0
        # "Remove from Working Quote" (the existing supported
        # CONFIRMED -> REJECTED state transition) removes it the same
        # way — no residual authority.
        client.post(review_url, {"action": "confirm"})
        assert replay_rows() == 1
        client.post(review_url, {"action": "remove"})
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED
        )
        assert not reviewed_present()
        assert replay_rows() == 0
        # Restore (undo) + re-confirm brings the verified
        # contribution back — the full existing state machine.
        client.post(review_url, {"action": "undo"})
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )
        client.post(review_url, {"action": "confirm"})
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        assert reviewed_present()
        assert replay_rows() == 1

    def _get(self, client, run):
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        return response

    def _assert_isolated(self, client, run, candidate) -> None:
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        # The context collections: no legacy price-authorizing
        # population.
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []
        assert ctx["confirmed_count"] == 0
        # The candidate is presented (explicitly non-price-authorizing
        # unavailable state only) — the bound presentation is isolated
        # (disposition UNAVAILABLE, no quote price).
        presentations = ctx["review_candidates"]
        mine = [p for p in presentations if p.candidate_id == str(candidate.id)]
        assert len(mine) == 1
        assert mine[0].working_quote_disposition == "UNAVAILABLE"
        assert mine[0].quote_price_available is False
        assert mine[0].candidate_id in [
            p.candidate_id for p in ctx["ai_unavailable_candidates"]
        ]
        # The rendered content: no legacy quote-evidence section, no
        # Reviewed Price block, the compact summary fails closed (or
        # carries no human-confirmed row), and the candidate card is
        # still present (as unavailable evidence).
        assert "AI-assisted quote evidence" not in content
        assert "<h2>Reviewed price</h2>" not in content
        assert "Human Confirmed" not in content
        assert f'ai-candidate-{candidate.id}' in content

    def test_confirmed_v2_candidate_stays_out_of_the_legacy_collections(
        self, client
    ) -> None:
        """B2-B replacement (the F4 legacy-collection isolation is
        PRESERVED for the legacy V1 collections; the temporary
        unavailable presentation is replaced by the verified V2
        surface): a CONFIRMED V2 candidate at the FU3B-eligible U1
        worst case (the shape where EVERY legacy guard would pass)
        still populates NO legacy price-authorizing presentation
        collection — the V2 surface renders it as a verified
        same-product confirmation with its truthful price-contribution
        note, the Reviewed Price block is the versioned boundary's,
        and the compact summary renders the verified row (no longer
        failing closed)."""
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
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        # The legacy V1 collections: untouched by the V2 surface.
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []
        assert ctx["ai_unavailable_candidates"] == []
        # The V2 surface: the verified same-product confirmation.
        v2_confirmed = ctx["v2_same_product_confirmed"]
        assert len(v2_confirmed) == 1
        assert v2_confirmed[0].candidate_id == str(candidate.id)
        assert v2_confirmed[0].advisory_class == "V2_ADVISORY_SAME_PRODUCT"
        assert v2_confirmed[0].v2_price_note == (
            "Confirmed — contributing to the Reviewed Price "
            "(human-confirmed offer)."
        )
        # The verified price renders (the stronger B2-B behavior).
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content
        assert "Quote & Market Summary unavailable." not in content
        assert f'ai-candidate-{candidate.id}' in content

    def test_unreviewed_v2_candidate_is_not_auto_included(self, client) -> None:
        """B2-B (acceptance 11 — no automatic V2 Working Quote
        inclusion; the F4 legacy-collection isolation preserved): an
        UNREVIEWED V2 candidate at the V1-compatible U2 SKU worst case
        (the shape the legacy auto-inclusion would render as quote
        evidence) is not auto-included anywhere — no legacy working-
        quote collection population, no rendered quote-evidence row —
        and it renders in the V2 awaiting-review section as a
        proposal only; the compact summary renders (the version-first
        dispatch) with zero review-derived rows."""
        obs_u2 = _sku_worst_case_observation()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_u2,),
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=False,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )
        assert candidate.v2_review_admission is not None
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        # No legacy population, no V2 auto-inclusion.
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []
        assert ctx["confirmed_count"] == 0
        assert ctx["v2_same_product_confirmed"] == []
        # The V2 awaiting-review surface carries the candidate.
        awaiting = ctx["v2_same_product_awaiting"]
        assert len(awaiting) == 1
        assert awaiting[0].candidate_id == str(candidate.id)
        # No auto-included quote row of any kind.
        assert "AI High — Not human verified" not in content
        assert "Human Confirmed" not in content
        assert "Quote & Market Summary unavailable." not in content
        assert f'ai-candidate-{candidate.id}' in content

    def test_suspected_variant_confirmed_v2_candidate_renders_the_variant_offers(
        self, client
    ) -> None:
        """B2-B replacement (the F4 legacy-collection isolation is
        preserved; the temporary unavailable presentation is replaced
        by the separate labeled Variant Offers block): a CONFIRMED V2
        SUSPECTED_VARIANT candidate (human review decision only —
        never identity) is isolated from the legacy presentation the
        same way — no price authority of any kind — and renders ONLY
        in the separate Variant Offers block with its explicit
        label, the published price as recorded, and the explicit
        sales-unit state."""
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
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        # Zero legacy population, zero same-product authority.
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []
        assert ctx["confirmed_count"] == 0
        assert "<h2>Reviewed price</h2>" not in content
        assert "Human Confirmed" not in content
        # The separate labeled variant offer (the strengthened
        # behavior).
        offers = ctx["variant_offers"]
        assert len(offers) == 1
        assert offers[0].label == "Suspected variant — pending verification"
        assert offers[0].price == "USD 1500"
        assert offers[0].sales_unit_display == "Sales unit unknown — not normalized"
        assert "Variant Offers" in content
        assert "Suspected variant — pending verification" in content
        # The confirmed variant review card renders with its truthful
        # note (comparison evidence only).
        v2_confirmed_variants = ctx["v2_variant_confirmed"]
        assert len(v2_confirmed_variants) == 1
        assert v2_confirmed_variants[0].candidate_id == str(candidate.id)
        assert "Variant Offers" in (v2_confirmed_variants[0].v2_price_note or "")

    def test_v1_first_candidate_with_out_of_band_v2_metadata_is_isolated(
        self, client
    ) -> None:
        """F4 + F2 (the mixed-policy row): a V1_FIRST run whose
        CONFIRMED V1-shaped candidate (every legacy V1 check passing)
        carries out-of-band non-NULL V2 admission metadata is isolated
        from the legacy presentation — a persisted CONFIRMED state is
        not proof of prior lawful service verification."""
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
        self._assert_isolated(client, run, candidate)
        # The compact summary renders (the persisted policy is
        # V1_FIRST — the replay does not fail closed) but carries no
        # human-confirmed row for the mixed-policy candidate.
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        assert "Quote & Market Summary unavailable." not in content
        assert "Human Confirmed" not in content

    def test_unknown_persisted_policy_fails_closed_on_the_live_report(
        self, client
    ) -> None:
        """F4 + F2: an UNKNOWN persisted policy (out-of-band raw write)
        fails closed on the live report — no Reviewed Price authority,
        the compact summary fails closed, and every candidate is
        isolated from the legacy presentation collections."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        run.refresh_from_db()
        self._assert_isolated(client, run, candidate)
        content = self._get(client, run).content.decode("utf-8")
        assert "Quote & Market Summary unavailable." in content

    def test_v1_u1_worst_case_candidate_still_renders_legacy_quote_evidence(
        self, client
    ) -> None:
        """F4 control (legitimate V1, CONFIRMED): the V1-compatible U1
        worst case with a CONFIRMED NULL-metadata candidate renders the
        legacy Reviewed Price authority AND the legacy quote-evidence
        presentation (the historical V1 behavior is preserved)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            create_v1_candidate=True,
            confirm=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission is None
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        assert len(ctx["ai_working_quote_candidates"]) == 1
        assert ctx["ai_working_quote_candidates"][0].candidate_id == str(
            candidate.id
        )
        assert ctx["confirmed_count"] == 1
        assert "AI-assisted quote evidence" in content
        assert "<h2>Reviewed price</h2>" in content
        assert f'ai-candidate-{candidate.id}' in content

    def test_v1_u2_worst_case_unreviewed_candidate_still_auto_includes(
        self, client
    ) -> None:
        """F4 control (legitimate V1, AUTO_INCLUDE_UNVERIFIED): the
        V1-compatible U2 SKU worst case (HIGH + exact target SKU + no
        conflicts) with an UNREVIEWED NULL-metadata candidate is still
        auto-included in the legacy working-quote presentation (the
        historical V1 behavior is preserved)."""
        obs_u2 = _sku_worst_case_observation()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            observations=(obs_u2,),
            create_v1_candidate=False,
            confirm=False,
        )
        # The matching V1-shaped candidate (the SKU_FIELD evidence
        # source the assessment carries — the helper's TITLE_TEXT
        # default is for the U1 shape).
        candidate = AiAssistedReviewCandidate.objects.create(
            run=run,
            assessment_index=0,
            source_url=obs_u2.source_url,
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title=obs_u2.product_title or "",
            candidate_mpn_field=obs_u2.manufacturer_part_number_text or "",
            candidate_sku=obs_u2.sku_text or "",
            evidence_source="SKU_FIELD",
            semantic_confidence="HIGH",
            semantic_reason_code="",
            semantic_matched_attributes=[],
            semantic_conflicting_attributes=[],
            actual_provider="amax",
            actual_model="qwen3.8-27b",
            prompt_version="1.0",
        )
        assert candidate.v2_review_admission is None
        response = self._get(client, run)
        content = response.content.decode("utf-8")
        ctx = response.context
        assert len(ctx["ai_working_quote_candidates"]) == 1
        assert ctx["ai_working_quote_candidates"][0].candidate_id == str(
            candidate.id
        )
        assert ctx["ai_working_quote_candidates"][0].working_quote_disposition == (
            "AUTO_INCLUDE_UNVERIFIED"
        )
        assert "AI-assisted quote evidence" in content
        assert "<h2>Reviewed price</h2>" not in content
        assert f'ai-candidate-{candidate.id}' in content


# ===========================================================================
# B2-B: every admitted state (U1-U5) becomes reviewable, and a properly
# confirmed SAME_PRODUCT candidate contributes through the versioned
# boundary (acceptances 2 / 3 / 5 + the truthful price-eligibility
# distinction)
# ===========================================================================


class TestAllAdmittedStatesContributeAfterConfirmation:
    """The existing V1 assessment eligibility checks in the Web review
    handler must not incorrectly block legitimate U4 / U5 V2
    candidates (U2 / U3 are the in-FU3B-triple states — the version-
    first dispatch sends them through the same V2 boundary, never the
    legacy v1 derivation, even though their assessments would satisfy
    the frozen V1 predicate)."""

    def _confirm_and_report(self, client, run, candidate):
        response = client.post(
            reverse(
                "research-review",
                kwargs={"run_id": run.id, "candidate_id": candidate.id},
            ),
            {"action": "confirm"},
        )
        assert response.status_code == 302
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        report = client.get(_detail_url(run))
        assert report.status_code == 200
        return report.content.decode("utf-8"), report.context

    def test_u2_sku_candidate_confirmed_contributes_verified_price(self, client) -> None:
        """B2-B (acceptance 2): a U2 SKU-based SAME_PRODUCT
        confirmation (the in-FU3B-triple shape — the version-first
        dispatch still routes it through the V2 boundary, never the
        legacy v1 derivation) contributes the verified price after the
        actual Web confirm POST."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(_sku_worst_case_observation(),),
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["admission_provenance"] == "U2_SKU_ONLY"
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_SAME_PRODUCT"
        )
        content, ctx = self._confirm_and_report(client, run, candidate)
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content
        assert "1 human-confirmed AI-assisted listing" in " ".join(content.split())
        # No legacy population (the V2 surface is separate — N3).
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []

    def test_u3_partial_boundary_candidate_confirmed_contributes_verified_price(
        self, client
    ) -> None:
        """B2-B (acceptance 3): a U3 partial-MPN SAME_PRODUCT
        confirmation (frozen 3C PARTIAL boundary overlap — inside the
        FU3B triple; the version-first dispatch routes it through the
        V2 boundary) contributes the verified price after the actual
        Web confirm POST."""
        obs_u3 = _observation(manufacturer_part_number_text="MZ")
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_u3,),
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["admission_provenance"] == (
            "U3_PARTIAL_BOUNDARY"
        )
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_SAME_PRODUCT"
        )
        content, _ctx = self._confirm_and_report(client, run, candidate)
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content

    def test_u5_in_shape_near_miss_match_confirmed_contributes_verified_price(
        self, client
    ) -> None:
        """B2-B (acceptance 5): a U5 in-shape near-miss MATCH (outside
        the FU3B triple — the new access this workflow exists to
        give) becomes a reviewable SAME_PRODUCT candidate and
        contributes the verified price after the actual Web confirm
        POST."""
        obs_u5 = _observation(manufacturer_part_number_text="MZ-QL23T800B")
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_u5,),
            v2_response=_v2_response(
                matched_attributes=[
                    {"dimension": "CAPACITY", "detail": "3.84TB"},
                ]
            ),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["admission_provenance"] == (
            "U5_NEAR_MISS_MPN"
        )
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_SAME_PRODUCT"
        )
        content, _ctx = self._confirm_and_report(client, run, candidate)
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content

    def test_a_confirmed_candidate_without_price_evidence_is_excluded_truthfully(
        self, client
    ) -> None:
        """B2-B (acceptance 23 — missing price evidence stays excluded
        even after legitimate confirmation; the human review state vs
        price-contributing eligibility distinction is displayed, never
        overclaimed): a CONFIRMED U1 candidate whose persisted listing
        carries no price is authorized (the confirmation verifies) but
        excluded from the Reviewed Price with its truthful bounded
        reason — no Reviewed Price block, no quote row on the replay,
        the candidate card states the exclusion."""
        obs_noprice = _observation(
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text=None,
            currency_text=None,
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs_noprice,),
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_SAME_PRODUCT"
        )
        content, _ctx = self._confirm_and_report(client, run, candidate)
        # The review state is a fact (confirmed) — the price authority
        # is not (no persisted price evidence): no price group is
        # rendered, and the section states the truthful bounded reason.
        assert "Reviewed comparable price group" not in content
        assert "No price groups are available" in content
        assert "not price-eligible for a reviewed price" in content
        assert "not price-eligible for the Reviewed Price" in content
        assert "no persisted price evidence" in content
        # The replay derives no human-confirmed row for it.
        from product_intelligence.execution.compact_quote_replay import (
            replay_compact_quote_projection,
        )

        result = replay_compact_quote_projection(str(run.id))
        assert not [
            r for r in result.projection.rows
            if r.source_type == "HUMAN_CONFIRMED"
        ]
        assert result.variant_offers == ()

# ===========================================================================
# B2-B-FU1 F2 — the incomplete variant commercial evidence (live report,
# real DB): the normalizer legitimately supports a price without a
# currency and a currency without a valid numeric price; the live report
# does not crash on a confirmed suspected variant carrying either shape
# and renders the recorded channel truthfully (no fabricated pair), with
# the snapshot instant labeled as the snapshot's recorded instant —
# never as the webpage retrieval time.
# ===========================================================================


def _variant_response() -> str:
    return _v2_response(
        conflicting_attributes=[
            {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
        ],
        conflict_classes=["REVISION_OR_SUFFIX"],
    )


class TestVariantIncompleteCommercialEvidence:
    def _confirm_variant_and_report(
        self, client, run, candidate
    ):
        response = client.post(
            reverse(
                "research-review",
                kwargs={"run_id": run.id, "candidate_id": candidate.id},
            ),
            {"action": "confirm"},
        )
        assert response.status_code == 302
        candidate.refresh_from_db()
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
        )
        report = client.get(_detail_url(run))
        assert report.status_code == 200
        return report.content.decode("utf-8"), report.context

    def test_a_confirmed_variant_with_a_price_and_no_currency_does_not_crash_the_report(
        self, client
    ) -> None:
        """The reproduced F2 shape (real persisted CONFIRMED
        suspected-variant candidate): the published price is recorded
        with NO currency. The live report renders (200 — no crash),
        the variant offer block shows the recorded amount with the
        missing currency explicitly labeled (no fabricated currency,
        no normalized unit price), the snapshot instant is labeled as
        the snapshot's recorded instant (never 'Retrieved' as webpage
        retrieval time), and the variant contributes nothing to
        same-product pricing."""
        obs = _observation(
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            currency_text=None,
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs,),
            v2_response=_variant_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        content, ctx = self._confirm_variant_and_report(
            client, run, candidate
        )
        # The live report does not crash and renders the separate
        # labeled Variant Offers block.
        assert "Variant Offers" in content
        variant_section = content.split('<section id="variant-offers">')[1].split(
            "</section>"
        )[0]
        offers = ctx["variant_offers"]
        assert len(offers) == 1
        offer = offers[0]
        # The independently recorded channels, truthfully: the amount
        # is preserved, the missing currency is explicitly labeled —
        # never fabricated.
        assert offer.price == "1500 (currency not recorded)"
        assert offer.currency is None
        assert "1500 (currency not recorded)" in variant_section
        # No fabricated / mislabeled timestamp: the snapshot's
        # publication instant is carried under its accurate name, and
        # the variant section never labels it as the webpage retrieval
        # time ('Retrieved').
        assert offer.snapshot_published_at is not None
        assert "Price snapshot recorded" in variant_section
        assert "<dt>Retrieved</dt>" not in variant_section
        # Zero same-product contribution (the frozen invariant).
        assert ctx["ai_working_quote_candidates"] == []
        assert ctx["ai_evidence_only_candidates"] == []
        assert ctx["confirmed_count"] == 0
        assert "<h2>Reviewed price</h2>" not in content
        assert "Human Confirmed" not in content

    def test_a_confirmed_variant_with_a_currency_and_no_valid_price_does_not_crash_the_report(
        self, client
    ) -> None:
        """The independently missing amount: the published currency is
        recorded but the price text is not a valid numeric amount. The
        live report renders (200 — no crash) and the variant offer
        block shows the recorded currency with the missing amount
        explicitly labeled (no fabricated amount)."""
        obs = _observation(
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="on request",
            currency_text="USD",
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(obs,),
            v2_response=_variant_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission["advisory_class"] == (
            "V2_ADVISORY_VARIANT_SUSPECTED"
        )
        content, ctx = self._confirm_variant_and_report(
            client, run, candidate
        )
        assert "Variant Offers" in content
        offers = ctx["variant_offers"]
        assert len(offers) == 1
        offer = offers[0]
        assert offer.price == "USD (amount not recorded)"
        assert offer.currency == "USD"
        assert offer.snapshot_published_at is not None
        assert "Price snapshot recorded" in content
        # Zero same-product contribution (the frozen invariant).
        assert ctx["confirmed_count"] == 0
        assert "<h2>Reviewed price</h2>" not in content
        assert "Human Confirmed" not in content

# ===========================================================================
# B2-B-FU1 F1 — the calculation inputs are the verified persisted
# snapshot inputs (live report surface): the view hands its own freshly
# loaded snapshot into the trusted partition service, which proves the
# COMPLETE EQUIVALENCE (row identity, raw payload, decoded result
# equality, request identity) or fails the whole V2 price surface
# closed — a stale / foreign consumer decode never drives a mixed
# calculation and never 500s the report.
# ===========================================================================


class TestLiveReportConsumerSnapshotEquivalence:
    def test_the_report_uses_the_verified_snapshot_input(self, client) -> None:
        """Positive: the live report over a confirmed SAME_PRODUCT V2
        candidate renders the verified Reviewed Price (the partition's
        verified persisted snapshot input — the view's own load is
        proven completely equivalent to it)."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "<h2>Reviewed price</h2>" in content
        assert "contributing to the Reviewed Price" in content

    def test_a_stale_consumer_decode_fails_the_v2_price_surface_closed(
        self, client
    ) -> None:
        """The demonstrated F1 defect, closed on the live surface: the
        view's OWN decode is a stale / foreign one (same request,
        different assessment price) while the trusted service's
        verified load is the persisted row. The report still renders
        (200 — never a 500), but the V2 price surface fails closed:
        no Reviewed Price section, no variant offer, no verified
        price contribution — the calculation is never run over the
        unverified input."""
        from unittest.mock import patch

        from product_intelligence.research import (
            aggregate_listing_prices,
            assess_listing_identity,
            normalize_listing_observation,
        )

        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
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
        assert stale_result.request == run.to_research_request()
        with patch(
            "product_intelligence.web.views.decode_price_aggregation_result",
            return_value=stale_result,
        ):
            response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        ctx = response.context
        # The V2 price surface failed closed (the view's own load was
        # proven non-equivalent to the verified persisted row).
        assert "<h2>Reviewed price</h2>" not in content
        assert ctx["variant_offers"] == []
        assert ctx["confirmed_count"] == 0
        # No verified price contribution is presented anywhere the V2
        # surface owns (the compact quote summary is the replay
        # boundary's own verified load — the view's stale decode never
        # drives it).
        assert "contributing to the Reviewed Price" not in content
