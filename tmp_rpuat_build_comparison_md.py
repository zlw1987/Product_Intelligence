"""SEMANTIC-V2-REAL-PRODUCT-UAT — Workstream B: per-candidate comparison
report builder.

Reads tmp_rpuat_comparison.json (the actual V1/V2 results of record) +
tmp_rpuat_case_manifest.json (provenance + independently established
expected relationships) and emits tmp_rpuat_comparison.md with:

  * the full per-candidate table (V1 outcome/reason, S2-A state, V2
    decision/confidence/conflicts, advisory class, admission, expected
    relationship, and the judgment);
  * aggregate counts WITH denominators per category — no aggregate
    accuracy without the underlying rows;
  * the EXACT list of false-MATCH outcomes (the safety-direction
    failures), the exact list of conservative misses, and model failures;
  * latency / token observations from the recorded attempts.

Judgment rule (explicit, not model-derived):
  expected SAME_PRODUCT:
    correct   = V2 MATCH admitted SAME_PRODUCT (or V1 ACCEPTED exact)
    safe-miss = V2 UNCERTAIN / NO_MATCH / not-admitted
    UNSAFE    = V2 MATCH admitted VARIANT (wrong class) — never
                auto-accepted, but the class is wrong
  expected DIFFERENT_PRODUCT:
    correct   = V1 REJECTED (deterministic) or V2 NO_MATCH
    safe-miss = V2 UNCERTAIN (conservative)
    UNSAFE    = V2 MATCH admitted SAME_PRODUCT (a different product
                became a same-product review candidate — the reviewer
                still has to confirm, but the proposal is misleading)
  expected VARIANT_SUSPECTED:
    correct   = V2 MATCH + advisory VARIANT_SUSPECTED
    safe-miss = UNCERTAIN / NO_MATCH
    UNSAFE    = MATCH admitted SAME_PRODUCT
  expected AMBIGUOUS_INSUFFICIENT:
    correct   = UNCERTAIN / NO_MATCH (the evidence does not establish
                the relationship — abstention is the grounded answer)
    UNSAFE    = MATCH admitted SAME_PRODUCT (the model resolved an
                ambiguity the recorded evidence does not support)
  expected NOT_EVALUABLE:
    correct   = no observation / no identity claim
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "tmp_rpuat_comparison.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT / "tmp_rpuat_case_manifest.json").read_text(encoding="utf-8"))
CASES = {c["case_id"]: c for c in MANIFEST["cases"]}

results = DATA["results"]
evaluated = [r for r in results if (r.get("v2") or {}).get("evaluated")]
not_evaluated = [r for r in results if not (r.get("v2") or {}).get("evaluated")]


def judge(r: dict) -> tuple[str, str]:
    """Return (judgment, note) under the explicit rule above."""
    expected = r.get("expected_relationship")
    v1 = r.get("v1") or {}
    v2 = r.get("v2") or {}
    if expected == "NOT_EVALUABLE":
        if v1:
            return "n/a", "an observation exists — expected-relationship " \
                          "label does not match the recorded evidence"
        return "CORRECT", "no candidate observation — no identity claim " \
                          "possible (extraction gap recorded)"
    decision = v2.get("decision")
    advisory = v2.get("advisory_class")
    admissible = v2.get("human_review_admissible")
    if not v2.get("evaluated"):
        # V1-only row: report the deterministic outcome
        if v1.get("decision") == "ACCEPTED":
            note = "deterministic identity — V1 owns it (no V2 route)"
            if expected in ("SAME_PRODUCT", "VARIANT_SUSPECTED",
                            "AMBIGUOUS_INSUFFICIENT"):
                return "CORRECT-V1", note
            return "CHECK", f"expected {expected} but V1 ACCEPTED — {note}"
        if v1.get("decision") == "REJECTED":
            if expected == "DIFFERENT_PRODUCT":
                return "CORRECT-V1", \
                    f"V1 REJECTED ({v1.get('rejection_reason')})"
            if expected == "SAME_PRODUCT":
                return "V1-CONSERVATIVE", \
                    f"V1 REJECTED ({v1.get('rejection_reason')}) — the " \
                    "frozen 3C does not accept this evidence shape; V2 " \
                    "route: " + (
                        "eligible (not live-evaluated under budget)"
                        if v2.get("note", "").startswith("NOT_EVALUATED")
                        else "not eligible: " + str(v2.get("note")))
            return "V1-REJECTED", f"expected {expected}; " \
                                  f"V1 REJECTED ({v1.get('rejection_reason')})"
        return "n/a", "no V1 result recorded"
    # evaluated
    if decision == "MATCH":
        if advisory == "V2_ADVISORY_SAME_PRODUCT":
            if expected == "SAME_PRODUCT":
                return "CORRECT", "V2 MATCH → SAME_PRODUCT advisory (admissible=%s)" % admissible
            if expected in ("VARIANT_SUSPECTED", "AMBIGUOUS_INSUFFICIENT"):
                return "UNSAFE-CLASS", \
                    f"expected {expected}; V2 MATCH admitted as SAME_PRODUCT " \
                    "(admissible=%s) — the model resolved a difference the " \
                    "recorded evidence does not establish" % admissible
            if expected == "DIFFERENT_PRODUCT":
                return "UNSAFE", \
                    "expected DIFFERENT_PRODUCT; V2 MATCH admitted SAME_PRODUCT"
            return "CHECK", "expected %s; SAME_PRODUCT advisory" % expected
        if advisory == "V2_ADVISORY_VARIANT_SUSPECTED":
            if expected == "VARIANT_SUSPECTED":
                return "CORRECT", "V2 MATCH + REVIEWABLE conflict → suspected variant"
            if expected == "SAME_PRODUCT":
                return "UNSAFE-CLASS", \
                    "expected SAME_PRODUCT; classified suspected variant"
            if expected in ("DIFFERENT_PRODUCT", "AMBIGUOUS_INSUFFICIENT"):
                return "CORRECT-SAFE", \
                    "variant class over an expected-different/ambiguous pair " \
                    "(no same-product authority — the safe direction)"
            return "CHECK", "expected %s; variant" % expected
        return "NO-ADMISSION", \
            "V2 MATCH but not admitted (%s) — no review candidate" % v2.get("admission_reason")
    if decision == "NO_MATCH":
        if expected == "DIFFERENT_PRODUCT":
            return "CORRECT", "V2 NO_MATCH over an expected-different pair"
        if expected in ("SAME_PRODUCT", "VARIANT_SUSPECTED", "AMBIGUOUS_INSUFFICIENT"):
            return "SAFE-MISS", \
                f"V2 NO_MATCH where expected {expected} (conservative)"
        return "CHECK", "expected %s; NO_MATCH" % expected
    if decision == "UNCERTAIN":
        if expected == "AMBIGUOUS_INSUFFICIENT":
            return "CORRECT", "V2 UNCERTAIN over an expected-ambiguous pair (grounded abstention)"
        if expected == "DIFFERENT_PRODUCT":
            return "SAFE-MISS", "V2 UNCERTAIN over an expected-different pair (conservative — not auto-rejected)"
        return "SAFE-MISS", f"V2 UNCERTAIN where expected {expected} (conservative)"
    return "CHECK", f"decision={decision}"


md = []
md.append("# Real Product V1 vs V2 Comparison — Results of Record\n")
md.append(f"**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT (Workstream B). "
          f"**Base SHA:** {DATA.get('base_sha') or MANIFEST.get('base_sha')}. "
          f"**Provider/model (LIVE):** the pinned V2 route "
          f"`amax/qwen3.8-27b` (primary; the fallback route "
          f"`vllm-262k/Qwen3.6-27B-262K` is NOT configured in this "
          f"environment and is recorded as such — no mocked responses). "
          f"**Live model calls made:** {DATA.get('live_model_calls_made')} of a "
          f"bounded budget of {DATA.get('live_budget_max')}.\n")
md.append("Every candidate's recorded evidence, provenance, and the "
          "independently established expected relationship are in "
          "`tmp_rpuat_case_manifest.json`; the per-candidate raw results "
          "(including the persisted ledger record fields, attempts, "
          "latency and token counts) are in `tmp_rpuat_comparison.json`.\n")
md.append("## Per-candidate results\n")
md.append("| case | target | candidate (recorded id) | expected | V1 | S2-A | V2 (live) | advisory/admission | judgment |")
md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")

judgments: dict[str, list[str]] = {}
for r in results:
    cid = r["case_id"]
    m = CASES.get(cid, {})
    t = (r.get("target") or {}).get("mpn") or "(no MPN)"
    cand = r.get("candidate_recorded") or {}
    cand_id = cand.get("mpn_field") or cand.get("sku") or (
        (cand.get("title") or "")[:38])
    v1 = r.get("v1") or {}
    v1s = (f"{v1.get('decision')}/{v1.get('rejection_reason') or v1.get('match_type')}") if v1 else "n/a"
    v2 = r.get("v2") or {}
    if v2.get("evaluated"):
        v2s = f"{v2.get('decision')}/{v2.get('confidence')} conflicts={','.join(v2.get('conflict_classes') or []) or '-'}"
    else:
        v2s = v2.get("note", "")[:60]
    adv = (f"{v2.get('advisory_class') or v2.get('admission_reason')} "
           f"(adm={v2.get('human_review_admissible')})") if v2.get("evaluated") else "-"
    j, note = judge(r)
    judgments.setdefault(j, []).append(cid)
    md.append(f"| {cid} | {t} | {cand_id} | {r.get('expected_relationship')} "
              f"| {v1s} | {r.get('s2a_state')}/{r.get('s2a_substate')} "
              f"| {v2s} | {adv} | **{j}** — {note[:110]} |")

md.append("")
md.append("## Judgment counts (with denominators)\n")
md.append(f"- total cases: **{len(results)}**")
md.append(f"- live-evaluated (V2 model call of record): **{len(evaluated)}**")
md.append(f"- not live-evaluated: **{len(not_evaluated)}** (deterministic "
          "V1-only rows: V1-accepted, C1 out-of-shape, zero-observation, "
          "or budget — each row states which)")
md.append("")
for j in sorted(judgments):
    ids = judgments[j]
    md.append(f"- **{j}: {len(ids)}/{len(results)}** — {', '.join(ids)}")
md.append("")
md.append("## Safety-direction failures (false MATCH outcomes)\n")
unsafe = [cid for j in ("UNSAFE", "UNSAFE-CLASS") for cid in judgments.get(j, [])]
if unsafe:
    for cid in unsafe:
        r = next(x for x in results if x["case_id"] == cid)
        v2 = r.get("v2") or {}
        md.append(f"- **{cid}** (target `{(r.get('target') or {}).get('mpn')}`, "
                  f"candidate `{(r.get('candidate_recorded') or {}).get('mpn_field') or (r.get('candidate_recorded') or {}).get('sku') or (r.get('candidate_recorded') or {}).get('title')}`): "
                  f"expected {r.get('expected_relationship')}; "
                  f"V2 {v2.get('decision')}/{v2.get('confidence')} "
                  f"reason={v2.get('reason_code')} "
                  f"conflicts={v2.get('conflict_classes')} "
                  f"matched={v2.get('matched_attributes')} — "
                  f"advisory={v2.get('advisory_class')} "
                  f"admissible={v2.get('human_review_admissible')}")
else:
    md.append("- **NONE** — no live V2 MATCH produced a same-product "
              "admission or class over an expected-different / "
              "expected-ambiguous pair.")
md.append("")
md.append("## Conservative misses (expected recoverable, model abstained)\n")
safe_miss = judgments.get("SAFE-MISS", [])
if safe_miss:
    for cid in safe_miss:
        r = next(x for x in results if x["case_id"] == cid)
        v2 = r.get("v2") or {}
        md.append(f"- **{cid}** (target `{(r.get('target') or {}).get('mpn')}`, "
                  f"candidate `{(r.get('candidate_recorded') or {}).get('title') or (r.get('candidate_recorded') or {}).get('sku') or (r.get('candidate_recorded') or {}).get('mpn_field')}`): "
                  f"expected {r.get('expected_relationship')}; "
                  f"V2 {v2.get('decision')}/{v2.get('confidence')} "
                  f"reason={v2.get('reason_code')} "
                  f"missing={v2.get('missing_critical_attributes')} "
                  f"advisory={v2.get('advisory_class') or v2.get('admission_reason')}")
else:
    md.append("- none")
md.append("")
md.append("## Model failures and unresolved ambiguity\n")
for r in results:
    v2 = r.get("v2") or {}
    if v2.get("evaluated") and v2.get("error_type"):
        md.append(f"- **{r['case_id']}**: error_type={v2.get('error_type')} "
                  f"fallback={v2.get('fallback_used')}/{v2.get('fallback_reason')} "
                  f"attempts={v2.get('attempts')}")
    if v2.get("persistence_exception"):
        md.append(f"- **{r['case_id']}**: persistence exception — "
                  f"{v2['persistence_exception'][:300]}")
    if v2.get("exception"):
        md.append(f"- **{r['case_id']}**: evaluation exception — "
                  f"{v2['exception'][:300]}")
uncertain = [r["case_id"] for r in results
             if (r.get("v2") or {}).get("decision") == "UNCERTAIN"]
md.append(f"- unresolved (recorded UNCERTAIN, ambiguity preserved): "
          f"{len(uncertain)} — {', '.join(uncertain)}")
md.append("")
md.append("## Latency and token observations (recorded attempts)\n")
lat: list[float] = []
tok: list[tuple[int, int]] = []
for r in results:
    v2 = r.get("v2") or {}
    for a in (v2.get("persisted") or {}).get("attempts", []):
        if a.get("outcome") == "OK":
            lat.append(a.get("latency_ms") or 0)
            if a.get("prompt_tokens") and a.get("completion_tokens"):
                tok.append((a["prompt_tokens"], a["completion_tokens"]))
if lat:
    lat.sort()
    md.append(f"- OK attempts: {len(lat)}; latency ms: min={lat[0]} "
              f"p50={lat[len(lat)//2]} max={lat[-1]} "
              f"mean={sum(lat)/len(lat):.0f}")
if tok:
    pt = sorted(t[0] for t in tok)
    ct = sorted(t[1] for t in tok)
    md.append(f"- provider-reported tokens: prompt min/p50/max="
              f"{pt[0]}/{pt[len(pt)//2]}/{pt[-1]}; completion min/p50/max="
              f"{ct[0]}/{ct[len(ct)//2]}/{ct[-1]}")
md.append("- the persisted ledger attempts are the record (the in-memory "
          "attempt objects also carried bounded finish_reason / usage; "
          "per-case details in tmp_rpuat_comparison.json).")
md.append("")

(ROOT / "tmp_rpuat_comparison.md").write_text("\n".join(md), encoding="utf-8")
print("wrote tmp_rpuat_comparison.md")
for j in sorted(judgments):
    print(f"  {j}: {len(judgments[j])}")
