"""PRODUCT-INTEL.SEMANTIC-V2-F-FU2 — final evidence consistency and
display truthfulness (the SV2-F-FU1 independent-review findings F1 /
F2 / F3 / F4).

F1 — the B1 bound admission entry preserves its original V2-PERF-only
record gate and refusal precedence (the gate-side regressions live in
``tests/execution/test_semantic_v2_b1_persisted_evidence.py``); here
the LEGITIMATE legacy V2 display path: a legacy V2 ledger record is
verified for display under its own frozen V2 contract (read-side
verification only) while the B1 admission entry refuses the same row
at the gate — the two paths are separate.

F2 — the admission display binds to the SAME verified ledger evidence
the surface row displays: before any V2 ADMITTED disposition, the
trusted verifier's returned row / record are proven equivalent to the
surface's verified evidence (ledger identity, run / index binding,
payload digest, contract binding). Independently inconsistent ledger
evidence cannot produce an admitted surface state — no ADMITTED
disposition, no candidate link, no human-review state association, no
verified_admission_count contribution. The shared persisted-state
verifier is still the ONLY admission verification (no second
admission verifier, no new classifier call site, no new transaction
infrastructure).

F3 — the mixed-policy isolation is preserved and sharpened: the
legitimate V1_FIRST candidate (null V2 admission metadata) keeps its
evidence-only association; V1_FIRST + non-null V2 admission metadata
(out of contract, N2) and an uninterpretable persisted review engine
policy fail closed (no candidate association, no human-review state);
the raw persisted review-candidate count remains the separately
labeled population and invalid candidates never contribute to
verified V2 admissions.

F4 — truthful no-applicable and ineligible-candidate wording: no
historical semantic non-invocation claim anywhere (deterministic
ineligibility establishes that evaluation was NOT REQUIRED under the
applicable rules — it does not establish historical execution
facts); unexpected or unverified ledger evidence is disclosed
accurately (it could not be verified); explicit verified
NOT_EVALUATED records continue to establish recorded no-call facts.

ZERO new live model calls (FakeSemanticModelTransport recorded /
constructed responses only); ZERO production vendor calls;
disposable test database only (the suite's in-memory Django test DB).
"""

from __future__ import annotations

import copy
import json

import pytest

from django.test import Client

from product_intelligence.execution.semantic_decision_persistence import (
    admit_v2_review_from_persisted_run,
    persist_semantic_decision,
)
from product_intelligence.research import (
    AttemptOutcome,
    AttemptRole,
    SemanticDecisionAttempt,
    SemanticDecisionRecordV2,
    SemanticEvaluationStateV2,
    SemanticEvaluationV2,
    SemanticReasonCodeV2,
    V2Confidence,
    V2ReviewAdmissionError,
    V2SemanticDecision,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    derive_authority_tier,
    derive_identity_state_v2,
    derive_product_evidence_quality,
    derive_relationship_authority,
)
from product_intelligence.research.semantic_decision_codec import (
    SEMANTIC_DECISION_SCHEMA_VERSION,
    canonical_payload_digest,
    decode_semantic_decision_record,
    encode_semantic_decision_record,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2_PERF_CONTRACT_BINDING,
)
from product_intelligence.runs import derive_semantic_evaluation_surface
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchRun,
    SemanticDecisionRecord as SemanticDecisionRecordRow,
)
from product_intelligence.web.presentation import (
    DETERMINISTIC_STATE_DISPLAY,
    SURFACE_STATE_DISPLAY,
    build_semantic_evaluation_presentation,
)

# The construction mechanism of record (the existing isolated
# test-construction path — single-sourced with the SV2-F / FU1
# suites, never duplicated).
from tests.web.test_semantic_v2_f_review_surface import (
    OBS_EXACT,
    OBS_U1,
    REQUEST,
    _attach_coherent_v2_metadata,
    _build_run,
    _decode_assessments,
    _get,
    _observation,
    _section,
    _v2_response,
)
from tests.web.test_semantic_v2_f_fu1_surface_binding import _row

# ---------------------------------------------------------------------------
# Fixtures (the same isolation as the SV2-F / FU1 suites)
# ---------------------------------------------------------------------------


@pytest.fixture
def client() -> Client:
    return Client()


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    AiAssistedReviewCandidate.objects.all().delete()
    SemanticDecisionRecordRow.objects.all().delete()
    ResearchRun.objects.all().delete()


