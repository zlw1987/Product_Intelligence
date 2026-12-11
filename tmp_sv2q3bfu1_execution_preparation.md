# EXACT QUALIFICATION EXECUTION PREPARATION (DRY-RUN OF RECORD +
# POST-AUTHORIZATION COMMANDS)

Task: PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE
(Workstream E). This task executed the canonical runner in DRY-RUN
mode ONLY (console of record below + the Q3-C dry-run of record). NO
live capture was executed, the qualification flag was NOT promoted,
and no fallback-model qualification is in scope.

## 1. Scope of the upcoming canonical capture (verified against the
actual CLI + runner)

| Parameter | Value | Verified at |
| --- | --- | --- |
| Model | `amax / qwen3.8-27b` (frozen PRIMARY_ROUTE; one run, one model) | `capture.py` route pins; `live_capture.validate_live_capture_config` L370-398 |
| Prompt | frozen 2.1, selected by the corpus's contract binding (system digest e2949e75…) | `_build_case_entries` L526-540; dry-run output |
| Corpus | `evaluation/semantic_v2_qualification/corpus_2_1.json` — sealed 1.1.0, digest 14396eae…, binding ("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3") | corpus document; dry-run output |
| Eligible cases | 43 (36 authoritative + 7 ambiguous), in corpus order | dry-run output: "eligible semantic cases: 43" |
| Contract negatives | 13 — NEVER rendered / sent / recorded | `_build_case_entries` L553-554; document schema refusal |
| Temperature | 0.0 (module constant, not caller-configurable) | `LIVE_TEMPERATURE` L198 |
| Max tokens | 32768 (module constant) | `LIVE_MAX_TOKENS` L202 |
| Concurrency | 1 (default; hard bound 4) | `--max-concurrency` default `LIVE_DEFAULT_CONCURRENCY` L217 |
| Request timeout | 300.0 s (default; hard bound 3600.0 s) | `--request-timeout` default L207-208 |
| Retry | fixed policy: `--max-attempts` default 3, hard bound 1..3; retryable = the 6 transient no-output statuses only; definitive / malformed outcomes final after one call; no semantic-error retries | `LIVE_DEFAULT_MAX_ATTEMPTS` / `LIVE_MAX_ATTEMPTS_BOUND` L212-213; `execute_one` L760; buckets L257-300 |
| Nominal model calls | 43 (one per eligible case) | — |
| Maximum transport invocations | **129** = 43 cases x 3 attempts (only if every case fails transiently on all three attempts; an abort-class outcome ends the run on its FIRST call) | verified: the `--max-attempts` CLI default is 3 and the config validator hard-bounds 1..3 (L417-430); the retry loop caps at `attempts < config.max_attempts` (L760) |

## 2. Dry-run of record (executed this task — DRY-RUN ONLY)

Command (Windows CMD, from `C:\dev\Product_Intelligence`):

    python -m product_intelligence.evaluation.semantic_v2.live_capture capture --provider amax --model qwen3.8-27b --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --run-id q3bfu1-review-dryrun --out-dir tmp_sv2q3bfu1_dryrun_out --dry-run

Console (of record `tmp_sv2q3bfu1_live_capture_dryrun_21.txt`, exit 0):

    dry run: amax/qwen3.8-27b (route role PRIMARY)
      corpus: PI-SEMANTIC-V2-QUALIFICATION v1.1.0 @14396eae8848...
      eligible semantic cases: 43
      prompt version (bound by the corpus): 2.1
      system prompt digest: e2949e7544d2...
      retry policy: max_attempts=3, concurrency=1, timeout=300.0s; retryable=CONNECTION_ERROR,DNS_ERROR,PROVIDER_UNAVAILABLE,RATE_LIMITED,TIMEOUT,TLS_ERROR
      no transport built; no model call made; no artifact written

No transport was built, no model call was made, no artifact was
written (the out-dir was not even created).

## 3. Exact post-authorization commands (Windows CMD, from
`C:\dev\Product_Intelligence`)

