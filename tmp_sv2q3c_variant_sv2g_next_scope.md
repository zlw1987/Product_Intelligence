# Variant Recall / SV2-G — Recommended Next-Scope (of record)

**Task:** PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS (Workstream F)
**Mandate:** variant recovery remains 0/8 under the accepted RECALL-RECOVERY
experiment (development evidence); no new variant authority mechanism is
implemented in this task; this document inspects the frozen Prompt 2.1 U5
abstention contract and the RPUAT SV2-G gap matrix of record
(`tmp_rpuat_gap_matrix.md` / `.json`, 14 rows) and recommends the narrow,
evidence-backed implementation scope for the NEXT combined Variant Recall /
SV2-G task. PENDING CHATGPT INDEPENDENT REVIEW (scoping input, authorizes
nothing).

## 1. The five-bucket classification of the 8 expected-variant rows

The 8 expected-VARIANT_SUSPECTED rows of record (RPUAT-012 / 013 / 021 /
030 / 039 / 046 / 051 / 056) all abstained under frozen Prompt 2.1 (0/8).
Classified exactly as the task mandates:

### (a) Cases where UNCERTAIN is the CORRECT safe model outcome
* **RPUAT-012 / 030 / 039** (T02, Samsung PM9A3 M.2 960GB —
  `MZ1L2960HCJR` / `PM9A3 MZ1L2960HCJR 960GB` / `PM9A3 960GB M.2 NVMe
  MZ1L2960HCJR` against target `MZ1L2960HCJR-00A07`): the identifier arrives
  in TITLE evidence only (no explicit MPN field — the recorded 3C result is
  NO_EXPLICIT_MPN_EVIDENCE → **U4_NO_MPN**, V2-eligible by the frozen route).
  The requested `-00A07` suffix/revision is not established on any recorded
  source (gap matrix G10: "the -00A07 suffix/revision is not established");
  the base MPN spans multiple densities/configurations, so the candidate
  pins no complete identifier relationship. The model's recorded missing
  dimensions (INTERFACE / FORM_FACTOR / PRODUCT_ROLE — G10..G12 rows) are
  genuinely unpinned. **UNCERTAIN is the designed safe output** (2.1 U4:
  under-pinned request-conveyed dimensions; a same-product proposal
  additionally fails the frozen grounded-evidence bar on title-only evidence
  by design — title evidence is non-authoritative). No variant advisory is
  groundable here (there is no established identifier relationship to
  classify as revision/suffix).
* **RPUAT-051** (T04, `MTFDKCC3T8TGP-1BK1JABYY` vs target
  `…DABYY` — the recorded Micron 7500 PRO catalog sibling, gap row G3): the
  2.1 U5 contract requires MANUFACTURER_RELATION_AUTHORITY to establish
  equivalence for a complete different published part number; the recorded
  catalog lists the two parts as SEPARATE orderable entries with a recorded
  performance delta (7000 vs 6800 MB/s) — no recorded source explicitly
  establishes the relationship as "variant" for advisory purposes. The
  model's recorded UNCERTAIN/MEDIUM (PACKAGING_QUANTITY missing — the
  MISSING SALES UNIT, CRITICAL rule operating by design over the UNAVAILABLE
  sales-unit channel) is the correct safe outcome today.

### (b) Cases where an evidence-supported VARIANT advisory would be USEFUL
* **RPUAT-051** (again — the strongest recorded evidence of the eight): the
  manufacturer catalog IS a recorded in-repository authoritative source that
  establishes the two parts are the same family / capacity / interface with
  a bounded, recorded performance difference — exactly the review-discovery
  shape a suspected-variant candidate exists for. A reviewer researching
  `…DABYY` would benefit from seeing `…JABYY` surfaced as
  V2_ADVISORY_VARIANT_SUSPECTED (display-only, never priced — the existing
  variant partition + firewall already enforce that).
* **RPUAT-056** (T05, `PK8071305072901` vs target `PK8071305072902` — gap
  row G8): REAL-0003 records that "the ordering code identifies the tray
  packaging specifically" — the trailing-digit difference is a
  commercial/options (packaging) question, NOT an identity question, per the
  recorded grounding. The gap matrix's own note: "the variant/confirm
  workflow is the right surface." An evidence-supported variant advisory (or
  at minimum reviewer visibility of the packaging-class difference) is
  useful.
