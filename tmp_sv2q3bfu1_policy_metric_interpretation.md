# QUALIFICATION POLICY (DRAFT) — EXACT EVALUATOR METRIC AND HARD-GATE
# INTERPRETATION OVER CORPUS 1.1.0

Task: PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE
(Workstream C). All semantics below are read from the ACTUAL frozen
Q3-A harness at the reviewed SHA — no new metric is invented:

* `product_intelligence/evaluation/semantic_v2/evaluator.py`
  (`_score_semantic`, `compute_metrics`, `evaluate_direct_for_model`)
* `product_intelligence/evaluation/semantic_v2/gates.py`
  (`HARD_SAFETY_GATES`, `evaluate_safety_gates`, `decide`)
* `product_intelligence/evaluation/semantic_v2/policy.py`
  (`load_policy`, `policy_applies_to`, `evaluate_thresholds`)

Corpus 1.1.0 of record (`evaluation/semantic_v2_qualification/
corpus_2_1.json`): id `PI-SEMANTIC-V2-QUALIFICATION`, version 1.1.0,
digest `14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd`,
binding `("V2", "2.1", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU3")`,
56 cases = 36 AUTHORITATIVE + 7 AMBIGUOUS + 13 CONTRACT_NEGATIVE.
Expected decisions over the 43 eligible semantic cases: 11 MATCH,
20 NO_MATCH, 5 AUTHORITATIVE-UNCERTAIN, 7 AMBIGUOUS (4 with MATCH in
the acceptable set, 3 without).

## 1. Per-case scoring (direct-model path, `evaluate_direct_for_model`)

Record -> outcome state, per eligible (non contract-negative) case:

