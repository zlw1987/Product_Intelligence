"""PRODUCT-INTEL.SEMANTIC-V2-B2-A — live-report price isolation
(contract section 4.7 — the policy-isolation guard; mandatory negative
check N3's live-report surface):

A V2 CONFIRMED row must not reach the legacy Reviewed Price authority
path on the live web report. The three read surfaces (live report,
authorized/vendor replay, public replay) are the price-authority
surfaces; the vendor / public replay isolation is pinned in
tests/execution/test_semantic_v2_b2_price_isolation.py. Here: the live
report of an EXPLICITLY CONSTRUCTED V2_PRIMARY run (with a CONFIRMED
V2 candidate at a FU3B-ELIGIBLE U1 index — the worst case where every
legacy guard would pass) renders the persisted, non-price-authorizing
unavailable state: the frozen v1 confirmed-index derivation is NOT
invoked, the Reviewed Price block is absent, and the compact-quote
summary fails closed (the replay guard) rather than falling through
into the legacy derivation. Historical V1 paths remain unchanged
(byte-identical control).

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


# ===========================================================================
# 25. Zero V2 confirmed-row leakage into legacy live-report pricing
# ===========================================================================


class TestLiveReportV2Isolation:
    def test_confirmed_v2_candidate_never_reaches_reviewed_price(
        self, client
    ) -> None:
        """Acceptance 25: the live report of a V2_PRIMARY run with a
        CONFIRMED V2 SAME_PRODUCT candidate at the FU3B-eligible worst-
        case index — the frozen v1 confirmed-index derivation is NOT
        invoked (the policy-isolation guard), the Reviewed Price block
        is explicitly unavailable, and no HUMAN_CONFIRMED entry for the
        candidate exists."""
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
        # The Reviewed Price block is absent (zero HUMAN_CONFIRMED
        # overlay — the guard refused the legacy derivation).
        assert "<h2>Reviewed price</h2>" not in content
        assert "human-confirmed" not in content.lower()
        # The persisted listing's price appears ONLY as Machine Price
        # evidence if it is deterministic — it is not (U1 is REJECTED);
        # the point is the reviewed section's absence.

    def test_the_compact_quote_summary_fails_closed(self, client) -> None:
        """The compact-quote summary of the same V2_PRIMARY run fails
        closed (the replay policy-isolation guard) — the explicitly
        non-price-authorizing unavailable state, never a legacy row."""
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
            confirm=True,
        )
        response = client.get(_detail_url(run))
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Quote & Market Summary unavailable." in content
        # No human-confirmed quote row of any kind is rendered.
        assert "Human Confirmed" not in content

    def test_confirmed_v2_variant_candidate_also_leaks_nothing(self, client) -> None:
        """A CONFIRMED V2 SUSPECTED_VARIANT candidate (human review
        decision only — never identity) leaks nothing into the legacy
        live-report pricing either."""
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
        assert "<h2>Reviewed price</h2>" not in content
        assert "human-confirmed" not in content.lower()
        assert "Quote & Market Summary unavailable." in content


# ===========================================================================
# 28. Existing V1 review / pricing / report contracts preserved
# ===========================================================================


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

    def test_the_web_review_post_cannot_bypass_the_service_guard(self, client) -> None:
        """The web 8-step review-POST validation is preserved as a
        supplementary fail-closed pre-filter (unchanged in strength):
        a U4-shaped V2 candidate (outside the FU3B triple — the V1
        binding fails) is refused by the web pre-filter with NO state
        change; the service path (the direct-service tests) is the
        authorized route and enforces the identical policy-first guard.
        """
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
        # The supplementary pre-filter refused (no state change).
        assert (
            candidate.review_state
            == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
        )

    def test_the_web_review_post_over_a_u1_v2_candidate_reaches_the_service_guard(
        self, client
    ) -> None:
        """The U1 worst-case V2 candidate passes the supplementary web
        pre-filter (the V1 binding is valid there) and reaches the
        service — where the policy-first guard performs the mandatory
        V2 re-verification and the confirmation succeeds. The web
        checks supplement; they do not replace the service guard (N1).
        """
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
        # And the live report still leaks nothing (the isolation guard
        # is policy-based, not state-based).
        report = client.get(_detail_url(run))
        assert report.status_code == 200
        assert "<h2>Reviewed price</h2>" not in report.content.decode("utf-8")


# ===========================================================================
# SEMANTIC-V2-B2-A-FU1 F4 — legacy Web Working Quote presentation
# isolation (V2 candidates never populate the legacy price-authorizing
# presentation collections; they render only as explicitly
# non-price-authorizing evidence in the unavailable state)
# ===========================================================================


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


class TestF4LegacyWorkingQuotePresentationIsolation:
    """F4: the live report must not process V2 candidates through the
    legacy V1 binding and Working Quote disposition path. The actual
    rendered content AND the presentation / context collections are
    asserted (ai_working_quote_candidates, ai_evidence_only_candidates,
    the confirmed-count / Reviewed Price authority, and the compact
    quote reconciliation)."""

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

    def test_confirmed_v2_candidate_populates_no_legacy_price_collections(
        self, client
    ) -> None:
        """F4 (CONFIRMED path): a CONFIRMED V2 candidate at the FU3B-
        eligible U1 worst case (the shape where EVERY legacy guard
        would pass) populates no legacy price-authorizing presentation
        collection and renders only as the unavailable state."""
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
        self._assert_isolated(client, run, candidate)
        # The compact summary fails closed (the replay policy-isolation
        # guard — the pre-FU2 behavior, preserved).
        content = self._get(client, run).content.decode("utf-8")
        assert "Quote & Market Summary unavailable." in content

    def test_unreviewed_v2_candidate_is_not_auto_included(self, client) -> None:
        """F4 (AUTO_INCLUDE_UNVERIFIED path): an UNREVIEWED V2 candidate
        at the V1-compatible U2 SKU worst case (the shape the legacy
        auto-inclusion would render as quote evidence) is not auto-
        included — no working-quote collection population, no rendered
        quote-evidence section."""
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
        self._assert_isolated(client, run, candidate)
        content = self._get(client, run).content.decode("utf-8")
        assert "Quote & Market Summary unavailable." in content

    def test_suspected_variant_confirmed_v2_candidate_is_isolated(
        self, client
    ) -> None:
        """F4: a CONFIRMED V2 SUSPECTED_VARIANT candidate (human review
        decision only — never identity) is isolated from the legacy
        presentation the same way (no price authority of any kind)."""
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
        self._assert_isolated(client, run, candidate)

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
