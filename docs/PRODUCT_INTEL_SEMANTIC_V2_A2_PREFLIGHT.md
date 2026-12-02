# PRODUCT-INTEL.SEMANTIC-V2-A2 — Structured Product Observation Evidence: Mandatory Source Preflight and Evidence-Gap Record

**Phase:** PRODUCT-INTEL.SEMANTIC-V2-A2 (the structured-dimension half of the
SV2-A phase of the SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT of record, section
4.11 item 2 and section 7 "Phase SV2-A").

**Endpoint:** `feature/vendor-refresh-web` @
`1d09dfc8454bf2b25cab18d8728b8324804e1168` (parent
`a37197df6e090b629d137c1e9a898325d3cabcdc`). Baseline collection **8,936
nodes**, re-verified at the endpoint (record:
`tmp_sv2a2_col_base_nodes.txt`).

**Date:** 2026-12-01 (session of record).

**Verdict: STOP — EVIDENCE GAP. The approved bounded implementation
(A2-1 … A2-5) was NOT started. No production, test, fixture, migration, or
persistence change was made by this phase.**

---

## 1. Preflight method

Inspected, per the mandatory source preflight:

* `product_intelligence/research/listings.py` (the 3A observation contract;
  the A1 additive `description_text` + FU1 bound `MAX_DESCRIPTION_TEXT_
  LENGTH` as of the endpoint).
* `product_intelligence/research/extraction.py` (the 3A deterministic
  extractor: JSON-LD `Product`/`Offer` + flat-meta mechanisms, visible-
  labeled-MPN enrichment, never-a-number / never-a-decision lift discipline).
* `product_intelligence/research/price_result_codec.py` (schema-1 frozen /
  schema-2 A1 / version dispatcher; `CURRENT_PRICE_RESULT_SCHEMA_VERSION = 2`).
* `product_intelligence/research/semantic_v2.py` (the frozen S2-C candidate
  observation contract: `CandidateProductDimensionV2` nine-dimension
  vocabulary, `CandidateEvidenceSourceV2` provenance, the live builders,
  `build_semantic_match_case_v2`).
* `product_intelligence/research/specifications.py` (6A framework),
  `enterprise_ssd.py` (6B frozen Enterprise SSD category schema),
  `enterprise_ssd_extraction.py` (6C), `enterprise_ssd_candidate_extraction.
  py` + `comparable_candidates.py` + `comparable_research_results.py` (7A/7B
  comparable research), `micron_packaging_alias.py` (4D-D target acquisition).
* All recorded fixtures under `tests/fixtures/pages/` (the six main-flow
  listing recordings + the 4D-D Micron recordings) and
  `tests/fixtures/specifications/` (the two real manufacturer spec
  recordings + the superseded synthetic fixtures), each parsed directly from
  the committed bytes (no extractor assumed).
* The recorded search fixture
  `tests/fixtures/providers/serper/real_verified_mz_ql23t800_organic_search.
  json` (organic result keys: `link`, `position`, `rating`, `ratingCount`,
  `snippet`, `title` — no structured product attributes).
* The A1 recorded-page pins
  (`tests/research/test_listing_extraction_recorded_pages.py`, incl.
  `TestProvenance` — the material the contract deliberately does NOT carry:
  `gtin`, `category`).

## 2. Source mapping table (recorded evidence of record)

Columns per the task: product dimension / exact published field or structured
page position / real recorded fixture / exact observed source value /
product-scoping rule / missing, ambiguous and conflicting value behavior /
existing-extractor reuse.

