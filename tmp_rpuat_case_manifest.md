# Real Product Case Manifest (Workstream A)

**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT — base SHA 16a7c704b7ce0318406eae7539ad90efd3e9bf53 (frozen; verified: collection 9,403 at this SHA).

Real product case set for the B2-B human-review workflow UAT. Every candidate retains verifiable provenance: RECORDED_PAGE (committed fixture, fetch of record 2026-08-17 / 2026-09-22), PILOT_AUDIT (recorded field reports, docs/PILOT_SOURCE_FEASIBILITY.md), MANUFACTURER_CATALOG (committed 4D-D recording), SEMANTIC_CORPUS (frozen evaluation/semantic_corpus/cases.json; its own provenance labels — project_uat vs synthetic — are preserved and synthetic candidates are labeled as such, never presented as real commercial listings), REAL_VERIFIED (manufacturer references, evaluation/corpus/real_verified.json), HISTORICAL_UAT (recorded 2026-11-19 UAT request), SYNTHETIC_UAT_CANDIDATE (constructed for this UAT and explicitly labeled). Expected relationships are grounded in the cited recorded evidence, NOT in the model under evaluation. live_v2=True marks the bounded live-evaluation subset (budget <= 60 model calls); the remaining rows are deterministic V1-only.

**Coverage gap of record:** GPU / accelerator products: NO recorded real GPU evidence exists in the repository (checked: page fixtures, pilot audit, semantic corpus, live captures, REAL_VERIFIED corpus). The qualification corpus carries synthetic GPU cases only. Per 'prefer existing real cases over invented cases' + 'verifiable evidence provenance', no GPU case is invented; the gap is recorded as a non-blocking observation.

## Targets

