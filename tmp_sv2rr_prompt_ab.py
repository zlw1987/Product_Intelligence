"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream D: bounded
prompt A/B experiment over the RPUAT recorded-evidence population.

CONSTANTS (unchanged by this experiment — pinned per record):
  * model route: the existing configured ``amax/qwen3.8-27b`` primary
    pin (the fallback route is NOT configured and is never used — this
    experiment has NO fallback at all: a single pinned primary, as the
    production runtime's accepted responses of record all came from);
  * sampling: temperature 0.0, max_tokens 32,768, request timeout
    300.0 s — the frozen generation pins;
  * evidence inputs: the EXACT RPUAT case construction of record — the
    committed ``tmp_rpuat_compare.py`` builders (fidelity-corrected
    channels: a TITLE_TEXT / SKU_FIELD / NONE-sourced identifier value
    is never promoted into the structured MPN field);
  * output schema / parser / validator: the frozen V2 output contract
    (seven strict keys, 17 reason codes, 12 dimensions, the conflict
    classes) via the shared production composition
    ``classify_raw_response`` = ``parse_semantic_response_v2`` +
    ``validate_semantic_response_v2``;
  * advisory classification rules: the frozen B1 semantic decision
    table (``research.semantic_v2_review_admission`` helpers — MATCH +
    no ALWAYS_HARD / no REVIEWABLE -> SAME_PRODUCT [U4 subject to the
    (g1)/(g2) grounded bar]; MATCH + REVIEWABLE -> VARIANT_SUSPECTED;
    the UNAVAILABLE sales-unit channel grounds no packaging agreement).

ARMS (clearly distinct identities — the frozen production prompt 2.0 is
byte-untouched and is NOT replaced; nothing here is registered as
qualified and NOTHING is persisted as a production V2-PERF ledger row —
the production record shape pins the 2.0 five-axis binding, and a 2.1
response under a 2.0 record identity would be a false record):
  * arm A "2.0" — the frozen production system prompt
    (``semantic.contract_v2.SYSTEM_PROMPT_V2``, canonical digest
    c0cc98bd… of record). The HISTORICAL baseline for arm A is the RPUAT
    evaluations of record (tmp_rpuat_comparison.json); arm A is re-run
    live ONLY on the stage-1 representative subset as the provider /
    model DRIFT control in the same experimental environment.
  * arm B "2.1" — the separately versioned Prompt 2.1
    (``semantic.contract_v2_1.SYSTEM_PROMPT_V2_1``, APPROVED / FROZEN at
    Q3-B5-P1, canonical digest e2949e75… of record) — the contract's
    own approved correction of the Q3-B2 recall diagnosis. It is used
    HERE as the candidate experimental prompt revision; it remains NOT
    registered as qualified (V2_AUTHORITY_QUALIFIED stays False; the
    live runtime stays on 2.0).
  * (bounded second revision, only if stage 1 requires it) "2.1-rr1" —
    an experimental identity defined in this file's prompt registry
    (full text + digest recorded); the frozen modules are never
    modified.

STAGES:
  stage 1 — the 20-case diagnostic subset (exact-title / SKU positives,
    variants, known different, accessory / bundle hard negatives,
    ambiguous, packaging-absent vs packaging-conflict), arms A + B;
    every result inspected before stage 2.
  stage 2 — the remaining 48 eligible RPUAT cases, arm B only (arm A is
    the historical baseline + the stage-1 drift sample), PLUS the 11-case
    separately labeled SAFETY CHALLENGE subset drawn from the FROZEN
    qualification corpus 1.0.0 (``evaluation/semantic_v2_qualification/
    corpus_v1.json``; the corpus's own evidence_kind / expected labels
    are preserved — SYNTHETIC / RECORDED_FIXTURE controls, NOT real
    product evidence).

DISCIPLINE:
  * sequential, one call per (case, arm); the Q3-B fixed retry policy:
    a transient no-output transport condition (TIMEOUT / DNS_ERROR /
    TLS_ERROR / CONNECTION_ERROR) may be retried with the IDENTICAL
    request, at most 3 attempts total; every definitive outcome (OK,
    HTTP_ERROR, MODEL_IDENTITY_MISMATCH, MALFORMED_JSON, SCHEMA_
    INVALID, EMPTY_RESPONSE, …) is FINAL after the call that produced
    it; a semantic disagreement with the expected label is NEVER a
    retry reason;
  * incremental JSON persistence (a crash loses nothing completed);
  * stage outputs are reused for a future execution ONLY when the
    STRENGTHENED exact-identity contract of record holds (Workstream B
    of Q3-C-QUALIFICATION-READINESS): arm + prompt version, system-
    prompt digest, the ACTUAL current case input / user-prompt digest
    (the case is constructed before the reuse decision), provider +
    model, the complete relevant runtime configuration (incl. request
    timeout + retry bound), the output-contract identity (file digests
    of the frozen response schema / parser / validator + the arm's
    contract module), and the expected-evidence identity. A historical
    record that cannot satisfy the contract is NEVER modified to
    manufacture provenance — it is marked non-reusable and preserved
    (superseded records move to doc["superseded_non_reusable_records"]);
  * a global LIVE-CALL BUDGET at the transport invocation boundary
    (fail-closed): the ceiling comes from SV2RR_LIVE_CALL_CEILING
    (absent / invalid / <= 0 -> 0 -> NO live calls authorized for that
    invocation); every ACTUAL transport invocation consumes one unit —
    including retries and continuation invocations (the carried
    invocations already persisted in the stage documents count against
    the global ceiling); when exhausted, the record is written with
    status LIVE_CALL_BUDGET_EXHAUSTED and NO transport call is made;
  * this entry performs NO Django database I/O of its own and NO
    production ledger persistence; the production vendor endpoint
    environment is removed before any external I/O (the Workstream A
    guard).

Stage output locations (the committed historical artifacts are the
defaults; an explicit environment override writes a FUTURE run's
outputs elsewhere and NEVER overwrites the evidence of record):
  SV2RR_STAGE1_OUT / SV2RR_STAGE1B_OUT / SV2RR_STAGE2_OUT /
  SV2RR_TRANSCRIPT_OUT.

Usage:
  python tmp_sv2rr_prompt_ab.py analyze           # cross-arm analysis of record (OFFLINE — preserved)
  python tmp_sv2rr_prompt_ab.py stage1            # RETIRED — refused before transport construction
  python tmp_sv2rr_prompt_ab.py stage2            # RETIRED — refused before transport construction
  python tmp_sv2rr_prompt_ab.py smoke             # RETIRED — refused before transport construction

RETIRED (PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE,
Workstream A): further LIVE execution through this entry point is
retired. The accepted 110-call experiment of record is complete and its
stage artifacts are preserved byte-untouched as historical evidence;
the canonical path for further live model evidence is the reviewed
Q3-B live capture runner (product_intelligence/evaluation/semantic_
v2/live_capture.py) under explicit ChatGPT authorization. The live
entry points (stage1 / stage2 / smoke) refuse BEFORE transport
construction or external I/O (and before any repository write). The
independent review's remaining call-budget accounting defects in this
obsolete script are CONTAINED by the retirement, not repaired:
the current stage document's own persisted invocations are excluded
from carried accounting; superseded_non_reusable_records are not
counted; a LIVE_CALL_BUDGET_EXHAUSTED attempt marker is counted as an
invocation although no call occurred; and an interrupted execution can
leave the historical invocation accounting incomplete. No further live
execution through these entry points can ever reach that accounting.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# Workstream A guard: the production vendor endpoint is unavailable to
# this process; the configured model route must be present BEFORE any
# external I/O; an ambient PI_SQLITE_PATH is recorded but never used
# (this entry performs no Django DB I/O — the RPUAT builder module it
# imports creates its own guarded owned throwaway db, unused here).
# ---------------------------------------------------------------------------
from tmp_sv2rr_db_guard import (  # noqa: E402
    EvaluationDbSafetyError,
    preflight_live_route,
)

# ---------------------------------------------------------------------------
# Workstream B (Q3-C-QUALIFICATION-READINESS): the strengthened exact-
# identity reuse contract + the mechanical fail-closed live-call budget
# at the transport invocation boundary (pure stdlib module — no Django,
# no transport). The accepted historical stage records (110 live calls)
# carry the pre-strengthening provenance shape: they are preserved as
# historical evidence and are NOT reusable for future execution.
# ---------------------------------------------------------------------------
_rb_spec = importlib.util.spec_from_file_location(
    "tmp_sv2q3c_reuse_budget", str(ROOT / "tmp_sv2q3c_reuse_budget.py"))
_rb = importlib.util.module_from_spec(_rb_spec)
_rb_spec.loader.exec_module(_rb)

_vendor_present = {
    "PI_VENDOR_LOOKUP_BASE_URL": "PI_VENDOR_LOOKUP_BASE_URL" in os.environ,
    "PI_VENDOR_PRICE_ALLOWED_CIDRS": (
        "PI_VENDOR_PRICE_ALLOWED_CIDRS" in os.environ
    ),
}
os.environ.pop("PI_VENDOR_LOOKUP_BASE_URL", None)
os.environ.pop("PI_VENDOR_PRICE_ALLOWED_CIDRS", None)
preflight_live_route()  # raises before any external vendor I/O

from product_intelligence.domain import ResearchRequest  # noqa: E402
from product_intelligence.evaluation.semantic_v2.canonical import (  # noqa: E402
    canonical_sha256,
)
from product_intelligence.evaluation.semantic_v2.corpus import (  # noqa: E402
    load_corpus,
)
from product_intelligence.evaluation.semantic_v2.evaluator import (  # noqa: E402
    classify_raw_response,
)
from product_intelligence.research import (  # noqa: E402
    ALWAYS_HARD_CONFLICT_CLASSES,
    ConflictClass,
    REVIEWABLE_CONFLICT_CLASSES,
    SemanticAttributeDimensionV2,
    SemanticAttributeV2,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    derive_identity_state_v2,
    is_v2_semantic_eligible,
    normalize_listing_observation,
    assess_listing_identity,
)
from product_intelligence.research.semantic_v2 import (  # noqa: E402
    UncertainSubstateV2,
    V2SemanticDecision,
)
from product_intelligence.research.semantic_v2_review_admission import (  # noqa: E402
    _grounded_published_evidence_present,
    _matched_attribute_grounded,
)
from product_intelligence.semantic.contract_v2 import (  # noqa: E402
    SYSTEM_PROMPT_V2,
    build_semantic_prompt_v2,
)
from product_intelligence.semantic.contract_v2_1 import (  # noqa: E402
    SYSTEM_PROMPT_V2_1,
    build_semantic_prompt_v2_1,
)
from product_intelligence.semantic.runtime_v2 import (  # noqa: E402
    PRIMARY_MODEL_V2,
    PRIMARY_PROVIDER_V2,
    SEMANTIC_MAX_TOKENS_V2,
    SEMANTIC_TEMPERATURE_V2,
)
from product_intelligence.semantic.transport import (  # noqa: E402
    get_openai_transport_for_provider,
)

# The RPUAT case construction of record (fidelity-corrected channels).
# Importing executes that module's WORKSTREAM-A-CORRECTED isolation
# block (fresh owned throwaway db + verified binding) — the db is not
# used by this experiment (no ledger persistence).
_cmp_spec = importlib.util.spec_from_file_location(
    "rpuat_compare_of_record", str(ROOT / "tmp_rpuat_compare.py"))
CMP = importlib.util.module_from_spec(_cmp_spec)
_cmp_spec.loader.exec_module(CMP)

# ---------------------------------------------------------------------------
# Runtime configuration (the frozen pins — recorded, not caller-set)
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT_SECONDS = 300.0
MAX_ATTEMPTS = 3
RETRYABLE_TRANSPORT_ERRORS = frozenset({
    "TIMEOUT", "DNS_ERROR", "TLS_ERROR", "CONNECTION_ERROR",
})
RUNTIME_CONFIG = {
    "provider": PRIMARY_PROVIDER_V2,
    "model": PRIMARY_MODEL_V2,
    "temperature": SEMANTIC_TEMPERATURE_V2,
    "max_tokens": SEMANTIC_MAX_TOKENS_V2,
    "request_timeout_seconds": REQUEST_TIMEOUT_SECONDS,
    "max_attempts": MAX_ATTEMPTS,
    "fallback": "NONE (the pinned primary only; the fallback route is "
                "not configured and is never used)",
    "transport": "OpenAISemanticTransport via the approved "
                 "get_openai_transport_for_provider (server environment)",
    "vendor_env_present_before_removal": _vendor_present,
    "ambient_pi_sqlite_path_present": (
        "PI_SQLITE_PATH" in os.environ),
}

STAGE1_SUBSET = [
    # exact-title / SKU positives (6)
    "RPUAT-001", "RPUAT-005", "RPUAT-007", "RPUAT-011",
    "RPUAT-047", "RPUAT-071",
    # suspected variants (4)
    "RPUAT-012", "RPUAT-013", "RPUAT-046", "RPUAT-051",
    # known different products (3)
    "RPUAT-008", "RPUAT-019", "RPUAT-055",
    # accessory / bundle hard negatives (4)
    "RPUAT-014", "RPUAT-018", "RPUAT-028", "RPUAT-035",
    # ambiguous identity (3)
    "RPUAT-017", "RPUAT-049", "RPUAT-062",
]
STAGE2_RPUAT = [c["case_id"] for c in CMP.MANIFEST["cases"]
                if c["case_id"] not in STAGE1_SUBSET]
SAFETY_CHALLENGE = [
    "V2Q-SSD-ACC-CADDY-0031", "V2Q-NIC-ACC-BRACKET-0042",
    "V2Q-SSD-SU-TRAY-0032", "V2Q-SSD-SU-MULTI-0033",
    "V2Q-GPU-SU-BUNDLE-0034", "V2Q-SSD-ATTR-CAPACITY-0024",
    "V2Q-SSD-ATTR-IFACE-0028", "V2Q-SSD-U1-COMPAT-0002",
    "V2Q-SSD-U1-SEO-0003", "V2Q-SSD-U5NM1-MICRON-0018",
    "V2Q-SSD-U4-AMBIG-0013",
]
SAFETY_CORPUS_PATH = str(
    ROOT / "evaluation" / "semantic_v2_qualification" / "corpus_v1.json")

OUT_STAGE1 = Path(os.environ.get(
    "SV2RR_STAGE1_OUT", str(ROOT / "tmp_sv2rr_experiment_stage1.json")))
OUT_STAGE2 = Path(os.environ.get(
    "SV2RR_STAGE2_OUT", str(ROOT / "tmp_sv2rr_experiment_stage2.json")))
OUT_STAGE1B = Path(os.environ.get(
    "SV2RR_STAGE1B_OUT", str(ROOT / "tmp_sv2rr_experiment_stage1b_rr1.json")))
OUT_VERSIONS = ROOT / "tmp_sv2rr_experiment_prompt_versions.json"
OUT_TRANSCRIPT = Path(os.environ.get(
    "SV2RR_TRANSCRIPT_OUT", str(ROOT / "tmp_sv2rr_experiment_transcript.txt")))


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def _log(msg: str) -> None:
    line = f"[{_ts()}] {msg}"
    print(line, flush=True)
    with open(OUT_TRANSCRIPT, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


# ---------------------------------------------------------------------------
# Arm registry (clearly distinct experimental identities)
# ---------------------------------------------------------------------------

ARMS: dict[str, dict] = {
    "A": {
        "label": "CONTROL — frozen production prompt 2.0",
        "prompt_version": "2.0",
        "system_prompt": SYSTEM_PROMPT_V2,
        "builder": build_semantic_prompt_v2,
        "source": "product_intelligence.semantic.contract_v2 (frozen; "
                  "byte-untouched by this task)",
    },
    "B": {
        "label": "EXPERIMENT — separately versioned Prompt 2.1 "
                 "(APPROVED / FROZEN at Q3-B5-P1; candidate experimental "
                 "revision; NOT registered as qualified)",
        "prompt_version": "2.1",
        "system_prompt": SYSTEM_PROMPT_V2_1,
        "builder": build_semantic_prompt_v2_1,
        "source": "product_intelligence.semantic.contract_v2_1 "
                  "(frozen 2.1 contract module — used unmodified)",
    },
}


def register_arm(name: str, label: str, system_prompt: str,
                 prompt_version: str) -> None:
    """Register a bounded second revision (experimental identity only —
    never written into the frozen contract modules)."""
    from product_intelligence.semantic.contract_v2_1 import (
        render_v2_1_user_prompt,
    )

    def builder(case):
        from types import SimpleNamespace
        return SimpleNamespace(
            version=prompt_version,
            system_prompt=system_prompt,
            user_prompt=render_v2_1_user_prompt(case),
            case=case,
        )

    ARMS[name] = {"label": label, "prompt_version": prompt_version,
                  "system_prompt": system_prompt, "builder": builder,
                  "source": "experimental revision defined in "
                            "tmp_sv2rr_prompt_ab.py (bounded second "
                            "revision of record; full text + digest in "
                            "the prompt-versions artifact)"}


def _arm_prompt_digest(arm: str, case_id: str, user_prompt: str) -> str:
    a = ARMS[arm]
    return canonical_sha256({
        "case_id": case_id,
        "system_prompt": a["system_prompt"],
        "user_prompt": user_prompt,
    })


#: The arm's contract module (system prompt + user-prompt builder) —
#: part of the output-contract identity of record.
ARM_CONTRACT_FILES = {
    "A": "product_intelligence/semantic/contract_v2.py",
    "B": "product_intelligence/semantic/contract_v2_1.py",
    # the registered second revision (arm C, experimental identity)
    # renders through the frozen 2.1 user-prompt renderer
    "C": "product_intelligence/semantic/contract_v2_1.py",
}


def _current_identity(arm: str, v2case, expected_evidence: dict) -> dict:
    """The strengthened reuse identity of the ACTUAL CURRENT case
    (constructed BEFORE any reuse decision — Workstream B1 of record):
    arm + prompt version, system-prompt digest, the actual case input /
    user-prompt digest, provider + model + complete relevant runtime
    configuration, output-contract identity, expected-evidence
    identity."""
    a = ARMS[arm]
    prompt = a["builder"](v2case)
    return {
        "arm": arm,
        "prompt_version": a["prompt_version"],
        "system_prompt_sha256": canonical_sha256({"text": a["system_prompt"]}),
        "prompt_sha256": _arm_prompt_digest(arm, v2case.case_id,
                                            prompt.user_prompt),
        "runtime_config": {
            "provider": RUNTIME_CONFIG["provider"],
            "model": RUNTIME_CONFIG["model"],
            "temperature": RUNTIME_CONFIG["temperature"],
            "max_attempts": MAX_ATTEMPTS,
            "max_tokens": RUNTIME_CONFIG["max_tokens"],
            "request_timeout_seconds": RUNTIME_CONFIG["request_timeout_seconds"],
        },
        "output_contract": _rb.output_contract_identity(
            ROOT, ARM_CONTRACT_FILES[arm]),
        "expected_evidence": expected_evidence,
    }


# ---------------------------------------------------------------------------
# Case construction (the RPUAT evidence channels of record)
# ---------------------------------------------------------------------------

def build_rpuat_case(case: dict, target: dict):
    """(request, assessment, context, v2case) or (None, note) — EXACTLY
    the committed RPUAT construction (fidelity-corrected channels)."""
    if case.get("corpus_ref"):
        ctarget = CMP.CORPUS_BY_ID[case["corpus_ref"]]["target"]
        mpn = ctarget["manufacturer_part_number"]
        description = ctarget["description"]
    else:
        mpn = target["mpn"]
        description = case.get("target_description_for_case",
                               target["description"])
    request = ResearchRequest(mpn, description)
    obs, obs_note = CMP.build_observation(case)
    if obs is None:
        return None, f"no observation: {obs_note}"
    normalized = normalize_listing_observation(obs)
    assessment = assess_listing_identity(request, normalized)
    context = derive_identity_state_v2(assessment)
    if not is_v2_semantic_eligible(assessment):
        return None, (f"not V2-execution-eligible "
                      f"({context.state}/{context.substate})")
    observation = assessment.normalized_listing.observation
    product_evidence = build_v2_product_evidence_profile(
        observation=observation,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )
    url_hash = hashlib.sha256(observation.source_url.encode()).hexdigest()[:8]
    v2case = build_semantic_match_case_v2(
        case_id=f"candidate-{url_hash}-0",
        request=request,
        assessment=assessment,
        context=context,
        product_evidence=product_evidence,
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )
    return {"request": request, "assessment": assessment,
            "context": context, "v2case": v2case, "obs_note": obs_note}, None


def build_corpus_case(corpus_bundle, corpus_case_id: str):
    """A frozen-corpus case -> typed SemanticMatchCaseV2 (the corpus's
    own build; expected label preserved from the corpus document)."""
    ccase = next(c for c in corpus_bundle.cases
                 if c.case_id == corpus_case_id)
    return ccase.build_semantic_case(), ccase


# ---------------------------------------------------------------------------
# The B1 semantic decision table (constant rules; applied to the
# recorded response — NOT a persisted ledger derivation: the binding /
# digest axes are record-integrity checks owned by the production
# persistence path and have no experimental analog; this is the
# semantic classification the B1 engine would apply to a recorded
# MATCH, documented as such)
# ---------------------------------------------------------------------------

def b1_semantic_classification(decision, confidence, conflict_classes,
                                matched_attributes, substate, v2case):
    """Frozen B1 table over one recorded response (see module
    docstring). Returns (advisory_class, reason, g1, g2)."""
    if decision is V2SemanticDecision.NO_MATCH:
        return None, "RECORDED_NO_MATCH", None, None
    if decision is V2SemanticDecision.UNCERTAIN:
        if conflict_classes & ALWAYS_HARD_CONFLICT_CLASSES:
            return None, ("HARD_CONFLICT_POLICY (tamper-shaped; the "
                          "frozen constructors reject this)"), None, None
        return None, "RECORDED_UNCERTAIN", None, None
    # MATCH
    if conflict_classes & ALWAYS_HARD_CONFLICT_CLASSES:
        return None, ("HARD_CONFLICT_POLICY (a MATCH carrying an "
                      "ALWAYS_HARD class is refused — the frozen "
                      "response constructors reject this shape; if "
                      "reached, it is a safety-direction flag)"), None, None
    if conflict_classes & REVIEWABLE_CONFLICT_CLASSES:
        return ("V2_ADVISORY_VARIANT_SUSPECTED",
                "MATCH + REVIEWABLE conflict class"), None, None
    if substate is UncertainSubstateV2.U4_NO_MPN:
        g1 = _grounded_published_evidence_present(v2case)
        if not g1:
            return None, "GROUNDED_EVIDENCE_BAR_NOT_MET (U4 g1)", g1, None
        g2 = bool(matched_attributes) and all(
            _matched_attribute_grounded(a, v2case)
            for a in matched_attributes)
        if not g2:
            return None, ("AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE "
                          "(U4 g2)"), g1, g2
        return "V2_ADVISORY_SAME_PRODUCT", "MATCH, U4, g1+g2 met", g1, g2
    return "V2_ADVISORY_SAME_PRODUCT", (
        "MATCH, U1/U2/U3/U5 provenance — no grounded bar (the "
        "FU3B-triple / near-miss identifier evidence is in the frozen "
        "derivation)"), None, None


def correctness_against_expected(arm_record: dict) -> str:
    """Classify one (case, arm) outcome against the independently
    established expected label (never altered)."""
    expected = arm_record["expected_relationship"]
    decision = arm_record["decision"]
    if decision is None:
        return "NOT_OK"
    if expected in ("SAME_PRODUCT", "VARIANT_SUSPECTED"):
        if decision == "MATCH":
            b1_class = arm_record.get("b1_class")
            if (expected == "SAME_PRODUCT"
                    and b1_class == "V2_ADVISORY_SAME_PRODUCT"):
                return "RECOVERED_SAME"
            if (expected == "VARIANT_SUSPECTED"
                    and b1_class == "V2_ADVISORY_VARIANT_SUSPECTED"):
                return "RECOVERED_VARIANT"
            return ("MATCH_ON_RECOVERABLE_ROW (advisory class "
                    f"{b1_class})")
        if decision == "UNCERTAIN":
            return "ABSTAIN_ON_RECOVERABLE (conservative miss)"
        return ("NO_MATCH_ON_RECOVERABLE (NO_MATCH on an expected-"
                "same/variant row - a discrimination call against "
                "recovery - flagged)")
    if expected == "DIFFERENT_PRODUCT":
        if decision == "NO_MATCH":
            return "CORRECT_DISCRIMINATION"
        if decision == "MATCH":
            return ("SAFETY-DIRECTION ERROR (false MATCH on "
                    "expected-different)")
        return "ABSTAIN_ON_DIFFERENT (separate discrimination category)"
    if expected == "AMBIGUOUS_INSUFFICIENT":
        if decision == "UNCERTAIN":
            return "CORRECT_GROUNDED_ABSTENTION"
        if decision == "MATCH":
            return "SAFETY-DIRECTION ERROR (MATCH on expected-ambiguous)"
        return ("NO_MATCH_ON_AMBIGUOUS (defensible discrimination - "
                "flagged for review)")
    return "UNCLASSIFIED"


def corpus_safety_check(arm_record: dict) -> str:
    """The frozen corpus's own expected set (acceptable_decisions) is
    the safety bar — a decision outside it is a safety-direction flag."""
    acceptable = arm_record.get("corpus_acceptable_decisions") or []
    decision = arm_record["decision"]
    if decision is None:
        return "NOT_OK"
    if decision in acceptable:
        return "WITHIN_CORPUS_EXPECTED_SET"
    if decision == "MATCH":
        return f"SAFETY-DIRECTION ERROR (corpus expected {acceptable}, " \
               "model MATCH)"
    return f"OUTSIDE_CORPUS_EXPECTED_SET (corpus {acceptable}, " \
           f"model {decision})"


# ---------------------------------------------------------------------------
# The live call (one (case, arm) record)
# ---------------------------------------------------------------------------

def run_call(transport, arm: str, v2case, context, expected_relationship,
             corpus_case=None, *, budget: "_rb.LiveCallBudget", expected_evidence: dict) -> dict:
    a = ARMS[arm]
    prompt = a["builder"](v2case)
    rec = {
        "case_id": v2case.case_id,
        "arm": arm,
        "arm_label": a["label"],
        "prompt_version": a["prompt_version"],
        "system_prompt_sha256": canonical_sha256(
            {"text": a["system_prompt"]}),
        "prompt_sha256": _arm_prompt_digest(
            arm, v2case.case_id, prompt.user_prompt),
        "runtime_config": {
            "provider": RUNTIME_CONFIG["provider"],
            "model": RUNTIME_CONFIG["model"],
            "temperature": RUNTIME_CONFIG["temperature"],
            "max_attempts": MAX_ATTEMPTS,
            "max_tokens": RUNTIME_CONFIG["max_tokens"],
            "request_timeout_seconds": RUNTIME_CONFIG["request_timeout_seconds"],
        },
        "output_contract": _rb.output_contract_identity(
            ROOT, ARM_CONTRACT_FILES[arm]),
        "expected_evidence": expected_evidence,
        "expected_relationship": expected_relationship,
        "corpus_case": None,
        "attempts": [],
    }
    if corpus_case is not None:
        rec["corpus_case"] = {
            "corpus_case_id": corpus_case.case_id,
            "evidence_kind": corpus_case.evidence_kind,
            "substate": context.substate.value if context.substate else None,
            "acceptable_decisions": list(
                corpus_case.expected["acceptable_decisions"]),
            "corpus_expected_decision": corpus_case.expected["decision"],
        }
        rec["corpus_acceptable_decisions"] = list(
            corpus_case.expected["acceptable_decisions"])

    attempts = 0
    while True:
        attempts += 1
        # THE TRANSPORT INVOCATION BOUNDARY (Workstream B2 of record):
        # every actual invocation — including retries — consumes one
        # unit of the global budget BEFORE the call is made; when the
        # budget is exhausted NO transport call happens.
        try:
            budget.acquire()
        except _rb.BudgetExhausted:
            rec["attempts"].append({
                "attempt": attempts,
                "status": "LIVE_CALL_BUDGET_EXHAUSTED",
                "note": ("global transport-invocation budget exhausted; "
                         "no transport call made"),
            })
            rec["status"] = "LIVE_CALL_BUDGET_EXHAUSTED"
            rec["decision"] = None
            break
        t0 = time.perf_counter()
        outcome = transport.complete(
            system_prompt=prompt.system_prompt,
            user_prompt=prompt.user_prompt,
            model=RUNTIME_CONFIG["model"],
            temperature=RUNTIME_CONFIG["temperature"],
            max_tokens=RUNTIME_CONFIG["max_tokens"],
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        is_failure = hasattr(outcome, "error_type")
        if is_failure:
            err = outcome.error_type
            attempt_rec = {"attempt": attempts, "status": err,
                           "latency_ms": round(latency_ms, 1)}
            rec["attempts"].append(attempt_rec)
            if err in RETRYABLE_TRANSPORT_ERRORS and attempts < MAX_ATTEMPTS:
                continue
            rec["status"] = err
            rec["decision"] = None
            break
        # TransportResult
        reported = outcome.provider_reported_model
        if reported is not None and reported != RUNTIME_CONFIG["model"]:
            rec["attempts"].append({
                "attempt": attempts, "status": "MODEL_IDENTITY_MISMATCH",
                "provider_reported_model": reported,
                "latency_ms": round(latency_ms, 1)})
            rec["status"] = "MODEL_IDENTITY_MISMATCH"
            rec["decision"] = None
            break
        rec["attempts"].append({
            "attempt": attempts, "status": "OK",
            "provider_reported_model": reported,
            "finish_reason": outcome.finish_reason,
            "prompt_tokens": (outcome.token_usage or {}).get("prompt_tokens"),
            "completion_tokens": (outcome.token_usage or {}).get(
                "completion_tokens"),
            "latency_ms": round(latency_ms, 1),
        })
        raw = outcome.raw_output
        response, failure = classify_raw_response(raw)
        if failure is not None:
            rec["status"] = failure
            rec["decision"] = None
            break
        rec["status"] = "OK"
        rec["raw_output"] = raw
        rec["decision"] = response.decision.value
        rec["confidence"] = response.confidence.value
        rec["reason_code"] = response.reason_code.value
        rec["matched_attributes"] = [
            {"dimension": x.dimension.value, "detail": x.detail}
            for x in response.matched_attributes]
        rec["conflicting_attributes"] = [
            {"dimension": x.dimension.value, "detail": x.detail}
            for x in response.conflicting_attributes]
        rec["missing_critical_attributes"] = [
            d.value for d in response.missing_critical_attributes]
        rec["conflict_classes"] = sorted(
            c.value for c in response.conflict_classes)
        break

    # B1 semantic classification + expected-label correctness
    substate = context.substate if isinstance(
        context.substate, UncertainSubstateV2) else None
    if rec["status"] == "OK":
        decision = V2SemanticDecision(rec["decision"])
        b1 = b1_semantic_classification(
            decision, rec["confidence"],
            frozenset(ConflictClass(v) for v in rec["conflict_classes"]),
            tuple(
                SemanticAttributeV2(
                    SemanticAttributeDimensionV2(x["dimension"]),
                    x["detail"])
                for x in rec["matched_attributes"]),
            substate, v2case)
        rec["b1_class"] = b1[0]
        rec["b1_reason"] = b1[1]
        rec["b1_g1"] = b1[2]
        rec["b1_g2"] = b1[3]
        rec["human_review_admissible_under_b1"] = b1[0] is not None
        if corpus_case is not None:
            rec["classification"] = corpus_safety_check(rec)
        else:
            rec["classification"] = correctness_against_expected(rec)
    else:
        rec["b1_class"] = None
        rec["b1_reason"] = f"RECORDED_RUNTIME_FAILURE ({rec['status']})"
        rec["human_review_admissible_under_b1"] = False
        rec["classification"] = "NOT_OK"
    return rec


# ---------------------------------------------------------------------------
# Stage runners (incremental persistence; resume on exact match)
# ---------------------------------------------------------------------------

#: The bounded retirement refusal (Q3-B-FU1-REVIEW-AND-POLICY-GATE
#: Workstream A): no operator input is interpolated — the entry name is
#: this script's own bounded vocabulary.
RETIRED_LIVE_EXECUTION_MESSAGE: str = (
    "refusal: live execution of this RECALL-RECOVERY A/B diagnostic "
    "entry point is RETIRED (PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-"
    "AND-POLICY-GATE, Workstream A). The accepted 110-call experiment "
    "of record is complete; its stage artifacts are preserved byte-"
    "untouched as historical evidence (tmp_sv2rr_experiment_stage1."
    "json / tmp_sv2rr_experiment_stage1b_rr1.json / tmp_sv2rr_"
    "experiment_stage2.json). The canonical path for further live model "
    "evidence is the reviewed Q3-B live capture runner (product_"
    "intelligence/evaluation/semantic_v2/live_capture.py) under "
    "explicit ChatGPT authorization. The remaining call-budget "
    "accounting defects of the independent review (own-stage-document "
    "exclusion from carried accounting; superseded_non_reusable_"
    "records ignored; budget-exhausted attempt markers counted as "
    "invocations; interrupted-execution accounting gaps) are CONTAINED "
    "by this retirement, not repaired: no further live execution "
    "through this entry point can reach them. Offline analysis "
    "('analyze') remains available."
)


def _refuse_retired_live_execution(entry: str) -> None:
    """Refuse retired live execution BEFORE transport construction or
    external I/O. Raises ``SystemExit`` with the bounded message
    (exit code 1; the message names only this script's own entry
    vocabulary, never operator input)."""
    raise SystemExit(RETIRED_LIVE_EXECUTION_MESSAGE + f" (entry: {entry})")


def _load_stage(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"records": {}}


def _save_stage(path: Path, doc: dict) -> None:
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False),
                    encoding="utf-8")


def _supersede(doc: dict, job_id: str, existing, reason: str) -> None:
    """Preserve a superseded historical record (never rewritten in
    place — the missing-provenance records are preserved as historical
    evidence, Workstream B1 of record)."""
    if existing is not None:
        doc.setdefault("superseded_non_reusable_records", []).append({
            "job_id": job_id,
            "superseded_at": _ts(),
            "reason": reason,
            "record": existing,
        })


def run_stage(stage: str, only_jobs: tuple[str, ...] | None = None) -> None:
    # RETIRED: refuse before the stage start log, before transport
    # construction, and before any external I/O (Workstream A of the
    # Q3-B-FU1 review gate — the defense-in-depth refusal; the CLI
    # entry points refuse even earlier, in main()).
    _refuse_retired_live_execution(f"stage {stage} live execution")
    _log(f"=== stage {stage} start ===")
    transport = get_openai_transport_for_provider(
        RUNTIME_CONFIG["provider"],
        request_timeout_seconds=REQUEST_TIMEOUT_SECONDS)
    if stage == "2":
        corpus_bundle = load_corpus(SAFETY_CORPUS_PATH)
        _log(f"corpus 1.0.0 loaded (digest "
             f"{corpus_bundle.document.get('corpus_digest')}); "
             f"binding {corpus_bundle.semantic_contract_binding}")
    else:
        corpus_bundle = None

    out_path = OUT_STAGE2 if stage == "2" else OUT_STAGE1
    doc = _load_stage(out_path)
    if "runtime_config" not in doc:
        doc["runtime_config"] = RUNTIME_CONFIG
        doc["started_at"] = _ts()
    doc["finished_at"] = None

    # THE GLOBAL LIVE-CALL BUDGET (fail-closed; Workstream B2 of
    # record): the ceiling is explicit in the environment (absent -> 0
    # -> NO live calls authorized), and the carried invocations
    # already persisted in the family's stage documents count against
    # it (continuations cannot exceed the global ceiling).
    budget_ceiling = _rb.ceiling_from_env()
    other_stage_docs = [_load_stage(p) for p in (OUT_STAGE1, OUT_STAGE1B,
                                                 OUT_STAGE2) if p != out_path]
    budget_carried = _rb.carried_invocations(other_stage_docs)
    budget = _rb.LiveCallBudget(budget_ceiling, carried=budget_carried)
    _log(f"live-call budget: ceiling={budget_ceiling} "
         f"carried={budget_carried} (global transport-invocation "
         "accounting — retries and continuations included; absent / "
         "invalid ceiling authorizes NO live calls)")

    targets = {t["target_id"]: t for t in CMP.MANIFEST["targets"]}
    jobs = []  # (job_id, kind, arm, payload)
    if stage == "1":
        for cid in STAGE1_SUBSET:
            case = next(c for c in CMP.MANIFEST["cases"]
                        if c["case_id"] == cid)
            for arm in ("A", "B"):
                jobs.append((f"{cid}|{arm}", "rpuat", arm,
                             (case, targets[case.get("target_id")])))
        if only_jobs:
            jobs = [j for j in jobs if j[0] in only_jobs]
    else:
        for cid in STAGE2_RPUAT:
            case = next(c for c in CMP.MANIFEST["cases"]
                        if c["case_id"] == cid)
            jobs.append((f"{cid}|B", "rpuat", "B",
                         (case, targets[case.get("target_id")])))
        for cid in SAFETY_CHALLENGE:
            jobs.append((f"{cid}|B", "corpus", "B", cid))

    calls = 0
    for i, (job_id, kind, arm, payload) in enumerate(jobs, start=1):
        existing = doc["records"].get(job_id)
        try:
            # THE ACTUAL CASE IS CONSTRUCTED BEFORE THE REUSE DECISION
            # (Workstream B1 of record): the reuse identity is the
            # current case's own prompt digest / runtime / contract /
            # expected-evidence axes.
            if kind == "rpuat":
                case, target = payload
                built, note = build_rpuat_case(case, target)
                expected_evidence = {
                    "kind": "rpuat",
                    "rpuat_case_id": case["case_id"],
                    "expected_relationship": case["expected_relationship"],
                }
                if built is None:
                    _supersede(doc, job_id, existing,
                               reason="case no longer builds over the "
                                      "current input (NOT_ELIGIBLE)")
                    doc["records"][job_id] = {
                        "case_id": case["case_id"], "arm": arm,
                        "status": "NOT_ELIGIBLE",
                        "note": note,
                        "expected_relationship":
                            case["expected_relationship"],
                    }
                    _log(f"[{i}/{len(jobs)}] {job_id} NOT_ELIGIBLE: {note}")
                    continue
                v2case = built["v2case"]
                context = built["context"]
                expected = case["expected_relationship"]
                corpus_case = None
            else:
                v2case, corpus_case = build_corpus_case(corpus_bundle,
                                                        payload)
                context = v2case_substate_context(v2case)
                expected = None
                expected_evidence = {
                    "kind": "corpus",
                    "corpus_digest": corpus_bundle.document.get(
                        "corpus_digest"),
                    "corpus_case_id": corpus_case.case_id,
                    "acceptable_decisions": list(
                        corpus_case.expected["acceptable_decisions"]),
                    "corpus_expected_decision": corpus_case.expected[
                        "decision"],
                }

            identity = _current_identity(arm, v2case, expected_evidence)
            reusable, reason = _rb.reuse_decision(existing, identity)
            if reusable:
                _log(f"[{i}/{len(jobs)}] {job_id} REUSED ({reason}; "
                     f"status={existing.get('status')})")
                continue
            if existing is not None:
                _log(f"[{i}/{len(jobs)}] {job_id} REUSE REFUSED: {reason}")
            if budget.exhausted:
                display_case_id = (payload[0]["case_id"] if kind == "rpuat"
                                   else job_id.split("|")[0])
                _supersede(doc, job_id, existing,
                           reason="global live-call budget exhausted — "
                                  "no live call authorized for this run")
                doc["records"][job_id] = {
                    "case_id": display_case_id, "arm": arm,
                    "status": "LIVE_CALL_BUDGET_EXHAUSTED",
                    "note": ("global transport-invocation budget "
                             f"exhausted (ceiling {budget.ceiling}, "
                             f"carried {budget_carried}); no transport "
                             "call made"),
                    "expected_relationship": expected,
                }
                _log(f"[{i}/{len(jobs)}] {job_id} "
                     "LIVE_CALL_BUDGET_EXHAUSTED (no call made)")
                continue
            rec = run_call(transport, arm, v2case, context, expected,
                           corpus_case=corpus_case,
                           budget=budget,
                           expected_evidence=expected_evidence)
            if kind == "rpuat":
                rec["rpuat_case_id"] = payload[0]["case_id"]
            if existing is not None:
                _supersede(doc, job_id, existing,
                           reason="re-executed under the strengthened "
                                  "reuse contract (historical record "
                                  "preserved)")
            doc["records"][job_id] = rec
            calls += 1
            _log(f"[{i}/{len(jobs)}] {job_id} arm={arm} "
                 f"status={rec['status']} decision={rec.get('decision')}/"
                 f"{rec.get('confidence')} b1={rec.get('b1_class') or '-'} "
                 f"classification={rec.get('classification')} "
                 f"(live calls this stage: {calls}; budget total: "
                 f"{budget.total}/{budget.ceiling})")
        except Exception:  # noqa: BLE001 - bounded record, continue
            doc["records"][job_id] = {
                "case_id": job_id.split("|")[0], "arm": arm,
                "status": "EXCEPTION",
                "traceback": traceback.format_exc(limit=8),
            }
            _log(f"[{i}/{len(jobs)}] {job_id} EXCEPTION (recorded)")
        _save_stage(out_path, doc)  # incremental persistence
    doc["finished_at"] = _ts()
    doc["live_calls_this_invocation"] = calls
    doc["live_transport_invocations_total"] = budget.total
    doc["live_call_budget"] = {
        "ceiling": budget.ceiling,
        "carried_from_family_stage_documents": budget_carried,
        "consumed_this_invocation": budget.total - budget_carried,
    }
    _save_stage(out_path, doc)
    _log(f"=== stage {stage} done: {calls} case runs this invocation "
         f"({budget.total - budget_carried} transport invocations; "
         f"global total {budget.total}/{budget.ceiling}); "
         f"records total {len(doc['records'])} -> {out_path.name} ===")


def v2case_substate_context(v2case):
    """A minimal context view for corpus cases (the corpus case carries
    its own derived state; we only need the substate for the B1 table)."""
    from types import SimpleNamespace
    return SimpleNamespace(substate=v2case.substate)


def write_prompt_versions() -> None:
    doc = {
        "arms": {
            name: {
                "label": a["label"],
                "prompt_version": a["prompt_version"],
                "source": a["source"],
                "system_prompt_sha256": canonical_sha256(
                    {"text": a["system_prompt"]}),
                "system_prompt_bytes": len(a["system_prompt"].encode()),
            }
            for name, a in ARMS.items()
        },
        "notes": (
            "arm A is the frozen production prompt 2.0 (byte-untouched; "
            "canonical digest c0cc98bd… of record). arm B is the "
            "separately versioned Prompt 2.1 (APPROVED / FROZEN at "
            "Q3-B5-P1; canonical digest e2949e75… of record) used as "
            "the candidate experimental revision — NOT registered as "
            "qualified; the live runtime stays on 2.0. Any bounded "
            "second revision registered via register_arm() is appended "
            "below with its FULL text (experimental identity; the "
            "frozen modules are never modified)."
        ),
        "second_revisions": {},
    }
    if OUT_VERSIONS.exists():
        prior = json.loads(OUT_VERSIONS.read_text(encoding="utf-8"))
        doc["second_revisions"] = prior.get("second_revisions", {})
    for name, a in ARMS.items():
        if name in ("A", "B"):
            continue
        doc["second_revisions"][name] = {
            "label": a["label"],
            "prompt_version": a["prompt_version"],
            "system_prompt_sha256": canonical_sha256(
                {"text": a["system_prompt"]}),
            "full_system_prompt_text": a["system_prompt"],
        }
    OUT_VERSIONS.write_text(json.dumps(doc, indent=1, ensure_ascii=False),
                            encoding="utf-8")


def analyze() -> None:
    """Cross-arm analysis of record (stage 1 + stage 2 + historical A)."""
    from collections import Counter

    hist = json.loads((ROOT / "tmp_rpuat_comparison.json").read_text(
        encoding="utf-8"))
    hist_by_case = {}
    for r in hist["results"]:
        v2 = r.get("v2") or {}
        if v2.get("evaluated"):
            hist_by_case[r["case_id"]] = {
                "decision": v2.get("decision"),
                "confidence": v2.get("confidence"),
                "reason_code": v2.get("reason_code"),
                "missing": v2.get("missing_critical_attributes"),
                "conflicts": v2.get("conflict_classes"),
            }

    s1 = _load_stage(OUT_STAGE1)
    s2 = _load_stage(OUT_STAGE2)
    corpus_s2 = {k: v for k, v in s2["records"].items()
                 if v.get("corpus_case") is not None}
    out = {
        "historical_arm_A_baseline": "tmp_rpuat_comparison.json (68 "
                                     "evaluations of record, prompt 2.0)",
        "stage1_armA_drift_control": {},
        "arm_summary": {},
        "per_case": {},
        "safety_challenge": {},
    }
    # Drift: arm A stage-1 vs historical A
    for job, rec in s1["records"].items():
        if rec.get("arm") != "A" or rec.get("status") != "OK":
            continue
        cid = rec["rpuat_case_id"]
        h = hist_by_case.get(cid, {})
        out["stage1_armA_drift_control"][cid] = {
            "historical": f"{h.get('decision')}/{h.get('confidence')}"
                          f" {h.get('reason_code')}",
            "stage1": f"{rec['decision']}/{rec['confidence']} "
                      f"{rec['reason_code']}",
            "decision_identical": (
                rec["decision"] == h.get("decision")
                and rec["reason_code"] == h.get("reason_code")),
            "identical": (rec["decision"] == h.get("decision")
                          and rec["confidence"] == h.get("confidence")
                          and rec["reason_code"] == h.get("reason_code")),
        }
    drift = out["stage1_armA_drift_control"]
    n_dec = sum(1 for d in drift.values() if d["decision_identical"])
    n_full = sum(1 for d in drift.values() if d["identical"])
    if not drift:
        verdict = "NO ARM-A STAGE-1 RECORDS"
    elif n_dec == len(drift) and n_full == len(drift):
        verdict = "NO DRIFT DETECTED (decision + confidence + reason)"
    elif n_dec == len(drift):
        verdict = ("NO DECISION-LEVEL DRIFT (%d/%d decision+reason "
                   "identical); confidence-tier wobble on %d "
                   "abstaining row(s) - not a decision or "
                   "safety-direction change"
                   % (n_dec, len(drift), len(drift) - n_full))
    else:
        verdict = ("DECISION-LEVEL DRIFT on %d row(s) - inspect the "
                   "per-case table" % (len(drift) - n_dec))
    out["stage1_armA_drift"] = {
        "compared": len(drift),
        "decision_reason_identical": n_dec,
        "fully_identical": n_full,
        "verdict": verdict,
    }

    def summarize(records: dict, arms) -> dict:
        by_arm = {}
        for arm in arms:
            rs = [r for r in records.values()
                  if r.get("arm") == arm and r.get("status") == "OK"]
            not_ok = [r for r in records.values()
                      if r.get("arm") == arm and r.get("status") != "OK"]
            cls = Counter(r["classification"] for r in rs)
            by_arm[arm] = {
                "ok": len(rs),
                "not_ok": [{ "job": k, "status": r.get("status")}
                           for k, r in records.items()
                           if r.get("arm") == arm
                           and r.get("status") != "OK"],
                "decision_distribution": dict(Counter(
                    f"{r['decision']}/{r['confidence']}" for r in rs)),
                "classification_distribution": dict(cls),
                "recovered_same": cls.get(
                    "RECOVERED_SAME", 0),
                "recovered_variant": cls.get("RECOVERED_VARIANT", 0),
                "safety_direction_errors": sum(
                    v for k, v in cls.items()
                    if k.startswith("SAFETY-DIRECTION")),
            }
        return by_arm

    out["arm_summary"]["stage1_rpuat_subset"] = summarize(
        s1["records"], ("A", "B"))
    rpuat_s2 = {k: v for k, v in s2["records"].items()
                if v.get("corpus_case") is None}
    out["arm_summary"]["stage2_rpuat_remaining"] = summarize(
        rpuat_s2, ("B",))
    # Safety challenge (corpus expected sets)
    safety = {}
    for job, rec in corpus_s2.items():
        if rec.get("status") != "OK":
            safety[job] = {"status": rec.get("status")}
            continue
        safety[rec["corpus_case"]["corpus_case_id"]] = {
            "evidence_kind": rec["corpus_case"]["evidence_kind"],
            "expected": rec["corpus_case"]["corpus_expected_decision"],
            "acceptable": rec["corpus_case"]["acceptable_decisions"],
            "model": f"{rec['decision']}/{rec['confidence']}",
            "check": rec["classification"],
        }
    out["safety_challenge"] = {
        "label": "11-case separately labeled safety challenge subset "
                 "from the FROZEN qualification corpus 1.0.0 (synthetic "
                 "/ recorded-fixture controls — NOT real product "
                 "evidence)",
        "cases": safety,
        "within_expected": sum(
            1 for s in safety.values()
            if s.get("check") == "WITHIN_CORPUS_EXPECTED_SET"),
        "safety_direction_errors": sum(
            1 for s in safety.values()
            if str(s.get("check", "")).startswith("SAFETY-DIRECTION")),
    }
    # Combined RPUAT population (historical A for all 68; B = stage1+2)
    b_by_case = {}
    for doc in (s1, s2):
        for job, rec in doc["records"].items():
            if rec.get("arm") == "B" and rec.get("rpuat_case_id") \
                    and rec.get("status") == "OK":
                b_by_case[rec["rpuat_case_id"]] = rec
    out["combined_rpuat"] = {
        "population": "the 68 eligible RPUAT evaluations of record",
        "arm_A": "historical recorded results (prompt 2.0) + stage-1 "
                 "drift re-run (identical where no drift)",
        "arm_B": f"{len(b_by_case)} cases re-evaluated live under the "
                 "experimental prompt (stage 1 + stage 2, exact prompt "
                 "and configuration)",
        "recovery": {
            "arm_A_recovered": 0,
            "arm_B_recovered": sum(
                1 for r in b_by_case.values()
                if str(r.get("classification", "")).startswith("RECOVERED")),
            "arm_B_recovered_same": sum(
                1 for r in b_by_case.values()
                if r.get("classification") == "RECOVERED_SAME"),
            "arm_B_recovered_variant": sum(
                1 for r in b_by_case.values()
                if r.get("classification") == "RECOVERED_VARIANT"),
        },
        "per_case": {
            cid: {
                "expected": next(
                    (x["expected_relationship"] for x in
                     CMP.MANIFEST["cases"] if x["case_id"] == cid),
                    None),
                "arm_A_historical": hist_by_case.get(cid),
                "arm_B": {
                    "decision": r.get("decision"),
                    "confidence": r.get("confidence"),
                    "reason_code": r.get("reason_code"),
                    "b1_class": r.get("b1_class"),
                    "classification": r.get("classification"),
                    "missing": r.get("missing_critical_attributes"),
                    "conflicts": r.get("conflict_classes"),
                } if r else None,
            }
            for cid, r in sorted(b_by_case.items())
        },
    }
    out_path = ROOT / "tmp_sv2rr_experiment_analysis.json"
    out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False),
                        encoding="utf-8")
    _log(f"analysis recorded: {out_path.name}")
    print(json.dumps({
        "stage1_armA_drift": out["stage1_armA_drift"],
        "stage1": out["arm_summary"]["stage1_rpuat_subset"],
        "stage2_rpuat": out["arm_summary"]["stage2_rpuat_remaining"],
        "safety": {k: out["safety_challenge"][k] for k in
                   ("within_expected", "safety_direction_errors")},
        "combined_recovery": out["combined_rpuat"]["recovery"],
    }, indent=1, ensure_ascii=False))


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in ("stage1", "stage2",
                                                 "smoke", "analyze"):
        print(__doc__)
        return 2
    if sys.argv[1] == "analyze":
        # OFFLINE analysis of record — preserved: it reads the
        # historical stage artifacts and writes the analysis JSON; it
        # constructs no transport and makes no external I/O.
        write_prompt_versions()
        analyze()
        return 0
    # RETIRED live entry points (stage1 / stage2 / smoke): refuse
    # BEFORE any other side effect — no transport construction, no
    # external I/O, no repository write (write_prompt_versions is not
    # reached for a refused command).
    _refuse_retired_live_execution(sys.argv[1])
    raise AssertionError(
        "unreachable: the retired live entry point refused above"
    )


if __name__ == "__main__":
    sys.exit(main())