def _surface(run: ResearchRun):
    return derive_semantic_evaluation_surface(run)


def _legacy_v2_artifact(run: ResearchRun, assessment, index: int) -> object:
    """A COHERENT legacy V2 record (the earlier frozen V2 contract
    family) bound to (run, index) — built from the run's own persisted
    facts (the same construction the execution-suite gate tests use)."""
    context = derive_identity_state_v2(assessment)
    profile = build_v2_product_evidence_profile(
        observation=assessment.normalized_listing.observation,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )
    case = build_semantic_match_case_v2(
        case_id="sv2ffu2-legacy-v2",
        request=run.to_research_request(),
        assessment=assessment,
        context=context,
        product_evidence=profile,
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )
    evaluation = SemanticEvaluationV2.evaluated(
        V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
    )
    tier = derive_authority_tier(
        context, evaluation, case.context_provenances, profile
    )
    return SemanticDecisionRecordV2.build(
        run_id=str(run.id),
        assessment_index=index,
        source_url=case.candidate_source_url,
        case=case,
        evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        decision=V2SemanticDecision.MATCH,
        confidence=V2Confidence.HIGH,
        reason_code=SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES,
        conflict_classes=frozenset(),
        matched_attributes=(),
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
        evaluation_finished_at="2026-02-10T12:00:03Z",
        product_evidence_quality=derive_product_evidence_quality(
            profile, frozenset()
        ),
        relationship_authority=derive_relationship_authority(
            context, frozenset()
        ),
        authority_tier=tier.tier,
        fired_rules=tier.fired_rules,
    )


def _persist_legacy_v2_row(
    run: ResearchRun, index: int
) -> SemanticDecisionRecordRow:
    """Persist a coherent legacy V2 record through the trusted write
    path (the registered V2 adapter — a real writer of the earlier
    contract family)."""
    assessment = _decode_assessments(run)[index]
    artifact = _legacy_v2_artifact(run, assessment, index)
    return persist_semantic_decision(run, artifact)