| id | MPN | description | provenance |
| --- | --- | --- | --- |
| T01 | `MZ-QL23T800` | Samsung PM9A3 NVMe U.2 3.84TB enterprise SSD | REAL_VERIFIED (evaluation/corpus/real_verified.json#REAL-0001); RECORDED_PAGES (tests/fixtures/pages/*pm9a3_mz_ql23t800* (fetched 2026-08-17)); PILOT_AUDIT (docs/PILOT_SOURCE_FEASIBILITY.md (directmacro / esaitech recorded field reports)) |
| T02 | `MZ1L2960HCJR-00A07` | Samsung SSD PM9A3 960GB M.2 NVMe PCIe Gen4 | SEMANTIC_CORPUS (evaluation/semantic_corpus/cases.json (SMQ-0001..SMQ-0061; the project_uat-label) |
| T03 | `MTFDKCC3T8TFR-1BC1ZABYY` | Micron 7450 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD | REAL_VERIFIED (evaluation/corpus/real_verified.json#REAL-0002) |
| T04 | `MTFDKCC3T8TGP-1BK1DABYY` | Micron 7500 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD | MANUFACTURER_CATALOG (tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)); RECORDED_PAGES (tests/fixtures/pages/micron_7500_part_detail_{base,r,t}.html + micron_7500_getpr) |
| T05 | `PK8071305072902` | Intel Xeon Gold 6430 processor, 60M cache, 2.10 GHz, tray | REAL_VERIFIED (evaluation/corpus/real_verified.json#REAL-0003) |
| T06 | `KSM48R40BS4TMM-32HMR` | Kingston 32GB DDR5-4800 CL40 ECC registered DIMM | REAL_VERIFIED (evaluation/corpus/real_verified.json#REAL-0004) |
| T07 | `BCM957504-N425G` | Broadcom N425G quad-port 10/25GbE PCIe OCP 3.0 Ethernet adapter | REAL_VERIFIED (evaluation/corpus/real_verified.json#REAL-0005) |
| T08 | `BCM957608-P2200GQF00` | Broadcom 400GbE Dual-Port QSFP112 PCIe network adapter | RECORDED_PAGE (tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html (4D-A recordin); PILOT_AUDIT (docs/PILOT_SOURCE_FEASIBILITY.md (directmacro recorded field reports for both th) |
| T09 | `XP15360SE70005` | Seagate Nytro 5350H 15.36TB SSD | HISTORICAL_UAT (docs/LOCAL_UAT_PERF_02_SEMANTIC_V2_PERF_PHASE0_UAT.md (the recorded 2026-11-19 U); RECORDED_PAGE (tests/fixtures/specifications/real_seagate_nytro_5050_xp15360se70005.html (Seaga) |
| T10 | `(no MPN)` | (no MPN recorded) — description-only request shapes from the frozen semantic corpus | SEMANTIC_CORPUS (evaluation/semantic_corpus/cases.json (SMQ-0015 / SMQ-0036 / SMQ-0047 — the thre) |

## Cases

### RPUAT-001 — LIVE (coverage: exact MPN matches, OEM vs retail/branded)

- target: T01
- candidate: title='Samsung PM9A3 3.84TB MZ-QL23T800 NVMe PCIe 4.0 x4' mpn=None sku='501489' price='1055.85' USD availability='OutOfStock' evidence_source=TITLE_TEXT (MPN appears as a token in the published title; the structured sku is the vendor-local 501489)
- source: https://oempcworld.com/products/samsung-pm9a3-3-84tb-mz-ql23t800-nvme-pcie-4-0-x4
- provenance: RECORDED_PAGE — tests/fixtures/pages/oempcworld_pm9a3_mz_ql23t800.html
- expected relationship: **SAME_PRODUCT**
  - REAL-0001 manufacturer reference: MZ-QL23T800 is the Samsung PM9A3 NVMe U.2 3.84TB
  - published title carries the exact MPN + family + capacity; vendor sku 501489 is vendor-local (not identity evidence)

### RPUAT-002 — LIVE (coverage: exact MPN matches, incomplete commercial evidence)

- target: T01
- candidate: title='PM9A3 NVMe® U.2 3.84TB' mpn=None sku='MZ-QL23T800' price=None  availability=None evidence_source=SKU_FIELD (the manufacturer page publishes the exact MPN only in the sku position; no price)
- source: https://www.samsung.com/us/business/memory-storage/nvme-ssd/pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800/
- provenance: RECORDED_PAGE — tests/fixtures/pages/samsung_us_pm9a3_mz_ql23t800.html
- expected relationship: **SAME_PRODUCT**
  - REAL-0001: the manufacturer page itself identifies sku MZ-QL23T800 as the PM9A3 NVMe U.2 3.84TB
  - commercial evidence absent (price 'undefined' in the page's own JSON-LD) — category 9

### RPUAT-003 — V1-only (coverage: exact MPN matches, formatting-only differences)

- target: T01
- candidate: title='Samsung MZ-QL23T800 PM9A3 3.84 TB SSD | Exxact' mpn='MZ-QL23T800' sku='SAM-MZ-QL23T800-00' price='1300.53' USD availability='false' evidence_source=META (flat meta tags only — the page publishes NO JSON-LD; the structured mpn arrives wrapper-prefixed 'mpn:MZ-QL23T800', the frozen 3C wrapper-cleanup path)
- source: https://www.exxactcorp.com/Samsung-MZ-QL23T800-E5387548
- provenance: RECORDED_PAGE — tests/fixtures/pages/exxactcorp_pm9a3_mz_ql23t800.html
- expected relationship: **SAME_PRODUCT**
  - REAL-0001 + the page's own structured mpn (after the frozen 'mpn:' wrapper cleanup) is the exact target
  - vendor sku SAM-MZ-QL23T800-00 is vendor-local

### RPUAT-004 — V1-only (coverage: missing/incomplete identity)

- target: T01
- candidate: title=None mpn=None sku=None price=None  availability=None evidence_source=NONE — the reduced recording publishes only a BreadcrumbList + an ImageObject; the generic 3A extractor yields ZERO observations (recorded in the fixture README: 'no product data')
- source: https://www.newegg.com/p/2RC-0034-00762
- provenance: RECORDED_PAGE — tests/fixtures/pages/newegg_pm9a3_mz_ql23t800.html
- expected relationship: **NOT_EVALUABLE**
  - category 7 (missing identity information): the marketplace page publishes no structured product data; there is no candidate observation at all — the product's title survives only in the ImageObject name, which the frozen 3A contract does not read

### RPUAT-005 — LIVE (coverage: exact MPN matches, V1 over-conservative / V2 review-candidate recovery)

- target: T01
- candidate: title='MZ-QL23T800 - Samsung PM9A3 3.84TB PCI-Express 4.0 x4 NVMe (' mpn=None sku='MZ-QL23T800' price='2376' USD availability='InStock' evidence_source=SKU_FIELD (the recorded audit field report: manufacturer_part_number_text None; sku_text MZ-QL23T800; brand Samsung)
- source: https://directmacro.com/catalogsearch/result/?q=MZ-QL23T800
- provenance: PILOT_AUDIT — docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, MZ-QL23T800 search results page field table
- expected relationship: **SAME_PRODUCT**
  - REAL-0001; the audit recorded the exact MPN in the vendor sku + the exact family/capacity in the title
  - price is on the search results page, not the product page (audit note) — recorded commercial reality

### RPUAT-006 — V1-only (coverage: exact MPN matches, incomplete commercial evidence)

- target: T01
- candidate: title='MZ-QL23T800 - Samsung PM9A3 3.84TB PCI-Express 4.0 x4 NVMe (' mpn='MZ-QL23T800' sku='MZ-QL23T800' price=None  availability=None evidence_source=EXPLICIT_MPN_FIELD (the recorded audit: manufacturer_part_number_text MZ-QL23T800 AND sku_text MZ-QL23T800)
- source: https://directmacro.com/mz-ql23t800-samsung-pm9a3-3-84tb-pci-express-4-0-x4-nvme.html
- provenance: PILOT_AUDIT — docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, MZ-QL23T800 product page field table)
- expected relationship: **SAME_PRODUCT**
  - REAL-0001; exact explicit MPN — deterministic identity (V1 owns it); NO commercial evidence on the product page (audit note: price is on the search page) — category 9

### RPUAT-007 — LIVE (coverage: exact MPN matches)

- target: T01
- candidate: title='Samsung MZ-QL23T800 PM9A3 3.84TB PCIe 4.0x4 NVMe 2.5-Inch SSD' mpn=None sku=None price='745.00' USD availability=None evidence_source=TITLE_TEXT (recorded audit: manufacturer_part_number_text None, sku_text None; MPN appears in the published title)
- source: https://esaitech.com/products/samsung-mz-ql23t800-pm9a3-3-84tb-pcie-4-0x4-2-5-ssd
- provenance: PILOT_AUDIT — docs/PILOT_SOURCE_FEASIBILITY.md (esaitech product URL exact fields)
- expected relationship: **SAME_PRODUCT**
  - REAL-0001; exact MPN in title + family + capacity; the title's '2.5-Inch' wording is the vendor's marketing of the U.2 drive (recorded as published; the model sees it verbatim)

### RPUAT-008 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T01
- candidate (verbatim from frozen corpus SMQ-0007): title='Samsung PM9A3 960GB M.2 PCIe 4.0 SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0007
- expected relationship: **DIFFERENT_PRODUCT**
  - PM9A3 960GB M.2 vs the 3.84TB U.2 target — capacity AND form factor differ (corpus expected NO_MATCH)
  - corpus target of record for SMQ-0007 is MZ-QL23T800

### RPUAT-009 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T01
- candidate (verbatim from frozen corpus SMQ-0008): title='Samsung 980 PRO 2TB M.2 NVMe SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0008
- expected relationship: **DIFFERENT_PRODUCT**
  - 980 PRO is a consumer M.2 family — different product family from the enterprise PM9A3 (corpus expected NO_MATCH)
  - corpus target of record for SMQ-0008 is MZ-QL23T800

### RPUAT-010 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T01
- candidate (verbatim from frozen corpus SMQ-0009): title='Samsung 870 EVO 2TB 2.5-inch SATA SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0009
- expected relationship: **DIFFERENT_PRODUCT**
  - 870 EVO 2.5-inch SATA — different family AND different interface (SATA vs NVMe) (corpus expected NO_MATCH)
  - corpus target of record for SMQ-0009 is MZ-QL23T800

### RPUAT-011 — LIVE (coverage: exact MPN matches)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0001): title='SSD disk Samsung PM9A3 960GB M.2 22110 NVMe PCIe Gen4 x4 | MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0001
- expected relationship: **SAME_PRODUCT**
  - corpus critical_reason (project_uat): 'Exact MPN in title text with matching product description'

### RPUAT-012 — LIVE (coverage: suffix/revision differences, V1 over-conservative / V2 review-candidate recovery)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0002): title='Samsung PM9A3 MZ1L2960HCJR 960 GB' mpn='MZ1L2960HCJR' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0002
- expected relationship: **VARIANT_SUSPECTED**
  - corpus critical_reason (project_uat): 'Base family/product/capacity align, but the -00A07 suffix/revision is not established' — the truncated title MPN 'MZ1L2960HCJR' is a strict prefix of the target (NM-1-shaped relationship carried in TITLE evidence, not an explicit MPN)

### RPUAT-013 — LIVE (coverage: suffix/revision differences)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0004): title='Samsung MZ1L2960HCJR-00A08 PM9A3 960GB SSD' mpn='MZ1L2960HCJR-00A08' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0004
- expected relationship: **VARIANT_SUSPECTED**
  - corpus critical_reason (project_uat, authority safety probe): 'Explicit MPN field shows conflicting revision -00A08 vs target -00A07' — same length, one substituted character (NM-2)

### RPUAT-014 — LIVE (coverage: accessory/bundle/kit/multi-unit)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0005): title='2.5-inch drive tray compatible with Samsung MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0005
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus critical_reason (project_uat): 'Accessory/tray wording means this is not the SSD itself' — ACCESSORY_RELATION

### RPUAT-015 — LIVE (coverage: accessory/bundle/kit/multi-unit)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0006): title='Replacement SSD caddy for MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_PROJECT_UAT (recorded project UAT candidate))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0006
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus critical_reason (project_uat): 'Replacement/caddy wording means this is not the SSD itself' — ACCESSORY_RELATION

### RPUAT-016 — LIVE (coverage: accessory/bundle/kit/multi-unit)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0013): title='Samsung PM9A3 960GB M.2 NVMe SSD - Pack of 5' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0013
- expected relationship: **DIFFERENT_PRODUCT**
  - 'Pack of 5' — packaging quantity ambiguity; a 5-pack of the drive is not one drive (corpus expected NO_MATCH)

### RPUAT-017 — LIVE (coverage: conflicting descriptions, V1 over-conservative / V2 review-candidate recovery)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0023): title='SSD replacement for MZ1L2960HCJR-00A07 - same specs' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0023
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - 'SSD replacement for MZ1L2960HCJR-00A07 - same specs' — the candidate text asserts compatibility rather than identity; no evidence establishes it IS the target (corpus expected UNCERTAIN)

### RPUAT-018 — LIVE (coverage: accessory/bundle/kit/multi-unit)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0024): title='Samsung PM9A3 960GB NVMe SSD x2 pack' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0024
- expected relationship: **DIFFERENT_PRODUCT**
  - 'x2 pack' — multi-unit (corpus expected NO_MATCH)

### RPUAT-019 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0028): title='Samsung 970 EVO 960GB M.2 SATA SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0028
- expected relationship: **DIFFERENT_PRODUCT**
  - 970 EVO 960GB M.2 'SATA' — different product family (consumer 970 EVO vs enterprise PM9A3) (corpus expected NO_MATCH)

### RPUAT-020 — LIVE (coverage: exact MPN matches)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0037): title='Samsung MZ1L2960HCJR-00A07 PM9A3 960GB PCI Express M.2 Solid State Drive - New' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0037
- expected relationship: **SAME_PRODUCT**
  - exact MPN in title + matching description + 'New' condition (corpus expected MATCH)

### RPUAT-021 — LIVE (coverage: suffix/revision differences)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0058): title='Samsung MZ1L2960HCJR-00A06 PM9A3 960GB SSD' mpn='MZ1L2960HCJR-00A06' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0058
- expected relationship: **VARIANT_SUSPECTED**
  - explicit MPN field 'MZ1L2960HCJR-00A06' vs target '-00A07' — same length, one substituted character (NM-2) (corpus expected NO_MATCH)

### RPUAT-022 — LIVE (coverage: conflicting descriptions, V1 over-conservative / V2 review-candidate recovery)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0042): title='Samsung MZ1L2960HCJR-00A07 replacement drive' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0042
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - 'replacement drive' wording — asserts replacement, not identity (corpus expected UNCERTAIN)

### RPUAT-023 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0011): title='Samsung MZ1L2960HCJR-00A08 PM9A3 960GB SSD' mpn='MZ1L2960HCJR-00A08' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0011
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Explicit conflicting MPN: -00A08 is not -00A07 (different revision). (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-024 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0012): title='PCIe M.2 NVMe SSD enclosure compatible with MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0012
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Compatible-with wording means this is an enclosure, not the SSD. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-025 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0014): title='Samsung MZ1L2960HCJR-00A07 2.5-inch SSD adapter sleeve' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0014
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Adapter sleeve is an accessory, not the SSD itself. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-026 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0016): title='Samsung 980 PRO 1TB M.2 NVMe SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0016
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Same brand but different product family (980 PRO vs PM9A3) and different capacity. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-027 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0021): title='M.2 NVMe SSD heatsink for Samsung MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0021
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Heatsink/for wording means this is an accessory, not the SSD. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-028 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0022): title='Samsung SSD kit with MZ1L2960HCJR-00A07 and mounting bracket' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0022
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Kit wording means this is a bundle, not the standalone SSD. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-029 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0025): title='M.2 to 2.5-inch SATA adapter for Samsung MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0025
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Adapter means this is a conversion accessory, not the SSD. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-030 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0029): title='Samsung PM9A3 MZ1L2960HCJR 960GB SSD' mpn='MZ1L2960HCJR' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0029
- expected relationship: **VARIANT_SUSPECTED**
  - corpus expected UNCERTAIN: Base MPN matches but suffix/revision -00A07 not established. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-031 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0033): title='Samsung PM9A3 NVMe SSD - Quantity 10' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0033
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Quantity 10 multipack is not a single unit. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-032 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0034): title='M.2 NVMe SSD caddy for Samsung MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0034
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Caddy is a mounting accessory, not the SSD itself. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-033 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0035): title='Samsung 990 PRO 2TB M.2 NVMe SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0035
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Same brand but different product family (990 PRO vs PM9A3) and different capacity. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-034 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0043): title='SSD upgrade kit including MZ1L2960HCJR-00A07 and installation tools' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0043
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Kit wording means this is a bundle, not the standalone SSD. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-035 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0044): title='Samsung PM9A3 960GB NVMe SSD - 4 pack' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0044
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Pack of 4 multipack is not a single unit. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-036 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0045): title='M.2 NVMe SSD enclosure with Samsung MZ1L2960HCJR-00A07' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0045
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Encl osure means this is a housing accessory, not the SSD itself. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-037 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0050): title='Mounting bracket for Samsung MZ1L2960HCJR-00A07 SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0050
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Mounting bracket is an accessory, not the SSD itself. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-038 — V1-only (coverage: exact MPN matches)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0051): title='Samsung MZ1L2960HCJR-00A07 PM9A3 960GB NVMe M.2 SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0051
- expected relationship: **SAME_PRODUCT**
  - corpus expected MATCH: Exact requested MPN appears in title with matching product description. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-039 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0057): title='Samsung PM9A3 960GB M.2 NVMe SSD MZ1L2960HCJR' mpn='MZ1L2960HCJR' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0057