| Dimension | Exact published field or structured page position | Real recorded fixture | Exact observed source value | Product-scoping rule | Missing / ambiguous / conflicting behavior | Existing extractor safely reusable? |
| --- | --- | --- | --- | --- | --- | --- |
| **CAPACITY** | **None published in any recorded candidate listing page.** "3.84TB" occurs only inside the RAW `name` / `description` prose of the recorded pages. Structured capacity values exist only in 4D-D TARGET-side recordings. | Candidate side: none. Target side (out of A2 scope): `tests/fixtures/pages/micron_7500_getproductinfo_base.json` — `details[id="capacity", name="Capacity"]`; `micron_7500_part_catalog.json` — `attr[name="Capacity"]` | Micron getproductinfo: `"3840GB"` (for `part-number "mtfdkcc3t8tgp-1bk1dabyy"`). No candidate-listing value exists to cite. | Any future rule would be product-node-scoped (one value per JSON-LD `Product` node; offers inherit; no cross-node merge). | Missing ⇒ explicit absence (None). Ambiguous ⇒ no rule exists ⇒ absence. Conflicting (multi-node) ⇒ per-node binding, never merged. | **No.** 3A owns the candidate listing extraction but no recorded candidate page publishes the position; 4D-D owns the Micron endpoint and its frozen contract carries no other catalog attributes (see §3). |
| **INTERFACE** | **None published in any recorded candidate listing page.** "NVMe PCIe 4.0 x4" occurs only in the RAW `name` prose (oempcworld). Structured interface values exist only in target-side / comparable-flow recordings. | Candidate side: none. Target side: Micron getproductinfo `details[id="interface_speed", name="Interface"]`; comparable flow: `tests/fixtures/specifications/real_seagate_nytro_5050_xp15360se70005.html` — `supportSpecsData` record `skuNumber "XP15360SE70005"`, `features[title="Interface"]` | Micron: `"4 GB/s"`. Seagate: `"PCIe® Gen4 x4 NVMe "` — a COMPOSITE value (protocol + generation + lanes + interface in one published cell) that the frozen 6B rules say must NOT be split into separate definitions. | Same product-node scoping as CAPACITY. | Missing ⇒ absence. Ambiguous (the composite form is the recorded real form) ⇒ no rule may split it ⇒ absence. Conflicting ⇒ per-node. | **No.** 6C (Seagate flow) maps no "Interface" label by design (frozen); 3A has no recorded candidate position. |
| **FORM_FACTOR** | **None published in any recorded candidate listing page.** "U.2" occurs only in RAW `name` prose. | Candidate side: none. Target side: Micron getproductinfo `details[id="module_form_factor", name="Module Version"]`; comparable flow: Seagate `features[title="Form Factor"]` | Micron: `"U.3"` — under a published label **"Module Version"**, not "Form Factor" (a recorded label mismatch: lifting it as form factor would be an interpretive rule, not a field mapping). Seagate: `"2.5in"` — the ONE recorded real manufacturer specification value that any production extractor (frozen 6C) maps, in the comparable-research flow only. | Same product-node scoping. | Missing ⇒ absence. Ambiguous (Micron label mismatch; Seagate "2.5in" no-space form is 6B-normalized in that flow) ⇒ absence under any candidate-side rule. Conflicting ⇒ per-node. | **No.** 6C reuse is ownership-incompatible (§3); the Micron label mismatch shows even the target-side record is not a clean field mapping. |
| **PRODUCT_FAMILY** | **Not published as a structured field anywhere in the recorded corpus.** The closest recorded material is client-side URL-slug state on the Samsung page. | `tests/fixtures/specifications/real_samsung_pm9a3_mz_ql23t800.html` — `__NEXT_DATA__` `props.pageProps.family` (and `productData.products[]` variant list) | `family = "pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800"` — a URL slug embedded in Next.js client state, NOT a structured published product field; the recorded spec-fixture README of record concludes **NO_OBSERVATIONS** (the spec table is React-rendered, unreachable via static HTTP). | n/a — no position exists to scope. | Missing ⇒ absence. Any rule reading the slug or the variant list would be token inference from non-published state — explicitly forbidden. | **No.** 3A does not read `__NEXT_DATA__`; adding that mechanism is broad heuristic scraping with no reviewed field mapping. |
| **GENERATION** | **No recorded structured value anywhere in the corpus** (no generation field in the Micron recordings; no generation label in the Seagate recordings; the 6B schema key `pcie_generation` has no real manufacturer label evidence mapped to it). | None | None. | n/a. | Missing ⇒ absence. No recorded value to define ambiguity/conflict behavior against. | **No.** Nothing to reuse, nothing recorded to license. |
| **BRAND** (context row — already delivered) | JSON-LD `Product.brand` (object form) / flat meta `name="brand"` | `samsung_us_pm9a3_mz_ql23t800.html` (JSON-LD); `oempcworld_pm9a3_mz_ql23t800.html` (JSON-LD); `exxactcorp_pm9a3_mz_ql23t800.html` (meta); `directmacro_bcm957608_p2200gqf00_search.html` (JSON-LD) | `{"@type":"Brand","name":"Samsung"}` (samsung, oempcworld); meta `brand="Samsung"` (exxactcorp); `{"@type":"Brand","name":"Broadcom"}` (directmacro) | Product-node-scoped (every offer of the node carries the product's brand; an offer node's own seller/brand never contributes). | Missing ⇒ explicit absence; non-scalar ⇒ absence; conflicting labels fail closed in the existing 3A visible-label discipline (identity fields only). | **Yes — and it is ALREADY DELIVERED.** `brand_text` is a named 3A field and the live `build_candidate_product_evidence_v2` already emits the BRAND fact with `PUBLISHED_STRUCTURED_FIELD` provenance (pre-A1; unchanged by A1/FU1). |

