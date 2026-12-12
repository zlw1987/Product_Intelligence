"""Final-preflight regression: the committed APPROVED corpus-1.1.0
qualification policy (the G2 approval of record).

The project lead (ChatGPT, acting as Product Intelligence project lead
under the project governance workflow — the final approval authority
of record) explicitly approved the reviewed draft-2 policy contents for
the selected qualification (candidate amax / qwen3.8-27b, frozen
Prompt 2.1, corpus 1.1.0). This suite pins the resulting committed
artifact of record
(``evaluation/semantic_v2_qualification/policy/
qualification_policy_approved_1.json``) against the frozen policy
contract and the frozen decision machinery — all OFFLINE (declared
test fixtures, ZERO model calls):

* the artifact loads strictly through the frozen ``load_policy`` and
  is recognized as APPROVED (the actual approval instant of record,
  the accurately identified approval authority, no fabricated user
  approval or historical timestamp);
* it is applicable to corpus 1.1.0 and NOT applicable to corpus
  1.0.0 or 1.2.0;
* the four approved thresholds are the preserved draft-1 / draft-2
  values exactly (0.99 / 0.90 / 0.99 / 1.00 — not adjusted for
  observed behavior);
* draft-1 and draft-2 remain DRAFT artifacts (NOT converted to
  approved);
* a no-capture evaluation under the approved policy can NEVER produce
  QUALIFIED (it fails closed at INCOMPLETE_COVERAGE; the
  draft-2-scoped comparison stays POLICY_PENDING);
* a hard safety-gate failure retains precedence over the approved
  policy and over every threshold outcome (frozen decide() precedence:
  safety > policy approval > coverage > thresholds);
* a fully correct declared capture under the approved policy reaches
  QUALIFIED (decision-mechanism proof only — it is NOT an actual
  qualification and grants no production authority).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.evaluation.semantic_v2._q3a_fu1_helpers import (
    write_direct_capture,
)
from tests.evaluation.semantic_v2._q3a_helpers import (
    CORPUS_2_1_PATH,
    CORPUS_DIR,
    POLICY_PATH,
    fallback_route,
    primary_route,
)
from product_intelligence.evaluation.semantic_v2.canonical import (
    UTC_INSTANT_PATTERN,
)
from product_intelligence.evaluation.semantic_v2.corpus import (
    CorpusBundle,
    load_corpus,
)
from product_intelligence.evaluation.semantic_v2.evaluator import (
    evaluate_direct_for_model,
    evaluate_no_capture,
)
from product_intelligence.evaluation.semantic_v2.gates import (
    HARD_SAFETY_GATES,
    decide,
    evaluate_safety_gates,
)
from product_intelligence.evaluation.semantic_v2.policy import (
    POLICY_SCHEMA_VERSION,
    load_policy,
    policy_applies_to,
)

APPROVED_POLICY_PATH = (
    CORPUS_DIR / "policy" / "qualification_policy_approved_1.json"
)
DRAFT_2_POLICY_PATH = (
    CORPUS_DIR / "policy" / "qualification_policy_draft_2.json"
)
CORPUS_1_2_PATH = CORPUS_DIR / "corpus_2_1_fu4.json"

#: The approved thresholds of record (preserved exactly from draft-1 /
#: draft-2; NOT adjusted for observed behavior).
APPROVED_THRESHOLDS = {
    "match_precision_min": 0.99,
    "match_recall_min": 0.9,
    "valid_structured_response_rate_min": 0.99,
    "eligible_coverage_min": 1.0,
}

#: An authoritative hard-conflict case (expected NO_MATCH, CAPACITY
#: conflict) for the deliberate-error fixture.
FALSE_MATCH_CASE = "V2Q-SSD-ATTR-CAPACITY-0024"


@pytest.fixture(scope="module")
def corpus_1_1() -> CorpusBundle:
    return load_corpus(CORPUS_2_1_PATH)


@pytest.fixture(scope="module")
def corpus_1_0() -> CorpusBundle:
    return load_corpus(CORPUS_DIR / "corpus_v1.json")


@pytest.fixture(scope="module")
def corpus_1_2() -> CorpusBundle:
    return load_corpus(CORPUS_1_2_PATH)


@pytest.fixture(scope="module")
def approved_policy():
    return load_policy(APPROVED_POLICY_PATH)


def _decide_direct(corpus, capture, policy):
    from product_intelligence.evaluation.semantic_v2.policy import (
        evaluate_thresholds,
    )

    result = evaluate_direct_for_model(
        corpus, capture, capture.target_provider, capture.target_model
    )
    gates = evaluate_safety_gates(result)
    te = (
        evaluate_thresholds(policy, result.metrics)
        if policy is not None
        and policy_applies_to(policy, corpus.corpus_id, corpus.corpus_version)
        else None
    )
    decision, rationale = decide(result, gates, policy, te)
    return result, gates, decision, rationale


# ===========================================================================
# 1. The committed artifact loads strictly and is recognized APPROVED
# ===========================================================================


class TestApprovedArtifactOfRecord:
    def test_loads_strict_and_is_recognized_approved(
        self, approved_policy
    ) -> None:
        p = approved_policy
        assert p.status == "APPROVED"
        assert p.approved is True
        assert p.policy_id == "PI-SEMANTIC-V2-QUALIFICATION-POLICY"
        assert p.policy_version == "approved-1"
        assert APPROVED_POLICY_PATH.exists()
        raw = json.loads(
            APPROVED_POLICY_PATH.read_text(encoding="utf-8")
        )
        assert raw["policy_schema_version"] == POLICY_SCHEMA_VERSION

    def test_the_approval_authority_and_instant_are_the_record(
        self, approved_policy
    ) -> None:
        p = approved_policy
        # The actual approval instant of record: it matches the frozen
        # UTC instant grammar and is NOT a historical / fabricated
        # timestamp (the draft artifacts carry no instant at all).
        assert p.approved_utc is not None
        assert UTC_INSTANT_PATTERN.match(p.approved_utc)
        # The approval authority is identified accurately: ChatGPT
        # acting as Product Intelligence project lead under the project
        # governance workflow (no fabricated user approval or
        # signature).
        by = p.approved_by.lower()
        assert by.startswith("chatgpt")
        assert "product intelligence project lead" in by
        assert "project governance workflow" in by
        assert "user" not in by

    def test_the_rationale_records_the_explicit_approval_of_record(
        self, approved_policy
    ) -> None:
        p = approved_policy
        rationale = p.rationale
        # The explicit approval of record (not the contradictory
        # DRAFT-only wording).
        assert rationale.startswith("APPROVED qualification policy")
        assert "draft-2 policy contents" in rationale
        assert "This artifact is DRAFT" not in rationale
        assert "approval.approved is false" not in rationale
        # The approved qualification identity of record.
        assert "amax/qwen3.8-27b" in rationale
        assert "frozen Prompt 2.1" in rationale
        assert (
            "14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd"
            in rationale
        )
        # The accepted exposure caveat is preserved in the record.
        assert "11 of the 43" in rationale
        assert "32 of 43" in rationale
        assert "NOT a completely untouched independent holdout" in rationale
        # The development safety record is preserved in the record.
        assert "RPUAT-060 / 062 / 074" in rationale
        # The mechanical approval grants no production authority.
        assert "NO production authority" in rationale
        assert "formal qualification capture is not yet authorized" in rationale


# ===========================================================================
# 2. Applicability: 1.1.0 only (not 1.0.0, not 1.2.0)
# ===========================================================================


class TestApplicability:
    def test_applies_to_corpus_1_1_0(
        self, approved_policy, corpus_1_1
    ) -> None:
        assert policy_applies_to(
            approved_policy,
            corpus_1_1.corpus_id,
            corpus_1_1.corpus_version,
        )

    def test_does_not_apply_to_corpus_1_0_0_or_1_2_0(
        self, approved_policy, corpus_1_0, corpus_1_2
    ) -> None:
        assert not policy_applies_to(
            approved_policy,
            corpus_1_0.corpus_id,
            corpus_1_0.corpus_version,
        )
        assert not policy_applies_to(
            approved_policy,
            corpus_1_2.corpus_id,
            corpus_1_2.corpus_version,
        )
        # The explicit version grammar check as well.
        assert not policy_applies_to(
            approved_policy, "PI-SEMANTIC-V2-QUALIFICATION", "1.0.0"
        )
        assert not policy_applies_to(
            approved_policy, "PI-SEMANTIC-V2-QUALIFICATION", "1.2.0"
        )

    def test_draft_artifacts_remain_draft_and_unconverted(self) -> None:
        draft_1 = load_policy(POLICY_PATH)
        draft_2 = load_policy(DRAFT_2_POLICY_PATH)
        assert draft_1.status == "DRAFT"
        assert draft_1.approved is False
        assert draft_1.corpus_version == "1.0.0"
        assert draft_2.status == "DRAFT"
        assert draft_2.approved is False
        assert draft_2.corpus_version == "1.1.0"
        # Neither draft carries an approver or an instant.
        assert draft_1.approved_by is None
        assert draft_1.approved_utc is None
        assert draft_2.approved_by is None
        assert draft_2.approved_utc is None

    def test_the_approved_thresholds_are_the_preserved_values(
        self, approved_policy
    ) -> None:
        assert approved_policy.thresholds == APPROVED_THRESHOLDS
        # Equal to the reviewed draft-2 contents exactly.
        draft_2 = load_policy(DRAFT_2_POLICY_PATH)
        assert approved_policy.thresholds == draft_2.thresholds
        assert approved_policy.corpus_version == draft_2.corpus_version


# ===========================================================================
# 3. No-capture evaluation cannot produce QUALIFIED
# ===========================================================================


class TestNoCaptureCannotQualify:
    def test_no_capture_with_the_approved_policy_fails_closed(
        self, corpus_1_1, approved_policy
    ) -> None:
        from product_intelligence.evaluation.semantic_v2.policy import (
            evaluate_thresholds,
        )

        for route in (primary_route(), fallback_route()):
            result = evaluate_no_capture(
                corpus_1_1, route[0], route[1]
            )
            gates = evaluate_safety_gates(result)
            te = evaluate_thresholds(
                approved_policy, result.metrics
            )  # the approved policy applies to 1.1.0
            decision, rationale = decide(
                result, gates, approved_policy, te
            )
            # Never a pass: the all-NOT_CAPTURED baseline fails closed
            # at INCOMPLETE_COVERAGE once the policy is applicable +
            # approved (previously POLICY_PENDING under the DRAFT).
            assert decision != "QUALIFIED"
            assert decision == "INCOMPLETE_COVERAGE"
            assert any("not_captured=43" in r for r in rationale)

    def test_no_capture_with_the_draft_stays_policy_pending(
        self, corpus_1_1
    ) -> None:
        from product_intelligence.evaluation.semantic_v2.policy import (
            evaluate_thresholds,
        )

        draft_2 = load_policy(DRAFT_2_POLICY_PATH)
        route = primary_route()
        result = evaluate_no_capture(corpus_1_1, route[0], route[1])
        gates = evaluate_safety_gates(result)
        te = evaluate_thresholds(draft_2, result.metrics)
        decision, rationale = decide(result, gates, draft_2, te)
        assert decision == "POLICY_PENDING"
        assert any("DRAFT, not approved" in r for r in rationale)


# ===========================================================================
# 4. Safety failures retain precedence over the approved policy
# ===========================================================================


class TestSafetyPrecedence:
    def test_a_hard_safety_failure_beats_the_approved_policy(
        self, corpus_1_1, approved_policy, tmp_path
    ) -> None:
        # A fully correct declared capture EXCEPT one authoritative
        # hard-conflict false MATCH (CAPACITY, expected NO_MATCH):
        # the safety gate fails, and the decision is NOT_QUALIFIED
        # regardless of the approved policy (frozen precedence:
        # safety > policy approval > coverage > thresholds).
        path = write_direct_capture(
            tmp_path / "false_match.json",
            corpus_1_1,
            decisions={FALSE_MATCH_CASE: "MATCH"},
            capture_run_id="Q3BPF-TEST-FIXTURE-1",
        )
        from product_intelligence.evaluation.semantic_v2.direct_capture import (
            load_direct_capture,
        )

        capture = load_direct_capture(path)
        result, gates, decision, rationale = _decide_direct(
            corpus_1_1, capture, approved_policy
        )
        assert decision == "NOT_QUALIFIED"
        assert not gates["zero_false_match_on_always_hard_conflicts"].passed
        assert any(
            r.startswith("SAFETY_GATE_FAILED") for r in rationale
        )
        # The failure stays visible in the metrics too.
        assert result.metrics["hard_conflict_false_match_count"] == 1

    def test_a_perfect_capture_reaches_qualified_mechanism_only(
        self, corpus_1_1, approved_policy, tmp_path
    ) -> None:
        """Decision-mechanism proof (test scope): a fully correct
        declared capture under the approved policy reaches QUALIFIED.
        This is NOT an actual qualification — no live capture exists,
        no production authority is granted, and the qualification
        flag is not promoted."""
        path = write_direct_capture(
            tmp_path / "perfect.json",
            corpus_1_1,
            capture_run_id="Q3BPF-TEST-FIXTURE-2",
        )
        from product_intelligence.evaluation.semantic_v2.direct_capture import (
            load_direct_capture,
        )

        capture = load_direct_capture(path)
        result, gates, decision, rationale = _decide_direct(
            corpus_1_1, capture, approved_policy
        )
        assert decision == "QUALIFIED"
        assert all(g.passed for g in gates.values())
        assert len(gates) == len(HARD_SAFETY_GATES)
        m = result.metrics
        assert m["match_precision"]["value"] == "1.000000"
        assert m["match_recall"]["value"] == "1.000000"
        assert m["valid_structured_response_rate"]["value"] == "1.000000"
        assert m["counts"]["eligible_semantic_cases"] == 43
        assert m["counts"]["evaluated_cases"] == 43


# ===========================================================================
# 5. The eight hard safety gates remain mandatory and unchanged
# ===========================================================================


class TestGatesUnchanged:
    def test_the_approved_policy_carries_no_gate_or_threshold_amendment(
        self, approved_policy, corpus_1_1, tmp_path
    ) -> None:
        # The policy schema has no gate surface: gates are
        # harness-resident and mandatory regardless of the policy
        # state. A perfect capture evaluated with the approved policy
        # passes exactly the eight frozen gates.
        path = write_direct_capture(
            tmp_path / "gates.json",
            corpus_1_1,
            capture_run_id="Q3BPF-TEST-FIXTURE-3",
        )
        from product_intelligence.evaluation.semantic_v2.direct_capture import (
            load_direct_capture,
        )

        capture = load_direct_capture(path)
        result = evaluate_direct_for_model(
            corpus_1_1, capture, *primary_route()
        )
        gates = evaluate_safety_gates(result)
        assert set(gates) == set(HARD_SAFETY_GATES)
        assert all(g.passed for g in gates.values())