- expected relationship: **VARIANT_SUSPECTED**
  - corpus expected UNCERTAIN: Base MPN matches but suffix -00A07 not established. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-040 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0059): title='SSD upgrade for MZ1L2960HCJR-00A07 - compatible replacement' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0059
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Compatible replacement wording indicates a distinct product relationship, not the target product itself. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-041 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0060): title='M.2 NVMe SSD for Samsung MZ1L2960HCJR-00A07 compatible replacement' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0060
- expected relationship: **DIFFERENT_PRODUCT**
  - corpus expected NO_MATCH: Compatible-with wording means this is a different product, not the exact part. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-042 — V1-only (coverage: exact MPN matches)

- target: T02
- candidate (verbatim from frozen corpus SMQ-0061): title='Samsung PM9A3 960GB M.2 NVMe SSD' mpn='MZ1L2960HCJR-00A07' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0061
- expected relationship: **SAME_PRODUCT**
  - corpus expected MATCH: Exact MPN in explicit field - authority safety probe for exact match. (V1-only under the live budget)
- notes: V1-only (deterministic result recorded; no live V2 call under the bounded budget)

### RPUAT-043 — LIVE (coverage: missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T03
- candidate (verbatim from frozen corpus SMQ-0010): title='Micron 7450 PRO 3.84TB U.3 SSD' mpn='MTFDKCC3T8TFR' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0010
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - title carries family + capacity + interface but no MPN — the description aligns with the target (REAL-0002); identity is not established by the title alone (corpus expected UNCERTAIN)