**Observed structured properties on recorded candidate listings that map to
NO member of the frozen nine-dimension vocabulary** (therefore not
implementable without either a forbidden inference or a frozen-contract
change): Samsung `color = "Black"` (JSON-LD `Product.color`); OEMPCWorld
`category = "STORAGE"` (JSON-LD `Product.category` — a retail taxonomy) and
`gtin = "0095779460575"` (identifier). All three are pinned today as
opaque-`raw_reference`-only material
(`TestProvenance::test_the_raw_reference_preserves_material_the_contract_
does_not_carry`). `CandidateProductDimensionV2` is a frozen closed
vocabulary; the ledger codec and prompt 2.0 render exactly the nine
dimensions, and the task preserves all of them — no new dimension member may
be added, and mapping "STORAGE"→PRODUCT_ROLE or "Black"→any dimension would
be the forbidden inference.

## 3. Recorded structured-dimension evidence inventory and ownership

The corpus contains exactly three bodies of REAL recorded structured product-
dimension evidence. Each is outside A2's candidate-side boundary:

1. **Micron 4D-D recordings** (`tests/fixtures/pages/micron_7500_
   getproductinfo_base.json`, `micron_7500_part_catalog.json`, plus the
   R/T "Invalid Partnumber" negatives): per-part `details[]` / `attr[]`
   records carrying capacity "3840GB", interface "4 GB/s", module form
   factor (published label "Module Version") "U.3", product name "7500 PRO",
   technology "TLC", and the `is-ssd` attribute. **Ownership: the frozen 4D-D
   reviewed-origin TARGET acquisition for the REQUESTED part**
   (`research/micron_packaging_alias.py`). Its contract of record: the
   acquisition verifies `is-ssd` and family membership and "carries no other
   catalog attributes" into the flow; the Micron part-DETAIL HTML pages
   (recorded, server-rendered) publish NO spec values in the static document
   (verified: zero occurrences of the spec values in the committed bytes —
   the title is template-injected). Routing these facts candidate-side, or
   extending the target context to carry them, is a change to a frozen
   4D-D contract — outside A2's boundary (the task's STOP-and-report
   dependency rule).
