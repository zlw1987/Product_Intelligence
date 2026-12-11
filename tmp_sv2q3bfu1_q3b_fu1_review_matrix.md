# Q3-B / Q3-B-FU1 FINAL REVIEW EVIDENCE — CURRENT ENDPOINT

Task: PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE (Workstream B).
Reviewed at: starting SHA `212a007b81faf331b29f9d591f95e77d9b03f517`
(feature/vendor-refresh-web). This matrix is NOT an approval; it is the
source-backed evidence ChatGPT reviews to approve / freeze the runner.

## 1. The historical record (recovered commits)

| Phase | Commit | Decision record | Canonical spec |
| --- | --- | --- | --- |
| Q3-B (controlled live direct-model capture) | `eee688e15085dafa7788eb17ac87ceec9732894f` | AD-074 | PLAN §26.30 |
| Q3-B-FU1 (live capture security + abort-safety correction) | `12f5bed109470af483aab135434ff1ca5071a141` | AD-075 | PLAN §26.31 |

The Q3-B review found exactly two independent RUNNER defects (no frozen
production artifact involved):

1. **Sensitive exception disclosure** — the CLI caught arbitrary
   exceptions and printed their raw string (provider URLs, request
   details, or credentials could leak), and the outcome interpreter
   embedded the transport-provided `error_type` value into raised
   exceptions.
2. **Concurrent dispatch beyond an observed run-level abort** — the
   concurrent path submitted ALL eligible cases before consuming
   results, so an abort-class failure was observed only after other
   requests had already started, and the evidence could not distinguish
   cancelled from never-attempted work.

State of record: Q3-B REVIEWED / NOT APPROVED / NOT FROZEN; Q3-B-FU1
IMPLEMENTED / PENDING FINAL REVIEW (AD-075).

## 2. What changed between the Q3-B-FU1 endpoint and the CURRENT runner

`git diff 12f5bed..HEAD -- product_intelligence/evaluation/semantic_v2/
live_capture.py` (of record: `tmp_sv2q3bfu1_runner_diff_since_fu1.txt`,
68 insertions / 20 deletions) — the ONLY delta is the Q3-B5-P1
corpus-bound prompt-version selection (corpus 1.0.0 -> frozen 2.0
builder; corpus 1.1.0 -> separately versioned 2.1 builder; unknown
axis fails closed; the document / manifest / dry-run now carry the
bound `prompt_version` and the REAL bound system-prompt digest). The
exception-disclosure boundary, the dispatch-stop boundary, the retry
policy, the manifest shape, and the artifact discipline are
byte-identical to the Q3-B-FU1 endpoint of record.

## 3. Source-backed review matrix at the CURRENT endpoint

All citations are `product_intelligence/evaluation/semantic_v2/
live_capture.py` at the reviewed SHA unless noted. Tests:
`tests/evaluation/semantic_v2/test_q3b_live_capture.py` (80 nodes,
Q3-B) + `tests/evaluation/semantic_v2/test_q3b_fu1_live_capture_safety.
py` (16 nodes, Q3-B-FU1) — scripted transports only; **96/96 pass at
the current endpoint** (JUnit of record `tmp_sv2q3bfu1_q3b_fu1.xml`).

