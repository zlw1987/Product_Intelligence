"""PRODUCT-INTEL.SEMANTIC-V2-F-FU1 — trusted display binding and state
accuracy (the SV2-F independent-review findings F1 / F2 / F3).

F1 — complete semantic evidence binding: a stale or foreign semantic
record can share the same run identity, assessment index and source URL
while describing a different target or candidate product evidence. The
display surface must verify every V2-family ledger row with the EXISTING
complete trusted evidence-binding rule (the shared B1 rule — record
contract gate, complete candidate evidence binding, source / target /
assessment / run / index / request-description / deterministic-context
binding) before any fact of it is displayed. Invalid evidence
contributes no MATCH / NO_MATCH / UNCERTAIN count and renders no
verified semantic decision. The negative controls below are INTERNALLY
CONSISTENT rewrites (the record's self-verification digest AND the row's
digest anchor recomputed) — not merely stale-digest corruption.

F2 — admission display requires verified persisted evidence: a V2
admitted display state requires an ACTUAL verified V2 ledger record.
Missing, malformed, stale, foreign or unbound ledger evidence cannot
support an admitted display claim; the candidate identity, review state
and admission fields come from the verified persisted evidence (the
shared trusted read-side verification — one rule, never re-run B1
admission classification as a new authority); caller-supplied admission
facts are consumer evidence only (proven equivalent to the freshly
loaded persisted metadata, or the invocation fails closed).

F3 — accurate completion and population semantics: the run-level state
is a persisted fact, never an overclaim of completeness (partial
coverage / completed-with-recorded-failures / completed — each
distinguished); the persisted review-candidate population is distinct
from the verified V2 admission count; a recorded RUNTIME_FAILURE /
NOT_EVALUATED outcome is never a successful model decision; unexpected
ledger evidence on an ineligible assessment never inflates the
evaluated population.

ZERO new live model calls (FakeSemanticModelTransport recorded /
constructed responses only — the existing isolated construction
mechanism of record); ZERO production vendor calls; disposable test
database only (the suite's in-memory Django test DB).
"""

from __future__ import annotations

import json

import pytest

from django.test import Client

