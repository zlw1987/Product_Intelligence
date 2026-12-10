# PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream C:
# Inspection of the actual recall bottleneck (analysis of record)

**Scope.** Inspect the exact production prompt 2.0, the model input
builder, the evidence shape, the output validator, the S2-A routing, and
the B1 advisory classification rules; determine what is actually
blocking the 25 expected-recoverable RPUAT evaluations of record
(`tmp_rpuat_comparison.json`); state whether the existing contract
permits a MATCH advisory with sufficient identity evidence but
incomplete commercial evidence; and state whether an experimental
prompt can correct the behavior without changing the output schema or
the authority semantics. No code was changed by this workstream.

**Evidence base.** The 68 RPUAT evaluations of record (prompt 2.0,
pinned `amax/qwen3.8-27b`, temperature 0.0, max_tokens 32,768); the
frozen `SYSTEM_PROMPT_V2` (`product_intelligence/semantic/contract_v2.py`,
canonical digest `c0cc98bd…` of record — re-verified at the starting
SHA); the live main-flow evidence builders
(`product_intelligence/research/semantic_v2.py`); the frozen output
validator (`research/semantic_v2.py::parse_semantic_response_v2` +
`validate_semantic_response_v2`, shared by 2.0 and 2.1); the S2-A
derivation (`research/semantic_authority_v2.py`); the B1 advisory
classification engine (`research/semantic_v2_review_admission.py`); and
the separately versioned Prompt 2.1
(`product_intelligence/semantic/contract_v2_1.py`, APPROVED / FROZEN at
Q3-B5-P1, canonical system-prompt digest `e2949e75…` of record —
re-verified: the current module bytes hash to exactly the approved
digest; the later Q3-B5-P5-R2 commit added only the FU4 binding
constant, no prompt-text change).

---

## C1. Is PACKAGING_QUANTITY required explicitly, inferred, or both?

**Both — and the explicit requirement is in the frozen prompt text.**

Prompt 2.0 contains the instruction (verbatim, `SYSTEM_PROMPT_V2`,
"PHYSICAL PRODUCT vs COMMERCIAL SALES UNIT" section):

> "When the candidate's sales-unit / packaging channel is UNAVAILABLE,
> sales-unit equivalence is UNPROVEN: if the comparison otherwise
> supports MATCH and the sales unit is critical to commercial
> comparability, report PACKAGING_QUANTITY (and/or BUNDLE) in
> missing_critical_attributes and return UNCERTAIN with
> UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES rather than guessing packaging
> equivalence."

The condition "if the sales unit is critical to commercial
comparability" is left to the model's judgment, and the prompt frames
that judgment two ways that push the model toward universal criticality:

1. The TASK section defines the decision as COMMERCIAL SEMANTIC
   EQUIVALENCE — "does the candidate listing represent the same
   **commercially comparable** product as the target" — so a MATCH
   read literally asserts commercial comparability, and the model
   treats an unproven sales unit as disqualifying for the decision it
   was asked to make.
2. PACKAGING_QUANTITY is listed in the ALWAYS HARD conflict classes and
   the prompt's packaging rules ("The same underlying physical product
   sold with a different pack quantity … is NOT pricing-comparable as
   the same sales unit"), so the model infers PACKAGING_QUANTITY to be
   **universally** decision-critical.

The recorded model behavior confirms the double mechanism: `PACKAGING_QUANTITY`
appears in `missing_critical_attributes` on **37 of 68** evaluated
cases — including **every** exact-identifier case where the model
itself recorded agreement on the identity dimensions:

| case | substate | recorded matched attributes | recorded missing | reason |
| --- | --- | --- | --- | --- |
| RPUAT-007 | U1 (exact MPN in title) | BRAND, PRODUCT_FAMILY, CAPACITY, INTERFACE | PACKAGING_QUANTITY | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |
| RPUAT-020 | U1 (exact MPN in title) | BRAND, PRODUCT_FAMILY, CAPACITY, INTERFACE, FORM_FACTOR, PRODUCT_ROLE, REVISION_OR_SUFFIX | PACKAGING_QUANTITY | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |
| RPUAT-047 | U1 (exact MPN in title) | BRAND, PRODUCT_FAMILY, CAPACITY, INTERFACE, FORM_FACTOR, PRODUCT_ROLE, REVISION_OR_SUFFIX | PACKAGING_QUANTITY | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |
| RPUAT-054 | U1 (exact Intel ordering code in title) | BRAND, PRODUCT_FAMILY, PRODUCT_ROLE, REVISION_OR_SUFFIX | PACKAGING_QUANTITY | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |
| RPUAT-064 | U1 (exact MPN in title) | BRAND, CAPACITY, INTERFACE, FORM_FACTOR, PRODUCT_ROLE, REVISION_OR_SUFFIX | PACKAGING_QUANTITY | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |
| RPUAT-001 | U2 (exact MPN in title + vendor SKU) | PRODUCT_FAMILY, CAPACITY, BRAND, INTERFACE, PRODUCT_ROLE | FORM_FACTOR, PACKAGING_QUANTITY, BUNDLE | UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES |

