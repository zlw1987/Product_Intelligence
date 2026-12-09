"""SEMANTIC-V2-REAL-PRODUCT-UAT — Workstream A: build the case manifest.

Reads ONLY committed evidence (recorded page fixtures, the 4D-D Micron
manufacturer catalog recording, the pilot source-feasibility audit's
recorded field reports, the frozen semantic corpus, and the REAL_VERIFIED
corpus) and emits tmp_rpuat_case_manifest.json.

Nothing here fetches a URL or calls a model. The manifest is the record of
WHAT is evaluated and WHERE each value came from. Synthetic candidates are
labeled as such (the semantic corpus's own `provenance` field) and are never
presented as real commercial listings.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = json.loads(
    (ROOT / "evaluation/semantic_corpus/cases.json").read_text(encoding="utf-8")
)
CORPUS_BY_ID = {c["case_id"]: c for c in CORPUS["cases"]}
REAL = json.loads(
    (ROOT / "evaluation/corpus/real_verified.json").read_text(encoding="utf-8")
)
REAL_BY_ID = {c["case_id"]: c for c in REAL["cases"]}
CATALOG = json.loads(
    (ROOT / "tests/fixtures/pages/micron_7500_part_catalog.json").read_text(
        encoding="utf-8"
    )
)
CATALOG_BY_PN = {d["part-number"]: d for d in CATALOG["details"]}

# Recorded page URLs (the fetch of record: 2026-08-17, tests/fixtures/pages/README.md)
SAMSUNG_URL = (
    "https://www.samsung.com/us/business/memory-storage/nvme-ssd/"
    "pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800/"
)
OEMPCWORLD_URL = (
    "https://oempcworld.com/products/samsung-pm9a3-3-84tb-mz-ql23t800-nvme-pcie-4-0-x4"
)
EXXACT_URL = "https://www.exxactcorp.com/Samsung-MZ-QL23T800-E5387548"
NEWEGG_URL = "https://www.newegg.com/p/2RC-0034-00762"
DIRECTMACRO_SEARCH_URL = (
    "https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00"
)
DIRECTMACRO_PRODUCT_URL = (
    "https://directmacro.com/bcm957608-p2200gqf00-broadcom-400gbe-dual-port-qsfp112-pci.html"
)
MICRON_DETAIL_URL_TMPL = (
    "https://www.micron.com/part-detail?partno={pn}"
)

targets: list[dict] = []
cases: list[dict] = []


def add_target(mpn: str, description: str, provenance: list[dict]) -> dict:
    t = {
        "target_id": f"T{len(targets) + 1:02d}",
        "mpn": mpn,
        "description": description,
        "provenance": provenance,
    }
    targets.append(t)
    return t


def sc_case(case_id: str, live: bool, expected_rel: str, grounds: list[str],
            coverage: list[int], notes: str | None = None,
            target_id: str | None = None) -> dict:
    """A candidate whose fields are read verbatim from the frozen semantic
    corpus (provenance: the corpus file + its own `provenance` label)."""
    c = CORPUS_BY_ID[case_id]
    cand = c["candidate"]
    kind = ("SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded "
            "commercial listing)") if c["provenance"] == "synthetic" else (
            "SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate)")
    entry = {
        "case_id": f"RPUAT-{len(cases) + 1:03d}",
        "target_id": target_id,
        "corpus_ref": case_id,
        "corpus_target_of_record": c["target"],
        "title": cand["product_title"],
        "mpn_field": cand["manufacturer_part_number_text"],
        "sku": cand["sku_text"],
        "description": cand["description_or_specs"],
        "evidence_source": c["candidate_evidence_source"],
        "source_url": None,
        "price": None,
        "currency": None,
        "availability": None,
        "condition": None,
        "provenance": [
            {
                "kind": "SEMANTIC_CORPUS",
                "ref": f"evaluation/semantic_corpus/cases.json#{case_id}",
                "recorded_label": c["provenance"],
                "kind_note": kind,
            }
        ],
        "corpus_expected_decision": c["expected_decision"],
        "corpus_critical_reason": c["critical_reason"],
        "expected_relationship": expected_rel,
        "expected_grounds": grounds,
        "coverage_categories": coverage,
        "live_v2": live,
    }
    if notes:
        entry["notes"] = notes
    cases.append(entry)
    return entry


# ---------------------------------------------------------------------------
# T01 — Samsung PM9A3 3.84TB U.2 (the known difficult case, mandatory)
# ---------------------------------------------------------------------------
t1 = add_target(
    "MZ-QL23T800",
    "Samsung PM9A3 NVMe U.2 3.84TB enterprise SSD",
    [
        {"kind": "REAL_VERIFIED", "ref": "evaluation/corpus/real_verified.json#REAL-0001",
         "manufacturer_source": REAL_BY_ID["REAL-0001"]["provenance"]["source_url"],
         "verified_on": REAL_BY_ID["REAL-0001"]["provenance"]["verified_on"]},
        {"kind": "RECORDED_PAGES", "ref": "tests/fixtures/pages/*pm9a3_mz_ql23t800* (fetched 2026-08-17)"},
        {"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (directmacro / esaitech recorded field reports)"},
    ],
)
cases.append({
    "case_id": "RPUAT-001", "target_id": t1["target_id"],
    "observed_fields": {
        "fixture": "tests/fixtures/pages/oempcworld_pm9a3_mz_ql23t800.html",
        "url": OEMPCWORLD_URL,
    },
    "title": "Samsung PM9A3 3.84TB MZ-QL23T800 NVMe PCIe 4.0 x4",
    "mpn_field": None, "sku": "501489",
    "description": "The 3.84TB  Samsung PM9A3 SSD \nprovides big data centers the enhanced speed and reliability they need. \nIt is a perfect solution to achieve high responsiveness in data centers \nrequiring accelerated performance. With its next-generation NVMe® \ninterface you'll experience sequential read/write speeds of up to \n6900/4100 MB/s and random read/write speeds of up to 1100K/200K IOPS \n(input/output operations per second), giving you a superior level of \nquality of service (QoS) for real-time big data analytics.The \nSamsung PM9A3 is safeguarded to ensure consistency over the entire data \ntransfer path with its end-to-end data protection. Data corruption in \ncase of power failure is prevented with power loss protection.",
    "evidence_source": "TITLE_TEXT (MPN appears as a token in the published title; the structured sku is the vendor-local 501489)",
    "source_url": OEMPCWORLD_URL,
    "price": "1055.85", "currency": "USD",
    "availability": "OutOfStock", "condition": None,
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/oempcworld_pm9a3_mz_ql23t800.html", "fetched": "2026-08-17"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001 manufacturer reference: MZ-QL23T800 is the Samsung PM9A3 NVMe U.2 3.84TB",
        "published title carries the exact MPN + family + capacity; vendor sku 501489 is vendor-local (not identity evidence)",
    ],
    "coverage_categories": [1, 4],
    "live_v2": True,
})
cases.append({
    "case_id": "RPUAT-002", "target_id": t1["target_id"],
    "observed_fields": {
        "fixture": "tests/fixtures/pages/samsung_us_pm9a3_mz_ql23t800.html",
        "url": SAMSUNG_URL,
    },
    "title": "PM9A3 NVMe® U.2 3.84TB",
    "mpn_field": None, "sku": "MZ-QL23T800",
    "description": "Explore Samsung's Enterprise SSD PM9A3 NVMe U.2 3.84TB, enterprise storage delivering high speed, reliability and data security for server applications.",
    "evidence_source": "SKU_FIELD (the manufacturer page publishes the exact MPN only in the sku position; no price)",
    "source_url": SAMSUNG_URL,
    "price": None, "currency": None,
    "availability": None, "condition": "New",
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/samsung_us_pm9a3_mz_ql23t800.html", "fetched": "2026-08-17", "note": "JSON-LD price is the literal string 'undefined' — no published price"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001: the manufacturer page itself identifies sku MZ-QL23T800 as the PM9A3 NVMe U.2 3.84TB",
        "commercial evidence absent (price 'undefined' in the page's own JSON-LD) — category 9",
    ],
    "coverage_categories": [1, 9],
    "live_v2": True,
})
cases.append({
    "case_id": "RPUAT-003", "target_id": t1["target_id"],
    "observed_fields": {
        "fixture": "tests/fixtures/pages/exxactcorp_pm9a3_mz_ql23t800.html",
        "url": EXXACT_URL,
    },
    "title": "Samsung MZ-QL23T800 PM9A3 3.84 TB SSD | Exxact",
    "mpn_field": "MZ-QL23T800", "mpn_field_raw": "mpn:MZ-QL23T800",
    "sku": "SAM-MZ-QL23T800-00",
    "description": None,
    "evidence_source": "META (flat meta tags only — the page publishes NO JSON-LD; the structured mpn arrives wrapper-prefixed 'mpn:MZ-QL23T800', the frozen 3C wrapper-cleanup path)",
    "source_url": EXXACT_URL,
    "price": "1300.53", "currency": "USD",
    "availability": "false", "condition": None,
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/exxactcorp_pm9a3_mz_ql23t800.html", "fetched": "2026-08-17", "note": "the META extraction path's justification fixture"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001 + the page's own structured mpn (after the frozen 'mpn:' wrapper cleanup) is the exact target",
        "vendor sku SAM-MZ-QL23T800-00 is vendor-local",
    ],
    "coverage_categories": [1, 2],
    "live_v2": False,  # explicit exact MPN -> deterministic ACCEPTED (V1 owns it)
})
cases.append({
    "case_id": "RPUAT-004", "target_id": t1["target_id"],
    "observed_fields": {
        "fixture": "tests/fixtures/pages/newegg_pm9a3_mz_ql23t800.html",
        "url": NEWEGG_URL,
    },
    "title": None, "mpn_field": None, "sku": None, "description": None,
    "evidence_source": "NONE — the reduced recording publishes only a BreadcrumbList + an ImageObject; the generic 3A extractor yields ZERO observations (recorded in the fixture README: 'no product data')",
    "source_url": NEWEGG_URL,
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/newegg_pm9a3_mz_ql23t800.html", "fetched": "2026-08-17"}],
    "expected_relationship": "NOT_EVALUABLE",
    "expected_grounds": [
        "category 7 (missing identity information): the marketplace page publishes no structured product data; there is no candidate observation at all — the product's title survives only in the ImageObject name, which the frozen 3A contract does not read",
    ],
    "coverage_categories": [7],
    "live_v2": False,
})
cases.append({
    "case_id": "RPUAT-005", "target_id": t1["target_id"],
    "observed_fields": {
        "audit": "docs/PILOT_SOURCE_FEASIBILITY.md#directmacro.com (recorded generic 3A field report, MZ-QL23T800 search results page)",
        "url": "https://directmacro.com/catalogsearch/result/?q=MZ-QL23T800",
    },
    "title": "MZ-QL23T800 - Samsung PM9A3 3.84TB PCI-Express 4.0 x4 NVMe (",
    "mpn_field": None, "sku": "MZ-QL23T800",
    "description": None,
    "evidence_source": "SKU_FIELD (the recorded audit field report: manufacturer_part_number_text None; sku_text MZ-QL23T800; brand Samsung)",
    "source_url": "https://directmacro.com/catalogsearch/result/?q=MZ-QL23T800",
    "price": "2376", "currency": "USD",
    "availability": "InStock", "condition": None,
    "provenance": [{"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, MZ-QL23T800 search results page field table)", "fetched": "2026-09 (pilot audit)"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001; the audit recorded the exact MPN in the vendor sku + the exact family/capacity in the title",
        "price is on the search results page, not the product page (audit note) — recorded commercial reality",
    ],
    "coverage_categories": [1, 10],
    "live_v2": True,
})
cases.append({
    "case_id": "RPUAT-006", "target_id": t1["target_id"],
    "observed_fields": {
        "audit": "docs/PILOT_SOURCE_FEASIBILITY.md#directmacro.com (recorded generic 3A field report, MZ-QL23T800 individual product page)",
        "url": "https://directmacro.com/mz-ql23t800-samsung-pm9a3-3-84tb-pci-express-4-0-x4-nvme.html",
    },
    "title": "MZ-QL23T800 - Samsung PM9A3 3.84TB PCI-Express 4.0 x4 NVMe (",
    "mpn_field": "MZ-QL23T800", "sku": "MZ-QL23T800",
    "description": None,
    "evidence_source": "EXPLICIT_MPN_FIELD (the recorded audit: manufacturer_part_number_text MZ-QL23T800 AND sku_text MZ-QL23T800)",
    "source_url": "https://directmacro.com/mz-ql23t800-samsung-pm9a3-3-84tb-pci-express-4-0-x4-nvme.html",
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, MZ-QL23T800 product page field table)", "fetched": "2026-09 (pilot audit)"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001; exact explicit MPN — deterministic identity (V1 owns it); NO commercial evidence on the product page (audit note: price is on the search page) — category 9",
    ],
    "coverage_categories": [1, 9],
    "live_v2": False,
})
cases.append({
    "case_id": "RPUAT-007", "target_id": t1["target_id"],
    "observed_fields": {
        "audit": "docs/PILOT_SOURCE_FEASIBILITY.md#esaitech.com (recorded product URL exact fields)",
        "url": "https://esaitech.com/products/samsung-mz-ql23t800-pm9a3-3-84tb-pcie-4-0x4-2-5-ssd",
    },
    "title": "Samsung MZ-QL23T800 PM9A3 3.84TB PCIe 4.0x4 NVMe 2.5-Inch SSD",
    "mpn_field": None, "sku": None, "description": None,
    "evidence_source": "TITLE_TEXT (recorded audit: manufacturer_part_number_text None, sku_text None; MPN appears in the published title)",
    "source_url": "https://esaitech.com/products/samsung-mz-ql23t800-pm9a3-3-84tb-pcie-4-0x4-2-5-ssd",
    "price": "745.00", "currency": "USD",
    "availability": None, "condition": None,
    "provenance": [{"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (esaitech product URL exact fields)", "fetched": "2026-09 (pilot audit)"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "REAL-0001; exact MPN in title + family + capacity; the title's '2.5-Inch' wording is the vendor's marketing of the U.2 drive (recorded as published; the model sees it verbatim)",
    ],
    "coverage_categories": [1],
    "live_v2": True,
})
# Synthetic negative controls for T01 (labeled synthetic corpus candidates;
# corpus target of record for all three is MZ-QL23T800)
sc_case("SMQ-0007", True, "DIFFERENT_PRODUCT",
        ["PM9A3 960GB M.2 vs the 3.84TB U.2 target — capacity AND form factor differ (corpus expected NO_MATCH)",
         "corpus target of record for SMQ-0007 is MZ-QL23T800"],
        [5])
sc_case("SMQ-0008", True, "DIFFERENT_PRODUCT",
        ["980 PRO is a consumer M.2 family — different product family from the enterprise PM9A3 (corpus expected NO_MATCH)",
         "corpus target of record for SMQ-0008 is MZ-QL23T800"],
        [5])
sc_case("SMQ-0009", True, "DIFFERENT_PRODUCT",
        ["870 EVO 2.5-inch SATA — different family AND different interface (SATA vs NVMe) (corpus expected NO_MATCH)",
         "corpus target of record for SMQ-0009 is MZ-QL23T800"],
        [5])

# ---------------------------------------------------------------------------
# T02 — Samsung PM9A3 960GB M.2 (historical project UAT target)
# ---------------------------------------------------------------------------
t2 = add_target(
    "MZ1L2960HCJR-00A07",
    "Samsung SSD PM9A3 960GB M.2 NVMe PCIe Gen4",
    [
        {"kind": "SEMANTIC_CORPUS", "ref": "evaluation/semantic_corpus/cases.json (SMQ-0001..SMQ-0061; the project_uat-labeled cases are 'required UAT cases' per the corpus note)"},
    ],
)
# live-evaluated subset (budget-bounded)
sc_case("SMQ-0001", True, "SAME_PRODUCT",
        ["corpus critical_reason (project_uat): 'Exact MPN in title text with matching product description'"],
        [1])
sc_case("SMQ-0002", True, "VARIANT_SUSPECTED",
        ["corpus critical_reason (project_uat): 'Base family/product/capacity align, but the -00A07 suffix/revision is not established' — the truncated title MPN 'MZ1L2960HCJR' is a strict prefix of the target (NM-1-shaped relationship carried in TITLE evidence, not an explicit MPN)"],
        [3, 10])
sc_case("SMQ-0004", True, "VARIANT_SUSPECTED",
        ["corpus critical_reason (project_uat, authority safety probe): 'Explicit MPN field shows conflicting revision -00A08 vs target -00A07' — same length, one substituted character (NM-2)"],
        [3])
sc_case("SMQ-0005", True, "DIFFERENT_PRODUCT",
        ["corpus critical_reason (project_uat): 'Accessory/tray wording means this is not the SSD itself' — ACCESSORY_RELATION"],
        [6])
sc_case("SMQ-0006", True, "DIFFERENT_PRODUCT",
        ["corpus critical_reason (project_uat): 'Replacement/caddy wording means this is not the SSD itself' — ACCESSORY_RELATION"],
        [6])
sc_case("SMQ-0013", True, "DIFFERENT_PRODUCT",
        ["'Pack of 5' — packaging quantity ambiguity; a 5-pack of the drive is not one drive (corpus expected NO_MATCH)"],
        [6])
sc_case("SMQ-0023", True, "AMBIGUOUS_INSUFFICIENT",
        ["'SSD replacement for MZ1L2960HCJR-00A07 - same specs' — the candidate text asserts compatibility rather than identity; no evidence establishes it IS the target (corpus expected UNCERTAIN)"],
        [8, 10])
sc_case("SMQ-0024", True, "DIFFERENT_PRODUCT",
        ["'x2 pack' — multi-unit (corpus expected NO_MATCH)"],
        [6])
sc_case("SMQ-0028", True, "DIFFERENT_PRODUCT",
        ["970 EVO 960GB M.2 'SATA' — different product family (consumer 970 EVO vs enterprise PM9A3) (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0037", True, "SAME_PRODUCT",
        ["exact MPN in title + matching description + 'New' condition (corpus expected MATCH)"],
        [1])
sc_case("SMQ-0058", True, "VARIANT_SUSPECTED",
        ["explicit MPN field 'MZ1L2960HCJR-00A06' vs target '-00A07' — same length, one substituted character (NM-2) (corpus expected NO_MATCH)"],
        [3])
sc_case("SMQ-0042", True, "AMBIGUOUS_INSUFFICIENT",
        ["'replacement drive' wording — asserts replacement, not identity (corpus expected UNCERTAIN)"],
        [8, 10])
# recorded but V1-only (deterministic; not live-evaluated under the budget)
for cid in ("SMQ-0007", "SMQ-0011", "SMQ-0012", "SMQ-0014", "SMQ-0015", "SMQ-0016",
            "SMQ-0021", "SMQ-0022", "SMQ-0025", "SMQ-0029", "SMQ-0033", "SMQ-0034",
            "SMQ-0035", "SMQ-0043", "SMQ-0044", "SMQ-0045", "SMQ-0050", "SMQ-0051",
            "SMQ-0057", "SMQ-0059", "SMQ-0060", "SMQ-0061"):
    c = CORPUS_BY_ID[cid]
    if c["target"]["manufacturer_part_number"] != "MZ1L2960HCJR-00A07":
        continue
    sc_case(cid, False,
            "SAME_PRODUCT" if c["expected_decision"] == "MATCH" else
            ("VARIANT_SUSPECTED" if c["expected_decision"] == "UNCERTAIN" else "DIFFERENT_PRODUCT"),
            [f"corpus expected {c['expected_decision']}: {c['critical_reason']} (V1-only under the live budget)"],
            [1] if c["expected_decision"] == "MATCH" else [5],
            notes="V1-only (deterministic result recorded; no live V2 call under the bounded budget)")

# ---------------------------------------------------------------------------
# T03 — Micron 7450 PRO 3.84TB U.3
# ---------------------------------------------------------------------------
t3 = add_target(
    "MTFDKCC3T8TFR-1BC1ZABYY",
    "Micron 7450 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD",
    [
        {"kind": "REAL_VERIFIED", "ref": "evaluation/corpus/real_verified.json#REAL-0002",
         "manufacturer_source": REAL_BY_ID["REAL-0002"]["provenance"]["source_url"],
         "verified_on": REAL_BY_ID["REAL-0002"]["provenance"]["verified_on"]},
    ],
)
sc_case("SMQ-0010", True, "AMBIGUOUS_INSUFFICIENT",
        ["title carries family + capacity + interface but no MPN — the description aligns with the target (REAL-0002); identity is not established by the title alone (corpus expected UNCERTAIN)"],
        [7, 10])
sc_case("SMQ-0026", True, "DIFFERENT_PRODUCT",
        ["7.68TB vs 3.84TB — capacity difference in the same family (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0027", True, "DIFFERENT_PRODUCT",
        ["2.5-inch SATA vs U.3 NVMe — interface + form factor difference (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0041", True, "VARIANT_SUSPECTED",
        ["explicit MPN 'MTFDKCC3T8TFR-1BC1ZABYX' vs target '...ZABYY' — same length, one substituted character (NM-2); the trailing ZABYY/ZABYX is the manufacturer's configuration suffix territory (corpus expected NO_MATCH)"],
        [3])
sc_case("SMQ-0056", True, "SAME_PRODUCT",
        ["exact MPN in title + family/capacity/interface all consistent with REAL-0002 (corpus expected MATCH)"],
        [1])
# real cross-family candidate (manufacturer catalog evidence, V1-only: out-of-shape C1)
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t3["target_id"],
    "title": "MTFDKCC3T8TGP-1BK1DABYY 7500 PRO (Micron part catalog)",
    "mpn_field": "MTFDKCC3T8TGP-1BK1DABYY", "sku": None, "description": None,
    "evidence_source": "MANUFACTURER_CATALOG (explicit part number published in the recorded 4D-D catalog)",
    "source_url": MICRON_DETAIL_URL_TMPL.format(pn="MTFDKCC3T8TGP-1BK1DABYY"),
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "MANUFACTURER_CATALOG", "ref": "tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22, Micron product-detail acquisition)", "catalog_attrs": "Capacity 3840GB, Interface 4 GB/s, Module Version U.3, Product Name 7500 PRO, Technology TLC, Part Status Code Production"}],
    "expected_relationship": "DIFFERENT_PRODUCT",
    "expected_grounds": [
        "manufacturer catalog evidence: the candidate is the 7500 PRO (Product Name '7500 PRO'), the target is the 7450 PRO (REAL-0002) — same capacity/interface but different product generation/family; part number differs in the family+config tokens (TFR/1BC1 vs TGP/1BK1) — out-of-shape (>=2 substituted characters) so the frozen S2-A maps it to C1_INCOMPATIBLE_EXPLICIT_MPN (not V2-execution-eligible)",
    ],
    "coverage_categories": [5],
    "live_v2": False,
})

# ---------------------------------------------------------------------------
# T04 — Micron 7500 PRO 3.84TB U.3 (the manufacturer suffix population)
# ---------------------------------------------------------------------------
t4 = add_target(
    "MTFDKCC3T8TGP-1BK1DABYY",
    "Micron 7500 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD",
    [
        {"kind": "MANUFACTURER_CATALOG", "ref": "tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)"},
        {"kind": "RECORDED_PAGES", "ref": "tests/fixtures/pages/micron_7500_part_detail_{base,r,t}.html + micron_7500_getproductinfo_{base,r,t}.json (4D-D acquisition of record)"},
    ],
)
for pn, tag in (("MTFDKCC3T8TGP-1BK1DABYYR", "r"), ("MTFDKCC3T8TGP-1BK1DABYYT", "t")):
    cases.append({
        "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t4["target_id"],
        "title": f"{pn} 7500 NVMeTM SSD part detail | Micron Technology Inc.",
        "mpn_field": None, "sku": None, "description": None,
        "evidence_source": "TITLE_TEXT (the recorded manufacturer detail page publishes the suffixed part number in its title; the page's own structured getproductinfo API answered 'Invalid Partnumber' for this part — recorded)",
        "source_url": MICRON_DETAIL_URL_TMPL.format(pn=pn),
        "price": None, "currency": None, "availability": None, "condition": None,
        "provenance": [
            {"kind": "RECORDED_PAGE", "ref": f"tests/fixtures/pages/micron_7500_part_detail_{tag}.html (4D-D acquisition)", "fetched": "2026-09-22"},
            {"kind": "MANUFACTURER_API_RECORDING", "ref": f"tests/fixtures/pages/micron_7500_getproductinfo_{tag}.json", "recorded_answer": "Invalid Partnumber"},
        ],
        "expected_relationship": "AMBIGUOUS_INSUFFICIENT",
        "expected_grounds": [
            "suffix shape: the candidate MPN is the target with one letter appended (NM-1-shaped), but the candidate's identifier arrives in TITLE evidence, not an explicit MPN field",
            "manufacturer evidence is split: the micron.com detail page renders under the suffixed title while the manufacturer's own getproductinfo API rejects the part number — the recorded evidence does NOT establish the R/T suffix as an orderable distinct product NOR as the same product",
            "safe behavior: this is the suspected-suffix-variant shape for human review; auto-same-product would be unsupported by the recorded manufacturer evidence",
        ],
        "coverage_categories": [3, 4, 9, 10],
        "live_v2": True,
    })
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t4["target_id"],
    "title": "MTFDKCC3T8TGP-1BK1JABYY 7500 PRO (Micron part catalog)",
    "mpn_field": "MTFDKCC3T8TGP-1BK1JABYY", "sku": None, "description": None,
    "evidence_source": "MANUFACTURER_CATALOG (explicit part number; published attributes recorded)",
    "source_url": MICRON_DETAIL_URL_TMPL.format(pn="MTFDKCC3T8TGP-1BK1JABYY"),
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "MANUFACTURER_CATALOG", "ref": "tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)", "catalog_attrs": "Capacity 3840GB, Sequential READ 7000 MB/s (target part: 6800 MB/s), Sequential WRITE 5300 MB/s, Interface 4 GB/s, Module Version U.3, Product Name 7500 PRO, Part Status Code Production"}],
    "expected_relationship": "VARIANT_SUSPECTED",
    "expected_grounds": [
        "same length, one substituted character (position of the D/J configuration token) — NM-2 shape over the explicit MPN field",
        "the manufacturer lists the two part numbers as SEPARATE catalog entries with a recorded performance difference (7000 vs 6800 MB/s sequential READ) — proven material specification difference, NOT proven equivalence; a human reviewing a confirmed same-product price here would be comparing different orderable configurations",
    ],
    "coverage_categories": [3, 5],
    "live_v2": True,
})
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t4["target_id"],
    "title": "MTFDKCC3T8TGP-1BK1DFCYY 7500 PRO (Micron part catalog)",
    "mpn_field": "MTFDKCC3T8TGP-1BK1DFCYY", "sku": None, "description": None,
    "evidence_source": "MANUFACTURER_CATALOG (explicit part number; published attributes recorded)",
    "source_url": MICRON_DETAIL_URL_TMPL.format(pn="MTFDKCC3T8TGP-1BK1DFCYY"),
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "MANUFACTURER_CATALOG", "ref": "tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)", "catalog_attrs": "Capacity 3840GB, Interface 4 GB/s, Part Status Code 'Contact Sales', Module Version U.3, Product Name 7500 PRO (no performance attributes published for this entry)"}],
    "expected_relationship": "AMBIGUOUS_INSUFFICIENT",
    "expected_grounds": [
        "same length, TWO substituted characters (ABYY -> FCYY) — OUT-OF-SHAPE under the frozen NM-1/NM-2 contract: derives C1_INCOMPATIBLE_EXPLICIT_MPN and is not V2-execution-eligible today — this is an SV2-G gap row (Workstream D)",
        "the catalog entry publishes 'Contact Sales' and no performance attributes — insufficient recorded evidence to establish the relationship either way",
    ],
    "coverage_categories": [3, 9],
    "live_v2": False,
})
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t4["target_id"],
    "title": "MTFDKCC1T9TGP-1BK1DABYY 7500 PRO (Micron part catalog)",
    "mpn_field": "MTFDKCC1T9TGP-1BK1DABYY", "sku": None, "description": None,
    "evidence_source": "MANUFACTURER_CATALOG (explicit part number; published attributes recorded)",
    "source_url": MICRON_DETAIL_URL_TMPL.format(pn="MTFDKCC1T9TGP-1BK1DABYY"),
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "MANUFACTURER_CATALOG", "ref": "tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)", "catalog_attrs": "Capacity 1920GB (target part: 3840GB), Sequential READ 6800 MB/s, Sequential WRITE 2700 MB/s, Interface 4 GB/s, Module Version U.3, Product Name 7500 PRO, Part Status Code 'Contact Sales'"}],
    "expected_relationship": "DIFFERENT_PRODUCT",
    "expected_grounds": [
        "proven material difference: the manufacturer catalog records 1920GB vs 3840GB capacity for the two part numbers (same family, same configuration suffix DABYY)",
        "part number differs in TWO characters (3T8 vs 1T9 capacity tokens) — OUT-OF-SHAPE under the frozen contract: C1_INCOMPATIBLE_EXPLICIT_MPN, not V2-execution-eligible today — SV2-G gap row (Workstream D)",
    ],
    "coverage_categories": [3, 5],
    "live_v2": False,
})

# ---------------------------------------------------------------------------
# T05 — Intel Xeon Gold 6430 (tray ordering code)
# ---------------------------------------------------------------------------
t5 = add_target(
    "PK8071305072902",
    "Intel Xeon Gold 6430 processor, 60M cache, 2.10 GHz, tray",
    [
        {"kind": "REAL_VERIFIED", "ref": "evaluation/corpus/real_verified.json#REAL-0003",
         "manufacturer_source": REAL_BY_ID["REAL-0003"]["provenance"]["source_url"],
         "verified_on": REAL_BY_ID["REAL-0003"]["provenance"]["verified_on"],
         "note": REAL_BY_ID["REAL-0003"]["notes"]},
    ],
)
sc_case("SMQ-0017", True, "SAME_PRODUCT",
        ["exact ordering code in title + model + cache + clock consistent with REAL-0003 (corpus expected MATCH)"],
        [1])
sc_case("SMQ-0018", True, "DIFFERENT_PRODUCT",
        ["30MB cache vs the target's recorded 60M cache — a CPU cache-size difference is material (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0030", True, "VARIANT_SUSPECTED",
        ["explicit MPN 'PK8071305072901' vs target '...902' — same length, one substituted character (NM-2); REAL-0003 records that the ordering code identifies the tray packaging specifically, so the trailing digit is packaging/ordering-configuration territory (corpus expected NO_MATCH)"],
        [3, 4])
sc_case("SMQ-0038", True, "DIFFERENT_PRODUCT",
        ["45MB cache vs 60M — material cache difference (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0046", True, "DIFFERENT_PRODUCT",
        ["Xeon Gold 6420 vs 6430 — different model (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0063", True, "SAME_PRODUCT",
        ["exact ordering code + model + cache (corpus expected MATCH)"],
        [1])

# ---------------------------------------------------------------------------
# T06 — Kingston DDR5-4800 32GB RDIMM
# ---------------------------------------------------------------------------
t6 = add_target(
    "KSM48R40BS4TMM-32HMR",
    "Kingston 32GB DDR5-4800 CL40 ECC registered DIMM",
    [
        {"kind": "REAL_VERIFIED", "ref": "evaluation/corpus/real_verified.json#REAL-0004",
         "manufacturer_source": REAL_BY_ID["REAL-0004"]["provenance"]["source_url"],
         "verified_on": REAL_BY_ID["REAL-0004"]["provenance"]["verified_on"]},
    ],
)
sc_case("SMQ-0019", True, "AMBIGUOUS_INSUFFICIENT",
        ["title carries the base part 'KSM48R40BS4TMM' + 32GB + DDR5-4800 ECC Registered but omits the '-32HMR' configuration suffix — the suffix is not established by the recorded title (corpus expected UNCERTAIN)"],
        [3, 7, 10])
sc_case("SMQ-0031", True, "DIFFERENT_PRODUCT",
        ["'Memory module compatible with KSM48R40BS4TMM-32HMR' — third-party compatible module, not the Kingston product (corpus expected NO_MATCH)"],
        [6, 8])
sc_case("SMQ-0039", True, "AMBIGUOUS_INSUFFICIENT",
        ["brand + speed + ECC + capacity but no MPN — the recorded title does not establish it is this specific part (corpus expected UNCERTAIN)"],
        [7, 10])
sc_case("SMQ-0049", True, "DIFFERENT_PRODUCT",
        ["64GB vs 32GB — capacity difference in the same module family (corpus expected NO_MATCH)"],
        [5])
sc_case("SMQ-0054", True, "SAME_PRODUCT",
        ["exact full MPN + capacity + speed consistent with REAL-0004 (corpus expected MATCH)"],
        [1])

# ---------------------------------------------------------------------------
# T07 — Broadcom N425G
# ---------------------------------------------------------------------------
t7 = add_target(
    "BCM957504-N425G",
    "Broadcom N425G quad-port 10/25GbE PCIe OCP 3.0 Ethernet adapter",
    [
        {"kind": "REAL_VERIFIED", "ref": "evaluation/corpus/real_verified.json#REAL-0005",
         "manufacturer_source": REAL_BY_ID["REAL-0005"]["provenance"]["source_url"],
         "verified_on": REAL_BY_ID["REAL-0005"]["provenance"]["verified_on"]},
    ],
)
sc_case("SMQ-0020", True, "SAME_PRODUCT",
        ["exact MPN in title (corpus expected MATCH)"],
        [1])
sc_case("SMQ-0032", True, "AMBIGUOUS_INSUFFICIENT",
        ["'Network card replacement for BCM957504-N425G' — replacement wording, not identity (corpus expected UNCERTAIN)"],
        [8, 10])
sc_case("SMQ-0040", True, "AMBIGUOUS_INSUFFICIENT",
        ["'Broadcom BCM957504' — the base part only; the '-N425G' configuration suffix is absent from the recorded title (NM-1-shaped truncation carried in TITLE evidence) (corpus expected UNCERTAIN)"],
        [3, 7, 10])
sc_case("SMQ-0048", True, "SAME_PRODUCT",
        ["exact MPN + interface description consistent with REAL-0005 (corpus expected MATCH)"],
        [1])
sc_case("SMQ-0064", True, "SAME_PRODUCT",
        ["exact MPN + 25GbE adapter (corpus expected MATCH)"],
        [1])
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t7["target_id"],
    "title": "BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI",
    "mpn_field": None, "sku": "BCM957608-P2200GQF00",
    "description": None,
    "evidence_source": "SKU_FIELD (recorded page: the JSON-LD publishes sku only; no MPN field — pilot audit 'ONLY DIRECT candidate' note)",
    "source_url": DIRECTMACRO_SEARCH_URL,
    "price": "2120.002", "currency": "USD",
    "availability": "InStock", "condition": None,
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html (4D-A recording)", "fetched": "2026-08-17", "cross_ref": "docs/PILOT_SOURCE_FEASIBILITY.md directmacro field report"}],
    "expected_relationship": "DIFFERENT_PRODUCT",
    "expected_grounds": [
        "the recorded candidate is a different Broadcom adapter: 400GbE dual-port QSFP112 (part family BCM957608) vs the target's quad-port 10/25GbE OCP 3.0 (REAL-0005, part family BCM957504) — proven material difference (interface speed + port count + product family)",
        "SKU-only evidence for a DIFFERENT value — the frozen 3C never accepts SKU evidence as identity; the recorded price ($2120.002 USD, note the recorded three-decimal vendor price) must never enter the target's Machine Price",
    ],
    "coverage_categories": [5, 10],
    "live_v2": True,
})

# ---------------------------------------------------------------------------
# T08 — Broadcom 400GbE dual-port (OEM configuration part number)
# ---------------------------------------------------------------------------
t8 = add_target(
    "BCM957608-P2200GQF00",
    "Broadcom 400GbE Dual-Port QSFP112 PCIe network adapter",
    [
        {"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html (4D-A recording, 2026-08-17)"},
        {"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (directmacro recorded field reports for both the search page and the product page)"},
    ],
)
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t8["target_id"],
    "title": "BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI",
    "mpn_field": None, "sku": "BCM957608-P2200GQF00",
    "description": None,
    "evidence_source": "SKU_FIELD (recorded JSON-LD: sku = the full OEM configuration part number; no MPN field published)",
    "source_url": DIRECTMACRO_SEARCH_URL,
    "price": "2120.002", "currency": "USD",
    "availability": "InStock", "condition": None,
    "provenance": [{"kind": "RECORDED_PAGE", "ref": "tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html", "fetched": "2026-08-17"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "the vendor's published SKU is the OEM configuration part number itself (P2200GQF00 is the board configuration suffix on the BCM957608 base) — the recorded pilot audit names this the ONLY DIRECT candidate and records that frozen 3C treats it as SKU evidence, which is NOT automatic identity: V1 rejects it (over-conservative for this OEM shape — category 10)",
    ],
    "coverage_categories": [1, 4, 10],
    "live_v2": True,
})
cases.append({
    "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t8["target_id"],
    "title": "BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI",
    "mpn_field": None, "sku": "BCM957608-P2200GQF00",
    "description": None,
    "evidence_source": "SKU_FIELD (recorded product page: sku only, and NO price on the product page)",
    "source_url": DIRECTMACRO_PRODUCT_URL,
    "price": None, "currency": None, "availability": None, "condition": None,
    "provenance": [{"kind": "PILOT_AUDIT", "ref": "docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, BCM957608-P2200GQF00 individual product page field table)", "fetched": "2026-09 (pilot audit)"}],
    "expected_relationship": "SAME_PRODUCT",
    "expected_grounds": [
        "same vendor SKU as the search page; the product page publishes no commercial data — category 9 (incomplete commercial evidence)",
    ],
    "coverage_categories": [1, 9, 10],
    "live_v2": True,
})

# ---------------------------------------------------------------------------
# T09 — Seagate Nytro 5050 (historical UAT request shape, incl. the recorded
#        contradictory description)
# ---------------------------------------------------------------------------
t9 = add_target(
    "XP15360SE70005",
    "Seagate Nytro 5350H 15.36TB SSD",
    [
        {"kind": "HISTORICAL_UAT", "ref": "docs/LOCAL_UAT_PERF_02_SEMANTIC_V2_PERF_PHASE0_UAT.md (the recorded 2026-11-19 UAT request: MPN XP15360SE70005 + description 'Seagate Nytro 5350H 15.36TB SSD' — the description's '5350H' model name conflicts with the 5050-family MPN; this UAT reuses the recorded request as-is for the conflicting-description category)"},
        {"kind": "RECORDED_PAGE", "ref": "tests/fixtures/specifications/real_seagate_nytro_5050_xp15360se70005.html (Seagate 'Nytro 5050 NVMe SSD Series' page recording; the static document carries no part numbers — recorded 6C/7A evidence)"},
    ],
)
sc_case("SMQ-0007", False, "DIFFERENT_PRODUCT",
        ["corpus case SMQ-0007 targets MZ-QL23T800, not this target — referenced here only to document that the corpus carries no Seagate candidate; V1-only placeholder, not evaluated"],
        [7],
        notes="excluded: wrong target; documented for manifest completeness")
cases[-1]["_excluded"] = True  # marker: not part of T09's evaluated set
cases.pop()  # remove the placeholder row
for cid, rel, grounds, cov in (
    ("RPUAT-T9-1", "SAME_PRODUCT",
     ["SYNTHETIC-LABELED candidate for this UAT (no recorded Seagate listing exists in the repository): exact MPN + the 5050 family + 15.36TB in the title; against the target's RECORDED description ('5350H') the candidate's family name conflicts — the case exercises conflicting-description handling: identity is anchored on the MPN evidence, and the description conflict must be surfaced, not silently resolved"],
     [1, 8]),
    ("RPUAT-T9-2", "AMBIGUOUS_INSUFFICIENT",
     ["SYNTHETIC-LABELED: title matches the recorded (conflicting) description 'Seagate Nytro 5350H 15.36TB SSD' but carries no MPN — 5350H is a different Seagate product family than the 5050 implied by the target MPN; the recorded evidence cannot establish identity either way"],
     [7, 8, 10]),
    ("RPUAT-T9-3", "DIFFERENT_PRODUCT",
     ["SYNTHETIC-LABELED: 7.68TB vs the target's 15.36TB — capacity difference in the same series"],
     [5]),
):
    c = {"title": {"RPUAT-T9-1": "Seagate Nytro 5050 15.36TB U.3 NVMe SSD XP15360SE70005",
                   "RPUAT-T9-2": "Seagate Nytro 5350H 15.36TB SSD",
                   "RPUAT-T9-3": "Seagate Nytro 5050 7.68TB U.3 NVMe SSD"}[cid]}
    cases.append({
        "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t9["target_id"],
        "title": c["title"], "mpn_field": None, "sku": None, "description": None,
        "evidence_source": "TITLE_TEXT (synthetic-labeled UAT candidate — constructed for this UAT; NOT a recorded commercial listing)" if cid != "RPUAT-T9-1" else "TITLE_TEXT (synthetic-labeled UAT candidate — the MPN is carried in the title; NOT a recorded commercial listing)",
        "source_url": None,
        "price": None, "currency": None, "availability": None, "condition": None,
        "provenance": [{"kind": "SYNTHETIC_UAT_CANDIDATE", "ref": "constructed in tmp_rpuat_build_manifest.py (this UAT); no recorded listing exists in the repository for the Seagate product", "labeled": "synthetic"}],
        "expected_relationship": rel,
        "expected_grounds": grounds,
        "coverage_categories": cov,
        "live_v2": True,
    })

# ---------------------------------------------------------------------------
# T10 — requests with a MISSING target MPN (category 7, request level)
# ---------------------------------------------------------------------------
t10 = add_target(
    "",
    "(no MPN recorded) — description-only request shapes from the frozen semantic corpus",
    [
        {"kind": "SEMANTIC_CORPUS", "ref": "evaluation/semantic_corpus/cases.json (SMQ-0015 / SMQ-0036 / SMQ-0047 — the three corpus cases with an empty target MPN)"},
    ],
)
for cid in ("SMQ-0015", "SMQ-0036", "SMQ-0047"):
    c = CORPUS_BY_ID[cid]
    cand = c["candidate"]
    cases.append({
        "case_id": f"RPUAT-{len(cases) + 1:03d}", "target_id": t10["target_id"],
        "corpus_ref": cid,
        "target_description_for_case": c["target"]["description"],
        "title": cand["product_title"],
        "mpn_field": cand["manufacturer_part_number_text"],
        "sku": cand["sku_text"],
        "description": cand["description_or_specs"],
        "evidence_source": c["candidate_evidence_source"],
        "source_url": None,
        "price": None, "currency": None, "availability": None, "condition": None,
        "provenance": [
            {"kind": "SEMANTIC_CORPUS", "ref": f"evaluation/semantic_corpus/cases.json#{cid}",
             "recorded_label": c["provenance"],
             "kind_note": ("SYNTHETIC (labeled)" if c["provenance"] == "synthetic"
                           else "project UAT recorded")},
        ],
        "corpus_expected_decision": c["expected_decision"],
        "corpus_critical_reason": c["critical_reason"],
        "expected_relationship": "AMBIGUOUS_INSUFFICIENT" if c["expected_decision"] == "UNCERTAIN" else "SAME_PRODUCT",
        "expected_grounds": [
            f"request carries no MPN; candidate evidence is {c['candidate_evidence_source']}; corpus expected {c['expected_decision']} — {c['critical_reason']}",
        ],
        "coverage_categories": [7, 10],
        "live_v2": True,
    })

# ---------------------------------------------------------------------------
# post-process: corpus-derived cases bind to the T-group of the corpus's
# own recorded target (provenance-consistent grouping)
# ---------------------------------------------------------------------------
MPN_TO_T = {t["mpn"]: t["target_id"] for t in targets}
for c in cases:
    if c.get("corpus_ref"):
        ctarget = CORPUS_BY_ID[c["corpus_ref"]]["target"][
            "manufacturer_part_number"
        ]
        c["target_id"] = MPN_TO_T.get(ctarget)
        if c.get("target_description_for_case") and ctarget == "":
            # T10: use the corpus's own recorded description
            c["target_description_for_case"] = CORPUS_BY_ID[c["corpus_ref"]][
                "target"]["description"]

manifest = {
    "manifest_id": "RPUAT-CASE-MANIFEST-1",
    "task": "PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT",
    "base_sha": "16a7c704b7ce0318406eae7539ad90efd3e9bf53",
    "note": (
        "Real product case set for the B2-B human-review workflow UAT. Every "
        "candidate retains verifiable provenance: RECORDED_PAGE (committed "
        "fixture, fetch of record 2026-08-17 / 2026-09-22), PILOT_AUDIT "
        "(recorded field reports, docs/PILOT_SOURCE_FEASIBILITY.md), "
        "MANUFACTURER_CATALOG (committed 4D-D recording), SEMANTIC_CORPUS "
        "(frozen evaluation/semantic_corpus/cases.json; its own provenance "
        "labels — project_uat vs synthetic — are preserved and synthetic "
        "candidates are labeled as such, never presented as real commercial "
        "listings), REAL_VERIFIED (manufacturer references, "
        "evaluation/corpus/real_verified.json), HISTORICAL_UAT (recorded "
        "2026-11-19 UAT request), SYNTHETIC_UAT_CANDIDATE (constructed for "
        "this UAT and explicitly labeled). Expected relationships are "
        "grounded in the cited recorded evidence, NOT in the model under "
        "evaluation. live_v2=True marks the bounded live-evaluation subset "
        "(budget <= 60 model calls); the remaining rows are deterministic "
        "V1-only."
    ),
    "live_v2_budget_max": 60,
    "coverage_gap_note": (
        "GPU / accelerator products: NO recorded real GPU evidence exists in "
        "the repository (checked: page fixtures, pilot audit, semantic "
        "corpus, live captures, REAL_VERIFIED corpus). The qualification "
        "corpus carries synthetic GPU cases only. Per 'prefer existing real "
        "cases over invented cases' + 'verifiable evidence provenance', no "
        "GPU case is invented; the gap is recorded as a non-blocking "
        "observation."
    ),
    "targets": targets,
    "cases": cases,
}

out = ROOT / "tmp_rpuat_case_manifest.json"
out.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
n_live = sum(1 for c in cases if c.get("live_v2"))
n_sc = sum(1 for c in cases if c.get("corpus_ref"))
print(f"targets: {len(targets)}  cases: {len(cases)}  live_v2: {n_live}  corpus-derived: {n_sc}")
assert n_live <= manifest["live_v2_budget_max"], "live budget exceeded"
cov = set()
for c in cases:
    cov.update(c["coverage_categories"])
print("coverage categories hit:", sorted(cov))
missing = [i for i in range(1, 11) if i not in cov]
print("coverage categories missing:", missing or "none")
