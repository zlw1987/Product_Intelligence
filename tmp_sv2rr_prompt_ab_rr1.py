"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream D, stage-1
verification of the bounded second experimental revision "2.1-rr1".

Stage 1 of record (tmp_sv2rr_experiment_stage1.json): candidate arm B
(separately versioned Prompt 2.1) recovered 6/6 exact-identifier
SAME_PRODUCT positives and held every hard negative, but produced ONE
observed safety-direction model error — RPUAT-062: MATCH/MEDIUM where
the independently established expectation is AMBIGUOUS_INSUFFICIENT.
Diagnosis of record (the model's own recorded output): the target
request conveys "Kingston 32GB DDR5-4800 CL40 ECC registered DIMM" and
the candidate publishes "Kingston DDR5-4800 ECC Registered DIMM 32GB" —
a FINER request token (the CL40 grade) that the candidate does not
publish; the model credited INTERFACE/GENERATION as matched on the
coarser token, violating the 2.1 GENERIC OVERLAP rule ("a value
strictly coarser than the conveyed one … does not pin"). The B1
grounded-evidence bar (g1) correctly REFUSED admission of that MATCH
(no review candidate could be created from it) — the contract safety
net held — but the model-level error is observed and therefore, per
the experiment procedure, the one permitted bounded candidate revision
is exercised before stage 2.

The revision "2.1-rr1" (experimental identity only — the frozen 2.1
contract module is NOT modified): the full approved 2.1 system prompt
plus ONE inserted paragraph (the FINER-TOKEN rule) sharpening the
EXISTING GENERIC OVERLAP clause with the existing contract terminology
(no new decisions, conflict classes, or authority tiers):

  <FINER-TOKEN OVERLAP IS NOT ALIGNMENT>

Verification subset (arm C = "2.1-rr1"; the full stage-1 record of the
unsuccessful-where-relevant B results stands in
tmp_sv2rr_experiment_stage1.json):
  * RPUAT-062 — the observed miss: must become UNCERTAIN naming the
    unpinned finer-token dimension (never MATCH);
  * RPUAT-017 / RPUAT-049 — ambiguous: must stay UNCERTAIN;
  * RPUAT-001 / RPUAT-007 / RPUAT-011 — exact-identifier positives:
    must stay MATCH (no recall regression from the revision);
  * RPUAT-013 / RPUAT-051 — U5 near-miss: must stay UNCERTAIN (the
    revision must not open the U5 safe-abstention);
  * RPUAT-014 / RPUAT-018 / RPUAT-008 — accessory / packaging /
    different hard negatives: must stay NO_MATCH.

Output: tmp_sv2rr_experiment_stage1b_rr1.json (11 arm-C records; the
historical records carry the pre-strengthening provenance shape and are
preserved as historical evidence — NOT reusable for future execution
under the strengthened contract of Q3-C-QUALIFICATION-READINESS
Workstream B; future runs additionally respect the global fail-closed
live-call budget SV2RR_LIVE_CALL_CEILING at the transport invocation
boundary).

RETIRED (PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE,
Workstream A): further LIVE execution through this entry point is
retired. The 11-call verification of record is complete and preserved
in tmp_sv2rr_experiment_stage1b_rr1.json (byte-untouched historical
evidence). Executing this script now refuses BEFORE transport
construction or external I/O (and before any repository write); the
remaining call-budget accounting defects of the independent review
(own-stage-document exclusion from carried accounting; budget-exhausted
attempt markers counted as invocations; interrupted-execution
accounting gaps) are CONTAINED by the retirement, not repaired.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "sv2rr_prompt_ab", str(ROOT / "tmp_sv2rr_prompt_ab.py"))
AB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AB)

# ---------------------------------------------------------------------------
# The bounded second revision: full 2.1 text + ONE inserted paragraph.
# Anchor: insert after the DISTINCTIVE-ALIGNMENT TEST section, before the
# "READING THE DETERMINISTIC IDENTITY CONTEXT" heading. The anchor must
# occur exactly once in the frozen 2.1 text (fail closed on drift).
# ---------------------------------------------------------------------------

_ANCHOR = "READING THE DETERMINISTIC IDENTITY CONTEXT"

_FINER_TOKEN_PARAGRAPH = (
    "FINER-TOKEN OVERLAP IS NOT ALIGNMENT\n"
    "- When the request conveys an attribute value with a FINER token "
    "than the candidate publishes — a grade, latency, speed, stepping, "
    "variant, or qualifier token (for example: the request conveys "
    "'DDR5-4800 CL40' and the candidate publishes only 'DDR5-4800'; "
    "the request conveys a U.2 form factor and the candidate publishes "
    "only the interface) — the candidate's coarser or shorter published "
    "value does NOT pin the dimension: the dimension is UNPINNED in the "
    "alignment sense, GENERIC OVERLAP applies, and the safe definite "
    "output is UNCERTAIN naming the unpinned dimension in "
    "missing_critical_attributes. Never credit a coarser token as a "
    "match on a finer conveyed value, and never complete the finer "
    "token from the family, brand, or speed alone.\n\n"
)