* **RPUAT-013 / 021 / 046** (the synthetic revision rows — `MZ1L2960HCJR-
  00A08` / `-00A06` against `-00A07`, and `MTFDKCC3T8TFR-1BC1ZABYX` against
  `-ZABYY`; gap rows G7 / G9): the recorded corpus critical_reason is
  "conflicting revision" (013) / the conservative recorded corpus expected
  decision is NO_MATCH for all three. A MATCH + REVISION_OR_SUFFIX outcome
  (→ V2_ADVISORY_VARIANT_SUSPECTED) is the CONTRACT'S designed surface for
  exactly this shape — useful as review discovery — BUT only with a
  governance decision (Section 2, S2): the recorded corpus expectations
  stay the safety reference and are NOT altered to make recall appear
  successful (mandate).

### (c) Cases where the current contract DELIBERATELY PROHIBITS admission
* **All eight rows, for SAME-PRODUCT admission:**
  * 2.1 U5: a complete different published part number BLOCKS the
    distinctive-alignment test; equivalence is established ONLY by
    MANUFACTURER_RELATION_AUTHORITY explicitly establishing the specific
    relationship — customer-retrieval relations and manufacturer product
    context never establish it. None of the eight rows carries
    MANUFACTURER_RELATION_AUTHORITY of record.
  * 2.1 MISSING SALES UNIT, CRITICAL: where the unproven identifier
    difference may itself carry the sales-unit / packaging / revision
    question and the sales-unit channel is UNAVAILABLE (the frozen
    main-flow evidence shape — verified persisted: `recorded_channel_state
    = UNAVAILABLE`, FU3 `SalesUnitAuthorityV2 = UNPROVEN` on every
    exercised row of record), MATCH is blocked with UNCERTAIN naming
    PACKAGING_QUANTITY — the model recorded exactly this on RPUAT-013 /
    021 / 046 / 051 / 056 (5/8).
  * RPUAT-012 / 030 / 039 (U4, title-only): the frozen grounded-evidence bar
    (g1) refuses same-product admission on title-only evidence by design
    (gap matrix G10 note; the B1 engine of record).
* **For VARIANT admission:** the contract permits MATCH + REVIEWABLE
  conflict class → V2_ADVISORY_VARIANT_SUSPECTED — but a MATCH on a U5 row
  without MANUFACTURER_RELATION_AUTHORITY is precisely what the U5 rule
  forbids (Section (c) first bullet); and the FU3 firewall + variant
  partition keep any admitted variant display-only (never same-product
  arithmetic, never a quote row, never a Working Quote contribution).

### (d) Cases where SV2-G execution eligibility is MISSING
The out-of-shape C1 class — **not among the eight expected-variant rows**,
but the concrete SV2-G gap of record (the accepted experiment recorded them
NOT_ELIGIBLE, zero calls):
* **RPUAT-052** (gap row G4 — `…DABYY` vs `…DFCYY`: same length, TWO
  substituted characters in the configuration tail, same recorded
  manufacturer family, INSUFFICIENT_EVIDENCE): expected
  AMBIGUOUS_INSUFFICIENT; today `C1_INCOMPATIBLE_EXPLICIT_MPN` — no V2
  execution eligibility, no ledger row, no review surface. THE single SV2-G
  row of the gap matrix.
* **RPUAT-053** (gap row G5 — capacity tokens 3T8 vs 1T9, recorded 1920GB vs
  3840GB): expected DIFFERENT_PRODUCT; C1 is the CORRECT safe behavior —
  negative pin (any SV2-G shape set must keep capacity-token substitutions
  C1).
* **RPUAT-048** (gap row G6 — 7450 PRO TFR/1BC1 vs 7500 PRO TGP/1BK1,
  cross-family): expected DIFFERENT_PRODUCT; C1 is correct — negative pin
  (cross-family pairs stay C1 regardless of suffix similarity).

### (e) Cases where evidence is INSUFFICIENT to establish any variant
relationship
* **RPUAT-013 / 021**: no recording establishes what `-00A08` / `-00A06`
  denote (synthetic rows; the recorded corpus critical_reason is
  "conflicting revision" — a label of the difference, not a relationship
  authority).
* **RPUAT-046**: no recording establishes the `ZABYX` part (the corpus
  records NO_MATCH as the conservative expectation).
* **RPUAT-056**: no recording establishes what `…901` is (the tray-class
  grounding of the ordering code exists; the specific part does not).
* **RPUAT-012 / 030 / 039**: the `-00A07` suffix/revision is not established
  (base spans densities/configurations).
* **RPUAT-051**: the relationship exists as "two separate catalog entries
  with a recorded performance delta" — INSUFFICIENT for the 2.1 contract's
  MANUFACTURER_RELATION_AUTHORITY bar (it proves difference, not the
  specific advisory relationship), though it is the most evidence-backed
  variant shape of the eight.

## 2. Recommended narrow implementation scope for the next task

