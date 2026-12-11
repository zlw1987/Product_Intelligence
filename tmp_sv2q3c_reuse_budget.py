"""PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS — Workstream B:
exact result reuse + mechanical live-call budget for the RECALL-RECOVERY
diagnostic experiment scripts (``tmp_sv2rr_prompt_ab.py`` and
``tmp_sv2rr_prompt_ab_rr1.py``).

WHY THIS MODULE EXISTS
The accepted experiment of record (110 live calls, tmp_sv2rr stage JSONs)
carried two diagnostic-loop defects found by the independent review:

* ``_resumable`` checked the arm / prompt version / system-prompt digest /
  temperature / max_tokens / model / status — but NOT the actual current
  case input (user-prompt digest), NOT the complete relevant runtime
  configuration (request timeout, retry bound), NOT the output-contract
  identity, and NOT the expected-evidence identity — and the reuse
  decision was made BEFORE the actual case was constructed.
* no global ceiling existed at the TRANSPORT INVOCATION boundary: the
  loop counted completed cases, not actual transport invocations (retries
  and continuation invocations were not bounded).

This module is the narrow mechanical correction (pure stdlib — no Django,
no transport, no repository imports): the strengthened reuse contract and
the fail-closed invocation budget the scripts wire around their live call.
It is a task-scoped guard, NOT a generic experiment-management framework.

REUSE CONTRACT (all axes must be present in the recorded result AND equal
to the ACTUAL CURRENT identity, which is constructed from the real case
before any reuse decision — the mandated order):

* arm + prompt version;
* system-prompt identity and digest;
* ACTUAL case input / user-prompt digest (the per-case prompt digest);
* provider and model;
* complete relevant runtime configuration (provider, model, temperature,
  max_tokens, request timeout, retry bound);
* output-contract identity (file digests of the frozen response schema /
  parser / validator module + the arm's contract module — the real bytes
  of the contract the recorded output was classified under);
* expected-evidence identity where applicable (the RPUAT case id +
  expected relationship, or the corpus digest + corpus case id + expected
  sets).

A historical record that cannot satisfy the strengthened contract is
NEVER modified to manufacture the missing provenance: it is marked
non-reusable for future execution and preserved as historical evidence
(the scripts move a superseded record to
``doc["superseded_non_reusable_records"]`` — they never rewrite it in
place).

BUDGET (fail-closed, mechanical):
* the ceiling comes from the environment (``SV2RR_LIVE_CALL_CEILING``);
  absent / non-integer / non-positive means 0 — NO live calls are
  authorized for that invocation;
* each ACTUAL transport invocation consumes one unit — including retries
  (``acquire`` is called at the transport boundary, before every
  ``transport.complete``) and continuation invocations (``carried`` counts
  the invocations already persisted in the stage documents, so a resumed
  run cannot exceed the global ceiling);
* when the budget is exhausted, the record is written with status
  ``LIVE_CALL_BUDGET_EXHAUSTED`` and NO transport call is made.

All refusals/decisions are data returns or explicit raises — never
``assert`` (``python -O`` strips assert).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

__all__ = [
    "BudgetExhausted",
    "LiveCallBudget",
    "ceiling_from_env",
    "carried_invocations",
    "reuse_decision",
    "output_contract_identity",
    "REUSABLE_STATUSES",
    "IDENTITY_KEYS",
]

#: The ceiling environment variable (absent / invalid / <= 0 -> 0,
#: i.e. NO live calls authorized for that invocation).
CEILING_ENV = "SV2RR_LIVE_CALL_CEILING"

#: A recorded status is reusable for future execution only when it is a
#: bounded, preserved outcome (a failure / invalid output is preserved
#: as-is — never re-called to "improve" it; the Q3-B fixed-retry policy
#: shape: definitive outcomes are final).
REUSABLE_STATUSES: frozenset[str] = frozenset({
    "OK",
    "MALFORMED_JSON",
    "SCHEMA_INVALID",
    "MODEL_IDENTITY_MISMATCH",
    "EMPTY_RESPONSE",
    "HTTP_ERROR",
    "INVALID_PROVIDER_RESPONSE",
    "RESPONSE_DECODE_ERROR",
    "TIMEOUT",
    "DNS_ERROR",
    "TLS_ERROR",
    "CONNECTION_ERROR",
})

#: The identity axes the strengthened reuse contract binds (all must be
#: present in BOTH the recorded result and the current identity and be
#: exactly equal).
IDENTITY_KEYS: tuple[str, ...] = (
    "arm",
    "prompt_version",
    "system_prompt_sha256",
    "prompt_sha256",  # the ACTUAL case input / user-prompt digest
    "runtime_config",  # complete relevant runtime configuration
    "output_contract",  # file digests of the output contract
    "expected_evidence",  # expected-evidence identity (where applicable)
)


class BudgetExhausted(RuntimeError):
    """The global transport-invocation budget is exhausted; no further
    live call may be made (fail-closed)."""


def ceiling_from_env(name: str = CEILING_ENV) -> int:
    """The global live-call ceiling for this invocation family: the
    integer from ``name`` in the environment, or 0 when absent / invalid
    / non-positive (0 authorizes NO live calls — fail-closed)."""
    raw = os.environ.get(name)
    if raw is None:
        return 0
    try:
        value = int(str(raw).strip())
    except ValueError:
        return 0
    return value if value > 0 else 0


def carried_invocations(docs: list) -> int:
    """The transport invocations ALREADY persisted across the supplied
    stage documents (the continuation accounting: every recorded attempt
    — success or failure, including retries — is one invocation)."""
    total = 0
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        records = doc.get("records")
        if not isinstance(records, dict):
            continue
        for rec in records.values():
            if not isinstance(rec, dict):
                continue
            attempts = rec.get("attempts")
            if isinstance(attempts, list):
                total += len(attempts)
    return total


class LiveCallBudget:
    """The mechanical transport-invocation budget (fail-closed).

    ``ceiling`` is the GLOBAL ceiling for the invocation family;
    ``carried`` is the number of invocations already consumed by
    previously persisted stage documents (continuations cannot exceed the
    global ceiling). Each actual transport invocation calls ``acquire``
    at the transport boundary (before the call), which raises
    ``BudgetExhausted`` when the ceiling is reached. Retries are counted
    the same way (they are invocations).
    """

    def __init__(self, ceiling: int, *, carried: int = 0) -> None:
        if not isinstance(ceiling, int) or isinstance(ceiling, bool) \
                or ceiling < 0:
            raise ValueError("ceiling must be a non-negative int")
        if not isinstance(carried, int) or isinstance(carried, bool) \
                or carried < 0:
            raise ValueError("carried must be a non-negative int")
        self.ceiling = ceiling
        self.total = carried

    @property
    def remaining(self) -> int:
        return max(0, self.ceiling - self.total)

    @property
    def exhausted(self) -> bool:
        return self.total >= self.ceiling

    def acquire(self) -> int:
        """Consume one invocation unit at the transport boundary. Raises
        ``BudgetExhausted`` WITHOUT consuming when the ceiling is
        reached (the caller must then make NO transport call)."""
        if self.total >= self.ceiling:
            raise BudgetExhausted(
                f"global live-call budget exhausted (ceiling "
                f"{self.ceiling}, carried {self.total}); no transport "
                "call made"
            )
        self.total += 1
        return self.total


def reuse_decision(existing: object, current_identity: dict) -> tuple[bool, str]:
    """The strengthened reuse contract (Workstream B1 of record).

    Returns ``(reusable, reason)``. Reusable ONLY when the recorded
    result is a bounded preserved outcome AND carries EVERY identity
    axis of ``current_identity`` with EXACT equality. A historical record
    missing provenance is refused (marked non-reusable) — never patched.
    """
    if not isinstance(existing, dict):
        return False, "NO_EXISTING_RECORD"
    status = existing.get("status")
    if status not in REUSABLE_STATUSES:
        return False, f"STATUS_NOT_REUSABLE ({status})"
    missing = [key for key in IDENTITY_KEYS if key not in existing]
    if missing:
        return False, (
            "PROVENANCE_INCOMPLETE (recorded result lacks: "
            + ", ".join(missing)
            + " — preserved as historical evidence, not reusable for "
              "future execution)"
        )
    for key in IDENTITY_KEYS:
        if existing.get(key) != current_identity.get(key):
            return False, f"IDENTITY_MISMATCH ({key})"
    return True, "EXACT_IDENTITY_MATCH"


def output_contract_identity(
    repo_root: Path,
    arm_contract_relpath: str,
) -> dict:
    """The output-contract identity: SHA-256 of the REAL bytes of the
    frozen response schema / parser / validator module plus the arm's
    contract module (the system prompt + user-prompt builder the output
    was rendered under). If any of those bytes drift, recorded results
    are non-reusable (their output contract is not the current one)."""
    files = (
        "product_intelligence/research/semantic_v2.py",
        arm_contract_relpath,
    )
    digests = {}
    for rel in files:
        data = Path(repo_root, rel).read_bytes()
        digests[rel] = hashlib.sha256(data).hexdigest()
    return digests