Prerequisites (gates of record): (G1) ChatGPT approves / freezes the
Q3-B-FU1-corrected runner (review matrix
`tmp_sv2q3bfu1_q3b_fu1_review_matrix.md`); (G2) the
1.1.0-scoped policy is APPROVED by ChatGPT (the DRAFT
`evaluation/semantic_v2_qualification/policy/qualification_policy_
draft_2.json` becomes status APPROVED with `approval.approved =
true`, the approver identity, and the approval instant — an approval
act this task does NOT perform); the server environment carries the
configured `amax` route (base URL + API key); a DISTINCT run id is
chosen (never a previously used one — existing artifacts are
append-only).

### 3a. The bounded live capture (NOMINAL 43 / MAX 129 transport
invocations)

    python -m product_intelligence.evaluation.semantic_v2.live_capture capture --provider amax --model qwen3.8-27b --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --run-id <DISTINCT_RUN_ID> --out-dir semantic_v2_live_captures

`<DISTINCT_RUN_ID>`: 1..128 chars of [A-Za-z0-9._-], starting and
ending alphanumeric (the runner's own grammar; when omitted the CLI
generates `q3b-<UTC-stamp>-amax`). Forward slashes are
CMD-compatible; no other flags are needed (defaults ARE the fixed
policy: max-attempts 3, concurrency 1, timeout 300 s).

### 3b. Output artifact paths and naming rules (exact)

* Capture document:
  `semantic_v2_live_captures\<DISTINCT_RUN_ID>__direct__amax_qwen3.8-27b.json`
  — the strict DIRECT_MODEL_QUALIFICATION schema v1 (frozen); one
  record per attempted in-vocabulary case, corpus order.
* Manifest sidecar:
  `semantic_v2_live_captures\<DISTINCT_RUN_ID>__direct__amax_qwen3.8-27b__manifest.json`
  — run identity, fixed retry policy, per-case attempt evidence +
  prompt digests, REAL system-prompt digest, git HEAD, dispatch
  states, abort record, api-key PRESENCE bool only.
* Naming rule: `<run_id>__direct__<provider>_<model>` (+
  `__manifest`) — `LiveCaptureRunner.artifact_stem`; an existing
  capture or manifest for the run id REFUSES the run (append-only,
  bounded exit-2 error) — choose a new run id for any re-capture.
* The directory `semantic_v2_live_captures/` is gitignore-protected
  (evidence stored separately from the corpus labels; the capture +
  manifest are recorded by digest in the approval evidence, like the
  Q3-B primary capture of record).

### 3c. Offline evaluation with the APPROVED policy (after capture)

    python -m product_intelligence.evaluation.semantic_v2.cli evaluate-direct --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --capture semantic_v2_live_captures/<DISTINCT_RUN_ID>__direct__amax_qwen3.8-27b.json --policy evaluation/semantic_v2_qualification/policy/qualification_policy_draft_2.json --out-dir evaluation/semantic_v2_qualification/reports/<DISTINCT_RUN_ID> --generated-utc <ISO8601_UTC_INSTANT>

(Use the policy artifact AS APPROVED — if the approval act supersedes
draft-2 with a new versioned artifact, name that file.) Reports
written: `<DISTINCT_RUN_ID>__direct__amax_qwen3.8-27b__report.json`
+ `__report.md` in the out-dir. The decision is read from the report
(verdict + rationale + the eight gates + the threshold evaluation +
coverage facts); `--generated-utc` is an explicit ISO-8601 UTC
instant of the operator's choosing (reproducible report bytes).

### 3d. Report verification

    python -m product_intelligence.evaluation.semantic_v2.cli verify-report --report evaluation/semantic_v2_qualification/reports/<DISTINCT_RUN_ID>/<DISTINCT_RUN_ID>__direct__amax_qwen3.8-27b__report.json --corpus evaluation/semantic_v2_qualification/corpus_2_1.json

## 4. Expected exit statuses (exact, from `live_capture.main` +
`cli.main`)