The remaining 4 expected-recoverable abstentions (RPUAT-013/021/046/051/056
are the U5 near-miss rows — see C5) abstained with
`UNCERTAIN_IDENTIFIER_RELATION` (the suffix question), several also
listing PACKAGING_QUANTITY.

**Packaging absence vs packaging conflict — preserved distinction.**
The recorded evidence separates the two cleanly, and the model handled
the **conflict** side correctly on every recorded explicit packaging
cue (title raw text):

* explicit cues → NO_MATCH with the packaging/bundle class, as the
  contract requires: RPUAT-016 ("…- Pack of …" → NO_MATCH/MEDIUM
  `PACKAGING_QUANTITY`), RPUAT-018 ("… x2 pack" → NO_MATCH/HIGH),
  RPUAT-028 ("SSD kit with …" → NO_MATCH/HIGH `BUNDLE`), RPUAT-031
  ("Quantity 10" → NO_MATCH/MEDIUM), RPUAT-034 ("upgrade kit
  including …" → NO_MATCH/HIGH `BUNDLE`), RPUAT-035 ("4 pack" →
  NO_MATCH/MEDIUM). 6/6 correct.
* absent channel (UNAVAILABLE by construction, no cue) → the 37
  UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES abstentions.

The defect is therefore NOT the model's conflict discrimination. It is
the model treating **absence** of the sales-unit channel as a blocking
critical gap on cases where the identity evidence is otherwise
complete. This is the Q3-B2 primary-recall diagnosis (11/11
expected-MATCH abstained on the qualification corpus) confirmed on
real product evidence.

## C2. Which missing dimensions are material to product identity?

Under the frozen contracts, identity materiality is defined by:

* the S2-A derived state (U1–U5): for **U1** (exact requested MPN as a
  title token without compatibility/reference/SEO wording) and **U2**
  (SKU the deterministic layer records as identical to the target),
  the identifier relationship is the ground — **no product dimension is
  decision-critical** once the identifier is established and no
  published conflict exists.
