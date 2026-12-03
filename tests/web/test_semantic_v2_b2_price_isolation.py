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