from product_intelligence.execution.semantic_decision_v2_execution import (
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research.semantic_decision_codec import (
    SEMANTIC_DECISION_SCHEMA_VERSION,
    canonical_payload_digest,
    decode_semantic_decision_record,
    encode_semantic_decision_record,
)
from product_intelligence.research.semantic_decision_record import (
    canonical_sha256,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionRecordV2Perf,
)
from product_intelligence.research import (
    PackagingEvidenceStateV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2Confidence,
    V2SemanticDecision,
    V2_REVIEW_ADMISSION_CONTRACT,
    V2_PERF_CONTRACT_BINDING,
    CandidateSalesUnitEvidenceV2,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2ReviewAdmissionDecodeError,
    V2ReviewAdmissionRecord,
    decode_v2_review_admission_record,
    encode_v2_review_admission_record,
)
from product_intelligence.runs import (
    create_v2_review_candidates,
    derive_semantic_evaluation_surface,
    SemanticEvaluationSurfaceError,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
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

# The construction mechanism of record (the existing isolated test-
# construction path — the fake transport, the explicit run
# construction, the production V2 candidate producer): single-sourced
# with the SV2-F suite, never duplicated.
from tests.web.test_semantic_v2_f_review_surface import (
    OBS_EXACT,
    OBS_U1,
    REQUEST,
    _build_run,
    _case_id_for,
    _counts_block,
    _decode_assessments,
    _get,
    _observation,
    _runtime_all_fail,
    _section,
    _v2_response,
    _v2_runtime,
)

# ---------------------------------------------------------------------------
# Fixtures (the same isolation as the SV2-F suite)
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


# ---------------------------------------------------------------------------
# The internally-consistent rewrite mechanism (F1 / F2 negative-control
# discipline of record): out-of-band rewrite of a persisted ledger
# payload with BOTH the record's self-verification input digest AND the
# row's digest anchor recomputed. A stale-digest corruption alone is a
# different (weaker) negative control and is NOT what these exercises
# rely on.
# ---------------------------------------------------------------------------


def _rewrite_row_payload(run: ResearchRun, index: int, mutate_payload) -> None:
    row = SemanticDecisionRecordRow.objects.get(
        run=run, assessment_index=index
    )
    payload = json.loads(json.dumps(row.payload))
    mutate_payload(payload)
    # The input section (binding + contract + case) is re-digested —
    # every F1 / F2 rewrite below touches the case (or the binding).
    payload["integrity"]["input_digest"] = canonical_sha256(
        {
            "binding": payload["binding"],
            "contract": payload["contract"],
            "case": payload["case"],
        }
    )
    SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _row(run: ResearchRun, index: int = 0) -> SemanticDecisionRecordRow:
    return SemanticDecisionRecordRow.objects.get(
        run=run, assessment_index=index
    )


def _reattach_candidate_metadata(run: ResearchRun, index: int = 0) -> None:
    """Give the run's candidate coherent persisted V2 admission
    metadata bound to the (possibly rewritten) row of record — the
    documented out-of-band mechanism of the B2-B / SV2-F suites."""
    candidate = AiAssistedReviewCandidate.objects.get(
        run=run, assessment_index=index
    )
    row = _row(run, index)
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


def _db_reconcile(run: ResearchRun, s) -> None:
    """Prove the surface counts reconcile to the ACTUAL persisted
    populations (F3: each population counted exactly once)."""
    assert s.recorded_row_count == (
        SemanticDecisionRecordRow.objects.filter(run=run).count()
    )
    assert s.review_candidate_count == (
        AiAssistedReviewCandidate.objects.filter(run=run).count()
    )
    states = [r.record_state for r in s.rows]
    # Per-state accounting over the in-range rows ... (F1: a verified
    # row can only bind a V2-eligible assessment — the complete
    # binding re-derives the S2-A state — so the verified population
    # IS the applicable-evidenced population).
    assert s.verified_v2_row_count == states.count("VERIFIED_V2")
    assert s.legacy_v1_row_count == states.count("LEGACY_V1")
    assert s.unsupported_contract_row_count == states.count(
        "UNSUPPORTED_CONTRACT"
    )
    # ... plus out-of-range rows, which count unverified (never
    # ignored, never evaluated, never no-applicable-completed noise).
    in_range_rows = len(states) - states.count("NONE")
    assert s.recorded_row_count >= in_range_rows
    assert s.unverified_row_count == (
        states.count("UNVERIFIED") + (s.recorded_row_count - in_range_rows)
    )
    assert s.evaluated_count == (
        s.match_count + s.no_match_count + s.uncertain_count
    )
    assert s.eligible_candidate_count == (
        s.verified_v2_row_count + s.assessments_without_recorded_evidence
    )


def _v1_candidate(run: ResearchRun, index: int) -> AiAssistedReviewCandidate:
    """A V1-engine review candidate (the persisted review-proposal
    shape — the isolated test-construction path of record)."""
    obs = _decode_assessments(run)[index].normalized_listing.observation
    return AiAssistedReviewCandidate.objects.create(
        run=run,
        assessment_index=index,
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


# ===========================================================================
# F1 — complete semantic evidence binding (adversarial; internally
# consistent rewrites with recomputed digests, not stale-digest
# corruption)
# ===========================================================================


class TestF1CompleteEvidenceBinding:
    def test_same_run_index_url_different_target_mpn_fails_binding(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        _rewrite_row_payload(
            run, 0, lambda p: p["case"]["target"].__setitem__(
                "mpn", "ZZ-OTHER-MPN"
            )
        )
        s = derive_semantic_evaluation_surface(run)
        # Invalid evidence contributes no decision count and renders no
        # verified semantic decision.
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.rows[0].decision is None
        assert s.verified_v2_row_count == 0
        assert s.unverified_row_count == 1
        assert s.evaluated_count == 0
        assert s.match_count == 0
        assert s.no_match_count == 0
        assert s.uncertain_count == 0
        assert s.overall_state == "EVIDENCE_UNAVAILABLE"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "could not be verified" in section
        assert "Model decision:" not in section
        assert "possible same product (model proposal)" not in section

    def test_same_run_index_url_different_target_description_fails_binding(
        self, client
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        _rewrite_row_payload(
            run,
            0,
            lambda p: p["case"]["target"].__setitem__(
                "description_raw_text", "a different target description"
            ),
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.verified_v2_row_count == 0
        assert s.match_count == 0
        assert s.overall_state == "EVIDENCE_UNAVAILABLE"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "could not be verified" in section
        assert "Model decision:" not in section

    @pytest.mark.parametrize(
        "mutate",
        [
            lambda p: p["case"]["candidate"]["product"].__setitem__(
                "raw_title_text", "Different published title"
            ),
            lambda p: p["case"]["candidate"]["product"].__setitem__(
                "raw_specification_text",
                "specification text that was never observed",
            ),
        ],
        ids=["candidate-title", "candidate-description"],
    )
    def test_same_run_index_url_different_candidate_title_or_description(
        self, client, mutate
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        _rewrite_row_payload(run, 0, mutate)
        s = derive_semantic_evaluation_surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.verified_v2_row_count == 0
        assert s.match_count == 0
        assert s.overall_state == "EVIDENCE_UNAVAILABLE"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "could not be verified" in section
        assert "Model decision:" not in section

    @pytest.mark.parametrize(
        "mutate",
        [
            lambda p: p["case"]["candidate"]["commercial"]["price"].__setitem__(
                "value", "1501"
            ),
            lambda p: p["case"]["candidate"]["product"].__setitem__(
                "brand",
                {"value": "OtherBrand", "source": "PUBLISHED_STRUCTURED_FIELD"},
            ),
        ],
        ids=["commercial-price", "structured-brand-fact"],
    )
    def test_same_run_index_url_different_structured_candidate_evidence(
        self, client, mutate
    ) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        _rewrite_row_payload(run, 0, mutate)
        s = derive_semantic_evaluation_surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.verified_v2_row_count == 0
        assert s.match_count == 0
        assert s.overall_state == "EVIDENCE_UNAVAILABLE"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "could not be verified" in section
        assert "Model decision:" not in section

    def test_recorded_context_inconsistent_with_actual_assessment(
        self, client
    ) -> None:
        # The frozen binding contract supports this verification: the
        # recorded S2-A deterministic context must agree with the
        # re-derivation over the CURRENT assessment. A consistent
        # rewrite of the recorded normalized candidate key (the same
        # run / index / URL, the same target, the same candidate
        # evidence) still fails closed.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        _rewrite_row_payload(
            run,
            0,
            lambda p: p["case"][
                "deterministic_identity_context"
            ].__setitem__("normalized_candidate_part_number", "MZ-QL23T801"),
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.verified_v2_row_count == 0
        assert s.match_count == 0
        assert s.overall_state == "EVIDENCE_UNAVAILABLE"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "could not be verified" in section
        assert "Model decision:" not in section

    def test_valid_fully_bound_control_verifies(self, client) -> None:
        # The control: the untouched production-built row (bound to the
        # current request + the complete current assessment evidence)
        # still verifies, renders the recorded decision, and reconciles.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.rows[0].record_state == "VERIFIED_V2"
        assert s.rows[0].decision == "MATCH"
        assert s.rows[0].admission_disposition == "ADMITTED_SAME_PRODUCT"
        assert s.verified_v2_row_count == 1
        assert s.match_count == 1
        assert s.evaluated_count == 1
        assert s.overall_state == "COMPLETED"
        assert s.verified_admission_count == 1
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "possible same product (model proposal)" in section
        assert "could not be verified" not in section
        assert "admitted to human review as a same-product proposal" in section


def _view_facts(run: ResearchRun) -> dict:
    """The caller facts the report view supplies (the view's recorded
    display decode over its own freshly loaded persisted candidates —
    the F2 consumer-evidence shape of record). The service-level F2
    exercises hand in exactly this evidence, mirroring the actual
    view wiring."""
    facts = {}
    for c in AiAssistedReviewCandidate.objects.filter(run=run):
        if c.v2_review_admission is None:
            continue
        try:
            admission = decode_v2_review_admission_record(
                c.v2_review_admission
            )
        except V2ReviewAdmissionDecodeError:
            continue
        facts[str(c.id)] = {
            "advisory_class": admission.advisory_class.value,
            "ledger_row_id": admission.ledger_row_id,
            "ledger_payload_digest": admission.ledger_payload_digest,
        }
    return facts


def _surface(run: ResearchRun):
    """The surface over the run with the view's own consumer evidence
    (the actual production wiring)."""
    return derive_semantic_evaluation_surface(
        run, candidate_admission_facts=_view_facts(run)
    )


# ===========================================================================
# F2 — admission display requires verified persisted evidence
# ===========================================================================


class TestF2AdmissionRequiresVerifiedEvidence:
    def test_valid_persisted_candidate_with_missing_ledger(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        # The ledger row deleted out-of-band: the persisted candidate
        # metadata stands (and the caller facts name it), but no
        # verified V2 ledger record exists.
        SemanticDecisionRecordRow.objects.filter(run=run).delete()
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "NONE"
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        # No misleading review-state association: the candidate is not
        # linked from the semantic row.
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.verified_admission_count == 0
        assert s.review_candidate_count == 1
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        # The unevidenced candidate is shown as such (the NONE record
        # state) — never a decision, never an admission claim.
        assert "no recorded evaluation evidence" in section
        assert "Human review:</strong>" not in section

    def test_candidate_with_stale_ledger_digest(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        # Out-of-band rewrite WITHOUT re-anchoring (stale row digest):
        # the whole-artifact digest anchor fails; the metadata's named
        # digest no longer matches either way.
        row = _row(run)
        payload = json.loads(json.dumps(row.payload))
        payload["evaluation"]["confidence"] = "LOW"
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=payload
        )
        s = _surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.rows[0].admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert s.rows[0].candidate_id is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert "could not be verified" in section

    def test_candidate_with_invalid_ledger_codec(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        # A structurally broken payload (the row anchor re-anchored so
        # the codec — not the digest — is the failure): the strict
        # decode refuses the record.
        _rewrite_row_payload(
            run, 0, lambda p: p["evaluation"].pop("reason_code")
        )
        s = _surface(run)
        assert s.rows[0].record_state == "UNVERIFIED"
        assert s.rows[0].admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert s.rows[0].candidate_id is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert "could not be verified" in section

    def test_candidate_with_consistently_rewritten_unbound_ledger(
        self, client
    ) -> None:
        # The sharpest F2 control: the ledger row is rewritten
        # consistently (target MPN changed, the record's self-
        # verification digest AND the row anchor recomputed) and the
        # candidate's persisted admission metadata is re-attached to
        # the rewritten row (row identity + payload digest coherent).
        # Pre-F2 this pair rendered an ADMITTED display state (the
        # metadata matched the row's identity / digest — the only
        # checks the old code ran). The complete binding rule refuses
        # it: the record no longer describes the current request.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        _rewrite_row_payload(
            run, 0, lambda p: p["case"]["target"].__setitem__(
                "mpn", "ZZ-OTHER-MPN"
            )
        )
        _reattach_candidate_metadata(run)
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "UNVERIFIED"
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.verified_admission_count == 0
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert "Human review:</strong>" not in section
        assert "could not be verified" in section

    def test_candidate_with_mismatched_persisted_admission_metadata(
        self, client
    ) -> None:
        # The candidate's persisted identity (target description) no
        # longer binds the run's canonical request: the metadata is
        # internally coherent, but the candidate is stale / foreign.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        AiAssistedReviewCandidate.objects.filter(run=run).update(
            target_description="a different target description"
        )
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"  # the ledger itself holds
        assert row.admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert row.candidate_id is None
        assert row.review_state is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section
        assert "Human review:</strong>" not in section

    def test_caller_supplied_facts_inconsistent_with_persisted_metadata(
        self, client
    ) -> None:
        # The caller's own display decode is consumer evidence only:
        # a disagreement with the surface's freshly loaded + verified
        # persisted metadata fails the whole invocation closed (the
        # B2-B-FU1 F1 consumer-equivalence pattern) — the caller state
        # never becomes an independent authority source.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        row = _row(run)
        with pytest.raises(SemanticEvaluationSurfaceError):
            derive_semantic_evaluation_surface(
                run,
                candidate_admission_facts={
                    str(candidate.id): {
                        "advisory_class": "V2_ADVISORY_VARIANT_SUSPECTED",
                        "ledger_row_id": str(row.id),
                        "ledger_payload_digest": row.payload_digest,
                    }
                },
            )
        # Matching facts (the view's own fresh decode) verify fine.
        s = derive_semantic_evaluation_surface(
            run,
            candidate_admission_facts={
                str(candidate.id): {
                    "advisory_class": "V2_ADVISORY_SAME_PRODUCT",
                    "ledger_row_id": str(row.id),
                    "ledger_payload_digest": row.payload_digest,
                }
            },
        )
        assert s.rows[0].admission_disposition == "ADMITTED_SAME_PRODUCT"
        assert s.verified_admission_count == 1

    def test_null_class_candidate_on_v2_primary_fails_closed(
        self, client
    ) -> None:
        # A V2_PRIMARY run's candidate carries the immutable persisted
        # admission metadata; an out-of-band NULL class is out of
        # contract (N2) — no admission claim of any kind.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        AiAssistedReviewCandidate.objects.filter(run=run).update(
            v2_review_admission=None
        )
        s = _surface(run)
        assert s.rows[0].admission_disposition == "EVIDENCE_UNAVAILABLE"
        assert s.rows[0].candidate_id is None
        assert s.verified_admission_count == 0
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "admitted to human review" not in section

    def test_valid_admitted_same_product_control(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
            create_v2_candidate=True,
        )
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "ADMITTED_SAME_PRODUCT"
        assert row.candidate_id == str(
            AiAssistedReviewCandidate.objects.get(run=run).id
        )
        assert row.review_state == "UNREVIEWED"
        assert s.verified_admission_count == 1
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "Review admission:</strong> admitted to human review as a "
            "same-product proposal" in section
        )
        assert "Human review:</strong> awaiting review" in section
        assert "Review entry</a>" in section

    def test_valid_admitted_suspected_variant_control(self, client) -> None:
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(
                conflicting_attributes=[
                    {"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}
                ],
                conflict_classes=["REVISION_OR_SUFFIX"],
            ),
            create_v2_candidate=True,
        )
        s = _surface(run)
        row = s.rows[0]
        assert row.record_state == "VERIFIED_V2"
        assert row.admission_disposition == "ADMITTED_VARIANT_SUSPECTED"
        assert row.review_state == "UNREVIEWED"
        assert s.verified_admission_count == 1
        section = _section(_get(client, run).content.decode("utf-8"))
        assert (
            "Review admission:</strong> admitted to human review as a "
            "suspected-variant proposal" in section
        )


# ===========================================================================
# F3 — accurate completion and population semantics
# ===========================================================================


def _two_eligible_observations() -> tuple:
    obs_a = _observation(url="https://e.com/a")
    obs_b = _observation(
        url="https://e.com/b", product_title="Generic enterprise SSD"
    )
    return (obs_a, obs_b)


def _mixed_case_runtime(
    by_url: dict, observations: tuple, fail_urls: frozenset[str]
) -> SemanticRuntimeV2:
    """A recorded-response runtime with per-case responses AND per-case
    failures (zero live calls): the named cases fail on the pinned
    route (primary + fallback), the others answer with their recorded
    response."""
    case_ids = tuple(
        _case_id_for(o.source_url, i) for i, o in enumerate(observations)
    )
    responses = {
        cid: by_url[o.source_url]
        for cid, o in zip(case_ids, observations)
        if o.source_url not in fail_urls
    }
    failures = {
        cid: "CONNECTION_ERROR"
        for cid, o in zip(case_ids, observations)
        if o.source_url in fail_urls
    }
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses=responses,
            failure_error_types=failures,
            case_ids=case_ids,
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


class TestF3CompletionAndPopulationSemantics:
    def test_one_valid_evaluation_plus_one_without_ledger_evidence(
        self, client
    ) -> None:
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_v2_runtime(
                _v2_response(
                    decision="UNCERTAIN",
                    confidence="MEDIUM",
                    reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                    missing_critical=["PACKAGING_QUANTITY"],
                )
            ),
        )
        records = build_semantic_decision_records_v2(
            run, assessments, outcomes
        )
        # Persist ONLY the first eligible index (the second applicable
        # candidate has no ledger evidence at all).
        persist_semantic_decision_records_v2(run, records[:1])
        s = derive_semantic_evaluation_surface(run)
        assert s.eligible_candidate_count == 2
        assert s.verified_v2_row_count == 1
        assert s.assessments_without_recorded_evidence == 1
        assert s.overall_state == "PARTIAL_COVERAGE"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Recorded evaluation coverage is partial" in section
        # No completeness overclaim.
        assert "Semantic evaluation completed" not in section
        assert "Applicable candidates without verifiable recorded evidence" in section
        # The unevidenced candidate is shown as such — never a decision.
        assert section.count("no recorded evaluation evidence") >= 1

    def test_mixed_successful_and_runtime_failure_outcomes(self, client) -> None:
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_mixed_case_runtime(
                {
                    "https://e.com/a": _v2_response(
                        decision="NO_MATCH",
                        reason_code="NO_MATCH_CAPACITY",
                        conflicting_attributes=[
                            {
                                "dimension": "CAPACITY",
                                "detail": "3840GB vs 1920GB",
                            }
                        ],
                        conflict_classes=["CAPACITY"],
                    )
                },
                observations,
                fail_urls=frozenset({"https://e.com/b"}),
            ),
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.eligible_candidate_count == 2
        assert s.verified_v2_row_count == 2
        assert s.assessments_without_recorded_evidence == 0
        # A recorded runtime failure is NEVER a successful model
        # decision.
        assert s.evaluated_count == 1
        assert s.no_match_count == 1
        assert s.runtime_failure_count == 1
        assert s.match_count == 0 and s.uncertain_count == 0
        assert s.overall_state == "COMPLETED_WITH_FAILURES"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Processing of the applicable candidates is complete" in section
        assert "Semantic evaluation completed" not in section
        assert "Evaluation failures (separately)" in section
        assert "1 different product" in section
        assert "evaluation failed at runtime" in section
        # Exactly one row carries a recorded model decision (the
        # failure row never does).
        assert section.count("Model decision:</strong>") == 1
        assert "no semantic decision was recorded" in section

    def test_all_runtime_failures(self, client) -> None:
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_runtime_all_fail(),
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.evaluated_count == 0
        assert s.match_count == 0
        assert s.no_match_count == 0
        assert s.uncertain_count == 0
        assert s.runtime_failure_count == 2
        assert s.verified_v2_row_count == 2
        assert s.assessments_without_recorded_evidence == 0
        assert s.overall_state == "COMPLETED_WITH_FAILURES"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Processing of the applicable candidates is complete" in section
        assert "Semantic evaluation completed" not in section
        assert "Evaluation failures (separately)" in section
        assert "<dd>2</dd>" in _counts_block(section)
        # No successful decision of any kind.
        assert section.count("Model decision:</strong>") == 0
        assert "possible same product (model proposal)" not in section
        assert "cannot be determined from the published evidence" not in section

    def test_all_not_evaluated_records(self, client) -> None:
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        )
        # Replace BOTH persisted rows with explicit NOT_EVALUATED
        # records (the persisted record of "no semantic call happened")
        # — same case / binding, the output sections empty per the
        # frozen record contract.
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
        s = derive_semantic_evaluation_surface(run)
        assert s.evaluated_count == 0
        assert s.match_count == 0
        assert s.no_match_count == 0
        assert s.uncertain_count == 0
        assert s.not_evaluated_record_count == 2
        assert s.verified_v2_row_count == 2
        assert s.assessments_without_recorded_evidence == 0
        assert s.overall_state == "COMPLETED_WITH_FAILURES"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Processing of the applicable candidates is complete" in section
        assert "Semantic evaluation completed" not in section
        assert "Recorded: no semantic call (separately)" in section
        assert "<dd>2</dd>" in _counts_block(section)

    def test_unexpected_ledger_row_on_ineligible_assessment(
        self, client
    ) -> None:
        # The unexpected row: the fully valid row of the eligible
        # candidate (index 0) re-addressed to the INELIGIBLE
        # deterministic-exact assessment (index 1) — binding rewritten,
        # both digests recomputed (internally consistent, foreign).
        observations = (OBS_U1, OBS_EXACT)
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(),
        )
        source_row = _row(run, 0)
        foreign_payload = json.loads(json.dumps(source_row.payload))
        foreign_payload["binding"]["assessment_index"] = 1
        foreign_payload["binding"]["source_url"] = OBS_EXACT.source_url
        foreign_payload["integrity"]["input_digest"] = canonical_sha256(
            {
                "binding": foreign_payload["binding"],
                "contract": foreign_payload["contract"],
                "case": foreign_payload["case"],
            }
        )
        SemanticDecisionRecordRow.objects.create(
            run=run,
            assessment_index=1,
            schema_version=source_row.schema_version,
            payload=foreign_payload,
            payload_digest=canonical_payload_digest(foreign_payload),
        )
        s = derive_semantic_evaluation_surface(run)
        # The foreign row does not inflate the evaluated population ...
        assert s.eligible_candidate_count == 1
        assert s.verified_v2_row_count == 1
        assert s.unverified_row_count == 1
        assert s.evaluated_count == 1
        assert s.match_count == 1
        # ... and produces no contradictory no-applicable / completed
        # state (the eligible candidate IS fully accounted for).
        assert s.assessments_without_recorded_evidence == 0
        assert s.overall_state == "COMPLETED"
        assert s.recorded_row_count == 2
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "No candidate in this run needed semantic evaluation" not in section
        assert "Recorded evidence not verifiable (separately" in section
        assert "possible same product (model proposal)" in section

    def test_persisted_candidate_without_verified_admission(
        self, client
    ) -> None:
        # A V1_FIRST run's persisted review candidate is NEVER a V2
        # admission: the persisted population and the verified V2
        # admission count are distinct.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            v2_response=_v2_response(),
            create_v1_candidate=True,
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.review_candidate_count == 1
        assert s.verified_admission_count == 0
        assert s.rows[0].admission_disposition == "EVIDENCE_ONLY"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Persisted review candidates (separate population)" in section
        assert "Verified V2 admissions" in section
        assert "admitted to human review" not in section
        assert "display evidence only" in section

    def test_v1_first_candidate_population(self, client) -> None:
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V1_FIRST,
            observations=observations,
            v2_response=None,
        )
        _v1_candidate(run, 0)
        _v1_candidate(run, 1)
        s = derive_semantic_evaluation_surface(run)
        assert s.review_candidate_count == 2
        assert s.review_pending_count == 2
        assert s.verified_admission_count == 0
        assert s.rows[0].admission_disposition == "EVIDENCE_ONLY"
        assert s.rows[1].admission_disposition == "EVIDENCE_ONLY"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Persisted review candidates (separate population)" in section
        assert "2 —" in _counts_block(section)
        assert "2 awaiting review" in section
        # The verified V2 admission count is zero (labeled as such —
        # the V1_FIRST candidates are not V2 admissions).
        assert "admitted to human review" not in section

    def test_valid_complete_mixed_control(self, client) -> None:
        # The fully accounted-for mixed MATCH / NO_MATCH / UNCERTAIN
        # control: the completed state with the reconciled population.
        obs_match = _observation(
            url="https://e.com/m",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_nomatch = _observation(
            url="https://e.com/n",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
        )
        obs_uncertain = _observation(
            url="https://e.com/u", product_title="Enterprise NVMe SSD 3.84TB"
        )
        observations = (obs_match, obs_nomatch, obs_uncertain)
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=None,
        )
        assessments = _decode_assessments(run)
        by_url = {
            "https://e.com/m": _v2_response(),
            "https://e.com/n": _v2_response(
                decision="NO_MATCH",
                reason_code="NO_MATCH_CAPACITY",
                conflicting_attributes=[
                    {"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}
                ],
                conflict_classes=["CAPACITY"],
            ),
            "https://e.com/u": _v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        }
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=_mixed_case_runtime(by_url, observations, frozenset()),
        )
        persist_semantic_decision_records_v2(
            run, build_semantic_decision_records_v2(run, assessments, outcomes)
        )
        create_v2_review_candidates(run)
        s = derive_semantic_evaluation_surface(run)
        assert s.overall_state == "COMPLETED"
        assert s.evaluated_count == 3
        assert s.match_count == 1
        assert s.no_match_count == 1
        assert s.uncertain_count == 1
        assert s.runtime_failure_count == 0
        assert s.not_evaluated_record_count == 0
        assert s.assessments_without_recorded_evidence == 0
        assert s.review_candidate_count == 1
        assert s.verified_admission_count == 1
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Semantic evaluation completed for the applicable candidates" in section
        assert "1 possible same product" in section
        assert "1 different product" in section
        assert "1 undetermined" in section
        assert "Verified V2 admissions" in section

    def test_zero_admitted_candidates_with_complete_evaluation(
        self, client
    ) -> None:
        # Zero admitted candidates with an otherwise complete valid
        # evaluation: the summary stays visible (F-UX-1) and the
        # completed state is truthful (every applicable candidate
        # carries a recorded model decision; nothing is admitted).
        observations = _two_eligible_observations()
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=observations,
            v2_response=_v2_response(
                decision="UNCERTAIN",
                confidence="MEDIUM",
                reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
                missing_critical=["PACKAGING_QUANTITY"],
            ),
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.overall_state == "COMPLETED"
        assert s.uncertain_count == 2
        assert s.evaluated_count == 2
        assert s.review_candidate_count == 0
        assert s.verified_admission_count == 0
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "Semantic evaluation completed for the applicable candidates" in section
        assert "2 undetermined" in section
        assert "0 awaiting review" in section
        assert "admitted to human review as a" not in section

    def test_in_progress_state_never_claims_running_semantic_execution(
        self, client
    ) -> None:
        # The broader research run is RUNNING: the surface may present
        # the lifecycle-backed in-progress state, but it must not claim
        # that semantic execution itself is currently running.
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            final_state="RUNNING",
            v2_response=None,
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.overall_state == "IN_PROGRESS"
        section = _section(_get(client, run).content.decode("utf-8"))
        assert "This run has not completed" in section
        # The lifecycle-backed state never claims semantic execution
        # is currently running for this run.
        assert (
            "Semantic evaluation runs during research execution"
            not in section
        )
        assert "does not by itself establish" in section
        assert "Semantic evaluation completed" not in section

    def test_no_applicable_candidates_with_unexpected_rows(
        self, client
    ) -> None:
        # No V2-eligible candidate + an unexpected (foreign) ledger
        # row: the no-applicable state holds — the row is counted
        # unverified, never evaluated, and never contradicts the state.
        # SV2-F-FU2 F4 (strengthened — the original contract preserved
        # and extended): the summary wording makes NO historical
        # execution claim (deterministic ineligibility establishes that
        # evaluation was not required under the applicable rules, not
        # that the model was never invoked), and the unexpected
        # recorded evidence is disclosed accurately (it could not be
        # verified).
        run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            observations=(OBS_EXACT,),
            v2_response=None,
        )
        row = SemanticDecisionRecordRow.objects.first()
        assert row is None  # no eligible candidate -> no production row
        # Out-of-band foreign row (a valid U1 record addressed at the
        # ineligible index).
        helper_run = _build_run(
            policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
            v2_response=_v2_response(),
        )
        source_row = _row(helper_run, 0)
        foreign_payload = json.loads(json.dumps(source_row.payload))
        foreign_payload["binding"]["run_id"] = str(run.id)
        foreign_payload["binding"]["assessment_index"] = 0
        foreign_payload["binding"]["source_url"] = OBS_EXACT.source_url
        foreign_payload["integrity"]["input_digest"] = canonical_sha256(
            {
                "binding": foreign_payload["binding"],
                "contract": foreign_payload["contract"],
                "case": foreign_payload["case"],
            }
        )
        SemanticDecisionRecordRow.objects.create(
            run=run,
            assessment_index=0,
            schema_version=source_row.schema_version,
            payload=foreign_payload,
            payload_digest=canonical_payload_digest(foreign_payload),
        )
        s = derive_semantic_evaluation_surface(run)
        assert s.eligible_candidate_count == 0
        assert s.verified_v2_row_count == 0
        assert s.unverified_row_count == 1
        assert s.evaluated_count == 0
        assert s.overall_state == "NO_APPLICABLE_CANDIDATES"
        _db_reconcile(run, s)
        section = _section(_get(client, run).content.decode("utf-8"))
        # The no-applicable state holds over the unexpected row (the
        # original contract — the corrected truthful wording).
        assert (
            "No candidate in this run required semantic evaluation"
            in section
        )
        # F4: no historical execution claim of any kind (the old
        # "was not invoked" wording is removed; deterministic
        # ineligibility establishes only that evaluation was not
        # required under the applicable rules).
        assert "was not invoked" not in section.lower()
        assert "not invoked" not in section.lower()
        assert "historical" not in section.lower()
        assert (
            "does not establish that semantic execution never happened"
            in section
        )
        # F4: the unexpected recorded evidence is disclosed accurately
        # (it could not be verified as applicable semantic evaluation
        # evidence — never swallowed, never a decision).
        assert (
            "could not be verified as applicable semantic evaluation "
            "evidence" in section
        )
        # The original negative pins (never a fabricated decision, the
        # separate unverified population line).
        assert "possible same product (model proposal)" not in section
        assert "Recorded evidence not verifiable (separately" in section