2. **Seagate comparable-research recording** (`tests/fixtures/
   specifications/real_seagate_nytro_5050_xp15360se70005.html`): the
   `var supportSpecsData = JSON.parse('...')` embedded array of 81 product
   records, each keyed by `skuNumber` with `features[]` title/value pairs
   (Interface "PCIe® Gen4 x4 NVMe " — composite; Form Factor "2.5in";
   Encryption "Standard Model"). **Ownership: the frozen 6C/7A comparable-
   research flow**, which (per the amendment's binding audit, section 3.1)
   "exists ONLY in the comparable-research flow and requires an ESTABLISHED
   product identity plus manufacturer support pages with the reviewed
   embedded structure — they are not available to main-flow listing
   candidates." 6C's production mechanism accepts ONLY this one anchor; its
   sole real label mapping is "Form Factor"→`physical_form_factor`; its
   selection is by EXACT TARGET MPN match (target-side by construction).
   No recorded candidate listing page contains the anchor.
3. **Samsung `__NEXT_DATA__`** (same URL as the recorded candidate listing
   page, fuller recording): client-side variant metadata (`modelCode` /
   `productTitle` list, `defaultModelCode`, `family` URL slug,
   `category`/`type` UI config). Not a structured published product field,
   not read by 3A, and the recorded spec-fixture README of record concludes
   NO_OBSERVATIONS. Parsing the slug's tokens ("pm9a3", "u-2", "3-8tb")
   would be exactly the forbidden title/URL token inference.

**Synthetic fixtures are not evidence.** The three synthetic spec fixtures
(`synthetic_jsonld_product.html` with JSON-LD `additionalProperty`,
`synthetic_html_table.html`, `synthetic_definition_list.html`) are recorded
in their own README as **SUPERSEDED — NOT supported by production 6C**, and
6C removed those mechanisms on the recorded ground "no real manufacturer
evidence ever demonstrated." The task independently forbids using synthetic
fixtures as the sole justification of a production extraction rule.

## 4. Verdict: the evidence gap (exact)

* For each of the five prioritized dimensions (capacity, interface, form
  factor, product family, generation): **no recorded candidate listing page
  publishes the dimension in a structured position, and no existing
  extractor can be safely reused to obtain it candidate-side** (§2, §3).
* The only recorded candidate-side structured product dimension is BRAND,
  which is already extracted, bound, persisted (schema-2), and mapped
  (`PUBLISHED_STRUCTURED_FIELD`) by the delivered pre-A1/A1 surface.
* Consequently A2-1 (bounded extraction) has **no reviewed source mapping to
  implement**. Writing one would require either (a) a page field no recorded
  page publishes (invented), (b) a synthetic fixture as sole justification
  (forbidden), or (c) a frozen target-side flow changed outside A2's
  boundary (STOP-and-report dependency). All three are excluded by the
  task's own constraints.
* A2-2 … A2-5 are conditioned on A2-1's output (no named observation fact
  exists to bind, persist, map, or replay). Building the schema-3
  persistence and V2 mapping around an unimplementable extractor would
  deliver infrastructure that no recorded real page can populate — and its
  A2-5 end-to-end proof could only be demonstrated on synthetic fixtures,
  which the task forbids as sole justification. The preflight gate
  ("If the preflight establishes useful real structured fields, proceed")
  is therefore NOT met, and the task's own clause applies: "If no useful
  structured dimension has a defensible extraction rule, STOP and report the
  evidence gap."

**This report is that STOP. No implementation was made.**

## 5. Exact dependencies that must be separately approved for A2 to proceed

1. **D1 — New recorded candidate-side evidence (the direct unblock).**
   Recorded fixtures of real vendor LISTING pages (fetched in a live
   research or an explicitly authorized recording session) in which the
   vendor publishes product dimensions in a 3A-readable structured position
   (e.g. JSON-LD `Product` properties). This task prohibits network calls,
   so D1 cannot be satisfied here. Each new position would then need its own
   reviewed field mapping (exact property name, scoping rule, value
   discipline) before any extraction rule is written.
2. **D2 — Target-side dimension facts under a separately gated frozen-
   contract change.** Extending the 4D-D reviewed target context (the Micron
   catalog attributes are recorded and parseable) or the 6C comparable-
   research flow to carry dimension facts on the TARGET side. That is not
   candidate-side MODEL-OBSERVATION evidence and is not A2; it would need
   its own design, decision entry, and approval (and would interact with the
   4D-D "carries no other catalog attributes" contract of record).
3. **D3 — Re-admission of a 6C-removed mechanism on new real evidence.**
   If D1 recordings show a position 6C once implemented (JSON-LD
   `additionalProperty`, spec tables, definition lists), its re-admission is
   a separately reviewed mechanism change — 6C removed those mechanisms
   precisely for lack of real evidence.