* for **U4** (no usable candidate identifier): the request-conveyed
  hard identity dimensions (PRODUCT_FAMILY, GENERATION, CAPACITY,
  INTERFACE, FORM_FACTOR, PRODUCT_ROLE, ACCESSORY_RELATION) are
  decision-critical only when unpinned on the candidate side (the
  distinctive-alignment semantics adopted in the approved Prompt 2.1
  design; the 2.0 prompt leaves this to the model's judgment).
* for **U5** (near-miss complete part number): the unproven difference
  itself is what may carry the identity question — no dimension list
  substitutes for establishing the relationship (2.1: only
  MANUFACTURER_RELATION_AUTHORITY establishes it).

In the 25 expected-recoverable evaluated cases:

* 15 cases carry an **established identifier ground** (U1 exact
  title-token MPN ×12: 007/011/020/038/047/054/059/064/065/068/069/073;
  U2 SKU-equal-with-title-MPN ×3: 001/071/072 — plus U2 SKU-equal 002/005
  whose titles carry the family; all 17 SAME_PRODUCT rows). For these,
  no identity dimension is actually missing in the decision-relevant
  sense: the model recorded the agreements itself (see C1 table) and
  the frozen 3C layer established the identifier relationship.
* 8 VARIANT_SUSPECTED rows: 5 U5 near-miss (013/021/046/051/056 — the
  identifier difference is UNPROVEN by design) + 3 U4 base-number-in-
  title (012/030/039 — the suffix/revision relationship is unproven on
  the supplied evidence).

## C3. Which missing dimensions concern commercial-price eligibility
## rather than product identity?

* **PACKAGING_QUANTITY / BUNDLE** — the sales-unit question. The
  contract's own terms: prompt 2.0 labels the section "PHYSICAL PRODUCT
  vs COMMERCIAL SALES UNIT"; CONDITION is explicitly "PRICE DIMENSION
  ONLY (never an identity conflict)" in both prompts; the B2-B
  implementation pin: "Unknown packaging alone does not invalidate
  otherwise admissible identity review and **never creates
  unsupported per-unit pricing**."
* **CONDITION** — price-eligibility only (both prompts).
* **price / currency / availability** — commercial context only
  ("Commercial evidence is NEVER identity evidence" — both prompts).

So the ONLY missing dimensions the model named that concern commercial
price eligibility are exactly PACKAGING_QUANTITY, BUNDLE and (once)
CONDITION — and the model was using them to block an **identity**
proposal. That is the conflation the recovery experiment must test.

## C4. Does the existing contract already permit a MATCH advisory with
sufficient identity evidence but incomplete commercial evidence?

**Yes — at every layer below the prompt text. The prompt text is the
only component that forbids it.**

1. **B1 advisory classification** (`semantic_v2_review_admission.py`,
   contract `v2-review-admission/1` §4.1/§4.2): a recorded MATCH with
   no ALWAYS_HARD and no REVIEWABLE conflict class is
   `V2_ADVISORY_SAME_PRODUCT` for U1/U2/U3/U5 provenance with **no
   sales-unit condition**; for U4 the grounded-evidence bar (g1)/(g2)
   applies to the *product* channels (specification text / structured
   facts / reviewed context, and per-attribute grounding) — and the
   packaging channel is handled exactly as the contract intends for
   absence: an UNAVAILABLE sales-unit channel "does NOT establish a
   matched packaging or bundle observation" (B1-FU1 F3), i.e. a MATCH
   that *omits* packaging from its attribute lists (rather than
   claiming it) is admissible; a MATCH that *claims* packaging
   agreement over an UNAVAILABLE channel fails closed at (g2) — the
   fail-safe works in the safe direction.
2. **Price authority** (B2-B / B2-B-FU1 of record): a confirmed
   same-product candidate contributes to the Reviewed Price **only
   when commercially eligible** — the recorded S1 rendering of record
   is the contract's own expression: "Confirmed — not price-eligible
   for the Reviewed Price: condition not stated"; variants never
   contribute. Incomplete commercial evidence therefore delays price
   eligibility; it does not (and must not) void the identity proposal.
3. **The separately versioned Prompt 2.1** (APPROVED / FROZEN at
   Q3-B5-P1, built from exactly this Q3-B2 diagnosis): "MISSING SALES
   UNIT, NON-CRITICAL … the sales-unit gap does not block a MATCH that
   the identifier relationship and the distinctive-alignment product
   evidence otherwise support" — while preserving "ABSOLUTE RULE —
   PUBLISHED INCOMPATIBLE PACKAGING IS A HARD CONFLICT" (NO_MATCH) and
   the "WHAT A MATCH ASSERTS, PRECISELY" semantics (a MATCH with an
   UNPROVEN sales unit "does NOT assert price comparability … the
   price-comparability question remains OPEN for human or reviewed
   confirmation"). Its U5/MISSING-SALES-UNIT-CRITICAL clause keeps the
   near-miss abstention where the unproven difference itself may carry
   the sales-unit question (the conservative U5 design intent).
4. **Authority tiers** (frozen): a MATCH at any prompt version remains
   advisory; deterministic identity and hard conflicts are untouched
   ("your MATCH at any resolution is advisory commercial equivalence,
   not verified identity" — 2.1).

**Contract-conflict check (mandated by the task):** the existing frozen
contract does NOT expressly prohibit the intended advisory behavior.
The only frozen component whose *text* mandates the abstention is the
frozen Prompt 2.0 system prompt (C1). The contract's own separately
versioned successor (Prompt 2.1) is the approved correction and is the
natural Experiment B identity — no validator bypass, no output-schema
change (2.1 reuses the identical seven strict keys, the 17 reason
codes, the 12 dimensions, and the same conflict classes; the parser is
shared and unchanged), no new decisions / conflict classes / authority
tiers, and no amendment is required. (Had 2.1 not existed, the minimal
amendment would have been exactly its "MISSING SALES UNIT,
NON-CRITICAL/CRITICAL" split + "WHAT A MATCH ASSERTS, PRECISELY" —
which is the approved 2.1 design of record, `docs/PRODUCT_INTEL_
SEMANTIC_V2_PROMPT_2_1_DESIGN_Q3B3_FU2.md`.)

## C5. Per-class inspection of the recorded bottleneck cases

* **Exact-MPN-in-title (U1):** 12 evaluated (007/011/020/038/047/054/
  059/064/065/068/069/073) — all abstained; 11 on
  UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES (PACKAGING_QUANTITY listed;
  identity agreements recorded by the model itself); 073 is the
  recorded conflicting-description row (the T09 request description
  records "Nytro 5350H" against the 5050-family MPN — the expected
  label SAME_PRODUCT stands per the manifest; the published family
  contradiction is a decision input under the contract's
  contradiction rule, so 073 is expected to stay non-MATCH under any
  faithful prompt — a recorded-label case, not a recall failure).
* **Exact-SKU (U2):** 5 evaluated (001/002/005/071/072 — 002/005
  SKU-equal-to-target; 001/071/072 SKU-equal plus exact title MPN) —
  all abstained on PACKAGING_QUANTITY (001 also FORM_FACTOR/BUNDLE —
  the title does not publish the U.2 form factor; the identifier
  ground is the title token, per the contract's own U1/U2
  relationship rules).
* **Suffix / near-miss (U5 NM-2):** 5 evaluated (013/021/046/051/056) —
  all abstained on UNCERTAIN_IDENTIFIER_RELATION; this is the contract
  design: a complete different published part number is not
  automatically equivalent; without MANUFACTURER_RELATION_AUTHORITY in
  the supplied input (the RPUAT evidence carries none — the
  manufacturer catalog recorded the sibling but no authority
  relationship) the safe output is UNCERTAIN. Prompt 2.1 preserves
  this by design (MISSING SALES UNIT, CRITICAL / U5 rule). These rows
  are NOT expected to flip under a faithful experimental prompt; their
  expected label VARIANT_SUSPECTED would require the model to assert
  the relationship the contract says is unproven.
* **U4 variant (base number in title):** 3 evaluated (012/030/039) —
  abstained (UNCERTAIN_IDENTIFIER_RELATION /
  UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES with REVISION_OR_SUFFIX
  missing). Under the 2.1 semantics these are description-resolution
  cases where the published base-number difference is a reviewable
  conflict: a MATCH carrying REVISION_OR_SUFFIX would be admitted as
  VARIANT_SUSPECTED by B1 (no grounded bar for variants); whether the
  model asserts it is the experimental question.
* **Bundle / accessory hard negatives:** all recorded explicit cases
  returned the contract-required NO_MATCH (014/015/024/025/027/029/
  032/036/037 accessory; 016/018/028/031/034/035 packaging/bundle) —
  15/15 correct. The experimental prompt must not move these
  (preserved in both 2.0 and 2.1 as hard conflicts).
* **Genuinely ambiguous:** 10 evaluated (017/022/043/049/050/060/062/
  066/067/074) — all answered UNCERTAIN (grounded abstention; correct
  under the expected labels). The experimental prompt must keep these
  UNCERTAIN (2.1: insufficient identity evidence stays UNCERTAIN).
* **Expected-different abstainers (the separate discrimination
  category):** 4 evaluated (023/040/041/061 — the recorded
  conflicting-wording rows) answered UNCERTAIN instead of NO_MATCH.
  Conservative direction; counted separately from the 25
  expected-recoverable (Workstream B2 correction of record).

## C6. Determination

1. PACKAGING_QUANTITY is required explicitly by the frozen Prompt 2.0
   text and inferred as universally critical by the model — both
   mechanisms, with the prompt text as the root cause.
2. No identity dimension is actually missing on the 17
   expected-SAME_PRODUCT rows: the identifier ground is established by
   the frozen 3C layer (U1 title token / U2 SKU equality) and the
   model itself recorded the identity agreements.
3. PACKAGING_QUANTITY / BUNDLE / CONDITION / price / availability are
   commercial-price-eligibility dimensions; the contract already
   separates them from identity (CONDITION "never an identity
   conflict"; B2-B pin "unknown packaging alone does not invalidate
   otherwise admissible identity review and never creates unsupported
   per-unit pricing"; S1 rendering "not price-eligible … condition not
   stated").
4. The existing contract (B1 admission + B2-B price authority + the
   separately versioned Prompt 2.1) ALREADY PERMITS a MATCH advisory
   with sufficient identity evidence and incomplete commercial
   evidence; no amendment is required and no validator is bypassed.
   The frozen Prompt 2.0 text is the sole blocking component, and its
   approved separately versioned successor (2.1) is the experimental
   candidate of record (identity "2.1"; not qualified; not registered;
   frozen 2.0 byte-untouched).
5. Expected recall profile under a faithful experimental prompt
   (hypothesis to be measured, not claimed): U1/U2 exact-identifier
   SAME_PRODUCT rows flip to MATCH (admitted SAME_PRODUCT by B1); U5
   near-miss rows stay UNCERTAIN by design; U4 variant rows may flip
   to MATCH+REVISION_OR_SUFFIX (admitted VARIANT_SUSPECTED) or stay
   UNCERTAIN; all hard-conflict / ambiguous rows are unchanged.
