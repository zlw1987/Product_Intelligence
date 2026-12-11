# WORK PLAN — PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE

Base: `212a007b81faf331b29f9d591f95e77d9b03f517` (feature/vendor-refresh-web).
Baseline re-verified: collection 9,446 nodes at the starting SHA
(`tmp_sv2q3bfu1_col_base.txt`).

Constraints: ZERO live model calls; no new qualification framework; no
repetition of the 110-call experiment; historical writable-DB continuation
stays on HOLD; every new DB-backed test uses a fresh disposable evaluation
DB; no git restore/reset/checkout/stash/clean; preserve all 9,446 nodes.

## A — Retire obsolete diagnostic live execution
1. `tmp_sv2rr_prompt_ab.py`: live entry points (stage1 / stage2 / smoke)
   refuse BEFORE transport construction or external I/O (the refusal sits
   at the top of `run_stage`, before the `_log` start line and the
   `get_openai_transport_for_provider` call; `main()` maps the refusal to
   a bounded console message + nonzero exit). `analyze` (offline) and
   `write_prompt_versions` (offline) PRESERVED.
2. `tmp_sv2rr_prompt_ab_rr1.py`: `main()` refuses BEFORE transport
   construction (first executable statement).
3. `tmp_sv2rr_db_guard.py` (the residual malformed-marker timestamp
   fail-open, the path remains executable for fresh disposable DBs):
   `verify_uat_owned_db` now REFUSES a marker whose `created_utc` is
   present but unparseable (was: file-replacement check silently skipped).
4. Budget defects of record (5, from the independent review) are NOT
   repaired — they are CONTAINED by the retirement (no further live
   execution through these entries can ever reach the flawed accounting):
   D1 run_stage excludes its own stage document from carried accounting;
   D2 rr1 omits its own persisted attempts; D3 carried_invocations ignores
   superseded_non_reusable_records; D4 LIVE_CALL_BUDGET_EXHAUSTED attempt
   markers count as invocations; D5 interrupted execution leaves incomplete
   historical accounting. Recorded in the retirement refusal text + STATUS
   + PLAN + evidence.
5. NEW `tests/test_tmp_sv2q3bfu1_retirement.py` — narrowly scoped negative
   controls over the ACTUAL retired entry points (subprocess execution with
   a configured-but-sentinel model route: refusal before transport, no
   stage output written, historical artifacts byte-untouched; + source
   ordering pin; + the malformed-marker refusal node lives in the
   guard test file as one additive node).

## B — Q3-B-FU1 final review evidence (current endpoint)
- Source-backed review matrix over the CURRENT
  `product_intelligence/evaluation/semantic_v2/live_capture.py` (15
  required evidence rows; file:line citations) —
  `tmp_sv2q3bfu1_q3b_fu1_review_matrix.md`.
- Historical commits of record: Q3-B `eee688e` (AD-074, §26.30),
  Q3-B-FU1 `12f5bed` (AD-075, §26.31). The two review blockers:
  (1) sensitive exception disclosure; (2) concurrent dispatch beyond an
  observed run-level abort. Both corrected at `12f5bed`; the only
  runner change since is the Q3-B5-P1 corpus-bound prompt version
  selection (2.0/2.1) — verified by `git diff 12f5bed..HEAD`
  (`tmp_sv2q3bfu1_runner_diff_since_fu1.txt`).
- Evidence: run the existing Q3-B (80 nodes) + Q3-B-FU1 (16 nodes)
  suites with scripted transports; re-run the 1.1.0 dry-run
  (`tmp_sv2q3bfu1_live_capture_dryrun_21.txt`).
- If an actual defect remains: report exact location + reproduction
  BEFORE any fix; only small concrete fixes within the existing runner
  contract are authorized. (Pre-implementation inspection found none —
  to be confirmed by the focused run.)

## C — Prompt 2.1 qualification policy (DRAFT, corpus 1.1.0)
- Document the exact evaluator metric semantics (denominators,
  ambiguous / expected-ambiguous MATCH treatment, runtime failures,
  coverage, contract-negative accounting, model-level vs B1 admission,
  the eight hard gates + failure semantics, decision precedence,
  POLICY_PENDING behavior) from `evaluator.py` / `gates.py` /
  `policy.py` — `tmp_sv2q3bfu1_policy_metric_interpretation.md`.
- Integer case-count requirements under corpus 1.1.0 (43 eligible =
  36 authoritative + 7 ambiguous; 11 authoritative expected-MATCH;
  20 expected-NO_MATCH; 5 authoritative expected-UNCERTAIN; 13
  contract-negative; digest 14396eae…).
- NEW `evaluation/semantic_v2_qualification/policy/qualification_policy_
  draft_2.json` — existing schema (v1), status DRAFT, approval.approved
  = false, no approver / timestamp, applicability corpus 1.1.0, the four
  preserved threshold values (0.99 / 0.90 / 0.99 / 1.00), 1.1.0-scoped
  rationale. draft-1 byte-untouched.
- Offline proof: `load_policy` + `policy_applies_to` true for 1.1.0 +
  no-capture `evaluate` over 1.1.0 with draft-2 -> decision
  POLICY_PENDING ("policy draft-2 is DRAFT, not approved") —
  `tmp_sv2q3bfu1_policy_draft2_no_capture/` + console.

## D — Qualification exposure reconciliation
- `tmp_sv2q3bfu1_exposure_reconciliation.md`: the 11 safety-challenge
  corpus cases of the RECALL-RECOVERY stage-2 experiment (exact IDs,
  present in corpus 1.1.0 — binding-only re-seal, labels byte-identical),
  sent with the SAME frozen 2.1 prompt under test (arm B) at
  temperature 0.0; the Q3-B primary capture (`q3b-20261009T010312Z-
  amax`, untracked of record) covered all 43 cases of 1.0.0 with the
  2.0 prompt (a different system prompt, recorded development exposure);
  the 68 RPUAT cases are not corpus cases (prompt-development exposure
  only). Contract position: the sealed corpus + 8 hard gates + policy
  thresholds bind the exposed cases exactly like any other; no
  mechanical rule of the existing contract forbids the exposures;
  the qualification result can / cannot establish (stated); no corpus
  created / relabeled / pruned; RPUAT-060/062/074 preserved as
  model-level erroneous MATCH findings with downstream B1 refusal.

## E — Exact qualification execution preparation (dry-run only)
- Windows CMD capture command (after future ChatGPT authorization),
  artifact naming rules, offline `evaluate-direct` command with the
  approved policy, `verify-report` command, exit statuses, abort /
  incomplete handling, the 43 / 129 budget verified against the CLI
  (default `--max-attempts 3`, hard bound 3, concurrency default 1),
  evidence list for final independent approval —
  `tmp_sv2q3bfu1_execution_preparation.md` + the dry-run console.

## F — Product roadmap record (task §8)
- The eight project-lead decisions recorded in STATUS + PLAN (AD-109).
  NOT implemented in this task.

## Regression / governance
- Focused suites: Q3-B + Q3-B-FU1 live-capture, Q3-A harness /
  evaluator / gates / policy / reports, corpus binding (1.0.0/1.1.0/
  1.2.0), runtime boundary, guard + reuse/budget + retirement controls.
- ONE full regression over final bytes + JUnit (same invocation);
  exact failure reconciliation against the 33-node persistent baseline
  (+ documented WinError 6/50 flake class; allowlist NOT expanded).
- `manage.py check` + `makemigrations --check --dry-run`.
- STATUS + PLAN updated; commit + push to feature/vendor-refresh-web;
  remote HEAD verified.