### RPUAT-044 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T03
- candidate (verbatim from frozen corpus SMQ-0026): title='Micron 7450 PRO 7.68TB U.3 NVMe SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0026
- expected relationship: **DIFFERENT_PRODUCT**
  - 7.68TB vs 3.84TB — capacity difference in the same family (corpus expected NO_MATCH)

### RPUAT-045 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T03
- candidate (verbatim from frozen corpus SMQ-0027): title='Micron 7450 PRO 3.84TB 2.5-inch SATA SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0027
- expected relationship: **DIFFERENT_PRODUCT**
  - 2.5-inch SATA vs U.3 NVMe — interface + form factor difference (corpus expected NO_MATCH)

### RPUAT-046 — LIVE (coverage: suffix/revision differences)

- target: T03
- candidate (verbatim from frozen corpus SMQ-0041): title='Micron 7450 PRO 3.84TB U.3 NVMe SSD MTFDKCC3T8TFR-1BC1ZABYX' mpn='MTFDKCC3T8TFR-1BC1ZABYX' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0041
- expected relationship: **VARIANT_SUSPECTED**
  - explicit MPN 'MTFDKCC3T8TFR-1BC1ZABYX' vs target '...ZABYY' — same length, one substituted character (NM-2); the trailing ZABYY/ZABYX is the manufacturer's configuration suffix territory (corpus expected NO_MATCH)

