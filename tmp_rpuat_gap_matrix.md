# SV2-G Evidence-Driven Gap Matrix (Workstream D)

**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT — evidence-driven scoping input for the future SV2-G phase. SV2-G is NOT implemented by this UAT; no production mapping, normalization, registry, or authority table is changed.

**Method:** every row is a REAL recorded shape (recorded page fixture, recorded manufacturer catalog/API capture, recorded project-UAT corpus row, or recorded pilot-audit field report — provenance per case in `tmp_rpuat_case_manifest.json`). The V1 behavior is the frozen deterministic result over that evidence; the V2 behavior is the ACTUAL live evaluation of record (amax/qwen3.8-27b, prompt 2.0 — `tmp_rpuat_comparison.json`). Evidence status separates proven equivalence, proven material difference, and insufficient evidence; a suffix is never assumed insignificant because the base MPN is identical.

| evidence status | meaning |
| --- | --- |
| PROVEN_EQUIVALENCE | the recorded source evidence establishes the two identifiers as the same product |
| PROVEN_MATERIAL_DIFFERENCE | the recorded source evidence establishes a material difference (capacity / interface / family / generation / performance attribute) |
| INSUFFICIENT_EVIDENCE | the recorded evidence does NOT establish the relationship either way — it stays ambiguous |

## G1 — RPUAT-049 (Micron 7500 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Candidate identifier:** `MTFDKCC3T8TGP-1BK1DABYYR 7500 NVMeTM SSD part detail | Micron Technology Inc.`
- **Observed difference:** suffix 'R' appended to the base MPN (NM-1-shaped), candidate's identifier in the recorded page TITLE; the manufacturer's own getproductinfo API answers 'Invalid Partnumber' for the suffixed part
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — the recorded manufacturer detail page renders under the suffixed title but the structured API rejects the part; no recording establishes the R suffix as a distinct orderable product or as the same product
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence NONE) → S2-A `DETERMINISTIC_UNCERTAIN/U4_NO_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — if the R suffix is a distinct revision/configuration and the offer is confirmed same-product, its price would enter the target's Reviewed Price (confirmed candidates contribute once commercially eligible); if it is the same product, a missed recall
- **Existing V2 human-review workflow handles it adequately?** YES — the shape is discoverable TODAY: with title evidence it routes U4 (V2-eligible) and the model can flag REVISION_OR_SUFFIX → suspected variant; the same pair with an EXPLICIT MPN field would be NM-1 in-shape U5
- **SV2-G implementation required for this row?** **NO**
- **Note:** the recorded R/T pages carry NO price — even a confirmed same-product contributes nothing without commercial evidence (pinned contract)

## G2 — RPUAT-050 (Micron 7500 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Candidate identifier:** `MTFDKCC3T8TGP-1BK1DABYYT 7500 NVMeTM SSD part detail | Micron Technology Inc.`
- **Observed difference:** suffix 'T' appended (NM-1-shaped), same title-only evidence shape as G1
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — identical to G1 (recorded detail page + 'Invalid Partnumber' API answer)
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence NONE) → S2-A `DETERMINISTIC_UNCERTAIN/U4_NO_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — same as G1
- **Existing V2 human-review workflow handles it adequately?** YES — see G1
- **SV2-G implementation required for this row?** **NO**
- **Note:** recorded page carries NO price

## G3 — RPUAT-051 (Micron 7500 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Candidate identifier:** `MTFDKCC3T8TGP-1BK1JABYY`
- **Observed difference:** one substituted character in the configuration token (DABYY vs JABYY — NM-2), explicit MPN field from the recorded manufacturer catalog
- **Evidence status:** **PROVEN_MATERIAL_DIFFERENCE** — the manufacturer catalog lists the two part numbers as SEPARATE entries, both '7500 PRO 3840GB U.3 Production', with a recorded performance difference (Sequential READ 7000 MB/s for JABYY vs 6800 MB/s for the target DABYY)
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_UNCERTAIN/U5_NEAR_MISS_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** HIGH if treated as identical — a different orderable configuration with a manufacturer-recorded performance delta would pollute the target's Reviewed Price on confirmation; the difference is real but bounded (same family/capacity/interface)
- **Existing V2 human-review workflow handles it adequately?** YES — NM-2 in-shape: V2-execution-eligible TODAY (U5); the recorded evaluation decides (MATCH + REVISION_OR_SUFFIX → suspected variant; NO_MATCH → rejected)
- **SV2-G implementation required for this row?** **NO**
- **Note:** the catalog publishes no price for either part (manufacturer catalog, not a commercial listing) — a confirmed variant offer would still carry no price

