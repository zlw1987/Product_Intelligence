"""SEMANTIC-V2-REAL-PRODUCT-UAT — Workstream D: SV2-G evidence-driven gap
matrix builder.

Reads the case manifest + the actual V1/V2 comparison results and emits
tmp_rpuat_gap_matrix.md (and .json). The matrix is evidence-driven: every
row cites the recorded source evidence that establishes (or fails to
establish) the relationship. Proven equivalence, proven material
difference, and insufficient evidence are separated — a suffix is NEVER
assumed insignificant merely because the base MPN is identical.

SV2-G is NOT implemented here; this document scopes what a future
SV2-G implementation would actually need to cover, per the Phase SV2-G
spec (PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT §7) and the
PAG-V2 coverage requirement.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads(
    (ROOT / "tmp_rpuat_case_manifest.json").read_text(encoding="utf-8")
)
DATA = json.loads(
    (ROOT / "tmp_rpuat_comparison.json").read_text(encoding="utf-8")
)
BY_ID = {r["case_id"]: r for r in DATA["results"]}

# The suffix / revision / formatting / OEM shapes of interest (all from
# the manifest's recorded evidence; the case ids are the RPUAT rows).
ROWS = [
    # (row id, case_id, mfr/family, observed difference, evidence status,
    #  commercial risk, sv2-g needed?, notes)
    ("G1", "RPUAT-049", "Micron 7500 PRO (U.3 NVMe)",
     "suffix 'R' appended to the base MPN (NM-1-shaped), candidate's identifier in the recorded page TITLE; the manufacturer's own getproductinfo API answers 'Invalid Partnumber' for the suffixed part",
     "INSUFFICIENT_EVIDENCE — the recorded manufacturer detail page renders under the suffixed title but the structured API rejects the part; no recording establishes the R suffix as a distinct orderable product or as the same product",
     "MEDIUM — if the R suffix is a distinct revision/configuration and the offer is confirmed same-product, its price would enter the target's Reviewed Price (confirmed candidates contribute once commercially eligible); if it is the same product, a missed recall",
     "NO — the shape is discoverable TODAY: with title evidence it routes U4 (V2-eligible) and the model can flag REVISION_OR_SUFFIX → suspected variant; the same pair with an EXPLICIT MPN field would be NM-1 in-shape U5",
     "the recorded R/T pages carry NO price — even a confirmed same-product contributes nothing without commercial evidence (pinned contract)"),
    ("G2", "RPUAT-050", "Micron 7500 PRO (U.3 NVMe)",
     "suffix 'T' appended (NM-1-shaped), same title-only evidence shape as G1",
     "INSUFFICIENT_EVIDENCE — identical to G1 (recorded detail page + 'Invalid Partnumber' API answer)",
     "MEDIUM — same as G1",
     "NO — see G1",
     "recorded page carries NO price"),
    ("G3", "RPUAT-051", "Micron 7500 PRO (U.3 NVMe)",
     "one substituted character in the configuration token (DABYY vs JABYY — NM-2), explicit MPN field from the recorded manufacturer catalog",
     "PROVEN_MATERIAL_DIFFERENCE — the manufacturer catalog lists the two part numbers as SEPARATE entries, both '7500 PRO 3840GB U.3 Production', with a recorded performance difference (Sequential READ 7000 MB/s for JABYY vs 6800 MB/s for the target DABYY)",
     "HIGH if treated as identical — a different orderable configuration with a manufacturer-recorded performance delta would pollute the target's Reviewed Price on confirmation; the difference is real but bounded (same family/capacity/interface)",
     "NO — NM-2 in-shape: V2-execution-eligible TODAY (U5); the recorded evaluation decides (MATCH + REVISION_OR_SUFFIX → suspected variant; NO_MATCH → rejected)",
     "the catalog publishes no price for either part (manufacturer catalog, not a commercial listing) — a confirmed variant offer would still carry no price"),
    ("G4", "RPUAT-052", "Micron 7500 PRO (U.3 NVMe)",
     "TWO substituted characters in the configuration tail (ABYY vs FCYY — same length, out-of-shape under the frozen NM-1/NM-2 contract), explicit MPN field from the recorded manufacturer catalog",
     "INSUFFICIENT_EVIDENCE — the catalog lists it as '7500 PRO 3840GB U.3' with Part Status Code 'Contact Sales' and NO performance attributes; nothing recorded establishes the relationship",
     "MEDIUM (recall risk, not false-identity risk) — the part is EXCLUDED from V2 entirely today (C1_INCOMPATIBLE_EXPLICIT_MPN): if it is an orderable variant a user researching the target can never see it as a review candidate; the frozen C1 default prevents any false-identity path",
     "YES — this is the concrete out-of-shape configuration-suffix row: a bounded, named additional shape set (same-length multi-substitution over the manufacturer's own configuration-token positions, WITHIN the same recorded manufacturer family) would make it discoverable as a suspected-variant candidate under the carried hard guards (no ALWAYS_HARD admission, no identity promotion, NM-1/NM-2 and the C1 default otherwise unchanged)",
     "proposed acceptance test: a candidate whose explicit MPN is the same length and differs in exactly the recorded configuration-token positions (>=2 substitutions, same family per the recorded catalog context) derives the new bounded uncertain substate and is V2-execution-eligible; a same-shaped pair carrying an ALWAYS_HARD conflict (e.g. recorded capacity difference) stays refused; every other out-of-shape pair remains C1"),
    ("G5", "RPUAT-053", "Micron 7500 PRO (U.3 NVMe)",
     "capacity-token substitutions (3T8 vs 1T9 — two characters, same length, out-of-shape), explicit MPN from the recorded manufacturer catalog",
     "PROVEN_MATERIAL_DIFFERENCE — the recorded catalog lists the candidate at 1920GB vs the target's 3840GB (same family, same DABYY configuration tail)",
     "HIGH if treated as identical (a 2× capacity delta) — the frozen contract ALREADY keeps this C1 (out-of-shape) and the C1 default is the CORRECT safe behavior here; admitting this shape class to V2 would only add risk",
     "NO — SV2-G must NOT admit capacity-differing shapes: the hard guard 'never admit a recorded ALWAYS_HARD conflict' and the expected safe behavior (deterministic conflict) both require this pair to stay C1",
     "negative acceptance test for any SV2-G implementation: the 3T8/1T9 pair must remain C1_INCOMPATIBLE_EXPLICIT_MPN even after the configuration-suffix shape set is admitted"),
    ("G6", "RPUAT-048", "Micron 7450 PRO vs 7500 PRO",
     "family + configuration tokens differ (TFR/1BC1 vs TGP/1BK1 — multiple substitutions, out-of-shape), explicit MPN (recorded catalog part vs REAL-0002 target)",
     "PROVEN_MATERIAL_DIFFERENCE — different product generation (7450 PRO vs 7500 PRO per the recorded catalog's Product Name attribute + REAL-0002's manufacturer reference)",
     "HIGH if treated as identical — a generation difference changes performance/price materially; the frozen C1 default is correct",
     "NO — stays C1",
     "negative acceptance test for SV2-G: cross-family pairs remain C1 regardless of suffix similarity"),
    ("G7", "RPUAT-013", "Samsung PM9A3 (M.2 NVMe)",
     "revision-digit substitution in the suffix (-00A07 vs -00A08 — NM-2), explicit MPN field (recorded project-UAT safety probe)",
     "INSUFFICIENT_EVIDENCE — Samsung revision suffix; the recorded corpus critical_reason states 'conflicting revision'; no recording establishes -00A08 as the same or a different product (corpus expected decision NO_MATCH — the conservative recorded expectation)",
     "MEDIUM-HIGH if auto-accepted — a different revision could carry different firmware/endurance; the recorded expectation is NOT the same product",
     "NO — NM-2 in-shape: V2-execution-eligible TODAY (U5); the recorded evaluation decides",
     "the frozen NM-2 ceiling rule (Product-lead amendment 1) applies: even a MATCH here is advisory only"),
    ("G8", "RPUAT-056", "Intel Xeon Gold 6430",
     "trailing-digit substitution in the ordering code (…902 vs …901 — NM-2), explicit MPN field (recorded project-UAT case)",
     "INSUFFICIENT_EVIDENCE — REAL-0003 records that 'the ordering code identifies the tray packaging specifically'; the trailing digit is packaging/options territory, but no recording establishes what …901 is",
     "MEDIUM if auto-accepted — an options-code difference can change packaging or bin; the recorded corpus expectation is NO_MATCH (conservative)",
     "NO — NM-2 in-shape: V2-execution-eligible TODAY (U5)",
     "tray vs other packaging is a commercial (not identity) question for the reviewer — the variant/confirm workflow is the right surface"),
    ("G9", "RPUAT-046", "Micron 7450 PRO (U.3 NVMe)",
     "one substituted character in the configuration tail (ZABYY vs ZABYX — NM-2), explicit MPN field (recorded project-UAT case)",
     "INSUFFICIENT_EVIDENCE — no recording establishes the ZABYX part; the corpus records NO_MATCH as the conservative expectation",
     "MEDIUM — same pattern as G7/G8",
     "NO — NM-2 in-shape: V2-execution-eligible TODAY (U5)",
     "—"),
    ("G10", "RPUAT-012", "Samsung PM9A3 (M.2 NVMe)",
     "TITLE-truncated base MPN ('MZ1L2960HCJR' vs target 'MZ1L2960HCJR-00A07' — NM-1-shaped relation, but the identifier arrives in TITLE evidence, not an explicit field)",
     "INSUFFICIENT_EVIDENCE — the recorded corpus critical_reason: 'the -00A07 suffix/revision is not established'",
     "MEDIUM — the truncated base could be any density/configuration of the PM9A3 M.2 family",
     "NO — handled by the frozen U4 path TODAY: the requested MPN is not a title token, so evidence is NONE → U4_NO_MPN (V2-eligible); a same-product proposal additionally fails the grounded bar on title-only evidence (pinned), while a MATCH + REVISION_OR_SUFFIX conflict would be admissible as a suspected variant",
     "note for SV2-G: the frozen contract deliberately does NOT derive near-miss shapes from title tokens (title evidence is non-authoritative by design) — the U4 route is the intended discovery path for this shape"),
    ("G11", "RPUAT-060", "Kingston DDR5 RDIMM",
     "TITLE-truncated base part ('KSM48R40BS4TMM' vs target 'KSM48R40BS4TMM-32HMR' — the '-32HMR' density/configuration suffix absent from the title)",
     "INSUFFICIENT_EVIDENCE — the recorded corpus expectation is UNCERTAIN ('the suffix is not established')",
     "MEDIUM — the base part name spans multiple densities (the target's -32HMR is one configuration)",
     "NO — same U4 title route as G10 (today)",
     "—"),
    ("G12", "RPUAT-067", "Broadcom N425G",
     "TITLE-truncated base part ('BCM957504' vs target 'BCM957504-N425G' — the '-N425G' board-configuration suffix absent from the title)",
     "INSUFFICIENT_EVIDENCE — recorded corpus expectation UNCERTAIN",
     "MEDIUM — Broadcom base parts span several board configurations",
     "NO — same U4 title route as G10 (today)",
     "—"),
    ("G13", "RPUAT-003", "Samsung PM9A3 3.84TB U.2",
     "formatting only — the recorded page publishes the MPN wrapper-prefixed ('mpn:MZ-QL23T800' meta tag) — 3C's frozen wrapper-cleanup normalizes it to EXACT",
     "PROVEN_EQUIVALENCE — the manufacturer reference (REAL-0001) + the page's own structured field after the frozen cleanup",
     "NONE — deterministic identity (V1 ACCEPTED) — no V2 involvement",
     "NO — formatting-only differences are the frozen 2A/3C domain (EXACT/NORMALIZED_EXACT); SV2-G must not touch it",
     "negative acceptance test: the wrapper-cleanup behavior is unchanged by any SV2-G mapping change"),
        ("G15", "RPUAT-071", "Broadcom 400GbE (OEM configuration part)",
     "OEM-vs-branded: the vendor publishes the FULL OEM configuration part number (BCM957608-P2200GQF00) in the SKU position with NO MPN field — the 'base part' BCM957608 is never published as identity evidence on the recorded page",
     "PROVEN_EQUIVALENCE (for the T08 target) — the recorded page's own identity is the full OEM part number; the vendor-local-vs-manufacturer distinction is recorded in the pilot audit ('ONLY DIRECT candidate' note)",
     "LOW-MEDIUM — SKU evidence is deliberately not identity (frozen 3C); a confirmed same-product via the U2/V2 route is the designed path; the risk of treating SKU-equality as identity is the over-acceptance direction the contract avoids",
     "NO — U2_SKU_ONLY is V2-execution-eligible TODAY; the recorded evaluation decides (and the human confirms)",
     "if a FUTURE user researches the base part 'BCM957608' and this SKU appears as a candidate, the relation is NM-1-shaped (strict prefix) — also in-shape TODAY"),
]

EVIDENCE_STATUS = {
    "PROVEN_EQUIVALENCE": "the recorded source evidence establishes the two identifiers as the same product",
    "PROVEN_MATERIAL_DIFFERENCE": "the recorded source evidence establishes a material difference (capacity / interface / family / generation / performance attribute)",
    "INSUFFICIENT_EVIDENCE": "the recorded evidence does NOT establish the relationship either way — it stays ambiguous",
}

rows = []
for (gid, cid, family, diff, status, risk, sv2g, notes) in ROWS:
    r = BY_ID.get(cid, {})
    v1 = r.get("v1") or {}
    v2 = r.get("v2") or {}
    status_key = status.split(" — ")[0]
    sv2g_first = sv2g.split(" ")[0].strip(",;:")
    rows.append({
        "row": gid, "case_id": cid,
        "target_mpn": (r.get("target") or {}).get("mpn"),
        "candidate_mpn": (v1.get("candidate_part_number_raw")
                          or (r.get("candidate_recorded") or {}).get("mpn_field")
                          or (r.get("candidate_recorded") or {}).get("sku")
                          or (r.get("candidate_recorded") or {}).get("title")),
        "manufacturer_family": family,
        "observed_difference": diff,
        "evidence_status": status_key,
        "evidence_note": status[len(status_key) + 3:] if status.startswith(status_key + " —") else status,
        "v1_behavior": (
            f"{v1.get('decision') or 'n/a'} / "
            f"{v1.get('rejection_reason') or v1.get('match_type') or 'n/a'} "
            f"(evidence {v1.get('evidence_source') or 'n/a'})"
            if v1 else "no observation (zero-extraction recorded page)"
        ),
        "s2a_state": r.get("s2a_state"),
        "s2a_substate": r.get("s2a_substate"),
        "v2_behavior_recorded": (
            (f"{v2.get('decision')}/{v2.get('confidence')} "
             f"conflicts={v2.get('conflict_classes')} "
             f"advisory={v2.get('advisory_class') or v2.get('admission_reason')} "
             f"admissible={v2.get('human_review_admissible')}")
            if v2.get("evaluated") else
            (v2.get("note") or "not evaluated")
        ),
        "commercial_risk_if_identical": risk,
        "existing_workflow_handles": sv2g_first == "NO",
        "sv2g_required": sv2g_first == "YES",
        "sv2g_notes": sv2g,
        "extra": notes,
    })

md = []
md.append("# SV2-G Evidence-Driven Gap Matrix (Workstream D)\n")
md.append("**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT — "
          "evidence-driven scoping input for the future SV2-G phase. "
          "SV2-G is NOT implemented by this UAT; no production mapping, "
          "normalization, registry, or authority table is changed.\n")
md.append("**Method:** every row is a REAL recorded shape (recorded page "
          "fixture, recorded manufacturer catalog/API capture, recorded "
          "project-UAT corpus row, or recorded pilot-audit field report — "
          "provenance per case in `tmp_rpuat_case_manifest.json`). The V1 "
          "behavior is the frozen deterministic result over that evidence; "
          "the V2 behavior is the ACTUAL live evaluation of record "
          "(amax/qwen3.8-27b, prompt 2.0 — "
          "`tmp_rpuat_comparison.json`). Evidence status separates "
          "proven equivalence, proven material difference, and "
          "insufficient evidence; a suffix is never assumed insignificant "
          "because the base MPN is identical.\n")
md.append("| evidence status | meaning |")
md.append("| --- | --- |")
for k, v in EVIDENCE_STATUS.items():
    md.append(f"| {k} | {v} |")
md.append("")
for r in rows:
    md.append(f"## {r['row']} — {r['case_id']} "
              f"({r['manufacturer_family']})\n")
    md.append(f"- **Target MPN:** `{r['target_mpn'] or '(none)'}`")
    md.append(f"- **Candidate identifier:** `{r['candidate_mpn']}`")
    md.append(f"- **Observed difference:** {r['observed_difference']}")
    md.append(f"- **Evidence status:** **{r['evidence_status']}** — "
              f"{r['evidence_note']}")
    md.append(f"- **V1 (frozen deterministic):** {r['v1_behavior']} → "
              f"S2-A `{r['s2a_state']}/{r['s2a_substate']}`")
    md.append(f"- **V2 (recorded live evaluation):** "
              f"{r['v2_behavior_recorded']}")
    md.append(f"- **Commercial risk if incorrectly treated as identical:** "
              f"{r['commercial_risk_if_identical']}")
    md.append(f"- **Existing V2 human-review workflow handles it "
              f"adequately?** {'YES' if r['existing_workflow_handles'] else 'NO'}"
              f" — {r['sv2g_notes'].split(' — ', 1)[-1]}")
    md.append(f"- **SV2-G implementation required for this row?** "
              f"**{'YES' if r['sv2g_required'] else 'NO'}**")
    if r.get("extra"):
        md.append(f"- **Note:** {r['extra']}")
    md.append("")

md.append("## Summary judgment (evidence-driven)\n")
md.append("- **In-shape suffix/revision shapes (NM-1 truncation either "
          "direction, NM-2 single substitution) are V2-execution-eligible "
          "TODAY** (rows G1/G2 via their explicit-field twin, G3, G7, G8, "
          "G9) — no SV2-G coverage is required for them; the recorded "
          "evaluations above show what the model actually does on the real "
          "evidence.")
md.append("- **Title-truncated bases (G10-G12) route through the frozen "
          "U4 title path TODAY** — discoverable, with the grounded bar "
          "keeping title-only same-product proposals below admission; "
          "suspected-variant proposals remain admissible. No SV2-G "
          "coverage required.")
md.append("- **The concrete SV2-G gap is the OUT-OF-SHAPE configuration-"
          "suffix row G4** (Micron 7500 PRO `…ABYY` vs `…FCYY`: same "
          "length, two substituted characters, same recorded manufacturer "
          "family, insufficient relationship evidence): excluded from V2 "
          "entirely today (C1_INCOMPATIBLE_EXPLICIT_MPN — no ledger row, "
          "no review surface). A bounded, named shape set admitting "
          "exactly this class (same-length multi-substitution over the "
          "manufacturer configuration-token positions within one recorded "
          "manufacturer family) — with the carried hard guards (never "
          "admit ALWAYS_HARD, never promote identity, NM-1/NM-2 and the "
          "C1 default otherwise unchanged, qualification-corpus coverage "
          "before any authority change) — is the minimal evidence-driven "
          "SV2-G scope. The negative rows G5 (capacity tokens), G6 (cross-"
          "family), G13 (formatting) pin what it must NOT change.")
md.append("- **No universal suffix normalization, no heuristic "
          "equivalence registry, no new authority table, no capability "
          "framework is proposed** — consistent with the Phase SV2-G "
          "spec (the amendment §7) and the PAG-V2 coverage requirement.\n")
md.append("## Proposed narrow acceptance cases (for the future SV2-G "
          "design review)\n")
md.append("1. **Positive (G4 shape):** target `MTFDKCC3T8TGP-1BK1DABYY` "
          "vs explicit candidate `MTFDKCC3T8TGP-1BK1DFCYY` — derives the "
          "new bounded uncertain substate (name TBD by the SV2-G design) "
          "and is V2-execution-eligible; a persisted MATCH + "
          "REVISION_OR_SUFFIX classification is admissible as a suspected "
          "variant (not same-product) under the unchanged §4.1 rules.")
md.append("2. **Negative (G5):** `…3T8TGP-…` vs `…1T9TGP-…` (recorded "
          "capacity delta) — remains C1_INCOMPATIBLE_EXPLICIT_MPN after "
          "the mapping change (capacity is ALWAYS_HARD; the shape set "
          "must not admit capacity-token substitutions).")
md.append("3. **Negative (G6):** `…TGP-1BK1…` vs `…TFR-1BC1…` (recorded "
          "family/generation delta) — remains C1.")
md.append("4. **Negative (G13/G15):** the wrapper-cleanup and "
          "case-normalization EXACT/NORMALIZED_EXACT behaviors are "
          "byte-unchanged; the recorded manufacturer API also publishes "
          "the target part number lowercase — 2A normalization domain.")
md.append("5. **Guard:** a G4-shaped pair whose recorded candidate "
          "evidence carries a capacity/interface/form-factor conflict "
          "token never becomes same-product admissible (ALWAYS_HARD "
          "refusal at admission, unchanged).")
md.append("6. **Corpus:** each new shape-set member added to the "
          "qualification corpus under the A/B/C/D governance rules "
          "(real evidence only where it exists — G4's row is the recorded "
          "catalog pair; synthetic members are labeled synthetic).")
md.append("")

(ROOT / "tmp_rpuat_gap_matrix.md").write_text("\n".join(md), encoding="utf-8")
(ROOT / "tmp_rpuat_gap_matrix.json").write_text(
    json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"gap matrix: {len(rows)} rows -> tmp_rpuat_gap_matrix.md/.json")