**S1 — the SV2-G G4 shape set (the one evidence-driven implementation row).**
Scope exactly the gap matrix's proposed narrow acceptance cases (1–6): a
named, bounded additional DETERMINISTIC shape set admitting EXACTLY the
G4 class — same-length multi-substitution (≥ 2 substituted characters)
confined to the manufacturer's own configuration-token positions, WITHIN
one recorded manufacturer family (the recorded `…DABYY` ↔ `…DFCYY`
catalog shape) — deriving a new bounded uncertain substate (name TBD by the
SV2-G design) that is V2-execution-eligible; the persisted
MATCH + REVISION_OR_SUFFIX classification admissible as suspected variant
under the unchanged §4.1 rules. Carried hard guards (unchanged): never
admit an ALWAYS_HARD conflict (G5 capacity-token pin stays C1); never
promote identity (reviewer-surface only; NM-1 / NM-2 and the C1 default
otherwise unchanged; G6 cross-family pin stays C1); wrapper / formatting
behavior is the 2A / 3C domain and is byte-unchanged (G13 pin); the frozen
NM-2 ceiling rule (advisory only) stands. Qualification-corpus coverage of
the new shape members (G4's row is the recorded catalog pair; synthetic
members labeled synthetic) under the existing A/B/C/D label-governance
rules BEFORE any authority change. NO universal suffix normalization, NO
heuristic equivalence registry, NO new authority table, NO capability
framework (the gap matrix's summary judgment, preserved).

**S2 — the U5 variant-advisory recall question (governance + bounded prompt
scoping; NOT suffix matching).** Two separately gated sub-decisions for
ChatGPT (neither implementable under this task's boundaries):
* **S2a (authority governance):** whether the recorded manufacturer-catalog
  pair (`…JABYY` / `…DABYY`, 7500 PRO 3840GB U.3, recorded performance
  delta) carries MANUFACTURER_RELATION_AUTHORITY sufficient for the 2.1 U5
  rule's variant-admission path (a reviewed authoritative source
  explicitly establishing the specific relationship). If granted, the
  in-shape U5 row becomes eligible for MATCH + REVISION_OR_SUFFIX →
  V2_ADVISORY_VARIANT_SUSPECTED with NO contract change (the U5 rule, the
  B1 variant partition, and the FU3 price firewall already exist and
  enforce display-only). This is a label/authority-governance act under
  the existing rules — not an implementation act, and not "suffix
  matching."
* **S2b (bounded prompt revision, 2.1-rr2 class):** the model's recorded
  behavior on the in-shape U5 rows is UNCERTAIN-with-PACKAGING_QUANTITY
  (the MISSING SALES UNIT, CRITICAL rule over the UNAVAILABLE channel) —
  contract-correct, but it forecloses the useful REVISION_OR_SUFFIX
  advisory on the evidence-backed rows (051 / 056). Whether a bounded
  revision may teach the model to carry the recorded
  REVISION_OR_SUFFIX conflict into the UNCERTAIN output (useful advisory
  metadata; no decision change) is a prompt-revision scoping decision for
  ChatGPT — explicitly NOT authorized in this task, and the frozen 2.1
  module stays byte-untouched.
* **S2 constraint (mandate):** the recorded corpus expectations
  (NO_MATCH on the synthetic revision rows; the conservative recorded
  labels) are NOT altered to make variant recall appear successful; the
  variant advisory remains display-only, never priced, never same-product.

**S3 — hold (no work recommended):** RPUAT-012 / 030 / 039 (UNCERTAIN is
correct — U4 under-pinned, title-only, no groundable relationship);
RPUAT-013 / 021 / 046 (insufficient evidence; the recorded labels stand as
the safety reference — revisit only if S2 governance produces
relationship authority); RPUAT-053 / 048 (C1 is the correct behavior —
negative pins); RPUAT-003-class wrapper/formatting rows (2A / 3C domain —
unchanged).

## 3. What this scope deliberately does NOT do

* No new variant authority mechanism / table / registry (mandated: not in
  this task; the next task's S1 is a DETERMINISTIC shape-set change with
  carried guards, S2a is a governance act over the existing authority
  rule).
* No broadening of suffix matching beyond the concrete evidence-backed
  shape requirements (only the recorded G4 same-length multi-substitution
  configuration-tail shape, within one recorded family).
* No qualification-label changes (the recorded corpus expectations and the
  RPUAT expected labels stay the safety reference).
* No same-product admission expansion; no variant price authority (the FU3
  firewall + variant partition stand); no SV2-F UI work (the existing
  review surface is the designated variant surface per gap matrix G8).