* capture: **0** = COMPLETED (every eligible case attempted,
  artifacts written, document self-verified); **1** = bounded
  run-level abort (AUTHENTICATION_FAILED / MODEL_NOT_FOUND /
  INVALID_REQUEST_CONFIGURATION / UNSUPPORTED_PARAMETER /
  UNRECOGNIZED_TRANSPORT_CODE — attempted evidence preserved,
  unattempted cases named in the manifest, console states the abort);
  **2** = bounded preflight / configuration / loader failure
  (unpinned route, invalid config, corpus / document load failure,
  artifact collision — the bounded message is printed, no transport
  built for preflight failures); **3** = unexpected non-bounded
  failure (the fixed non-sensitive UNEXPECTED_RUNNER_FAILURE message
  only; no artifact; the run failed with no capture outcome implied).
* evaluate-direct: **0** = command completed (one report per capture
  written — the DECISION inside may be QUALIFIED / NOT_QUALIFIED /
  INCOMPLETE_COVERAGE / BELOW_THRESHOLD / THRESHOLD_INDETERMINATE /
  POLICY_PENDING / FAIL_CLOSED; a void evaluation still writes an
  explicit FAIL_CLOSED report — read the report, never the exit
  code); **2** = bounded CLI error (missing capture file, policy
  load failure, ...).
* verify-report: **0** = "report verifies against the presented
  corpus"; **1** = "REPORT VERIFICATION FAILED: <bounded reason>".

## 5. Abort and incomplete-capture handling (the contract)

* An abort-class outcome on case N: the run stops the very next
  dispatch (sequential, concurrency 1); case N's bounded status is
  recorded (in-vocabulary statuses get a document record;
  INVALID_REQUEST_CONFIGURATION / UNSUPPORTED_PARAMETER /
  UNRECOGNIZED_TRANSPORT_CODE are manifest-only — the frozen document
  schema cannot represent them); cases N+1..43 are
  `never_attempted` in the manifest's dispatch_states; exit 1.
* The incomplete capture is NEVER a pass: at replay, every missing
  case is NOT_CAPTURED -> the decision is at best
  INCOMPLETE_COVERAGE (a gate failure says NOT_QUALIFIED first), and
  the coverage fact is visible in the rationale.
* A re-capture MUST use a distinct run id (the aborted run's
  artifacts are preserved and are part of the evidence); the aborted
  run's manifest (attempted evidence + unattempted ids + abort code)
  is submitted with the approval evidence.
* Transport health before the run: an unconfigured provider fails
  closed at preflight (exit 2, no network call, no artifact) — the
  server environment must carry the configured amax route.

## 6. Evidence required for final independent approval

1. The capture document + manifest of the approved run (exact paths
   + SHA-256 digests + manifest git_head + run id + timestamps).
2. The offline evaluation report (JSON + MD): the decision, the
   rationale (coverage line + policy line), the eight hard gates with
   failing case ids (expected: none), the threshold evaluation
   (numerator / denominator integers), per-case outcomes.
3. `verify-report` exit 0 for that report against corpus 1.1.0.
4. The APPROVED policy artifact (approval block: approver, instant,
   status APPROVED; corpus applicability 1.1.0; the preserved four
   thresholds) + its digest.
5. Corpus seal + prompt identity confirmation at replay time: corpus
   digest 14396eae… unchanged; system prompt digest e2949e75…
   (manifest field); the 13 contract-negatives absent from the
   document (schema-enforced).
6. The transport-invocation count from the manifest per-case attempts
   (nominal 43; max 129; the actual number of record).
7. The exposure reconciliation acceptance (Workstream D) — the
   11-case development exposure disclosed and accepted as a caveat,
   or additional independently governed evidence required.
8. This review matrix (Workstream B) as the runner-approval record.

The approval acts (runner approval, policy approval, capture
authorization, and the qualification decision) are ChatGPT's — this
task prepares the exact surface and performs none of them.
