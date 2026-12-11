# PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS — Work Plan (of record)

Bounded implementer task; ChatGPT remains project lead / final approval authority.
Branch `feature/vendor-refresh-web`; starting SHA `c9faf77bea196ec82076c67a85c7e9ea1d53e6ef`
(RECALL-RECOVERY endpoint of record, experimentally ACCEPTED per the independent
review decisions of record); expected regression baseline **9,412 nodes**.

## Findings of record (pre-implementation inspection)

1. **Guard defects confirmed in source** (`tmp_sv2rr_db_guard.py`):
   * A1: `verify_uat_owned_db(owner_token=None)` accepts a DB on prefix +
     location + header ALONE (markerless bypass); the three continuation
     consumers (`tmp_rpuat_compare.py`, `tmp_rpuat_compare_finish.py`,
     `tmp_rpuat_web_uat.py`) omit the token.
   * A2: `verify_django_db_binding` SKIPS the live-file equality check when
     PRAGMA main file is `:memory:` / empty (must refuse).
   * A3: `ensure_connection()` runs BEFORE the connection-wrapper
     `settings_dict` check (an unauthorized already-configured target is
     opened before the mismatch is detected).
   * A4: `install_guarded_environment` accepts any absolute path with no
     ownership evidence; `fresh_evaluation_db(db_name=...)` can carry a
     path separator (filename escape); `prefix=` is not restricted to the
     recorded UAT-owned prefixes.
2. **Historical pre-guard RPUAT database of record**:
   `C:\Users\LEVIN-Z\AppData\Local\Temp\tmp_rpuat_evaldb_1bytnrjw\rpuat.sqlite3`
   (named in `tmp_rpuat_evidence.md`; pre-guard: no ownership marker).
   Its writable continuation is UNNECESSARY (the RPUAT comparison 65/65,
   the bounded +5 finish pass, and the 7-scenario web UAT are all executed
   and recorded). Disposition: **Option 1 — retire writable continuation;
   preserve as historical evidence only** (the simpler mandated option).
3. **Reuse defect confirmed** (`tmp_sv2rr_prompt_ab.py::_resumable`):
   checks arm / prompt_version / system digest / temperature / max_tokens /
   model / status — but NOT the actual case input (user prompt digest), NOT
   request_timeout_seconds, NOT the output contract, NOT the expected
   evidence identity; and the reuse decision is made BEFORE the actual
   case is constructed. `tmp_sv2rr_prompt_ab_rr1.py` reuses the same
   functions (`AB._resumable`, `AB.run_call`).
4. **Budget defect confirmed**: no global ceiling at the transport
   invocation boundary; `run_stage` counts completed cases
   (`live_calls_this_invocation`), not transport invocations (retries
   uncounted); no cross-continuation accounting.
5. **Qualification state of record (semantic V2 lineage — the workflow
   that applies to Prompt 2.1)**:
   * Q3-A / Q3-A-FU1: APPROVED / FROZEN (offline harness, corpus 1.0.0,
     DRAFT policy scoped to 1.0.0).
   * Q3-B: REVIEWED / NOT APPROVED / NOT FROZEN (two runner blockers
     corrected in Q3-B-FU1; awaiting review of the corrected candidate).
     Its live capture for 2.0/amax WAS executed (evidence of record:
     `semantic_v2_live_captures/q3b-20261009T010312Z-amax__direct__amax_qwen3.8-27b*`
     + report — decision POLICY_PENDING).
   * Q3-B-FU1: IMPLEMENTED / PENDING FINAL REVIEW.
   * Q3-B3-FU2: APPROVED design; Q3-B4 decision APPROVED (ratified);
     Q3-B4-FU1 / FU2: APPROVED / FROZEN.
   * Q3-B5-P1: IMPLEMENTED / APPROVED / FROZEN (2.1 contract, corpus
     1.1.0 binding-only re-seal; audit PASS).
   * Q3-B5-P2 / P2-FU1 / P4 / P4-FU1 / P4-FU2 / P5-R1 / R1-FU1 / R2 / R2-FU1:
     IMPLEMENTED / PENDING (INDEPENDENT) REVIEW (FU4 authority line).
   * Q3-C-C0 .. Q3-C-C1-FU4 + C2-FU2 (BUNDLE authority lineage — a SEPARATE
     corpus family `PI-FU4-BUNDLE-AUTHORITY-QUALIFICATION`, 94-case DRAFT,
     NOT sealed, NO independent reviewer signoff, family policy DRAFT,
     state UNAPPROVED / NOT EXECUTED; C3/E1/E2/P1/Q1/W1 not executed).
   * Policy: the ONLY semantic-family policy is `qualification_policy_draft_1.json`
     (status DRAFT, approval.approved=false, applicability corpus 1.0.0).
     `policy_applies_to` is an exact (corpus_id, corpus_version) match —
     the DRAFT is inapplicable to 1.1.0 / 1.2.0.
   * Runtime: `V2_AUTHORITY_QUALIFIED = False` (both pinned locations);
     live runtime pinned to 2.0 (`PRODUCTION_ROUTE` loader 2.0-only);
     `CURRENT_REVIEW_POLICY_VERSION = V1_FIRST`; F-2 HOLD OPEN.
   * Therefore the EXACT remaining approval gates for Prompt 2.1
     qualification: (G1) approval of the Q3-B-FU1-corrected live capture
     runner (the Q3-B phase is NOT APPROVED), and (G2) the policy-
     governance step (an APPROVED policy scoped to the 2.1 corpus version)
     — until both, the best possible decision is POLICY_PENDING, and no
     formal qualification live capture is authorized this task.