| # | Required evidence | Current source mechanism | Pinning tests | Verdict |
| --- | --- | --- | --- | --- |
| 1 | Unexpected exception output is bounded and non-sensitive | `main()` (L1252-1280): approved bounded types -> their bounded messages, exit 2; bounded run-level abort -> exit 1; ANY other exception -> the fixed module constant `UNEXPECTED_RUNNER_FAILURE_MESSAGE` (L1243-1250), exit 3. Raw text / type / traceback never printed | `test_unexpected_exception_cli_is_fixed_and_non_sensitive`; `test_unexpected_transport_exception_propagates_unconverted` (an unexpected transport exception propagates out of the run UNCONVERTED — never a bounded status, never success, no artifact) | RESOLVED (Blocker 1a) |
| 2 | Unknown transport codes cannot disclose secret-bearing content | `_interpret_outcome` (L574-603): an unrecognized string code or non-string classification returns the bounded `LIVE_UNRECOGNIZED_TRANSPORT_CODE` marker (L312) — the transport-provided value is never echoed into any message, manifest, or artifact; run-level abort; manifest-only (no document record — the frozen schema cannot represent it) | `test_out_of_vocabulary_code_aborts_with_bounded_marker_and_no_echo` (secret payload asserted absent from manifest / summary / document); `test_non_string_error_type_aborts_with_bounded_marker_and_no_echo` | RESOLVED (Blocker 1b) |
| 3 | Operator-supplied invalid configuration values are not leaked | `validate_live_capture_config` (L370-450): rejected provider/model names only the frozen pinned identities (L389-396, "the rejected value is not echoed"); rejected run_id names only the accepted grammar (L436-441, "the rejected value is not echoed"); numerics named as validated values of the operator's own bounded CLI surface; `build_live_transport` (L452-470) converts the factory `ValueError` with `from None` (L465) — no exception chain retained, no provider name echoed | `test_bounded_config_errors_do_not_echo_operator_input` (hostile run_id, unpinned provider/model, unknown provider via the transport factory, no retained cause chain); `test_cli_bounded_errors_keep_exit_2_and_stay_non_sensitive` | RESOLVED (Blocker 1c) |
| 4 | Authentication or other run-level abort stops further dispatch | Sequential (L789-791): `if abort is not None: dispatch_states[...] = "never_attempted"; continue` — the very next dispatch stops. Concurrent (L821-860): strict dispatch-stop bounded dispatcher — a new case is submitted ONLY while `abort is None` (L821 `while abort is None` + the in-flight bound at L833-839); `LIVE_ABORT_STATUSES` (L286-296) + the out-of-vocabulary marker (`_is_abort_status`, L876-882) | `test_no_new_dispatch_after_observed_abort_on_real_threads` (REAL worker threads, barrier + event sync; any further call fails loudly); `test_out_of_vocabulary_code_stops_the_concurrent_dispatch`; `test_sequential_abort_marks_the_rest_never_attempted` | RESOLVED (Blocker 2a) |
| 5 | Already-started calls are preserved honestly | Concurrent abort path (L844-859): in-flight futures are WAITED on and collected via `collect()` (L812-819) — `fut.result()` returns the REAL `_CaseExecution` (no substitution); the manifest's per-case `cases` entries (L941-952) preserves attempts / final_status / latency / finish_reason / token_usage / prompt digest verbatim | `test_in_flight_work_is_preserved_when_the_abort_is_observed` | RESOLVED (Blocker 2b) |
| 6 | Cancelled and never-attempted cases remain distinct | `dispatch_states` (additive manifest key, L1002-1005): `cancelled` ONLY where `fut.cancel()` returned True (submitted, not started — L844-855); `never_attempted` for the un-dispatched tail (L789-790, L861-863); in-flight cases are always collected before the manifest is written (the abort branch waits at L856-859), so no uncollected state survives | `test_cancelled_pending_work_is_never_called_and_is_distinguished` (driven bounded-executor stand-in, REAL futures + wait/cancel semantics; the dispatcher is proven to submit EXACTLY the first batch); `test_dispatch_states_are_a_bounded_vocabulary`; `test_the_manifest_shape_is_exact` (Q3-B key set + the single new key; per-case attempt-evidence key set unchanged) | RESOLVED (Blocker 2c) |
| 7 | No fabricated model responses | `raw_output` is preserved when (and only when) the status is OK (`execute_one` L745-781: `_interpret_outcome` returns None raw for every failure/abort status); the frozen record schema enforces it independently (direct_capture.py `_dec_record`: OK requires non-empty raw; a failed record carrying raw is REJECTED at load); cancelled / never-attempted cases get NO record and replay as NOT_CAPTURED (evaluator L788-806) | `test_an_invalid_output_is_never_replaced_by_a_later_one`; `test_exactly_one_record_per_case`; `test_an_aborted_concurrent_capture_reports_incomplete_coverage` (replays fail-closed) | VERIFIED |
| 8 | Only permitted transient no-output failures are retried | `LIVE_RETRYABLE_STATUSES` (L257-268): TIMEOUT, DNS_ERROR, TLS_ERROR, CONNECTION_ERROR, RATE_LIMITED, PROVIDER_UNAVAILABLE — exactly the no-output transient transport conditions; retry re-issues the IDENTICAL request (the same `entry` prompts; L755-759) | `test_every_retryable_status_is_retried_then_recorded`; `test_retryable_then_success_records_the_single_real_output`; `test_the_retry_policy_is_complete_and_disjoint` (the four buckets are complete and disjoint) | VERIFIED |
| 9 | Definitive decisions and malformed outputs are not retried to obtain better answers | `LIVE_FINAL_STATUSES` (L271-282): OK, HTTP_ERROR, EMPTY_RESPONSE, MALFORMED_JSON, SCHEMA_INVALID, INVALID_RESPONSE, MODEL_IDENTITY_MISMATCH — each FINAL after exactly one call (the retry condition at L760 requires membership in `LIVE_RETRYABLE_STATUSES`); a semantic disagreement is not a retry input (the retry decision at L760 reads only the transport-derived status — the label is never consulted; the runner has no label access) | `test_an_output_or_identity_failure_is_final_after_one_call`; `test_an_unfavorable_semantic_decision_is_never_retried` (scored as-is); `test_a_successful_first_attempt_never_gets_a_second_call` | VERIFIED |
| 10 | Retry bounds are enforced | `LIVE_DEFAULT_MAX_ATTEMPTS = 3`, hard bound 1..3 (L212-213, L417-430); the loop at L760 `attempts < config.max_attempts` caps total attempts; the CLI default is 3 (`--max-attempts`, L1146-1150) | `test_retries_are_hard_bounded`; `test_max_attempts_bound_is_enforced` | VERIFIED |
| 11 | Contract-negative cases are never sent | `_build_case_entries` (L505-556): `if case.case_class == CONTRACT_NEGATIVE_CASE_CLASS: continue  # never rendered into a prompt, never sent` (L553-554) — BEFORE any transport construction (preflight order in `__init__`, L669-704); the document schema independently refuses a record for a contract-negative case (direct_capture.py `verify_direct_capture_against_corpus`, schema-bypass attack) | `test_no_contract_negative_case_is_ever_rendered_or_sent`; `test_the_document_records_exactly_the_43_eligible_cases` | VERIFIED |
| 12 | Existing capture artifacts cannot be overwritten | `__init__` (L691-699, non-dry-run: the message at L697): an existing capture or manifest path raises `LiveCaptureConfigError` ("live captures are append-only - choose a new run id") BEFORE transport construction; dry-run skips the reservation and never writes | `test_cli_artifact_collision_is_bounded_exit_2`; `test_a_dry_run_builds_no_transport_and_writes_nothing` | VERIFIED |
| 13 | Dry-run builds no transport and makes no model calls | `__init__` (L702-704): `if not dry_run and self._transport is None: build_live_transport(...)` — the lazy import (L456-459) is reached only for real runs; `run()` (L729-733) refuses execution for a dry-run runner; the CLI dry-run path (L1172-1209) prints "no transport built; no model call made; no artifact written" (L1208) and returns 0 | `test_a_dry_run_builds_no_transport_and_writes_nothing`; `test_the_cli_dry_run_is_offline_and_bounded`; `test_the_module_imports_no_live_transport_at_module_level` (blocked-socket proof in `test_the_full_fake_pipeline_makes_no_network_call`) | VERIFIED |
| 14 | Provider/model/contract/corpus identity is correctly bound | `validate_live_capture_config` (L370-398): only the two frozen pinned route identities pass (L383-398); generation parameters are module constants, not fields (L198-202); the document carries `target_provider/target_model/corpus_id/corpus_version/corpus_digest/semantic_contract/prompt_version/capture_run_id` (L884-908) and self-verifies through the UNCHANGED strict loader after writing (`write_artifacts`, L1022-1051); the prompt axis is corpus-bound (L526-540) and the evaluator re-verifies the cross-version binding (direct_capture.py `verify_direct_capture_against_corpus`); corpus 1.1.0 dry-run of record: `tmp_sv2q3bfu1_live_capture_dryrun_21.txt` (43 eligible; prompt 2.1; system digest e2949e75…; exit 0; no artifact) | `test_pinned_primary_route_is_accepted` / `test_unpinned_or_mixed_identities_fail_closed`; `test_generation_parameters_are_the_frozen_pins`; `test_the_artifact_carries_the_frozen_contract_identity`; `test_the_written_document_round_trips_the_frozen_loader`; `test_a_tampered_corpus_digest_fails_closed_at_verification`; `test_the_manifest_binds_the_real_system_prompt_by_digest` | VERIFIED |
| 15 | Capture and manifest preserve sufficient provenance for independent replay | Capture document (frozen schema v1, `_capture_document` L886-914): per-case `case_id/execution_status/raw_output` in corpus order. Manifest sidecar (`_manifest_document` L916-1020): run_id, run_status (COMPLETED / ABORTED_<bounded code>), target + route_role, corpus id/version/digest, semantic contract + bound prompt version + REAL system-prompt digest (L968-970), generation parameters, the FULL fixed retry policy (L975-981), transport parameters (timeout, concurrency, transport class, api-key PRESENCE as a bare bool only — L983-990), started_at/finished_at instants, git_head (L921-933), per-case attempt evidence (attempts, retried, final_status, latency_ms, finish_reason, token_usage, documented, prompt_sha256 — L941-952), attempted/not-attempted ids (L996-1000), dispatch_states (L1002-1005), undocumented_cases, abort (case + bounded code, L1010-1018). The evaluator replays the document independently (the manifest is evidence only, never read by the evaluator) | `test_the_manifest_shape_is_exact`; `test_the_direct_report_builds_verifies_and_binds_the_run`; `test_failure_classifications_are_preserved_verbatim` | VERIFIED |