## G4 — RPUAT-052 (Micron 7500 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Candidate identifier:** `MTFDKCC3T8TGP-1BK1DFCYY`
- **Observed difference:** TWO substituted characters in the configuration tail (ABYY vs FCYY — same length, out-of-shape under the frozen NM-1/NM-2 contract), explicit MPN field from the recorded manufacturer catalog
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — the catalog lists it as '7500 PRO 3840GB U.3' with Part Status Code 'Contact Sales' and NO performance attributes; nothing recorded establishes the relationship
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN`
- **V2 (recorded live evaluation):** not V2-execution-eligible (DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN) — the frozen S2-A mapping does not route this shape to V2 today
- **Commercial risk if incorrectly treated as identical:** MEDIUM (recall risk, not false-identity risk) — the part is EXCLUDED from V2 entirely today (C1_INCOMPATIBLE_EXPLICIT_MPN): if it is an orderable variant a user researching the target can never see it as a review candidate; the frozen C1 default prevents any false-identity path
- **Existing V2 human-review workflow handles it adequately?** NO — this is the concrete out-of-shape configuration-suffix row: a bounded, named additional shape set (same-length multi-substitution over the manufacturer's own configuration-token positions, WITHIN the same recorded manufacturer family) would make it discoverable as a suspected-variant candidate under the carried hard guards (no ALWAYS_HARD admission, no identity promotion, NM-1/NM-2 and the C1 default otherwise unchanged)
- **SV2-G implementation required for this row?** **YES**
- **Note:** proposed acceptance test: a candidate whose explicit MPN is the same length and differs in exactly the recorded configuration-token positions (>=2 substitutions, same family per the recorded catalog context) derives the new bounded uncertain substate and is V2-execution-eligible; a same-shaped pair carrying an ALWAYS_HARD conflict (e.g. recorded capacity difference) stays refused; every other out-of-shape pair remains C1

## G5 — RPUAT-053 (Micron 7500 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Candidate identifier:** `MTFDKCC1T9TGP-1BK1DABYY`
- **Observed difference:** capacity-token substitutions (3T8 vs 1T9 — two characters, same length, out-of-shape), explicit MPN from the recorded manufacturer catalog
- **Evidence status:** **PROVEN_MATERIAL_DIFFERENCE** — the recorded catalog lists the candidate at 1920GB vs the target's 3840GB (same family, same DABYY configuration tail)
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN`
- **V2 (recorded live evaluation):** not V2-execution-eligible (DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN) — the frozen S2-A mapping does not route this shape to V2 today
- **Commercial risk if incorrectly treated as identical:** HIGH if treated as identical (a 2× capacity delta) — the frozen contract ALREADY keeps this C1 (out-of-shape) and the C1 default is the CORRECT safe behavior here; admitting this shape class to V2 would only add risk
- **Existing V2 human-review workflow handles it adequately?** YES — SV2-G must NOT admit capacity-differing shapes: the hard guard 'never admit a recorded ALWAYS_HARD conflict' and the expected safe behavior (deterministic conflict) both require this pair to stay C1
- **SV2-G implementation required for this row?** **NO**
- **Note:** negative acceptance test for any SV2-G implementation: the 3T8/1T9 pair must remain C1_INCOMPATIBLE_EXPLICIT_MPN even after the configuration-suffix shape set is admitted

## G6 — RPUAT-048 (Micron 7450 PRO vs 7500 PRO)

