"""Emit the human-readable case manifest (tmp_rpuat_case_manifest.md)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
m = json.loads((ROOT / "tmp_rpuat_case_manifest.json").read_text(encoding="utf-8"))

md = []
md.append("# Real Product Case Manifest (Workstream A)\n")
md.append(f"**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT — base SHA "
          f"{m['base_sha']} (frozen; verified: collection 9,403 at this SHA).\n")
md.append(m["note"] + "\n")
md.append(f"**Coverage gap of record:** {m['coverage_gap_note']}\n")
md.append("## Targets\n")
md.append("| id | MPN | description | provenance |")
md.append("| --- | --- | --- | --- |")
for t in m["targets"]:
    prov = "; ".join(
        f"{p['kind']} ({p.get('ref', p.get('manufacturer_source', ''))[:80]})"
        for p in t["provenance"]
    )
    md.append(f"| {t['target_id']} | `{t['mpn'] or '(no MPN)'}` | {t['description']} | {prov} |")
md.append("")
md.append("## Cases\n")
cov_names = {
    1: "exact MPN matches", 2: "formatting-only differences",
    3: "suffix/revision differences", 4: "OEM vs retail/branded",
    5: "different capacity/interface/form factor/generation",
    6: "accessory/bundle/kit/multi-unit", 7: "missing/incomplete identity",
    8: "conflicting descriptions", 9: "incomplete commercial evidence",
    10: "V1 over-conservative / V2 review-candidate recovery",
}
for c in m["cases"]:
    prov = "; ".join(
        f"{p['kind']} — {p.get('ref', '')[:90]}" for p in c["provenance"]
    )
    live = "LIVE" if c.get("live_v2") else "V1-only"
    md.append(f"### {c['case_id']} — {live} "
              f"(coverage: {', '.join(cov_names[i] for i in c['coverage_categories'])})\n")
    md.append(f"- target: {c.get('target_id')}")
    if c.get("corpus_ref"):
        md.append(f"- candidate (verbatim from frozen corpus "
                  f"{c['corpus_ref']}): title={c.get('title')!r} "
                  f"mpn={c.get('mpn_field')!r} sku={c.get('sku')!r} "
                  f"evidence_source={c.get('evidence_source')} "
                  f"(corpus label: {c['provenance'][0].get('kind_note', '')})")
    else:
        md.append(f"- candidate: title={c.get('title')!r} "
                  f"mpn={c.get('mpn_field')!r} sku={c.get('sku')!r} "
                  f"price={c.get('price')!r} {c.get('currency') or ''} "
                  f"availability={c.get('availability')!r} "
                  f"evidence_source={c.get('evidence_source')}")
    md.append(f"- source: {c.get('source_url') or '(no URL in the recorded source)'}")
    md.append(f"- provenance: {prov}")
    md.append(f"- expected relationship: **{c['expected_relationship']}**")
    for g in c["expected_grounds"]:
        md.append(f"  - {g}")
    if c.get("notes"):
        md.append(f"- notes: {c['notes']}")
    md.append("")

(ROOT / "tmp_rpuat_case_manifest.md").write_text("\n".join(md), encoding="utf-8")
print("wrote tmp_rpuat_case_manifest.md")