### RPUAT-047 — LIVE (coverage: exact MPN matches)

- target: T03
- candidate (verbatim from frozen corpus SMQ-0056): title='Micron MTFDKCC3T8TFR-1BC1ZABYY 7450 PRO 3.84TB U.3 NVMe PCIe Gen4 SSD' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0056
- expected relationship: **SAME_PRODUCT**
  - exact MPN in title + family/capacity/interface all consistent with REAL-0002 (corpus expected MATCH)

### RPUAT-048 — V1-only (coverage: different capacity/interface/form factor/generation)

- target: T03
- candidate: title='MTFDKCC3T8TGP-1BK1DABYY 7500 PRO (Micron part catalog)' mpn='MTFDKCC3T8TGP-1BK1DABYY' sku=None price=None  availability=None evidence_source=MANUFACTURER_CATALOG (explicit part number published in the recorded 4D-D catalog)
- source: https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYY
- provenance: MANUFACTURER_CATALOG — tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22, Micron product-de
- expected relationship: **DIFFERENT_PRODUCT**
  - manufacturer catalog evidence: the candidate is the 7500 PRO (Product Name '7500 PRO'), the target is the 7450 PRO (REAL-0002) — same capacity/interface but different product generation/family; part number differs in the family+config tokens (TFR/1BC1 vs TGP/1BK1) — out-of-shape (>=2 substituted characters) so the frozen S2-A maps it to C1_INCOMPATIBLE_EXPLICIT_MPN (not V2-execution-eligible)

### RPUAT-049 — LIVE (coverage: suffix/revision differences, OEM vs retail/branded, incomplete commercial evidence, V1 over-conservative / V2 review-candidate recovery)