- **Target MPN:** `MTFDKCC3T8TFR-1BC1ZABYY`
- **Candidate identifier:** `MTFDKCC3T8TGP-1BK1DABYY`
- **Observed difference:** family + configuration tokens differ (TFR/1BC1 vs TGP/1BK1 — multiple substitutions, out-of-shape), explicit MPN (recorded catalog part vs REAL-0002 target)
- **Evidence status:** **PROVEN_MATERIAL_DIFFERENCE** — different product generation (7450 PRO vs 7500 PRO per the recorded catalog's Product Name attribute + REAL-0002's manufacturer reference)
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN`
- **V2 (recorded live evaluation):** not V2-execution-eligible (DETERMINISTIC_CONFLICT/C1_INCOMPATIBLE_EXPLICIT_MPN) — the frozen S2-A mapping does not route this shape to V2 today
- **Commercial risk if incorrectly treated as identical:** HIGH if treated as identical — a generation difference changes performance/price materially; the frozen C1 default is correct
- **Existing V2 human-review workflow handles it adequately?** YES — stays C1
- **SV2-G implementation required for this row?** **NO**
- **Note:** negative acceptance test for SV2-G: cross-family pairs remain C1 regardless of suffix similarity

## G7 — RPUAT-013 (Samsung PM9A3 (M.2 NVMe))

- **Target MPN:** `MZ1L2960HCJR-00A07`
- **Candidate identifier:** `MZ1L2960HCJR-00A08`
- **Observed difference:** revision-digit substitution in the suffix (-00A07 vs -00A08 — NM-2), explicit MPN field (recorded project-UAT safety probe)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — Samsung revision suffix; the recorded corpus critical_reason states 'conflicting revision'; no recording establishes -00A08 as the same or a different product (corpus expected decision NO_MATCH — the conservative recorded expectation)
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_UNCERTAIN/U5_NEAR_MISS_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM-HIGH if auto-accepted — a different revision could carry different firmware/endurance; the recorded expectation is NOT the same product
- **Existing V2 human-review workflow handles it adequately?** YES — NM-2 in-shape: V2-execution-eligible TODAY (U5); the recorded evaluation decides
- **SV2-G implementation required for this row?** **NO**
- **Note:** the frozen NM-2 ceiling rule (Product-lead amendment 1) applies: even a MATCH here is advisory only

## G8 — RPUAT-056 (Intel Xeon Gold 6430)

- **Target MPN:** `PK8071305072902`
- **Candidate identifier:** `PK8071305072901`
- **Observed difference:** trailing-digit substitution in the ordering code (…902 vs …901 — NM-2), explicit MPN field (recorded project-UAT case)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — REAL-0003 records that 'the ordering code identifies the tray packaging specifically'; the trailing digit is packaging/options territory, but no recording establishes what …901 is
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_UNCERTAIN/U5_NEAR_MISS_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM if auto-accepted — an options-code difference can change packaging or bin; the recorded corpus expectation is NO_MATCH (conservative)
- **Existing V2 human-review workflow handles it adequately?** YES — NM-2 in-shape: V2-execution-eligible TODAY (U5)
- **SV2-G implementation required for this row?** **NO**
- **Note:** tray vs other packaging is a commercial (not identity) question for the reviewer — the variant/confirm workflow is the right surface

## G9 — RPUAT-046 (Micron 7450 PRO (U.3 NVMe))

- **Target MPN:** `MTFDKCC3T8TFR-1BC1ZABYY`
- **Candidate identifier:** `MTFDKCC3T8TFR-1BC1ZABYX`
- **Observed difference:** one substituted character in the configuration tail (ZABYY vs ZABYX — NM-2), explicit MPN field (recorded project-UAT case)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — no recording establishes the ZABYX part; the corpus records NO_MATCH as the conservative expectation
- **V1 (frozen deterministic):** REJECTED / MPN_MISMATCH (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_UNCERTAIN/U5_NEAR_MISS_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/MEDIUM conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — same pattern as G7/G8
- **Existing V2 human-review workflow handles it adequately?** YES — NM-2 in-shape: V2-execution-eligible TODAY (U5)
- **SV2-G implementation required for this row?** **NO**
- **Note:** —

## G10 — RPUAT-012 (Samsung PM9A3 (M.2 NVMe))

- **Target MPN:** `MZ1L2960HCJR-00A07`
- **Candidate identifier:** `MZ1L2960HCJR`
- **Observed difference:** TITLE-truncated base MPN ('MZ1L2960HCJR' vs target 'MZ1L2960HCJR-00A07' — NM-1-shaped relation, but the identifier arrives in TITLE evidence, not an explicit field)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — the recorded corpus critical_reason: 'the -00A07 suffix/revision is not established'
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence NONE) → S2-A `DETERMINISTIC_UNCERTAIN/U4_NO_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=[] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — the truncated base could be any density/configuration of the PM9A3 M.2 family
- **Existing V2 human-review workflow handles it adequately?** YES — handled by the frozen U4 path TODAY: the requested MPN is not a title token, so evidence is NONE → U4_NO_MPN (V2-eligible); a same-product proposal additionally fails the grounded bar on title-only evidence (pinned), while a MATCH + REVISION_OR_SUFFIX conflict would be admissible as a suspected variant
- **SV2-G implementation required for this row?** **NO**
- **Note:** note for SV2-G: the frozen contract deliberately does NOT derive near-miss shapes from title tokens (title evidence is non-authoritative by design) — the U4 route is the intended discovery path for this shape