def _foreign_row_at(run: ResearchRun, index: int) -> None:
    """An out-of-band foreign (internally consistent, unbound) V2-PERF
    ledger row at (run, index) — the recorded unexpected-evidence
    mechanism of the FU1 suite (a valid row of a helper run,
    re-addressed, both digests recomputed)."""
    from product_intelligence.research import canonical_sha256

    helper_run = _build_run(
        policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        observations=(OBS_U1,),
        v2_response=_v2_response(),
    )
    source_row = _row(helper_run, 0)
    payload = json.loads(json.dumps(source_row.payload))
    payload["binding"]["run_id"] = str(run.id)
    payload["binding"]["assessment_index"] = index
    payload["binding"]["source_url"] = (
        _decode_assessments(run)[index].normalized_listing.observation
        .source_url
    )
    payload["integrity"]["input_digest"] = canonical_sha256(
        {
            "binding": payload["binding"],
            "contract": payload["contract"],
            "case": payload["case"],
        }
    )
    SemanticDecisionRecordRow.objects.create(
        run=run,
        assessment_index=index,
        schema_version=source_row.schema_version,
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _admitted_setup() -> ResearchRun:
    """The legitimate admitted same-product shape (the F2 positive
    control base): a V2_PRIMARY run, a verified V2-PERF row, and the
    producer-minted candidate (coherent immutable metadata)."""
    return _build_run(
        policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
        v2_response=_v2_response(),
        create_v2_candidate=True,
    )


def _swapped_verifier(monkeypatch: pytest.MonkeyPatch, *, row=None, record=None):
    """The shared trusted verifier, wrapped so its RETURNED evidence is
    the independently loaded (inconsistent) evidence under test — the
    surface's explicit F2 equivalence check (not the verifier's own
    checks) is what must fail closed. The verifier itself is untouched
    (still the ONLY admission verification)."""
    import product_intelligence.runs.semantic_v2_review_surface as surface

    real = surface.verify_v2_confirmation_persisted_state

    def wrapper(*args, **kwargs):
        admission, assessment, rec, rw = real(*args, **kwargs)
        return (
            admission,
            assessment,
            record if record is not None else rec,
            row if row is not None else rw,
        )

    monkeypatch.setattr(surface, "verify_v2_confirmation_persisted_state", wrapper)


# ===========================================================================
# F1 — the legitimate legacy V2 display path (read-side verification
# under the record's own frozen contract; the B1 admission path
# refuses the same row at the gate)
# ===========================================================================


class TestF1LegacyV2DisplayPath:
    def test_legacy_v2_record_verifies_for_display_under_its_own_contract(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            observations=(OBS_U1,),
            v2_response=None,
        )
        # The earlier contract family's row (a real registered writer),
        # coherent with the current assessment.
        _persist_legacy_v2_row(run, 0)
        s = _surface(run)
        row = s.rows[0]
        # Verified for display under its own frozen V2 contract (the
        # shared read-side rule — the display's legitimate legacy
        # verification path).
        assert row.record_state == "VERIFIED_V2"
        assert row.evaluation_state == "EVALUATED"
        assert row.decision == "MATCH"
        assert s.verified_v2_row_count == 1
        assert s.match_count == 1
        assert s.eligible_candidate_count == 1
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "possible same product (model proposal)" in section
        # Display-only (the V1_FIRST policy label) — no admission
        # claim of any kind from the legacy evidence.
        assert "display evidence only" in section
        assert "admitted to human review" not in section
        # The same row is refused by the B1 bound admission entry at
        # the V2-PERF-only gate — legacy V2 never enters the V2-PERF
        # admission classification path (the display and admission
        # paths are separate).
        with pytest.raises(
            V2ReviewAdmissionError, match="must be the decoded V2-PERF record"
        ):
            admit_v2_review_from_persisted_run(run, 0)


# ===========================================================================
# F2 — the admission display binds to the same verified ledger
# evidence the surface row displays
# ===========================================================================


class TestF2AdmissionBindsDisplayedEvidence:
    def test_candidate_metadata_naming_a_different_ledger_row_fails_closed(
        self, client
    ) -> None:
        # Independently inconsistent ledger evidence (DB-level): the
        # candidate at index 0 carries coherent admission metadata
        # naming the row at index 1 — a different ledger identity than
        # the displayed evidence of its own row. No admitted surface
        # state can come from it.
        observations = (
            _observation(
                url="https://e.com/a",
                product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            ),
            _observation(
                url="https://e.com/b",
                product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            ),
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidates = list(
            AiAssistedReviewCandidate.objects.filter(run=run).order_by(
                "assessment_index"
            )
        )
        row_1 = _row(run, 1)
        candidate_0 = candidates[0]
        from product_intelligence.research import (
            V2_REVIEW_ADMISSION_CONTRACT,
            V2AdvisoryClass,
            UncertainSubstateV2,
        )
        from product_intelligence.research.semantic_v2_review_admission import (
            V2ReviewAdmissionRecord,
            encode_v2_review_admission_record,
        )
        from product_intelligence.research import (
            CandidateSalesUnitEvidenceV2,
            PackagingEvidenceStateV2,
        )

        # The metadata names ROW 1 (coherent with row 1's identity) —
        # independently consistent evidence for a DIFFERENT ledger row
        # than the one displayed at index 0.
        metadata = encode_v2_review_admission_record(
            V2ReviewAdmissionRecord(
                contract_version=V2_REVIEW_ADMISSION_CONTRACT,
                advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
                admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
                ledger_row_id=str(row_1.id),
                ledger_payload_digest=row_1.payload_digest,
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
        AiAssistedReviewCandidate.objects.filter(pk=candidate_0.pk).update(
            v2_review_admission=metadata
        )
        s = _surface(run)
        # Index 0: no ADMITTED disposition over independently
        # inconsistent ledger evidence — no candidate link, no review
        # state association, no verified admission contribution.
        row_0 = s.rows[0]
        assert row_0.record_state == "VERIFIED_V2"  # the display holds
        assert row_0.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row_0.candidate_id is None
        assert row_0.review_state is None
        # Index 1: its OWN coherent candidate still verifies (the
        # defect is bounded to the inconsistent metadata).
        row_1_surface = s.rows[1]
        assert row_1_surface.admission_disposition == "ADMITTED_SAME_PRODUCT"
        assert s.verified_admission_count == 1
        assert s.review_candidate_count == 2  # the separate population
        section = _section(_get(client, run).content.decode("utf-8"))
        # Exactly one admitted claim (index 1's own evidence) ...
        assert section.count("admitted to human review") == 1
        # ... and no candidate link from index 0's row.
        assert f"#ai-candidate-{candidate_0.id}" not in section

    def test_verifier_row_identity_mismatch_fails_closed(
        self, client, monkeypatch
    ) -> None:
        # The explicit F2 equivalence pin: the trusted verifier's
        # RETURNED row is not the surface's verified evidence (a
        # separately loaded row of a different run) — no ADMITTED
        # disposition (pre-FU2 the surface never compared the two).
        run = _admitted_setup()
        helper_run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        foreign_row = _row(helper_run, 0)
        assert str(foreign_row.id) != str(_row(run, 0).id)
        _swapped_verifier(monkeypatch, row=foreign_row)
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section

    def test_verifier_row_digest_mismatch_fails_closed(
        self, client, monkeypatch
    ) -> None:
        # The verifier's returned row carries a different payload
        # digest than the displayed evidence — independently loaded
        # evidence is not equivalent to the displayed evidence.
        run = _admitted_setup()
        real_row = _row(run, 0)
        swapped_row = copy.copy(real_row)
        swapped_row.payload_digest = "f" * 64
        _swapped_verifier(monkeypatch, row=swapped_row)
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section

    def test_verifier_record_contract_binding_mismatch_fails_closed(
        self, client, monkeypatch
    ) -> None:
        # The verifier's returned record carries a different contract
        # binding than the displayed (verified V2-PERF) evidence — a
        # legacy V2 record (the earlier frozen contract family) as the
        # independently loaded admission evidence: the necessary
        # contract binding does not agree.
        run = _admitted_setup()
        assessment = _decode_assessments(run)[0]
        legacy_record = _legacy_v2_artifact(run, assessment, 0)
        assert isinstance(legacy_record, SemanticDecisionRecordV2)
        _swapped_verifier(monkeypatch, record=legacy_record)
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section

    def test_equivalent_evidence_still_yields_the_admitted_disposition(
        self, client
    ) -> None:
        # Positive control: the verifier's returned evidence IS the
        # surface's verified evidence (identity, run / index, digest,
        # contract binding) — the admitted disposition holds (the F2
        # check does not over-refuse the legitimate path).
        run = _admitted_setup()
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "ADMITTED_SAME_PRODUCT"
        assert row.candidate_id == str(
            AiAssistedReviewCandidate.objects.get(run=run).id
        )
        assert row.review_state == "UNREVIEWED"
        assert s.verified_admission_count == 1
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "Review admission:</strong> admitted to human review as a "
            "same-product proposal" in section
        )


# ===========================================================================
# F3 — the mixed-policy isolation (legitimate V1_FIRST preserved; the
# out-of-contract combinations fail closed)
# ===========================================================================


class TestF3MixedPolicyIsolation:
    def test_v1_first_legitimate_candidate_preserves_evidence_only_association(
        self, client
    ) -> None:
        # The legitimate V1_FIRST case (the V1 engine's persisted
        # review proposal — NULL V2 admission metadata): the
        # evidence-only candidate association is preserved (never a
        # V2 admission).
        from tests.web.test_semantic_v2_f_fu1_surface_binding import (
            _v1_candidate,
        )

        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
        )
        candidate = _v1_candidate(run, 0)
        assert candidate.v2_review_admission is None
        s = _surface(run)
        row = s.rows[0]
        assert row.admission_disposition == "EVIDENCE_ONLY"
        assert row.candidate_id == str(candidate.id)
        assert row.review_state == "UNREVIEWED"
        assert s.review_candidate_count == 1
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "display evidence only" in section
        assert "admitted to human review" not in section
        assert f"#ai-candidate-{candidate.id}" in section

    def test_v1_first_candidate_with_non_null_v2_metadata_fails_closed(
        self, client
    ) -> None:
        # Out of contract (N2): V1_FIRST + non-null V2 admission
        # metadata (the out-of-band mixed-policy candidate of
        # record). Fail closed — no unverified candidate association,
        # no human-review state, no admission claim; the raw persisted
        # candidate remains the separately labeled population and
        # never contributes to verified V2 admissions.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        assert candidate.v2_review_admission is None
        _attach_coherent_v2_metadata(candidate)
        candidate.refresh_from_db()
        assert candidate.v2_review_admission is not None
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"  # the ledger holds
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.review_candidate_count == 1  # separate population
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert f"#ai-candidate-{candidate.id}" not in section

    def test_uninterpretable_policy_fails_closed_without_candidate(
        self, client
    ) -> None:
        # An uninterpretable persisted review engine policy: fail
        # closed — no disposition of any kind (the policy cannot be
        # read as the verified display-only wiring), no admission or
        # refusal claimed.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
        )
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        s = _surface(run)
        assert s.policy == "UNVERIFIABLE"
        row = s.rows[0]
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "not interpretable" in section
        assert "admitted to human review" not in section

    def test_uninterpretable_policy_fails_closed_with_candidate(
        self, client
    ) -> None:
        # Uninterpretable policy + a persisted candidate: the
        # candidate association is NOT established (no human-review
        # state, no link, no admission claim of any kind).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        ResearchRun.objects.filter(pk=run.pk).update(
            review_engine_policy="V2_SECONDARY"
        )
        s = _surface(run)
        row = s.rows[0]
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.review_candidate_count == 1
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert f"#ai-candidate-{candidate.id}" not in section