## 4. The two original blockers at the CURRENT endpoint

**Blocker 1 (sensitive exception disclosure): RESOLVED.** The
exception-to-output surface is explicit and bounded (row 1-3 above);
the adversarial redaction node (synthetic API key + bearer token + URL
with credentials + request secret) proves none of them reach
stdout/stderr/artifacts (exit 3, fixed message only).

**Blocker 2 (concurrent dispatch beyond an observed abort):
RESOLVED.** The strict dispatch-stop boundary is implemented and
deterministically proven (rows 4-6 above) — real-thread and
driven-future proofs, the cancelled/never-attempted distinction in the
manifest, in-flight preservation, and the exact manifest shape pin.

**No new defect found in this review.** The current endpoint was
inspected source-by-source against the §26.30/§26.31 contract and the
15 evidence rows; the 96 scripted-transport nodes of the two existing
suites pass unchanged; the 1.1.0 dry-run passes. If ChatGPT's
independent review finds a defect, the exact source location +
reproduction must be reported before any fix; only small concrete
fixes within the existing runner contract are authorized (no redesign
of capture, evaluation, transport, or artifact schemas).

## 5. State requested of ChatGPT

APPROVED / FROZEN status for the Q3-B-FU1-corrected runner (gate G1 of
record) — NOT claimed by this task. This matrix is the review
evidence; the approval act belongs to ChatGPT.