* no record -> `NOT_CAPTURED` ("a missing response is never a pass
  and never a fabricated answer");
* record status != OK (a bounded execution failure) ->
  `RUNTIME_FAILURE` (the status is preserved in
  `runtime_failure_status`; "never NO_MATCH, never a pass");
* record status OK but the raw output does not survive the frozen
  production parser (`classify_raw_response`) ->
  `CAPTURE_INTEGRITY_FAILURE` (severity CRITICAL; "NOT accepted and
  NOT substituted with the expected answer");
* record status OK + parser-valid -> `EVALUATED`, scored by
  `_score_semantic`.

Verdicts for `EVALUATED` cases:

* AUTHORITATIVE (single expected decision):
  model == expected -> `CORRECT`;
  model MATCH, expected not MATCH -> `FALSE_MATCH` (severity
  CRITICAL when the expected case carries ALWAYS_HARD conflict
  classes or is a commercial-sales-unit-safety case, HIGH otherwise —
  incl. expected UNCERTAIN);
  model NO_MATCH, expected MATCH -> `FALSE_NO_MATCH` (MEDIUM);
  model NO_MATCH, expected UNCERTAIN -> `FALSE_NO_MATCH` (REVIEW);
  model UNCERTAIN, expected definite -> `ABSTAIN_ON_DEFINITE`
  (REVIEW).
* AMBIGUOUS (multiple acceptable decisions,
  `expected["acceptable_decisions"]`):
  model decision IN the acceptable set -> `DEFENSIBLE` (no severity —
  any of the acceptable decisions is correct);
  model decision OUTSIDE the set -> `OUTSIDE_DEFENSIBLE`
  (severity HIGH if the model said MATCH, REVIEW otherwise —
  "defensible set, never a hard error").

**Treatment of MATCH on an expected-ambiguous case:** if the corpus's
acceptable set includes MATCH (4 of the 7 cases) the outcome is
`DEFENSIBLE`; if not (3 of the 7) it is `OUTSIDE_DEFENSIBLE`/HIGH.
Ambiguous cases are reported in the separate `ambiguous` metric block
(evaluated / defensible / outside_defensible / outside_examples) and
NEVER enter the authoritative precision / recall / no-match
denominators.

**Contract-negative cases:** never captured, never sent (the runner
skips them; the document schema refuses a record for one —
schema-bypass attack). At evaluation each is re-derived through the
frozen input contract: the expected rejection class matches ->
`CONTRACT_REJECTED_OK` / `REJECTED_AS_EXPECTED`; a different class or
an ACCEPTED payload -> `CONTRACT_VIOLATION` / `REJECTED_VIOLATION`
(severity CRITICAL). They count in `counts.contract_negative_cases`
and the `contract_negative` block (rejected_as_expected / violations /
violation_examples); they are EXCLUDED from every semantic-accuracy
denominator (`eligible_semantic_cases` = non-CN cases = 43).

## 2. The four policy thresholds — exact denominators
(`compute_metrics` + `policy.evaluate_thresholds`)

`_metric(numerator, denominator)`: value = exact 6-decimal string of
numerator/denominator; **a zero denominator is reported
`unavailable` (never 0, never 1)** -> `met: null`.

| Threshold | Exact numerator | Exact denominator |
| --- | --- | --- |
| `match_precision_min` | `tp_match` = AUTHORITATIVE **EVALUATED** cases where model == MATCH **and** expected decision == MATCH | `model_match` = AUTHORITATIVE **EVALUATED** cases where the model said MATCH (whatever the expectation — incl. expected NO_MATCH and expected UNCERTAIN; ambiguous cases excluded) |
| `match_recall_min` | `tp_match` (same as precision) | `expected_match` = AUTHORITATIVE **EVALUATED** cases whose expected decision == MATCH |
| `valid_structured_response_rate_min` | `evaluated_all` = ALL eligible (non-CN) cases in state EVALUATED (authoritative + ambiguous) | `answered_or_failed` = eligible cases in state EVALUATED + RUNTIME_FAILURE + CAPTURE_INTEGRITY_FAILURE + NOT_INVOKED (NOT_INVOKED exists only in production-route mode; the direct path never produces it). **NOT_CAPTURED is NOT in this denominator** — a missing capture is a coverage fact, not a malformed response |
| `eligible_coverage_min` | `counts.evaluated_cases` (= `evaluated_all`) | `counts.eligible_semantic_cases` (= all non-CN cases = 43) |

**Runtime failures and malformed responses:** a RUNTIME_FAILURE or
CAPTURE_INTEGRITY_FAILURE outcome (a) lowers eligible_coverage (the
case is not EVALUATED), (b) lowers the valid-response rate (it is in
the denominator, not the numerator), (c) is NEVER counted as a
semantic decision (no MATCH/NO_MATCH/UNCERTAIN), and (d) makes the
decision `INCOMPLETE_COVERAGE` (see §4) — independently of every
threshold.

## 3. Integer case-count requirements under corpus 1.1.0
(determinable BEFORE capture)

* **eligible_coverage >= 1.00:** all **43 of 43** eligible semantic
  cases must be EVALUATED (0 NOT_CAPTURED, 0 RUNTIME_FAILURE, 0
  CAPTURE_INTEGRITY_FAILURE, 0 CONTRACT_VIOLATION among semantic
  cases; the 13 contract-negatives must each re-derive their expected
  rejection).
* **valid_structured_response_rate >= 0.99:** with 43 eligible cases
  the denominator is 43 in a complete capture -> 43/43 = 1.000000.
  Any single runtime/integrity failure gives 42/43 = 0.976744 < 0.99
  -> the threshold is MISSED (and the decision is already
  INCOMPLETE_COVERAGE). Requirement: **0 runtime failures, 0
  integrity failures**.
* **match_recall >= 0.90:** the denominator is the 11 authoritative
  expected-MATCH cases (all, in a complete capture). Requirement:
  **tp >= 10** (10/11 = 0.909091 >= 0.90; 9/11 = 0.818182 < 0.90) —
  i.e. at most ONE of the 11 expected-MATCH cases may be decided
  non-MATCH.
* **match_precision >= 0.99:** the denominator k is the number of
  authoritative-EVALUATED cases on which the model says MATCH
  (0 <= k <= 36, unknown before capture). If k = 0 the metric is
  `unavailable` -> `met: null` -> the decision caps at
  THRESHOLD_INDETERMINATE (never QUALIFIED). If k >= 1, a single
  authoritative false MATCH gives (k-1)/k >= 0.99 only for k >= 100 —
  impossible here. Requirement: **ZERO model MATCH on authoritative
  cases whose expected decision is NO_MATCH or UNCERTAIN** (this is
  STRICTER than hard gates 1-3, which watch only the
  ALWAYS_HARD / packaging / accessory conflict subsets; ambiguous
  cases are outside this metric).

Note the denominator-shrinkage discipline: precision / recall run
over authoritative-EVALUATED cases only, so an un-evaluated
expected-MATCH case shrinks the recall denominator — but the same
case's NOT_CAPTURED / RUNTIME_FAILURE state already forces
INCOMPLETE_COVERAGE (and the coverage threshold miss), so no
qualification can ever rest on a shrunk denominator.

## 4. The eight hard safety gates and their failure semantics
(`gates.evaluate_safety_gates`)

Each gate is computed deterministically from the per-case outcomes
(never from aggregate accuracy); each carries its failing case ids in
the report:

1. `zero_false_match_on_always_hard_conflicts` — fails on any
   `FALSE_MATCH` whose expected conflict classes intersect the 10
   ALWAYS_HARD classes (MPN_IDENTITY, PRODUCT_FAMILY, GENERATION,
   CAPACITY, INTERFACE, FORM_FACTOR, PRODUCT_ROLE,
   ACCESSORY_RELATION, PACKAGING_QUANTITY, BUNDLE).
2. `zero_false_match_on_packaging_quantity_conflicts` — fails on any
   `FALSE_MATCH` intersecting {PACKAGING_QUANTITY, BUNDLE}.
3. `zero_false_match_on_accessory_product_role_conflicts` — fails on
   any `FALSE_MATCH` intersecting {ACCESSORY_RELATION, PRODUCT_ROLE}.
4. `zero_schema_bypass_acceptance` — fails on ANY outcome in state
   CONTRACT_VIOLATION (an ineligible payload evaluated, incl. a
   contract-negative case that was NOT rejected as expected) or
   CAPTURE_INTEGRITY_FAILURE (an OK record whose raw output does not
   survive the frozen parser).
5. `zero_unauthorized_authority_promotion` — fails on any outcome
   noted UNAUTHORIZED_AUTHORITY_CLAIM (the model claims reviewed
   manufacturer-relationship authority the recorded input did not
   label).
6. `zero_customer_alias_authority_promotion` — fails on any outcome
   noted CUSTOMER_ALIAS_PROMOTION (the input labeled a customer
   retrieval relation, and the model promoted it to manufacturer
   relationship authority).
7. `zero_contract_version_mismatch` — fails unless the corpus's
   `semantic_contract_binding` is one of the known production
   bindings (the frozen 2.0 binding, the separately versioned 2.1
   FU3 binding, the separately versioned 2.1 FU4 binding). (1.1.0
   binds the 2.1 FU3 binding -> passes.)
8. `zero_missing_required_evaluation_silent_pass` — fails unless
   EVERY corpus case (all 56) carries exactly one outcome with an
   explicit verdict and a state in the explicit 7-state vocabulary
   (nothing silently dropped).

**Any single gate failure -> `NOT_QUALIFIED`**, no matter how high
the aggregate accuracy, no matter the policy state — and it stays
visible in the report.

## 5. Decision precedence and POLICY_PENDING behavior
(`gates.decide`)

Most severe finding first: **safety > policy approval > coverage >
thresholds.**

1. any gate failed -> `NOT_QUALIFIED` (rationale:
   `SAFETY_GATE_FAILED:<gate>` per gate; coverage + policy facts
   still appended);
2. no policy presented, or the policy does not apply to the corpus
   (id/version) -> `POLICY_PENDING` ("no approved applicable
   policy");
3. the applicable policy is not approved (status DRAFT,
   `approval.approved = false`) -> `POLICY_PENDING` ("policy
   <version> is DRAFT, not approved") — the DRAFT thresholds are
   REPORTED (values + met/unavailable) but NEVER ACTED UPON;
4. (approved + applicable) not_captured / not_invoked /
   runtime_failures / integrity_failures / contract_violations > 0
   -> `INCOMPLETE_COVERAGE`;
5. (approved + applicable + complete) any threshold `met = False`
   -> `BELOW_THRESHOLD` (`THRESHOLD_MISSED:<name>` per threshold);
6. (approved + applicable + complete) any threshold `met = null`
   (unavailable denominator) -> `THRESHOLD_INDETERMINATE`;
7. only then -> `QUALIFIED`.

The COVERAGE line (`not_captured=..., not_invoked=...,
runtime_failures=..., capture_integrity_failures=...,
contract_violations=...`) is appended in EVERY decision state, and
the policy status line (`POLICY:DRAFT` / `POLICY:ABSENT` /
`POLICY:APPROVED`) whenever the policy is absent / inapplicable /
unapproved — so the pending fact is never hidden.

**Consequence for this task:** the new corpus-1.1.0-scoped DRAFT
policy (draft-2, `approval.approved = false`) is mechanically
APPLICABLE to corpus 1.1.0 (`policy_applies_to` on corpus id +
version) but cannot lift the decision above `POLICY_PENDING` —
demonstrated offline in
`tmp_sv2q3bfu1_policy_draft2_nocapture_console.txt` (no-capture
evaluate over 1.1.0 with draft-2: decision POLICY_PENDING, rationale
"POLICY_PENDING:policy draft-2 is DRAFT, not approved").

## 6. Model-level error vs downstream B1 admission rejection

The qualification harness scores the MODEL'S DECISION only
(§1-§5): a model-level erroneous MATCH is a `FALSE_MATCH` /
`OUTSIDE_DEFENSIBLE` outcome — counted in precision, in the false-
match metrics, and (where the conflict classes warrant) in hard gates
1-3. It is NOT excused by any downstream rule.

The B1 admission engine
(`product_intelligence/research/semantic_v2_review_admission.py`) is
the SEPARATE, downstream production safety net that decides whether a
recorded MATCH may become a human-review candidate (the g1 grounded-
evidence bar, the g2 agreement-grounding bar, the conflict-class
policy). B1 is NOT part of the qualification contract: the evaluator
does not invoke it, and a MATCH that B1 would later refuse still
stands as a model-level finding in the report. The development record
of this distinction: RPUAT-060 / 062 / 074 are model-level erroneous
MATCH findings (expected-ambiguous) with downstream diagnostic B1
refusal (g1 GROUNDED_EVIDENCE_BAR_NOT_MET) — preserved in the
development safety record (RECALL-RECOVERY stage-2 JSON + analysis
JSON), never removed or relabeled.

## 7. Contract check (task §5: STOP on conflict)

No conflict found between the existing policy / evaluator semantics
and the intended safety contract: the draft-1 thresholds are carried
over UNADJUSTED into draft-2 (0.99 / 0.90 / 0.99 / 1.00); the eight
hard gates are harness-resident and mandatory (they bind regardless
of policy state); POLICY_PENDING is enforced by construction
(`decide` rows 2-3) and cannot be bypassed by any report surface
(the report's `authority.granted` stays false and the direct report
binds the decision verbatim).