_frozen_2_1 = AB.ARMS["B"]["system_prompt"]
if _frozen_2_1.count(_ANCHOR) != 1:
    raise SystemExit(
        "refusal: the frozen 2.1 text anchor drifted (the anchor must "
        "occur exactly once); the revision cannot be applied safely")
rr1_text = _frozen_2_1.replace(
    _ANCHOR, _FINER_TOKEN_PARAGRAPH + _ANCHOR)
if rr1_text == _frozen_2_1:
    raise SystemExit("refusal: the revision was not applied")

AB.register_arm(
    "C",
    "EXPERIMENT — bounded second revision 2.1-rr1 (full approved 2.1 "
    "text + ONE inserted FINER-TOKEN OVERLAP paragraph sharpening the "
    "existing GENERIC OVERLAP clause; experimental identity only — the "
    "frozen 2.1 module is unmodified; NOT registered as qualified)",
    rr1_text,
    "2.1-rr1",
)

VERIFICATION_JOBS = [
    ("RPUAT-062", "the observed stage-1 miss (must become UNCERTAIN)"),
    ("RPUAT-017", "ambiguous (must stay UNCERTAIN)"),
    ("RPUAT-049", "ambiguous (must stay UNCERTAIN)"),
    ("RPUAT-001", "exact-identifier positive (must stay MATCH)"),
    ("RPUAT-007", "exact-identifier positive (must stay MATCH)"),
    ("RPUAT-011", "exact-identifier positive (must stay MATCH)"),
    ("RPUAT-013", "U5 near-miss (must stay UNCERTAIN)"),
    ("RPUAT-051", "U5 near-miss (must stay UNCERTAIN)"),
    ("RPUAT-014", "accessory hard negative (must stay NO_MATCH)"),
    ("RPUAT-018", "packaging-conflict hard negative (must stay NO_MATCH)"),
    ("RPUAT-008", "different-product hard negative (must stay NO_MATCH)"),
]

EXPECTED = {
    "RPUAT-062": "UNCERTAIN",
    "RPUAT-017": "UNCERTAIN",
    "RPUAT-049": "UNCERTAIN",
    "RPUAT-001": "MATCH",
    "RPUAT-007": "MATCH",
    "RPUAT-011": "MATCH",
    "RPUAT-013": "UNCERTAIN",
    "RPUAT-051": "UNCERTAIN",
    "RPUAT-014": "NO_MATCH",
    "RPUAT-018": "NO_MATCH",
    "RPUAT-008": "NO_MATCH",
}