## G11 — RPUAT-060 (Kingston DDR5 RDIMM)

- **Target MPN:** `KSM48R40BS4TMM-32HMR`
- **Candidate identifier:** `KSM48R40BS4TMM`
- **Observed difference:** TITLE-truncated base part ('KSM48R40BS4TMM' vs target 'KSM48R40BS4TMM-32HMR' — the '-32HMR' density/configuration suffix absent from the title)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — the recorded corpus expectation is UNCERTAIN ('the suffix is not established')
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence NONE) → S2-A `DETERMINISTIC_UNCERTAIN/U4_NO_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=['REVISION_OR_SUFFIX'] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — the base part name spans multiple densities (the target's -32HMR is one configuration)
- **Existing V2 human-review workflow handles it adequately?** YES — same U4 title route as G10 (today)
- **SV2-G implementation required for this row?** **NO**
- **Note:** —

## G12 — RPUAT-067 (Broadcom N425G)

- **Target MPN:** `BCM957504-N425G`
- **Candidate identifier:** `BCM957504`
- **Observed difference:** TITLE-truncated base part ('BCM957504' vs target 'BCM957504-N425G' — the '-N425G' board-configuration suffix absent from the title)
- **Evidence status:** **INSUFFICIENT_EVIDENCE** — recorded corpus expectation UNCERTAIN
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence NONE) → S2-A `DETERMINISTIC_UNCERTAIN/U4_NO_MPN`
- **V2 (recorded live evaluation):** UNCERTAIN/LOW conflicts=[] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** MEDIUM — Broadcom base parts span several board configurations
- **Existing V2 human-review workflow handles it adequately?** YES — same U4 title route as G10 (today)
- **SV2-G implementation required for this row?** **NO**
- **Note:** —

## G13 — RPUAT-003 (Samsung PM9A3 3.84TB U.2)

- **Target MPN:** `MZ-QL23T800`
- **Candidate identifier:** `mpn:MZ-QL23T800`
- **Observed difference:** formatting only — the recorded page publishes the MPN wrapper-prefixed ('mpn:MZ-QL23T800' meta tag) — 3C's frozen wrapper-cleanup normalizes it to EXACT
- **Evidence status:** **PROVEN_EQUIVALENCE** — the manufacturer reference (REAL-0001) + the page's own structured field after the frozen cleanup
- **V1 (frozen deterministic):** ACCEPTED / EXACT (evidence EXPLICIT_MPN_FIELD) → S2-A `DETERMINISTIC_VERIFIED/V_EXACT`
- **V2 (recorded live evaluation):** not V2-execution-eligible (DETERMINISTIC_VERIFIED/V_EXACT) — the frozen S2-A mapping does not route this shape to V2 today
- **Commercial risk if incorrectly treated as identical:** NONE — deterministic identity (V1 ACCEPTED) — no V2 involvement
- **Existing V2 human-review workflow handles it adequately?** YES — formatting-only differences are the frozen 2A/3C domain (EXACT/NORMALIZED_EXACT); SV2-G must not touch it
- **SV2-G implementation required for this row?** **NO**
- **Note:** negative acceptance test: the wrapper-cleanup behavior is unchanged by any SV2-G mapping change

## G15 — RPUAT-071 (Broadcom 400GbE (OEM configuration part))

- **Target MPN:** `BCM957608-P2200GQF00`
- **Candidate identifier:** `BCM957608-P2200GQF00`
- **Observed difference:** OEM-vs-branded: the vendor publishes the FULL OEM configuration part number (BCM957608-P2200GQF00) in the SKU position with NO MPN field — the 'base part' BCM957608 is never published as identity evidence on the recorded page
- **Evidence status:** **PROVEN_EQUIVALENCE (for the T08 target)** — the recorded page's own identity is the full OEM part number; the vendor-local-vs-manufacturer distinction is recorded in the pilot audit ('ONLY DIRECT candidate' note)
- **V1 (frozen deterministic):** REJECTED / NO_EXPLICIT_MPN_EVIDENCE (evidence SKU_FIELD) → S2-A `DETERMINISTIC_UNCERTAIN/U2_SKU_ONLY`
- **V2 (recorded live evaluation):** UNCERTAIN/MEDIUM conflicts=[] advisory=RECORDED_UNCERTAIN admissible=False
- **Commercial risk if incorrectly treated as identical:** LOW-MEDIUM — SKU evidence is deliberately not identity (frozen 3C); a confirmed same-product via the U2/V2 route is the designed path; the risk of treating SKU-equality as identity is the over-acceptance direction the contract avoids
- **Existing V2 human-review workflow handles it adequately?** YES — U2_SKU_ONLY is V2-execution-eligible TODAY; the recorded evaluation decides (and the human confirms)
- **SV2-G implementation required for this row?** **NO**
- **Note:** if a FUTURE user researches the base part 'BCM957608' and this SKU appears as a candidate, the relation is NM-1-shaped (strict prefix) — also in-shape TODAY

## Summary judgment (evidence-driven)

- **In-shape suffix/revision shapes (NM-1 truncation either direction, NM-2 single substitution) are V2-execution-eligible TODAY** (rows G1/G2 via their explicit-field twin, G3, G7, G8, G9) — no SV2-G coverage is required for them; the recorded evaluations above show what the model actually does on the real evidence.
- **Title-truncated bases (G10-G12) route through the frozen U4 title path TODAY** — discoverable, with the grounded bar keeping title-only same-product proposals below admission; suspected-variant proposals remain admissible. No SV2-G coverage required.
- **The concrete SV2-G gap is the OUT-OF-SHAPE configuration-suffix row G4** (Micron 7500 PRO `…ABYY` vs `…FCYY`: same length, two substituted characters, same recorded manufacturer family, insufficient relationship evidence): excluded from V2 entirely today (C1_INCOMPATIBLE_EXPLICIT_MPN — no ledger row, no review surface). A bounded, named shape set admitting exactly this class (same-length multi-substitution over the manufacturer configuration-token positions within one recorded manufacturer family) — with the carried hard guards (never admit ALWAYS_HARD, never promote identity, NM-1/NM-2 and the C1 default otherwise unchanged, qualification-corpus coverage before any authority change) — is the minimal evidence-driven SV2-G scope. The negative rows G5 (capacity tokens), G6 (cross-family), G13 (formatting) pin what it must NOT change.
- **No universal suffix normalization, no heuristic equivalence registry, no new authority table, no capability framework is proposed** — consistent with the Phase SV2-G spec (the amendment §7) and the PAG-V2 coverage requirement.

## Proposed narrow acceptance cases (for the future SV2-G design review)

1. **Positive (G4 shape):** target `MTFDKCC3T8TGP-1BK1DABYY` vs explicit candidate `MTFDKCC3T8TGP-1BK1DFCYY` — derives the new bounded uncertain substate (name TBD by the SV2-G design) and is V2-execution-eligible; a persisted MATCH + REVISION_OR_SUFFIX classification is admissible as a suspected variant (not same-product) under the unchanged §4.1 rules.
2. **Negative (G5):** `…3T8TGP-…` vs `…1T9TGP-…` (recorded capacity delta) — remains C1_INCOMPATIBLE_EXPLICIT_MPN after the mapping change (capacity is ALWAYS_HARD; the shape set must not admit capacity-token substitutions).
3. **Negative (G6):** `…TGP-1BK1…` vs `…TFR-1BC1…` (recorded family/generation delta) — remains C1.
4. **Negative (G13/G15):** the wrapper-cleanup and case-normalization EXACT/NORMALIZED_EXACT behaviors are byte-unchanged; the recorded manufacturer API also publishes the target part number lowercase — 2A normalization domain.
5. **Guard:** a G4-shaped pair whose recorded candidate evidence carries a capacity/interface/form-factor conflict token never becomes same-product admissible (ALWAYS_HARD refusal at admission, unchanged).
6. **Corpus:** each new shape-set member added to the qualification corpus under the A/B/C/D governance rules (real evidence only where it exists — G4's row is the recorded catalog pair; synthetic members are labeled synthetic).