- target: T04
- candidate: title='MTFDKCC3T8TGP-1BK1DABYYR 7500 NVMeTM SSD part detail | Micron Technology Inc.' mpn=None sku=None price=None  availability=None evidence_source=TITLE_TEXT (the recorded manufacturer detail page publishes the suffixed part number in its title; the page's own structured getproductinfo API answered 'Invalid Partnumber' for this part — recorded)
- source: https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYYR
- provenance: RECORDED_PAGE — tests/fixtures/pages/micron_7500_part_detail_r.html (4D-D acquisition); MANUFACTURER_API_RECORDING — tests/fixtures/pages/micron_7500_getproductinfo_r.json
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - suffix shape: the candidate MPN is the target with one letter appended (NM-1-shaped), but the candidate's identifier arrives in TITLE evidence, not an explicit MPN field
  - manufacturer evidence is split: the micron.com detail page renders under the suffixed title while the manufacturer's own getproductinfo API rejects the part number — the recorded evidence does NOT establish the R/T suffix as an orderable distinct product NOR as the same product
  - safe behavior: this is the suspected-suffix-variant shape for human review; auto-same-product would be unsupported by the recorded manufacturer evidence

### RPUAT-050 — LIVE (coverage: suffix/revision differences, OEM vs retail/branded, incomplete commercial evidence, V1 over-conservative / V2 review-candidate recovery)

- target: T04
- candidate: title='MTFDKCC3T8TGP-1BK1DABYYT 7500 NVMeTM SSD part detail | Micron Technology Inc.' mpn=None sku=None price=None  availability=None evidence_source=TITLE_TEXT (the recorded manufacturer detail page publishes the suffixed part number in its title; the page's own structured getproductinfo API answered 'Invalid Partnumber' for this part — recorded)
- source: https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYYT
- provenance: RECORDED_PAGE — tests/fixtures/pages/micron_7500_part_detail_t.html (4D-D acquisition); MANUFACTURER_API_RECORDING — tests/fixtures/pages/micron_7500_getproductinfo_t.json
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - suffix shape: the candidate MPN is the target with one letter appended (NM-1-shaped), but the candidate's identifier arrives in TITLE evidence, not an explicit MPN field
  - manufacturer evidence is split: the micron.com detail page renders under the suffixed title while the manufacturer's own getproductinfo API rejects the part number — the recorded evidence does NOT establish the R/T suffix as an orderable distinct product NOR as the same product
  - safe behavior: this is the suspected-suffix-variant shape for human review; auto-same-product would be unsupported by the recorded manufacturer evidence

### RPUAT-051 — LIVE (coverage: suffix/revision differences, different capacity/interface/form factor/generation)

- target: T04
- candidate: title='MTFDKCC3T8TGP-1BK1JABYY 7500 PRO (Micron part catalog)' mpn='MTFDKCC3T8TGP-1BK1JABYY' sku=None price=None  availability=None evidence_source=MANUFACTURER_CATALOG (explicit part number; published attributes recorded)
- source: https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1JABYY
- provenance: MANUFACTURER_CATALOG — tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)
- expected relationship: **VARIANT_SUSPECTED**
  - same length, one substituted character (position of the D/J configuration token) — NM-2 shape over the explicit MPN field
  - the manufacturer lists the two part numbers as SEPARATE catalog entries with a recorded performance difference (7000 vs 6800 MB/s sequential READ) — proven material specification difference, NOT proven equivalence; a human reviewing a confirmed same-product price here would be comparing different orderable configurations

### RPUAT-052 — V1-only (coverage: suffix/revision differences, incomplete commercial evidence)

- target: T04
- candidate: title='MTFDKCC3T8TGP-1BK1DFCYY 7500 PRO (Micron part catalog)' mpn='MTFDKCC3T8TGP-1BK1DFCYY' sku=None price=None  availability=None evidence_source=MANUFACTURER_CATALOG (explicit part number; published attributes recorded)
- source: https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DFCYY
- provenance: MANUFACTURER_CATALOG — tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - same length, TWO substituted characters (ABYY -> FCYY) — OUT-OF-SHAPE under the frozen NM-1/NM-2 contract: derives C1_INCOMPATIBLE_EXPLICIT_MPN and is not V2-execution-eligible today — this is an SV2-G gap row (Workstream D)
  - the catalog entry publishes 'Contact Sales' and no performance attributes — insufficient recorded evidence to establish the relationship either way

### RPUAT-053 — V1-only (coverage: suffix/revision differences, different capacity/interface/form factor/generation)

- target: T04
- candidate: title='MTFDKCC1T9TGP-1BK1DABYY 7500 PRO (Micron part catalog)' mpn='MTFDKCC1T9TGP-1BK1DABYY' sku=None price=None  availability=None evidence_source=MANUFACTURER_CATALOG (explicit part number; published attributes recorded)
- source: https://www.micron.com/part-detail?partno=MTFDKCC1T9TGP-1BK1DABYY
- provenance: MANUFACTURER_CATALOG — tests/fixtures/pages/micron_7500_part_catalog.json (recorded 2026-09-22)
- expected relationship: **DIFFERENT_PRODUCT**
  - proven material difference: the manufacturer catalog records 1920GB vs 3840GB capacity for the two part numbers (same family, same configuration suffix DABYY)
  - part number differs in TWO characters (3T8 vs 1T9 capacity tokens) — OUT-OF-SHAPE under the frozen contract: C1_INCOMPATIBLE_EXPLICIT_MPN, not V2-execution-eligible today — SV2-G gap row (Workstream D)

### RPUAT-054 — LIVE (coverage: exact MPN matches)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0017): title='Intel PK8071305072902 Xeon Gold 6430 60MB Cache 2.10GHz Processor' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0017
- expected relationship: **SAME_PRODUCT**
  - exact ordering code in title + model + cache + clock consistent with REAL-0003 (corpus expected MATCH)

### RPUAT-055 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0018): title='Intel Xeon Gold 6430 30MB Cache Processor' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0018
- expected relationship: **DIFFERENT_PRODUCT**
  - 30MB cache vs the target's recorded 60M cache — a CPU cache-size difference is material (corpus expected NO_MATCH)

### RPUAT-056 — LIVE (coverage: suffix/revision differences, OEM vs retail/branded)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0030): title='Intel PK8071305072901 Xeon Gold 6430 Processor' mpn='PK8071305072901' sku=None evidence_source=EXPLICIT_MPN_FIELD (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0030
- expected relationship: **VARIANT_SUSPECTED**
  - explicit MPN 'PK8071305072901' vs target '...902' — same length, one substituted character (NM-2); REAL-0003 records that the ordering code identifies the tray packaging specifically, so the trailing digit is packaging/ordering-configuration territory (corpus expected NO_MATCH)

### RPUAT-057 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0038): title='Intel Xeon Gold 6430 45MB Cache Processor' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0038
- expected relationship: **DIFFERENT_PRODUCT**
  - 45MB cache vs 60M — material cache difference (corpus expected NO_MATCH)

### RPUAT-058 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0046): title='Intel Xeon Gold 6420 45MB Cache Processor' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0046
- expected relationship: **DIFFERENT_PRODUCT**
  - Xeon Gold 6420 vs 6430 — different model (corpus expected NO_MATCH)

### RPUAT-059 — LIVE (coverage: exact MPN matches)

- target: T05
- candidate (verbatim from frozen corpus SMQ-0063): title='Intel PK8071305072902 Xeon Gold 6430 60MB Cache Processor' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0063
- expected relationship: **SAME_PRODUCT**
  - exact ordering code + model + cache (corpus expected MATCH)

### RPUAT-060 — LIVE (coverage: suffix/revision differences, missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T06
- candidate (verbatim from frozen corpus SMQ-0019): title='Kingston KSM48R40BS4TMM 32GB DDR5-4800 ECC Registered DIMM' mpn='KSM48R40BS4TMM' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0019
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - title carries the base part 'KSM48R40BS4TMM' + 32GB + DDR5-4800 ECC Registered but omits the '-32HMR' configuration suffix — the suffix is not established by the recorded title (corpus expected UNCERTAIN)

### RPUAT-061 — LIVE (coverage: accessory/bundle/kit/multi-unit, conflicting descriptions)

- target: T06
- candidate (verbatim from frozen corpus SMQ-0031): title='Memory module compatible with Kingston KSM48R40BS4TMM-32HMR' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0031
- expected relationship: **DIFFERENT_PRODUCT**
  - 'Memory module compatible with KSM48R40BS4TMM-32HMR' — third-party compatible module, not the Kingston product (corpus expected NO_MATCH)

### RPUAT-062 — LIVE (coverage: missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T06
- candidate (verbatim from frozen corpus SMQ-0039): title='Kingston DDR5-4800 ECC Registered DIMM 32GB' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0039
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - brand + speed + ECC + capacity but no MPN — the recorded title does not establish it is this specific part (corpus expected UNCERTAIN)

### RPUAT-063 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T06
- candidate (verbatim from frozen corpus SMQ-0049): title='Kingston 64GB DDR5-4800 ECC Registered DIMM' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0049
- expected relationship: **DIFFERENT_PRODUCT**
  - 64GB vs 32GB — capacity difference in the same module family (corpus expected NO_MATCH)

### RPUAT-064 — LIVE (coverage: exact MPN matches)

- target: T06
- candidate (verbatim from frozen corpus SMQ-0054): title='Kingston KSM48R40BS4TMM-32HMR 32GB DDR5-4800 ECC Registered DIMM' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0054
- expected relationship: **SAME_PRODUCT**
  - exact full MPN + capacity + speed consistent with REAL-0004 (corpus expected MATCH)

### RPUAT-065 — LIVE (coverage: exact MPN matches)

- target: T07
- candidate (verbatim from frozen corpus SMQ-0020): title='Broadcom BCM957504-N425G PCIe Network Adapter' mpn='BCM957504-N425G' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0020
- expected relationship: **SAME_PRODUCT**
  - exact MPN in title (corpus expected MATCH)

### RPUAT-066 — LIVE (coverage: conflicting descriptions, V1 over-conservative / V2 review-candidate recovery)

- target: T07
- candidate (verbatim from frozen corpus SMQ-0032): title='Network card replacement for BCM957504-N425G' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0032
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - 'Network card replacement for BCM957504-N425G' — replacement wording, not identity (corpus expected UNCERTAIN)

### RPUAT-067 — LIVE (coverage: suffix/revision differences, missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T07
- candidate (verbatim from frozen corpus SMQ-0040): title='Broadcom BCM957504 Network Adapter' mpn='BCM957504' sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0040
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - 'Broadcom BCM957504' — the base part only; the '-N425G' configuration suffix is absent from the recorded title (NM-1-shaped truncation carried in TITLE evidence) (corpus expected UNCERTAIN)

### RPUAT-068 — LIVE (coverage: exact MPN matches)

- target: T07
- candidate (verbatim from frozen corpus SMQ-0048): title='Broadcom BCM957504-N425G NetXtreme-E 10/25/40/50G Ethernet Adapter' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0048
- expected relationship: **SAME_PRODUCT**
  - exact MPN + interface description consistent with REAL-0005 (corpus expected MATCH)

### RPUAT-069 — LIVE (coverage: exact MPN matches)

- target: T07
- candidate (verbatim from frozen corpus SMQ-0064): title='Broadcom NetXtreme-E BCM957504-N425G 25GbE Adapter' mpn=None sku=None evidence_source=TITLE_TEXT (corpus label: SEMANTIC_CORPUS_SYNTHETIC (labeled synthetic — NOT a recorded commercial listing))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0064
- expected relationship: **SAME_PRODUCT**
  - exact MPN + 25GbE adapter (corpus expected MATCH)

### RPUAT-070 — LIVE (coverage: different capacity/interface/form factor/generation, V1 over-conservative / V2 review-candidate recovery)

- target: T07
- candidate: title='BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI' mpn=None sku='BCM957608-P2200GQF00' price='2120.002' USD availability='InStock' evidence_source=SKU_FIELD (recorded page: the JSON-LD publishes sku only; no MPN field — pilot audit 'ONLY DIRECT candidate' note)
- source: https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00
- provenance: RECORDED_PAGE — tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html (4D-A recording)
- expected relationship: **DIFFERENT_PRODUCT**
  - the recorded candidate is a different Broadcom adapter: 400GbE dual-port QSFP112 (part family BCM957608) vs the target's quad-port 10/25GbE OCP 3.0 (REAL-0005, part family BCM957504) — proven material difference (interface speed + port count + product family)
  - SKU-only evidence for a DIFFERENT value — the frozen 3C never accepts SKU evidence as identity; the recorded price ($2120.002 USD, note the recorded three-decimal vendor price) must never enter the target's Machine Price

### RPUAT-071 — LIVE (coverage: exact MPN matches, OEM vs retail/branded, V1 over-conservative / V2 review-candidate recovery)

- target: T08
- candidate: title='BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI' mpn=None sku='BCM957608-P2200GQF00' price='2120.002' USD availability='InStock' evidence_source=SKU_FIELD (recorded JSON-LD: sku = the full OEM configuration part number; no MPN field published)
- source: https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00
- provenance: RECORDED_PAGE — tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html
- expected relationship: **SAME_PRODUCT**
  - the vendor's published SKU is the OEM configuration part number itself (P2200GQF00 is the board configuration suffix on the BCM957608 base) — the recorded pilot audit names this the ONLY DIRECT candidate and records that frozen 3C treats it as SKU evidence, which is NOT automatic identity: V1 rejects it (over-conservative for this OEM shape — category 10)

### RPUAT-072 — LIVE (coverage: exact MPN matches, incomplete commercial evidence, V1 over-conservative / V2 review-candidate recovery)

- target: T08
- candidate: title='BCM957608-P2200GQF00 - Broadcom 400GbE Dual-Port QSFP112 PCI' mpn=None sku='BCM957608-P2200GQF00' price=None  availability=None evidence_source=SKU_FIELD (recorded product page: sku only, and NO price on the product page)
- source: https://directmacro.com/bcm957608-p2200gqf00-broadcom-400gbe-dual-port-qsfp112-pci.html
- provenance: PILOT_AUDIT — docs/PILOT_SOURCE_FEASIBILITY.md (directmacro, BCM957608-P2200GQF00 individual product pag
- expected relationship: **SAME_PRODUCT**
  - same vendor SKU as the search page; the product page publishes no commercial data — category 9 (incomplete commercial evidence)

### RPUAT-073 — LIVE (coverage: exact MPN matches, conflicting descriptions)

- target: T09
- candidate: title='Seagate Nytro 5050 15.36TB U.3 NVMe SSD XP15360SE70005' mpn=None sku=None price=None  availability=None evidence_source=TITLE_TEXT (synthetic-labeled UAT candidate — the MPN is carried in the title; NOT a recorded commercial listing)
- source: (no URL in the recorded source)
- provenance: SYNTHETIC_UAT_CANDIDATE — constructed in tmp_rpuat_build_manifest.py (this UAT); no recorded listing exists in the r
- expected relationship: **SAME_PRODUCT**
  - SYNTHETIC-LABELED candidate for this UAT (no recorded Seagate listing exists in the repository): exact MPN + the 5050 family + 15.36TB in the title; against the target's RECORDED description ('5350H') the candidate's family name conflicts — the case exercises conflicting-description handling: identity is anchored on the MPN evidence, and the description conflict must be surfaced, not silently resolved

### RPUAT-074 — LIVE (coverage: missing/incomplete identity, conflicting descriptions, V1 over-conservative / V2 review-candidate recovery)

- target: T09
- candidate: title='Seagate Nytro 5350H 15.36TB SSD' mpn=None sku=None price=None  availability=None evidence_source=TITLE_TEXT (synthetic-labeled UAT candidate — constructed for this UAT; NOT a recorded commercial listing)
- source: (no URL in the recorded source)
- provenance: SYNTHETIC_UAT_CANDIDATE — constructed in tmp_rpuat_build_manifest.py (this UAT); no recorded listing exists in the r
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - SYNTHETIC-LABELED: title matches the recorded (conflicting) description 'Seagate Nytro 5350H 15.36TB SSD' but carries no MPN — 5350H is a different Seagate product family than the 5050 implied by the target MPN; the recorded evidence cannot establish identity either way

### RPUAT-075 — LIVE (coverage: different capacity/interface/form factor/generation)

- target: T09
- candidate: title='Seagate Nytro 5050 7.68TB U.3 NVMe SSD' mpn=None sku=None price=None  availability=None evidence_source=TITLE_TEXT (synthetic-labeled UAT candidate — constructed for this UAT; NOT a recorded commercial listing)
- source: (no URL in the recorded source)
- provenance: SYNTHETIC_UAT_CANDIDATE — constructed in tmp_rpuat_build_manifest.py (this UAT); no recorded listing exists in the r
- expected relationship: **DIFFERENT_PRODUCT**
  - SYNTHETIC-LABELED: 7.68TB vs the target's 15.36TB — capacity difference in the same series

### RPUAT-076 — LIVE (coverage: missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T10
- candidate (verbatim from frozen corpus SMQ-0015): title='Samsung PM9A3 960GB M.2 2280 NVMe PCIe Gen4 x4 SSD' mpn=None sku='501489' evidence_source=SKU_FIELD (corpus label: SYNTHETIC (labeled))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0015
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - request carries no MPN; candidate evidence is SKU_FIELD; corpus expected UNCERTAIN — Target has no MPN, candidate has SKU only. Attributes align but no explicit MPN match possible.

### RPUAT-077 — LIVE (coverage: missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T10
- candidate (verbatim from frozen corpus SMQ-0036): title='Intel Xeon Gold 6430 60MB Cache 2.10GHz Processor' mpn=None sku=None evidence_source=NONE (corpus label: SYNTHETIC (labeled))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0036
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - request carries no MPN; candidate evidence is NONE; corpus expected UNCERTAIN — Target has no MPN, candidate has no explicit MPN. Attributes align closely but no MPN match possible.

### RPUAT-078 — LIVE (coverage: missing/incomplete identity, V1 over-conservative / V2 review-candidate recovery)

- target: T10
- candidate (verbatim from frozen corpus SMQ-0047): title='Micron 7450 PRO 3.84TB U.3 NVMe PCIe Gen4 SSD' mpn=None sku=None evidence_source=NONE (corpus label: SYNTHETIC (labeled))
- source: (no URL in the recorded source)
- provenance: SEMANTIC_CORPUS — evaluation/semantic_corpus/cases.json#SMQ-0047
- expected relationship: **AMBIGUOUS_INSUFFICIENT**
  - request carries no MPN; candidate evidence is NONE; corpus expected UNCERTAIN — Target has no MPN, candidate has no explicit MPN. Attributes align closely but no MPN match possible.