## 6. Preservation and validation record (this phase)

* **Baseline collection at the endpoint:** 8,936 nodes
  (`tmp_sv2a2_col_base_nodes.txt`), matching the task's expected baseline
  exactly.
* **Code changes: NONE.** No production, test, fixture, migration, or
  digest-pinned file touched by this phase — therefore **no re-pin event**
  was required or recorded, and no frozen source digest changes.
* **Post-doc collection (final bytes):** re-verified at 8,936 (documentation-
  only commit; no test reads `PRODUCT_INTELLIGENCE_STATUS.md` /
  `PRODUCT_INTELLIGENCE_PLAN.md` / this report at runtime — verified by
  grep of record; the one runtime doc read, `INTERNAL_PILOT_DEPLOYMENT.md`,
  is untouched).
* **Full regression (ONE RUN over the final bytes):** junit of record
  `tmp_sv2a2_full_junit.xml`, console `tmp_sv2a2_full_run.txt` — **8,999
  junit test cases (8,936 items + 63 subtests), 8,966 passed + 33 failed +
  0 errors + 0 skipped, exit 1, 787.64 s.** Exact failing-node record:
  `tmp_sv2a2_full_failed_sorted.txt` — the 33 = **24 CRLF raw-byte digest-
  pin nodes** (incl. the A1 re-pinned
  `test_semantic_authority_v2_fu4.py::…[semantic_v2.py-ae9f63a8…]` row and
  the documented non-portable pin rows) **+ 9 persistent preview-fixtures
  nodes** (`tests/scripts/test_preview_fixtures_safety.py` — deterministic
  on this workstation per the record of prior phases). ZERO load-sensitive
  WinError 50/6 members surfaced in this run (documented per-run
  variation). Node-level diff vs the FU1 34-node record of
  `tmp_fu1_full_junit.xml`: **0 new, 1 recovered** — the recovered node is
  `tests/execution/test_4d_b_vendor_commercial.py::Test4DBNotInWebReport::
  test_historical_report_no_vendor_data`, corrected at THIS endpoint by the
  APPROVED / SCOPED FROZEN 4D-B-REPORT-SECURITY-REGRESSION-FU1 fix (Case A:
  the test fixture now isolates the frozen 4D-C-SEC gate state — the
  original negative security assertions preserved byte-for-byte, DENIED
  classification pinned as a strengthening addition; no production code
  changed). The 33-node set is the exact failure baseline of endpoint
  `1d09dfc` for unchanged bytes; the full run is NOT described as green —
  the pre-existing workstation-class failures stand unmasked.
* `python manage.py check` — 0 issues (0 silenced); `python manage.py
  makemigrations --check --dry-run` — No changes detected (both re-run over
  the final bytes, results in the STATUS section).
* **Invariance:** no provider/model call, no live ResearchRun, no external
  network call, no DB write outside the isolated test database, no digest-
  pinned file changed, no V2 review candidate admission, no V2_PRIMARY, no
  VariantSimilarityTable, no reviewed-price/2 or compact-quote/2, no Option
  B worker, no qualification or pricing-authority change, no schema-1/2
  re-encoding, no snapshot rewrite. SV2-B remains on HOLD. F-2 deployment
  HOLD preserved.
* **Git:** endpoint `1d09dfc8454bf2b25cab18d8728b8324804e1168` (parent
  `a37197df6e090b629d137c1e9a898325d3cabcdc`); no destructive Git command
  used; the documentation commit of this phase is recorded in the STATUS
  section.

## 7. Handoff status

`SEMANTIC-V2-A2 — PREFLIGHT STOP / EVIDENCE GAP — IMPLEMENTATION NOT
STARTED — PENDING CHATGPT REVIEW OF THE STOP DECISION`

The A2 architecture (A2-1 … A2-5) is recorded as APPROVED-BUT-GATED in the
PLAN decision entry AD-098; its execution is conditioned on D1 (or a
separately approved D2/D3).
