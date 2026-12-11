"""PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS — Workstream B:
regression nodes for the strengthened exact-identity reuse contract +
the mechanical fail-closed live-call budget at the transport invocation
boundary (``tmp_sv2q3c_reuse_budget`` — the narrow pure module the
RECALL-RECOVERY experiment scripts wire around their live call).

Every node is offline: no transport, no network, no Django database, no
live model call. The historical stage artifacts of record (the accepted
110-call experiment) are READ-ONLY inputs here — they are proven
non-reusable under the strengthened contract (their provenance is
preserved as historical evidence, never modified).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO_ROOT / "tmp_sv2q3c_reuse_budget.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "tmp_sv2q3c_reuse_budget_under_test", str(MODULE_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_RB = _load_module()


@pytest.fixture(scope="module")
def rb():
    return _RB


def _full_identity(**overrides) -> dict:
    identity = {
        "arm": "B",
        "prompt_version": "2.1",
        "system_prompt_sha256": "s" * 64,
        "prompt_sha256": "p" * 64,
        "runtime_config": {
            "provider": "amax",
            "model": "qwen3.8-27b",
            "temperature": 0.0,
            "max_attempts": 3,
            "max_tokens": 32768,
            "request_timeout_seconds": 300.0,
        },
        "output_contract": {
            "product_intelligence/research/semantic_v2.py": "o" * 64,
            "product_intelligence/semantic/contract_v2_1.py": "c" * 64,
        },
        "expected_evidence": {
            "kind": "rpuat",
            "rpuat_case_id": "RPUAT-001",
            "expected_relationship": "SAME_PRODUCT",
        },
    }
    for key, value in overrides.items():
        identity[key] = value
    return identity


def _record(identity: dict, status: str = "OK", **extra) -> dict:
    rec = dict(identity)
    rec["status"] = status
    rec.update(extra)
    return rec


# ---------------------------------------------------------------------------
# The fail-closed ceiling
# ---------------------------------------------------------------------------

def test_ceiling_from_env_is_fail_closed(rb, monkeypatch) -> None:
    monkeypatch.delenv("SV2RR_LIVE_CALL_CEILING", raising=False)
    assert rb.ceiling_from_env() == 0
    monkeypatch.setenv("SV2RR_LIVE_CALL_CEILING", "0")
    assert rb.ceiling_from_env() == 0
    monkeypatch.setenv("SV2RR_LIVE_CALL_CEILING", "-5")
    assert rb.ceiling_from_env() == 0
    monkeypatch.setenv("SV2RR_LIVE_CALL_CEILING", "garbage")
    assert rb.ceiling_from_env() == 0
    monkeypatch.setenv("SV2RR_LIVE_CALL_CEILING", "7")
    assert rb.ceiling_from_env() == 7


# ---------------------------------------------------------------------------
# The carried (continuation) accounting
# ---------------------------------------------------------------------------

def test_carried_invocations_count_persisted_attempts(rb) -> None:
    docs = [
        {"records": {
            "a": {"attempts": [1, 2]},
            "b": {"attempts": [1]},
            "c": {},  # no attempts (NOT_ELIGIBLE shape) -> 0
        }},
        {"records": {"d": {"attempts": [1, 2, 3]}}},
        {"no_records_key": True},
        None,
    ]
    assert rb.carried_invocations(docs) == 2 + 1 + 3


def test_carried_invocations_count_retries_as_invocations(rb) -> None:
    # a retried case (two attempts) is two invocations — the mandated
    # "count each actual transport invocation, including retries"
    docs = [{"records": {"r": {"attempts": [1, 1]}}}]
    assert rb.carried_invocations(docs) == 2


# ---------------------------------------------------------------------------
# The budget itself
# ---------------------------------------------------------------------------

def test_budget_acquire_enforces_the_ceiling(rb) -> None:
    budget = rb.LiveCallBudget(3, carried=1)
    assert budget.total == 1
    assert budget.remaining == 2
    assert budget.acquire() == 2
    assert budget.acquire() == 3
    assert budget.exhausted
    with pytest.raises(rb.BudgetExhausted):
        budget.acquire()
    assert budget.total == 3  # the refused acquire consumed nothing


def test_budget_zero_ceiling_allows_no_calls(rb) -> None:
    budget = rb.LiveCallBudget(0)
    assert budget.exhausted
    with pytest.raises(rb.BudgetExhausted):
        budget.acquire()


def test_budget_carried_above_ceiling_is_immediately_exhausted(rb) -> None:
    budget = rb.LiveCallBudget(10, carried=11)
    assert budget.exhausted
    with pytest.raises(rb.BudgetExhausted):
        budget.acquire()


def test_budget_constructor_validates(rb) -> None:
    with pytest.raises(ValueError):
        rb.LiveCallBudget(-1)
    with pytest.raises(ValueError):
        rb.LiveCallBudget(1, carried=-2)


# ---------------------------------------------------------------------------
# The strengthened reuse contract
# ---------------------------------------------------------------------------

def test_reuse_accepted_on_exact_identity_match(rb) -> None:
    identity = _full_identity()
    reusable, reason = rb.reuse_decision(_record(identity), identity)
    assert reusable is True
    assert reason == "EXACT_IDENTITY_MATCH"


def test_historical_record_shape_is_non_reusable(rb) -> None:
    """The accepted 110-call experiment's recorded results carry the
    pre-strengthening provenance shape (no output_contract / no
    expected_evidence): they are refused for future execution — never
    patched to manufacture the missing provenance."""
    identity = _full_identity()
    historical = _record(identity)
    historical.pop("output_contract")
    historical.pop("expected_evidence")
    reusable, reason = rb.reuse_decision(historical, identity)
    assert reusable is False
    assert reason.startswith("PROVENANCE_INCOMPLETE")
    assert "output_contract" in reason and "expected_evidence" in reason


def test_case_input_drift_is_refused(rb) -> None:
    identity = _full_identity()
    record = _record(identity)
    record["prompt_sha256"] = "q" * 64  # the actual case input moved
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (prompt_sha256)"


def test_system_prompt_drift_is_refused(rb) -> None:
    identity = _full_identity()
    record = _record(identity)
    record["system_prompt_sha256"] = "t" * 64
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (system_prompt_sha256)"


def test_runtime_config_drift_is_refused(rb) -> None:
    """The COMPLETE relevant runtime configuration is bound — a request
    timeout drift (invisible to the old temperature/max_tokens/model
    check) refuses reuse."""
    identity = _full_identity()
    record = _record(identity)
    record["runtime_config"] = dict(identity["runtime_config"])
    record["runtime_config"]["request_timeout_seconds"] = 600.0
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (runtime_config)"
    record["runtime_config"] = dict(identity["runtime_config"])
    record["runtime_config"]["model"] = "some-other-model"
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (runtime_config)"


def test_output_contract_drift_is_refused(rb) -> None:
    identity = _full_identity()
    record = _record(identity)
    record["output_contract"] = dict(identity["output_contract"])
    record["output_contract"][
        "product_intelligence/research/semantic_v2.py"] = "x" * 64
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (output_contract)"


def test_expected_evidence_drift_is_refused(rb) -> None:
    identity = _full_identity()
    record = _record(identity)
    record["expected_evidence"] = dict(identity["expected_evidence"])
    record["expected_evidence"]["rpuat_case_id"] = "RPUAT-002"
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (expected_evidence)"
    record["expected_evidence"] = dict(identity["expected_evidence"])
    record["expected_evidence"]["expected_relationship"] = "DIFFERENT_PRODUCT"
    reusable, reason = rb.reuse_decision(record, identity)
    assert reusable is False
    assert reason == "IDENTITY_MISMATCH (expected_evidence)"


def test_unbounded_statuses_are_not_reusable(rb) -> None:
    identity = _full_identity()
    for status in ("NOT_ELIGIBLE", "EXCEPTION", "LIVE_CALL_BUDGET_EXHAUSTED",
                   None):
        reusable, reason = rb.reuse_decision(_record(identity, status),
                                             identity)
        assert reusable is False, status
        assert reason.startswith("STATUS_NOT_REUSABLE"), status
    # a bounded preserved failure (a definitive / invalid outcome) with
    # the full identity IS reusable — it is never re-called to "improve"
    for status in ("MALFORMED_JSON", "SCHEMA_INVALID", "TIMEOUT"):
        reusable, reason = rb.reuse_decision(_record(identity, status),
                                             identity)
        assert reusable is True, status


def test_no_existing_record_is_not_reusable(rb) -> None:
    reusable, reason = rb.reuse_decision(None, _full_identity())
    assert reusable is False
    assert reason == "NO_EXISTING_RECORD"


# ---------------------------------------------------------------------------
# The output-contract identity binds the real bytes
# ---------------------------------------------------------------------------

def test_output_contract_identity_is_the_real_file_digests(rb) -> None:
    identity = rb.output_contract_identity(
        REPO_ROOT, "product_intelligence/semantic/contract_v2_1.py")
    assert set(identity) == {
        "product_intelligence/research/semantic_v2.py",
        "product_intelligence/semantic/contract_v2_1.py",
    }
    for rel, digest in identity.items():
        assert digest == hashlib.sha256(
            (REPO_ROOT / rel).read_bytes()).hexdigest()
    # arm A binds the 2.0 contract module — a distinct identity
    identity_a = rb.output_contract_identity(
        REPO_ROOT, "product_intelligence/semantic/contract_v2.py")
    assert identity_a != identity


# ---------------------------------------------------------------------------
# The budget at the transport invocation boundary (the wiring shape the
# scripts use: acquire BEFORE every transport.complete, retries included;
# an exhausted budget makes NO transport call)
# ---------------------------------------------------------------------------

class _RecordingTransport:
    def __init__(self, outcomes) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    def complete(self, **kwargs):
        self.calls += 1
        return self._outcomes.pop(0) if len(self._outcomes) > 1 \
            else self._outcomes[0]


def _simulated_case_run(budget, transport, retryable_statuses, max_attempts: int = 3) -> dict:
    """The scripts' boundary shape: one acquire per actual transport
    invocation (retries included); on exhaustion the attempt is recorded
    and NO transport call is made."""
    rec = {"attempts": [], "status": None, "decision": None}
    attempts = 0
    while True:
        attempts += 1
        try:
            budget.acquire()
        except _RB.BudgetExhausted:
            rec["attempts"].append({
                "attempt": attempts,
                "status": "LIVE_CALL_BUDGET_EXHAUSTED",
            })
            rec["status"] = "LIVE_CALL_BUDGET_EXHAUSTED"
            break
        outcome = transport.complete()
        rec["attempts"].append({"attempt": attempts, "status": outcome})
        if outcome in retryable_statuses and outcome != "OK" \
                and attempts < max_attempts:
            continue  # the Q3-B fixed-retry shape (retryable, counted)
        rec["status"] = outcome
        rec["decision"] = "MATCH" if outcome == "OK" else None
        break
    return rec


def test_budget_counts_retries_and_stops_before_the_next_call(rb) -> None:
    # ceiling 2, no carried: job 1 retries once (DNS_ERROR) then OK
    # (two invocations); job 2 must be refused WITHOUT a transport call.
    retryable = {"TIMEOUT", "DNS_ERROR", "TLS_ERROR", "CONNECTION_ERROR"}
    budget = rb.LiveCallBudget(2)
    transport = _RecordingTransport(["DNS_ERROR", "OK", "OK"])
    rec1 = _simulated_case_run(budget, transport, retryable)
    rec2 = _simulated_case_run(budget, transport, retryable)
    assert transport.calls == 2, "the exhausted job made a transport call"
    assert rec1["status"] == "OK"
    assert len(rec1["attempts"]) == 2  # the retry was counted
    assert rec2["status"] == "LIVE_CALL_BUDGET_EXHAUSTED"
    assert rec2["attempts"] == [
        {"attempt": 1, "status": "LIVE_CALL_BUDGET_EXHAUSTED"}]


def test_budget_zero_ceiling_makes_no_calls(rb, monkeypatch) -> None:
    monkeypatch.delenv("SV2RR_LIVE_CALL_CEILING", raising=False)
    budget = rb.LiveCallBudget(rb.ceiling_from_env())  # env absent -> 0
    transport = _RecordingTransport(["OK"])
    rec = _simulated_case_run(budget, transport, set())
    assert transport.calls == 0
    assert rec["status"] == "LIVE_CALL_BUDGET_EXHAUSTED"


def test_budget_continuation_cannot_exceed_the_global_ceiling(rb) -> None:
    # a continuation run: the family's persisted documents already
    # consumed 2 invocations; the global ceiling is 2 -> this run
    # authorizes ZERO new calls
    prior_docs = [{"records": {
        "a": {"attempts": [1]}, "b": {"attempts": [1]}}}]
    budget = rb.LiveCallBudget(2,
                               carried=rb.carried_invocations(prior_docs))
    transport = _RecordingTransport(["OK"])
    rec = _simulated_case_run(budget, transport, set())
    assert transport.calls == 0
    assert rec["status"] == "LIVE_CALL_BUDGET_EXHAUSTED"


# ---------------------------------------------------------------------------
# The historical stage artifacts of record (READ-ONLY): every accepted
# 110-call record is proven non-reusable under the strengthened contract
# (missing provenance axes) — and the artifacts are preserved untouched
# by this test (no write of any kind).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("artifact", [
    "tmp_sv2rr_experiment_stage1.json",
    "tmp_sv2rr_experiment_stage2.json",
    "tmp_sv2rr_experiment_stage1b_rr1.json",
])
def test_historical_stage_records_fail_the_strengthened_contract(
    rb, artifact
) -> None:
    path = REPO_ROOT / artifact
    assert path.exists(), f"the evidence of record is missing: {artifact}"
    doc = json.loads(path.read_text(encoding="utf-8"))
    seen = 0
    for job, rec in doc["records"].items():
        if not isinstance(rec, dict) or "status" not in rec:
            continue
        seen += 1
        identity = _full_identity()
        reusable, reason = rb.reuse_decision(rec, identity)
        if rec.get("status") in rb.REUSABLE_STATUSES:
            # the recorded results predate the strengthened provenance
            # axes — they cannot be reused for future execution
            assert reusable is False, job
            assert reason.startswith(
                ("PROVENANCE_INCOMPLETE", "IDENTITY_MISMATCH")), (job, reason)
    assert seen > 0, f"{artifact} carries no records at all"