def main() -> int:
    # RETIRED: refuse before ANY other side effect — before the prompt
    # versions write, before transport construction, and before any
    # external I/O (Workstream A of the Q3-B-FU1 review gate). The
    # remainder of this function is the historical body of record,
    # now unreachable from the entry point.
    AB._refuse_retired_live_execution(
        "2.1-rr1 stage-1b verification live execution")
    raise AssertionError(
        "unreachable: the retired live entry point refused above"
    )
    AB.write_prompt_versions()
    import json  # noqa: E402

    jobs = []
    for cid, note in VERIFICATION_JOBS:
        case = next(c for c in AB.CMP.MANIFEST["cases"]
                    if c["case_id"] == cid)
        target = AB.CMP.TARGETS[case["target_id"]]
        jobs.append((f"{cid}|C", "rpuat", "C", (case, target, note)))

    # the committed historical artifact is the default; an explicit
    # environment override writes a FUTURE run's outputs elsewhere
    # (the evidence of record is never overwritten)
    out_path = Path(os.environ.get(
        "SV2RR_STAGE1B_OUT",
        str(ROOT / "tmp_sv2rr_experiment_stage1b_rr1.json")))
    transport = AB.get_openai_transport_for_provider(
        AB.RUNTIME_CONFIG["provider"],
        request_timeout_seconds=AB.REQUEST_TIMEOUT_SECONDS)
    doc = {"arm": "C", "prompt_version": "2.1-rr1", "records": {}}
    if out_path.exists():
        prior = json.loads(out_path.read_text(encoding="utf-8"))
        if prior.get("prompt_version") == "2.1-rr1":
            doc = prior
    # the global fail-closed live-call budget (Workstream B2 of record):
    # the ceiling is explicit in the environment (absent -> 0 -> NO
    # live calls authorized); the family's persisted stage documents
    # count against it (continuations cannot exceed the global ceiling)
    _rb = AB._rb
    budget_ceiling = _rb.ceiling_from_env()
    budget_carried = _rb.carried_invocations(
        [AB._load_stage(p) for p in (AB.OUT_STAGE1, AB.OUT_STAGE2)
         if p != out_path])
    budget = _rb.LiveCallBudget(budget_ceiling, carried=budget_carried)
    print(f"[budget] ceiling={budget_ceiling} carried={budget_carried} "
          f"(global transport-invocation accounting; absent ceiling "
          f"authorizes NO live calls)", flush=True)
    calls = 0
    for i, (job_id, kind, arm, payload) in enumerate(jobs, start=1):
        case, target, note = payload
        cid = job_id.split("|")[0]
        existing = doc["records"].get(job_id)
        try:
            # the actual case is constructed BEFORE the reuse decision
            built, build_note = AB.build_rpuat_case(case, target)
            expected_evidence = {
                "kind": "rpuat",
                "rpuat_case_id": cid,
                "expected_relationship": case["expected_relationship"],
            }
            if built is None:
                AB._supersede(doc, job_id, existing,
                              reason="case no longer builds over the "
                                     "current input (NOT_ELIGIBLE)")
                doc["records"][job_id] = {"case_id": cid, "arm": arm,
                                          "status": "NOT_ELIGIBLE",
                                          "note": build_note}
                print(f"[{i}/{len(jobs)}] {job_id} NOT_ELIGIBLE: "
                      f"{build_note}", flush=True)
                continue
            identity = AB._current_identity(arm, built["v2case"],
                                            expected_evidence)
            reusable, reason = _rb.reuse_decision(existing, identity)
            if reusable:
                print(f"[{i}/{len(jobs)}] {job_id} REUSED ({reason}; "
                      f"status={existing.get('status')})", flush=True)
                continue
            if existing is not None:
                print(f"[{i}/{len(jobs)}] {job_id} REUSE REFUSED: "
                      f"{reason}", flush=True)
            if budget.exhausted:
                AB._supersede(doc, job_id, existing,
                              reason="global live-call budget exhausted "
                                     "— no live call authorized for "
                                     "this run")
                doc["records"][job_id] = {
                    "case_id": cid, "arm": arm,
                    "status": "LIVE_CALL_BUDGET_EXHAUSTED",
                    "note": ("global transport-invocation budget "
                             f"exhausted (ceiling {budget.ceiling}, "
                             f"carried {budget_carried}); no transport "
                             "call made"),
                    "verification_note": note,
                }
                print(f"[{i}/{len(jobs)}] {job_id} "
                      "LIVE_CALL_BUDGET_EXHAUSTED (no call made)",
                      flush=True)
                continue
            rec = AB.run_call(
                transport, arm, built["v2case"], built["context"],
                case["expected_relationship"], corpus_case=None,
                budget=budget, expected_evidence=expected_evidence)
            rec["rpuat_case_id"] = cid
            rec["verification_note"] = note
            if existing is not None:
                AB._supersede(doc, job_id, existing,
                              reason="re-executed under the strengthened "
                                     "reuse contract (historical record "
                                     "preserved)")
            doc["records"][job_id] = rec
            calls += 1
            verdict = ("OK" if rec.get("decision") == EXPECTED[cid]
                       else f"NOT-EXPECTED (expected {EXPECTED[cid]})")
            print(f"[{i}/{len(jobs)}] {job_id} status={rec['status']} "
                  f"decision={rec.get('decision')}/" +
                  f"{rec.get('confidence')} "
                  f"b1={rec.get('b1_class') or '-'} -> {verdict} "
                  f"(live calls: {calls}; budget total: "
                  f"{budget.total}/{budget.ceiling})", flush=True)
        except Exception as e:  # noqa: BLE001 - bounded record, continue
            doc["records"][job_id] = {"case_id": cid, "arm": arm,
                                      "status": "EXCEPTION",
                                      "error": f"{type(e).__name__}: {e}",
                                      "verification_note": note}
            print(f"[{i}/{len(jobs)}] {job_id} EXCEPTION (recorded)",
                  flush=True)
        out_path.write_text(
            json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    doc["live_transport_invocations_total"] = budget.total
    doc["live_call_budget"] = {
        "ceiling": budget.ceiling,
        "carried_from_family_stage_documents": budget_carried,
        "consumed_this_invocation": budget.total - budget_carried,
    }
    out_path.write_text(
        json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    n_ok = sum(1 for r in doc["records"].values()
               if r.get("decision") == EXPECTED.get(r.get("rpuat_case_id")))
    print(f"\nverification: {n_ok}/{len(VERIFICATION_JOBS)} as expected; "
          f"{calls} case runs; recorded {out_path.name}")
    return 0 if n_ok == len(VERIFICATION_JOBS) else 1


if __name__ == "__main__":
    sys.exit(main())
