# Work plan — PRODUCT-INTEL.SEMANTIC-V2-QUALIFICATION-FINAL-PREFLIGHT

Base SHA: 5d5ed0d4ccc311442da7a57d26bb6301aaa9c383
Branch: feature/vendor-refresh-web
Baseline: 9,453 collected test nodes (re-verified at the starting SHA before
any change — tmp_sv2q3bpfl_col_base.txt).

ChatGPT independent review decisions of record (input to this task):
obsolete diagnostic live-execution retirement APPROVED; historical
diagnostic budget defects CONTAINED BY RETIREMENT (not repaired); the
9,453 regression baseline ACCEPTED; the Q3-B-FU1 exception-disclosure and
dispatch-stop corrections accepted; the G1 canonical runner final approval
PENDING ONE CONCRETE APPEND-ONLY ARTIFACT CORRECTION; the G2
qualification policy contents APPROVED; the corpus 1.1.0 exposure caveat
ACCEPTED; formal qualification capture NOT YET AUTHORIZED; the production
activation and F-2 deployment security HOLD unchanged. No new framework,
no repetition of the historical experiments.

Workstreams:

1. G1 append-only correction (product_intelligence/evaluation/
   semantic_v2/live_capture.py): the runner reserves artifact paths at
   initialization (existence check) but write_artifacts() used
   Path.write_text() — a check-then-write race: an artifact appearing
   after initialization could be overwritten. Correction (smallest
   appropriate): both the manifest sidecar and the capture document are
   created EXCLUSIVELY (os.open with O_WRONLY | O_CREAT | O_EXCL) and are
   never truncated, replaced, or overwritten; a late collision is refused
   with a bounded LiveCaptureError (CLI exit 2 class — not the
   unexpected-failure exit 3, not a config error); no automatic retry
   under a new run id; the first successfully exclusive-written artifact
   is preserved as partial evidence; write_artifacts raises before any
   success can be reported when either required artifact cannot be
   written. Artifact names and schemas are unchanged; no redesign of the
   artifact writer, schema, dispatcher, transport, or evaluator. Focused
   regression tests (scripted transport only; ZERO real model calls):
   manifest collision after successful init; capture-document collision
   after successful init; sentinel bytes unchanged after each refusal;
   normal exclusive creation + strict loader round-trip.

2. G2 approved policy materialization
   (evaluation/semantic_v2_qualification/policy/
   qualification_policy_approved_1.json): a separately versioned
   APPROVED artifact on the existing policy schema v1 — corpus family
   PI-SEMANTIC-V2-QUALIFICATION, corpus 1.1.0 (digest
   14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd),
   frozen Prompt 2.1 (digest e2949e75…), candidate amax / qwen3.8-27b;
   the four approved thresholds preserved EXACTLY (0.99 / 0.90 / 0.99 /
   1.00); the eight hard safety gates remain mandatory and unchanged
   (harness-resident, not in the policy); the ACTUAL approval
   date/time; the approval authority identified accurately as ChatGPT
   acting as Product Intelligence project lead under the project
   governance workflow (no fabricated user approval, signature, or
   historical timestamp); the rationale updated to the explicit approval
   of record (the contradictory DRAFT-only wording is not retained).
   Draft-1 and draft-2 preserved byte-for-byte. Offline verification:
   applicable to 1.1.0; recognized APPROVED; NOT applicable to 1.0.0 or
   1.2.0; no-capture evaluation cannot produce QUALIFIED; safety
   failures retain precedence over approved policy + thresholds.
   The mechanical approval grants no production authority.

3. Qualification limitations preserved (recorded, not mechanical):
   the accepted exposure caveat (11/43 cases with recorded Prompt 2.1
   development exposure; 32/43 without; all 43 previously captured
   under Prompt 2.0; NOT a completely untouched independent holdout);
   RPUAT-060 / 062 / 074 remain in the development safety record; the
   final qualification review must separately inspect all seven
   ambiguous cases and any OUTSIDE_DEFENSIBLE MATCH outcomes. No
   evaluator metric changed, no new mechanical gate added.

4. Credential incident record (accurate, boolean-only): the previously
   disclosed working-JUnit credential exposure. The committed artifacts
   are reported scan-clean; absence from the commit does NOT establish
   absence from other logs or caches. Credential rotation is an
   operator / security-owner action — OUTSTANDING. No access / print /
   copy / persist / rotate of actual credentials in this task; no
   deletion of additional evidence; the incident is NOT claimed closed.

5. Validation: baseline collection re-check; focused suites (canonical
   live capture, FU1 safety, policy, evaluator, runtime-boundary,
   execution-integration); ONE full regression over the final candidate
   bytes with exact node reconciliation (console + JUnit, SAME
   invocation) against the 33-node historical persistent failure
   reference; Windows subprocess flake allowlist NOT expanded;
   manage.py check; makemigrations --check --dry-run; the canonical
   Prompt 2.1 / corpus 1.1.0 capture DRY-RUN (exit 0; no transport /
   call / artifact). NO live capture executed. NO production
   activation. NO qualification flag or CURRENT_REVIEW_POLICY_VERSION
   change. NO git restore / reset / checkout / stash / clean / force
   push.

Completion: update PLAN (AD-110) + STATUS with the accepted G2 policy
approval, the G1 append-only correction pending final review, the
obsolete diagnostic retirement disposition, and the credential incident
+ outstanding operator action; commit + push to feature/vendor-refresh-web;
verify remote HEAD.