6. **Commercial utility inputs (Workstream E)**: the six recovered
   recorded-commercial cases are RPUAT-001 / 002 / 005 / 007 / 071 / 072
   (stage-1 + stage-2 arm-B records; all MATCH/HIGH; B1
   V2_ADVISORY_SAME_PRODUCT, U1/U2/U3/U5 provenance — no grounded bar).
   Recorded commercial channels: 001 $1,055.85 USD OutOfStock no-condition;
   002 NO price (JSON-LD 'undefined') condition New; 005 $2,376 USD
   InStock no-condition; 007 $745.00 USD no-condition no-availability;
   071 $2,120.002 USD InStock no-condition; 072 NO commercial data.
   Frozen 4A price eligibility (fixed precedence):
   IDENTITY_NOT_ACCEPTED -> NO_NUMERIC_PRICE -> NO_COMPARABLE_CURRENCY ->
   UNKNOWN_CONDITION. The reviewed-price/2 v2 aggregation runs the
   IDENTICAL 4A arithmetic over the authorized (human-confirmed) index set
   — confirmation overrides ONLY the identity gate. Expected honest result:
   all six are QUOTE-ONLY (001/005/007/071 UNKNOWN_CONDITION; 002/072
   NO_NUMERIC_PRICE); NONE contributes to Reviewed Price as recorded.
   One explicitly labeled contract-coherent workflow fixture (full
   commercial evidence) demonstrates the existing Reviewed-Price
   contribution behavior.
7. **Variant / SV2-G inputs (Workstream F)**: the 8 expected-variant rows
   (RPUAT-012/013/021/030/039/046/051/056) all abstained under 2.1
   (0/8); gap matrix G1-G15 of record; the single SV2-G row is G4
   (…ABYY vs …FCYY out-of-shape multi-substitution configuration suffix,
   C1_INCOMPATIBLE_EXPLICIT_MPN today — no V2 execution eligibility);
   negative pins G5 (capacity), G6 (cross-family), G13 (wrapper/formatting).

## Execution order (mandated)

A. Guard corrections (before any further DB-backed evaluation):
   1. Preserve RECALL-RECOVERY bytes (guard + 3 scripts + negative
      controls + prompt_ab + rr1) under `tmp_sv2q3c_scripts_preserved/`
      + SHA-256 manifest (the pre-RECALL-RECOVERY originals remain in
      `tmp_sv2rr_scripts_preserved/`).
   2. Correct `tmp_sv2rr_db_guard.py` (A1-A4).
   3. Correct the three continuation consumers (+ retire the finish
      script's writable continuation — Option 1).
   4. Extend the negative controls (new scenarios, old transcript
      preserved) + run normal / -O / -OO.
   5. Preserve the 7 existing test nodes; ADD negative-control test nodes.
B. Reuse + budget corrections (`tmp_sv2q3c_reuse_budget.py` pure module;
   `tmp_sv2rr_prompt_ab.py` + `tmp_sv2rr_prompt_ab_rr1.py` wiring;
   additive tests; ZERO live calls).
C. Qualification readiness: execute the existing authorized mechanical
   checks (offline only — corpus-build byte-reproducibility, corpus-
   digest, no-capture evaluate, verify-report, 2.1 prompt identity /
   digest / route pins); produce the readiness matrix document.
D. STOP at the exact approval gate (G1/G2 above); report ready artifacts
   + the exact next authorized command + the budget estimate derived from
   the frozen Q3-B spec (43 eligible cases per model; fixed retry policy
   max_attempts 3 for transient failures only; 13 contract-negative never
   sent). NO live calls this task.
E. Commercial utility closure: `tmp_sv2q3c_commercial_utility.py` (fresh
   guarded DB; recorded responses through the production execution entry
   — RECORDED_RESPONSE_CONSTRUCTED, explicitly labeled; confirm via the
   production entry; partition + 4A reasons; Machine Price invariance;
   authorized/public replay; the one full-evidence fixture that
   contributes to Reviewed Price).
F. Variant / SV2-G next-scope recommendation document.
Regression: focused batches + ONE full pytest run over final bytes
(console + JUnit same invocation) + manage.py check + makemigrations
--check; exact node delta vs 9,412; 33-historical reconciliation.
Docs: STATUS + PLAN (AD-108); commit + push; verify remote HEAD.

## Live-call accounting (of record)

ZERO new model calls in this task. Workstreams B/E/D use no live
transport (the E workflow uses FakeSemanticModelTransport — the existing
B2-B test entry point — and the D stop-gate precludes any authorized
qualification capture this task).