# ===========================================================================
# F4 — truthful no-applicable and ineligible-candidate wording (no
# historical execution claim without verified evidence; unexpected
# evidence disclosed accurately)
# ===========================================================================


class TestF4TruthfulWording:
    def test_no_applicable_summary_makes_no_historical_execution_claim(
        self, client
    ) -> None:
        # Clean no-applicable state (zero eligible candidates, zero
        # ledger rows): the summary states that evaluation was not
        # REQUIRED under the applicable rules — and makes no claim
        # about historical execution of any kind.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_EXACT,),
            v2_response=None,
        )
        s = _surface(run)
        assert s.overall_state == "NO_APPLICABLE_CANDIDATES"
        assert s.recorded_row_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "No candidate in this run required semantic evaluation"
            in section
        )
        assert "was not invoked" not in section.lower()
        assert "not invoked" not in section.lower()
        # The semantic section never renders the word the vendor-refresh
        # zero-knowledge contract forbids page-wide (the DENIED
        # connection must not learn the historical-quote concept from
        # any section of the report).
        assert "historical" not in section.lower()
        assert (
            "does not establish that semantic execution never happened"
            in section
        )
        # No unexpected recorded evidence -> no verification-failure
        # disclosure in the summary.
        assert (
            "could not be verified as applicable semantic evaluation "
            "evidence" not in section
        )

    def test_no_applicable_summary_discloses_unverifiable_recorded_evidence(
        self, client
    ) -> None:
        # No-applicable state + an unexpected (foreign) ledger row:
        # the summary discloses accurately that the recorded evidence
        # could not be verified (never swallowed, never a decision,
        # never a historical execution claim).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_EXACT,),
            v2_response=None,
        )
        _foreign_row_at(run, 0)
        s = _surface(run)
        assert s.overall_state == "NO_APPLICABLE_CANDIDATES"
        assert s.unverified_row_count == 1
        display = build_semantic_evaluation_presentation(s)
        assert (
            "could not be verified as applicable semantic evaluation "
            "evidence" in display.overall_state_label
        )
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "could not be verified as applicable semantic evaluation "
            "evidence" in section
        )
        assert "was not invoked" not in section.lower()
        assert "possible same product (model proposal)" not in section
        assert "Recorded evidence not verifiable (separately" in section

    def test_ineligible_source_notice_makes_no_execution_claim(
        self, client
    ) -> None:
        # Per-source ineligible assessment (no ledger row): the notice
        # states that no semantic evaluation was REQUIRED for this
        # source (the applicable-rules fact) — the old "Not
        # semantically evaluated" historical claim is gone, and no
        # verification-failure disclosure appears (there is no
        # recorded evidence).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_U1, OBS_EXACT),
            v2_response=_v2_response(),
        )
        s = _surface(run)
        assert s.rows[1].v2_eligible is False
        assert s.rows[1].record_state == "NONE"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "No semantic evaluation was required for this source"
            in section
        )
        assert "Not semantically evaluated" not in section
        assert "not semantically evaluated" not in section.lower()
        assert (
            "Recorded ledger evidence exists for this source"
            not in section
        )

    def test_ineligible_source_discloses_unverifiable_recorded_evidence(
        self, client
    ) -> None:
        # Per-source ineligible assessment WITH an unexpected (foreign)
        # ledger row: the recorded evidence is disclosed accurately
        # (it could not be verified as applicable semantic evaluation
        # evidence for this source) — never presented as an
        # evaluation of the source.
        observations = (OBS_U1, OBS_EXACT)
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(),
        )
        _foreign_row_at(run, 1)
        s = _surface(run)
        assert s.rows[1].v2_eligible is False
        assert s.rows[1].record_state == "UNVERIFIED"
        assert s.unverified_row_count == 1
        section = _section(_get(client, run).content.decode("utf-8"))
        normalized = " ".join(section.split())
        assert (
            "No semantic evaluation was required for this source"
            in section
        )
        assert (
            "Recorded ledger evidence exists for this source, but it "
            "could not be verified as applicable semantic evaluation "
            "evidence for this source" in normalized
        )
        # The foreign row never inflates the evaluated population.
        assert s.evaluated_count == 1
        assert s.match_count == 1

    def test_deterministic_conflict_labels_make_no_execution_claim(self) -> None:
        # The bounded deterministic-display vocabulary: the conflict
        # label states that no semantic evaluation was REQUIRED — it
        # does not assert actual non-execution (no verified evidence
        # establishes that).
        for label in (
            DETERMINISTIC_STATE_DISPLAY["DETERMINISTIC_CONFLICT"],
            SURFACE_STATE_DISPLAY["NO_APPLICABLE_CANDIDATES"],
        ):
            assert "not semantically evaluated" not in label.lower()
            assert "was not invoked" not in label.lower()
            assert "not invoked" not in label.lower()
        assert (
            "no semantic evaluation required"
            in DETERMINISTIC_STATE_DISPLAY["DETERMINISTIC_CONFLICT"]
        )

    def test_verified_not_evaluated_record_still_establishes_the_recorded_no_call(
        self, client
    ) -> None:
        # Explicit, VERIFIED NOT_EVALUATED records continue to
        # establish the recorded no-call fact (the persisted record of
        # "no semantic call happened") — the F4 correction removes
        # only the unverified historical claims.
        from product_intelligence.research import (
            SemanticDecisionRecordV2Perf,
        )

        observations = (
            _observation(url="https://e.com/a"),
            _observation(url="https://e.com/b", product_title="Generic drive"),
        )
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(),
        )
        for index, obs in enumerate(observations):
            row = _row(run, index)
            record = decode_semantic_decision_record(
                row.payload, schema_version=row.schema_version
            )
            SemanticDecisionRecordRow.objects.filter(pk=row.pk).delete()
            not_evaluated = SemanticDecisionRecordV2Perf.build(
                run_id=str(run.id),
                assessment_index=index,
                source_url=obs.source_url,
                case=record.case,
                evaluation_state=SemanticEvaluationStateV2.NOT_EVALUATED,
                decision=None,
                confidence=None,
                reason_code=None,
                conflict_classes=frozenset(),
                matched_attributes=(),
                conflicting_attributes=(),
                missing_critical_attributes=(),
                attempts=(),
                fallback_used=False,
                fallback_reason=None,
                error_type=None,
                actual_provider=None,
                actual_model=None,
                evaluation_started_at=None,
                evaluation_finished_at=None,
                product_evidence_quality=record.product_evidence_quality,
                relationship_authority=record.relationship_authority,
                authority_tier=record.authority_tier,
                fired_rules=record.fired_rules,
            )
            payload = encode_semantic_decision_record(not_evaluated)
            SemanticDecisionRecordRow.objects.create(
                run=run,
                assessment_index=index,
                schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
                payload=payload,
                payload_digest=canonical_payload_digest(payload),
            )
        s = _surface(run)
        assert s.not_evaluated_record_count == 2
        assert s.overall_state == "COMPLETED_WITH_FAILURES"
        section = _section(_get(client, run).content.decode("utf-8"))
        # The verified recorded no-call fact remains displayed.
        assert "Recorded: no semantic call (separately)" in section
        assert "recorded: no semantic call happened" in section
        assert "not invoked" not in section.lower()
