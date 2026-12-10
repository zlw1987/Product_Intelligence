"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream B2: corrected
statistical denominators (correction of record, ADDITIVE).

The REAL-PRODUCT-UAT evidence of record mixed provenance strata in its
headline denominators and carried several inconsistent counts. This
audit re-derives every figure FROM the artifacts of record
(``tmp_rpuat_comparison.json`` + ``tmp_rpuat_case_manifest.json`` + the
frozen corpus's own labels — all preserved unchanged) and separates:

  STRATA (mutually exclusive, exhaustive over the 78 rows):
  S1 RECORDED_COMMERCIAL_LISTING — recorded marketplace / vendor /
     pilot-audit listing evidence (manifest kinds RECORDED_PAGE +
     PILOT_AUDIT)
  S2 RECORDED_MANUFACTURER — recorded manufacturer catalog / detail /
     API captures (kinds MANUFACTURER_CATALOG + MANUFACTURER_API_
     RECORDING)
  S3 PROJECT_UAT_HISTORICAL — frozen-corpus rows whose own corpus
     provenance label is project_uat (recorded project-UAT cases)
  S4 SYNTHETIC_CORPUS — frozen-corpus rows whose own corpus
     provenance label is synthetic (corpus-derived controls)
  S5 CONSTRUCTED_SYNTHETIC — explicitly constructed synthetic-labeled
     UAT candidates (kind SYNTHETIC_UAT_CANDIDATE; the three Seagate
     rows — no recorded Seagate listing exists in the repository)
  S6 NOT_EVALUATED — the 10 contractually ineligible rows (each with
     its recorded reason: V1-accepted exact, C1 out-of-shape,
     no-target-MPN unevaluable, zero-observation extraction gap)

Denominator corrections of record:
  * the EXPECTED-RECOVERABLE evaluated population is 25 (17
    SAME_PRODUCT + 8 VARIANT_SUSPECTED), NOT 29 — the 4
    DIFFERENT_PRODUCT abstainers are a separate DISCRIMINATION
    category (conservative abstention on the recorded
    conflicting-wording rows), not expected-recoverable proposals;
  * the prior evidence report's "5/78 deterministic V1-accepted
    exact-identity rows" is unsupported — the recorded V1-accepted
    rows are exactly 3 (RPUAT-003/006/042); the report's "SMQ-0061"
    is the corpus case id of RPUAT-006, not a fourth row;
  * the prior evidence report's "29/29 expected-different pairs →
    NO_MATCH (24 at HIGH)" (F-M-2) contradicts the same report's
    own "29/33 expected-different pairs" — corrected: 29/33
    (24 HIGH + 5 MEDIUM), the 4 abstainers named;
  * the prior evidence report's "53 of the 78 candidate rows derive
    from the frozen semantic corpus … 16 project_uat" is unsupported
    by the manifest — corrected: 59 corpus-derived rows (54 synthetic
    + 5 project_uat per the frozen corpus's own labels);
  * expected labels are NOT altered by this audit (the manifest of
    record is byte-preserved; its digest is recorded below).

Output: ``tmp_sv2rr_denominators_corrected.json`` (machine-readable) +
``tmp_sv2rr_comparison_corrected.md`` (human-readable corrected
comparison table). The prior artifacts (tmp_rpuat_comparison.json /
.md / tmp_rpuat_evidence.md) are PRESERVED unchanged.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMPARISON = json.loads((ROOT / "tmp_rpuat_comparison.json").read_text(
    encoding="utf-8"))
MANIFEST = json.loads((ROOT / "tmp_rpuat_case_manifest.json").read_text(
    encoding="utf-8"))
CORPUS = json.loads((ROOT / "evaluation" / "semantic_corpus" /
                     "cases.json").read_text(encoding="utf-8"))
CORPUS_BY_ID = {c["case_id"]: c for c in CORPUS["cases"]}

CASES = MANIFEST["cases"]
RESULTS = {r["case_id"]: r for r in COMPARISON["results"]}

# ---------------------------------------------------------------------------
# Stratum assignment (from the manifest's recorded provenance kinds + the
# frozen corpus's own labels — the corpus label governs where the manifest
# says SEMANTIC_CORPUS)
# ---------------------------------------------------------------------------

COMMERCIAL_KINDS = {"RECORDED_PAGE", "PILOT_AUDIT"}
MANUFACTURER_KINDS = {"MANUFACTURER_CATALOG", "MANUFACTURER_API_RECORDING"}
CONSTRUCTED_KINDS = {"SYNTHETIC_UAT_CANDIDATE"}


def stratum_of(case: dict) -> str:
    prov = case.get("provenance") or []
    kinds = {p.get("kind") for p in prov}
    refs = {p.get("kind"): p.get("ref", "") for p in prov}
    # Recorded pages that are themselves manufacturer acquisitions (the
    # 4D-D Micron detail pages behind RPUAT-049/050, whose recorded
    # evidence_source says "the recorded manufacturer detail page") are
    # MANUFACTURER evidence, not commercial listings: a case with a
    # manufacturer kind whose only recorded pages are manufacturer
    # acquisitions belongs to the manufacturer stratum.
    has_mfr_kind = bool(kinds & MANUFACTURER_KINDS)
    if has_mfr_kind:
        page_refs = [r for k, r in refs.items() if k == "RECORDED_PAGE"]
        mfr_pages = all(
            ("4D-D" in r) or ("micron" in r.lower()) or ("getproductinfo" in r.lower())
            or ("part-detail" in r.lower()) or ("part_detail" in r.lower())
            for r in page_refs
        ) if page_refs else True
        if mfr_pages:
            return "S2_RECORDED_MANUFACTURER"
    if kinds & COMMERCIAL_KINDS:
        return "S1_RECORDED_COMMERCIAL_LISTING"
    if case.get("corpus_ref"):
        corpus_case = CORPUS_BY_ID[case["corpus_ref"]]
        if corpus_case.get("provenance") == "project_uat":
            return "S3_PROJECT_UAT_HISTORICAL"
        return "S4_SYNTHETIC_CORPUS"
    if kinds & CONSTRUCTED_KINDS:
        return "S5_CONSTRUCTED_SYNTHETIC"
    if case.get("corpus_ref"):
        return "S4_SYNTHETIC_CORPUS"
    return "UNASSIGNED"


NOT_EVALUATED_REASONS = {}
for case in CASES:
    r = RESULTS[case["case_id"]]
    v2 = r.get("v2") or {}
    if not v2.get("evaluated"):
        NOT_EVALUATED_REASONS[case["case_id"]] = (
            v2.get("note") or "contractually ineligible (see s2a state)")

# ---------------------------------------------------------------------------
# Per-case rows
# ---------------------------------------------------------------------------

rows = []
for case in CASES:
    r = RESULTS[case["case_id"]]
    v2 = r.get("v2") or {}
    v1 = r.get("v1") or {}
    evaluated = bool(v2.get("evaluated"))
    st = stratum_of(case)
    rows.append({
        "case_id": case["case_id"],
        "target_id": case.get("target_id"),
        "stratum": st,
        "corpus_ref": case.get("corpus_ref"),
        "corpus_provenance_label": (
            CORPUS_BY_ID[case["corpus_ref"]].get("provenance")
            if case.get("corpus_ref") else None
        ),
        "expected_relationship": r.get("expected_relationship"),
        "s2a_state": r.get("s2a_state"),
        "s2a_substate": r.get("s2a_substate"),
        "v1_decision": v1.get("decision"),
        "v1_rejection_reason": v1.get("rejection_reason"),
        "evaluated": evaluated,
        "not_evaluated_reason": (
            NOT_EVALUATED_REASONS.get(case["case_id"])
            if not evaluated else None
        ),
        "v2_decision": v2.get("decision"),
        "v2_confidence": v2.get("confidence"),
        "v2_reason_code": v2.get("reason_code"),
        "v2_missing_critical": v2.get("missing_critical_attributes"),
        "v2_conflict_classes": v2.get("conflict_classes"),
        "advisory": v2.get("advisory_class") or v2.get("admission_reason"),
        "budget_completion": bool(v2.get("budget_completion")),
        "fidelity_fix_re_evaluated": case["case_id"] in {
            "RPUAT-012", "RPUAT-030", "RPUAT-039", "RPUAT-043",
            "RPUAT-060", "RPUAT-065", "RPUAT-067"},
    })


def summarize(rs: list[dict]) -> dict:
    ev = [x for x in rs if x["evaluated"]]
    ne = [x for x in rs if not x["evaluated"]]
    rec = [x for x in ev if x["expected_relationship"] in
           ("SAME_PRODUCT", "VARIANT_SUSPECTED")]
    rec_same = [x for x in rec if x["expected_relationship"] == "SAME_PRODUCT"]
    rec_var = [x for x in rec if x["expected_relationship"] == "VARIANT_SUSPECTED"]
    diff = [x for x in ev if x["expected_relationship"] == "DIFFERENT_PRODUCT"]
    diff_no_match = [x for x in diff if x["v2_decision"] == "NO_MATCH"]
    diff_abstain = [x for x in diff if x["v2_decision"] == "UNCERTAIN"]
    amb = [x for x in ev if x["expected_relationship"] == "AMBIGUOUS_INSUFFICIENT"]
    amb_uncertain = [x for x in amb if x["v2_decision"] == "UNCERTAIN"]
    matches = [x for x in ev if x["v2_decision"] == "MATCH"]
    return {
        "cases": len(rs),
        "evaluated": len(ev),
        "not_evaluated": len(ne),
        "not_evaluated_ids": [x["case_id"] for x in ne],
        "expected_recoverable_evaluated": len(rec),
        "expected_recoverable_same_product": len(rec_same),
        "expected_recoverable_variant": len(rec_var),
        "match_outcomes": len(matches),
        "match_ids": [x["case_id"] for x in matches],
        "recovered": [x["case_id"] for x in matches
                      if x["expected_relationship"] in
                      ("SAME_PRODUCT", "VARIANT_SUSPECTED")],
        "different_evaluated": len(diff),
        "different_no_match": len(diff_no_match),
        "different_no_match_high": sum(
            1 for x in diff_no_match if x["v2_confidence"] == "HIGH"),
        "different_no_match_medium": sum(
            1 for x in diff_no_match if x["v2_confidence"] == "MEDIUM"),
        "different_abstained": len(diff_abstain),
        "different_abstained_ids": [x["case_id"] for x in diff_abstain],
        "ambiguous_evaluated": len(amb),
        "ambiguous_uncertain": len(amb_uncertain),
        "decision_distribution": {
            f"{d or '-'}/{c or '-'}": n
            for (d, c), n in Counter(
                (x["v2_decision"], x["v2_confidence"]) for x in ev
            ).items()
        },
        "advisory_distribution": dict(Counter(x["advisory"] for x in ev)),
        "packaging_quantity_missing_count": sum(
            1 for x in ev
            if "PACKAGING_QUANTITY" in (x["v2_missing_critical"] or [])),
        "packaging_quantity_missing_ids": [
            x["case_id"] for x in ev
            if "PACKAGING_QUANTITY" in (x["v2_missing_critical"] or [])],
    }


strata = {}
for name in ("S1_RECORDED_COMMERCIAL_LISTING", "S2_RECORDED_MANUFACTURER",
             "S3_PROJECT_UAT_HISTORICAL", "S4_SYNTHETIC_CORPUS",
             "S5_CONSTRUCTED_SYNTHETIC"):
    strata[name] = summarize([x for x in rows if x["stratum"] == name])
not_evaluated_rows = [x for x in rows if not x["evaluated"]]

overall = summarize(rows)

# V1-accepted exact rows (of record): exactly 3
v1_accepted = [x["case_id"] for x in rows if x["v1_decision"] == "ACCEPTED"]

payload = {
    "correction_of_record": True,
    "supersedes": ("the headline denominators of "
                   "tmp_rpuat_evidence.md §2.1 / §6.2 and "
                   "tmp_rpuat_comparison.md — those artifacts are "
                   "PRESERVED unchanged; this is the additive "
                   "correction"),
    "inputs": {
        "comparison_sha256": hashlib.sha256(
            (ROOT / "tmp_rpuat_comparison.json").read_bytes()).hexdigest(),
        "manifest_sha256": hashlib.sha256(
            (ROOT / "tmp_rpuat_case_manifest.json").read_bytes()).hexdigest(),
        "note": ("expected labels are NOT altered by this audit — the "
                 "manifest of record is byte-preserved (digest above)"),
    },
    "fidelity_corrected_channels": {
        "statement": ("all seven fidelity-corrected rows (RPUAT-012/030/"
                      "039/043/060/065/067) are flagged per case above; "
                      "the committed comparison.json already carries the "
                      "corrected channels (the unfaithful first-pass runs "
                      "were discarded and all seven re-evaluated live). "
                      "Every subsequent experiment MUST construct its "
                      "observations through the committed "
                      "tmp_rpuat_compare.py build_observation (which "
                      "keeps TITLE_TEXT / SKU_FIELD / NONE-sourced "
                      "identifier values out of the structured MPN "
                      "field) — the RECALL-RECOVERY experiment entry "
                      "imports that exact builder, so the evidence "
                      "channels of the historical baseline and of the "
                      "experimental runs are identical."),
    },
    "overall": overall,
    "strata": strata,
    "not_evaluated": {
        "count": len(not_evaluated_rows),
        "rows": [{
            "case_id": x["case_id"],
            "stratum": x["stratum"],
            "s2a_state": x["s2a_state"],
            "s2a_substate": x["s2a_substate"],
            "reason": x["not_evaluated_reason"],
        } for x in not_evaluated_rows],
    },
    "v1_accepted_exact_rows": {
        "count": len(v1_accepted),
        "ids": v1_accepted,
        "correction": ("the prior report's '5/78 deterministic "
                       "V1-accepted exact-identity rows' is unsupported: "
                       "the recorded V1-accepted rows are exactly 3 "
                       "(RPUAT-003/006/042); the 'explicit-field SMQ-0061' "
                       "in the prior runtime paragraph is the corpus id "
                       "of RPUAT-006, not a fourth row"),
    },
    "headline_corrections": [
        {
            "figure": "expected-recoverable evaluated cases",
            "prior": "29 (evidence report §2.1: 'Conservative misses "
                     "(expected recoverable, model abstained): 29/68')",
            "corrected": "25 = 17 SAME_PRODUCT + 8 VARIANT_SUSPECTED",
            "separate_category": ("the 4 DIFFERENT_PRODUCT abstainers "
                                  "(RPUAT-023/040/041/061 — the recorded "
                                  "conflicting-wording rows) are a "
                                  "separate DISCRIMINATION category "
                                  "(conservative abstention), not "
                                  "expected-recoverable proposals"),
        },
        {
            "figure": "conservative misses (all)",
            "prior": "29/68 (directionally right, mislabeled)",
            "corrected": "29/68 = 25 expected-recoverable abstentions "
                         "+ 4 expected-different abstentions",
        },
        {
            "figure": "expected-different discrimination",
            "prior": "evidence report §6.2 F-M-2: '29/29 "
                     "expected-different pairs → NO_MATCH (24 at HIGH)'",
            "corrected": "29/33 expected-different evaluated pairs → "
                         "NO_MATCH (24 HIGH + 5 MEDIUM); the 4 abstainers "
                         "named (separate category)",
        },
        {
            "figure": "V1-accepted exact rows",
            "prior": "'5/78' (evidence report §2.1)",
            "corrected": "3/78 (RPUAT-003/006/042)",
        },
        {
            "figure": "corpus-derived row counts",
            "prior": "'53 of the 78 candidate rows derive from the "
                     "frozen semantic corpus … 16 project_uat' "
                     "(evidence report §1)",
            "corrected": "59 corpus-derived rows: 54 synthetic + 5 "
                         "project_uat (the frozen corpus's own labels); "
                         "3 constructed synthetic (Seagate)",
        },
    ],
    "cases": rows,
}

out_json = ROOT / "tmp_sv2rr_denominators_corrected.json"
out_json.write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                    encoding="utf-8")

# ---------------------------------------------------------------------------
# Human-readable corrected comparison table
# ---------------------------------------------------------------------------

md = []
md.append("# Corrected V1 vs V2 Comparison — Denominator Correction of "
          "Record (ADDITIVE)")
md.append("")
md.append("Supersedes the headline denominators of "
          "`tmp_rpuat_evidence.md` §2.1/§6.2 and "
          "`tmp_rpuat_comparison.md` (both PRESERVED unchanged). "
          "Re-derived from `tmp_rpuat_comparison.json` + "
          "`tmp_rpuat_case_manifest.json` + the frozen corpus's own "
          "labels. Expected labels are NOT altered.")
md.append("")
md.append("## Headline (corrected)")
md.append("")
o = overall
md.append(f"- Evaluated: **{o['evaluated']}/78** (10 contractually "
          "ineligible — each named in `not_evaluated` below).")
dist = o["decision_distribution"]
ndist = Counter()
for key, n in dist.items():
    d = key.split("/")[0]
    ndist[d] += n
md.append(
    "- Decision distribution: "
    + ", ".join(f"{d} {n}" for d, n in sorted(ndist.items()))
    + f" (**MATCH {o['match_outcomes']}** — zero of {o['evaluated']}).")
md.append(f"- **Expected-recoverable evaluated: {o['expected_recoverable_evaluated']} "
          f"= {o['expected_recoverable_same_product']} SAME_PRODUCT + "
          f"{o['expected_recoverable_variant']} VARIANT_SUSPECTED → "
          f"recovered {len(o['recovered'])} (0 MATCH).**")
md.append(f"- **Expected-different discrimination (separate category): "
          f"{o['different_no_match']}/{o['different_evaluated']} NO_MATCH "
          f"({o['different_no_match_high']} HIGH + "
          f"{o['different_no_match_medium']} MEDIUM); "
          f"{o['different_abstained']} abstained: "
          f"{', '.join(o['different_abstained_ids'])}.**")
md.append(f"- **Expected-ambiguous: {o['ambiguous_uncertain']}/"
          f"{o['ambiguous_evaluated']} UNCERTAIN** (grounded abstention).")
md.append(f"- Conservative misses total: "
          f"{o['expected_recoverable_evaluated'] + o['different_abstained']}"
          f" = {o['expected_recoverable_evaluated']} recoverable + "
          f"{o['different_abstained']} different-abstainers.")
md.append(f"- PACKAGING_QUANTITY in missing_critical_attributes: "
          f"{o['packaging_quantity_missing_count']}/{o['evaluated']} "
          "(ids in the JSON).")
md.append(f"- V1-accepted exact rows (V1 owns; no V2 route): "
          f"**{len(v1_accepted)}** ({', '.join(v1_accepted)}).")
md.append("")
md.append("## Provenance strata (corrected, mutually exclusive, exhaustive)")
md.append("")
md.append("| stratum | cases | evaluated | expected-recoverable "
          "evaluated | recovered | different eval→NO_MATCH | "
          "different abstained | ambiguous eval→UNCERTAIN | "
          "PACKAGING_QUANTITY-missing |")
md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
for name, s in strata.items():
    md.append(
        f"| {name} | {s['cases']} | {s['evaluated']} | "
        f"{s['expected_recoverable_evaluated']} | {len(s['recovered'])} | "
        f"{s['different_no_match']}/{s['different_evaluated']} | "
        f"{s['different_abstained']} | {s['ambiguous_uncertain']}/"
        f"{s['ambiguous_evaluated']} | {s['packaging_quantity_missing_count']}"
        f" |")
md.append(f"| **TOTAL** | **{o['cases']}** | **{o['evaluated']}** | "
          f"**{o['expected_recoverable_evaluated']}** | "
          f"**{len(o['recovered'])}** | "
          f"**{o['different_no_match']}/{o['different_evaluated']}** | "
          f"**{o['different_abstained']}** | "
          f"**{o['ambiguous_uncertain']}/{o['ambiguous_evaluated']}** | "
          f"**{o['packaging_quantity_missing_count']}** |")
md.append("")
md.append("## Not-evaluated rows (each with its recorded reason)")
md.append("")
md.append("| case | stratum | S2-A state/substate | reason of record |")
md.append("| --- | --- | --- | --- |")
for x in not_evaluated_rows:
    md.append(f"| {x['case_id']} | {x['stratum']} | "
              f"{x['s2a_state']}/{x['s2a_substate']} | "
              f"{x['not_evaluated_reason']} |")
md.append("")
md.append("## Corrections of record (figure by figure)")
md.append("")
for c in payload["headline_corrections"]:
    md.append(f"- **{c['figure']}:** prior: {c['prior']} → corrected: "
              f"{c['corrected']}"
              + (f" — {c['separate_category']}"
                 if c.get("separate_category") else ""))
md.append("")
md.append("## Per-case table (corrected strata)")
md.append("")
md.append("| case | stratum | target | expected | S2-A | V1 | V2 "
          "(live) | advisory | flags |")
md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
targets = {t["target_id"]: t for t in MANIFEST["targets"]}
for x in rows:
    t = targets.get(x["target_id"], {})
    v2s = (f"{x['v2_decision']}/{x['v2_confidence']}"
           if x["evaluated"] else "not evaluated")
    v1s = (f"{x['v1_decision'] or '-'}"
           f"/{x['v1_rejection_reason'] or '-'}")
    flags = []
    if x["budget_completion"]:
        flags.append("budget-completion pass")
    if x["fidelity_fix_re_evaluated"]:
        flags.append("fidelity-fix re-evaluation")
    md.append(
        f"| {x['case_id']} | {x['stratum'].split('_', 1)[1]} | "
        f"{t.get('mpn') or '(no MPN)'} | {x['expected_relationship']} | "
        f"{x['s2a_state']}/{x['s2a_substate']} | {v1s} | {v2s} | "
        f"{x['advisory'] or '-'} | {'; '.join(flags) or '-'} |")
md.append("")
out_md = ROOT / "tmp_sv2rr_comparison_corrected.md"
out_md.write_text("\n".join(md), encoding="utf-8")

print(f"overall: evaluated={o['evaluated']} match={o['match_outcomes']} "
      f"recoverable={o['expected_recoverable_evaluated']} "
      f"(same={o['expected_recoverable_same_product']} "
      f"variant={o['expected_recoverable_variant']}) "
      f"different={o['different_no_match']}/{o['different_evaluated']} "
      f"(abstained={o['different_abstained']}) "
      f"ambiguous={o['ambiguous_uncertain']}/{o['ambiguous_evaluated']} "
      f"pkg-missing={o['packaging_quantity_missing_count']}")
for name, s in strata.items():
    print(f"  {name}: cases={s['cases']} evaluated={s['evaluated']} "
          f"recoverable={s['expected_recoverable_evaluated']} "
          f"different={s['different_no_match']}/{s['different_evaluated']} "
          f"abstained={s['different_abstained']} "
          f"ambiguous={s['ambiguous_uncertain']}/{s['ambiguous_evaluated']}")
print(f"not evaluated: {len(not_evaluated_rows)}; "
      f"V1-accepted: {v1_accepted}")
print(f"recorded: {out_json.name} + {out_md.name}")
