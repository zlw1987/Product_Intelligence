# SEMANTIC-V2-B2-B — Evidence report (sensitive-data reviewed: clean)

Phase: PRODUCT-INTEL.SEMANTIC-V2-B2-B — Trusted price authority and
human-review product integration (B2-B1..B2-B4 + synchronous SV2-F).
Base: `82b67b0904d8ecd11268ef44fa03bb304bc1c71c` (B2-A-FU2 endpoint of
record, branch `feature/vendor-refresh-web`).
Runtime of record: Python 3.14.7, Django 5.2.17, pytest 9.1.1,
isolated in-memory SQLite test DB.

## 1. Collection manifests (independently accessible, exact)

| Artifact | Contents |
| --- | --- |
| `tmp_sv2b2b_col_base.txt` | per-file collection at the base (9,306 items) |
| `tmp_sv2b2b_col_base_nodes.txt` | 9,306 sorted node IDs (base) |
| `tmp_sv2b2b_col_cur_nodes.txt` | 9,381 sorted node IDs (final code) |
| `tmp_sv2b2b_col_final_nodes.txt` | 9,381 sorted node IDs (post-doc, verified stable — diff vs cur: empty) |
| `tmp_sv2b2b_added_nodes.txt` | 92 added node IDs |
| `tmp_sv2b2b_removed_nodes.txt` | 17 removed node IDs (= 12 authorized replacements of the temporary B2-A expectations + 5 same-name class moves; no other node removed) |
| `tmp_sv2b2b_collect_api.py` | the collection script (reproducible: `python tmp_sv2b2b_collect_api.py <out>`) |

Delta: 9,306 → 9,381 (+75 net; 92 added / 17 removed; 0 skipped / 0
xfailed / 0 deselected). New: 54 pure boundary nodes
(`tests/research/test_semantic_v2_price_authority.py`) + 3 execution
partition-refusal nodes + 4 web admitted-state nodes + 2 new web
lifecycle nodes + 13 auto-expanded members of EXISTING parameterized
boundary scans over the two new modules (all pass; no scan widened).

## 2. Full regression (ONE invocation — console and JUnit from the SAME run)

- Start 2026-12-07T19:36:41Z; 1085.97 s; exit 1.
- `tmp_sv2b2b_full_run.txt` (console) + `tmp_sv2b2b_full_junit.xml`
  (JUnit from the same invocation).
- JUnit: tests attr 9,444 = 9,381 items + 63 subtests (the 63-subtest
  baseline PRESERVED); testcase elements 9,381 = the collected items;
  failures 46, errors 0, skipped 0.
- Console: 9,335 passed + 46 failed + 63 subtests passed.
- Reconciliation: 9,381 − 46 = 9,335 ✓; 9,335 + 46 + 63 = 9,444 ✓.
- The 46 failed, classified from this JUnit node-for-node (B2-B-FU1
  F3 attribution correction — the XML / console below are preserved
  unchanged): 24 CRLF raw-byte digest pins + 8 persistent preview
  fixtures (in this run one of the 9 preview nodes, `TestSubprocess-
  FailClosed::test_refusal_happens_before_any_database_access`,
  manifested as a WinError Popen member) + 13 members of the
  documented load-sensitive WinError 50/6 Popen class (each `OSError
  [WinError 50|6]` at subprocess.py:1380/1431 `_get_handles` BEFORE
  any project code; per-run membership varies with workstation state
  — the class documented in the B1 / B2-A records; ALL 13 PASS in
  isolated execution — demonstrated in two isolated invocations after
  environment recovery, `tmp_sv2b2b_isolated11.txt` / `tmp_sv2b2b_
  isolated12.txt`) + 1 BUSINESS ASSERTION failure: `tests/execution/
  test_fx_cache_authority.py::TestAuthorityInvariance::test_usd_
  equivalent_identical_live_vs_cache_hit` (`AssertionError: assert
  ['$1,858.780000 USD'] == ['$6,388.71 U...8.780000 USD']` at
  test line 313). CORRECTION OF RECORD: the earlier attribution that
  counted this FX node among the 13 WinError members ("incl. the FX
  member ... proving no FX regression") was INACCURATE — the JUnit
  shows a business assertion failure, and the 13 WinError members are
  exactly the 13 subprocess / import-boundary Popen tests (none of
  them the FX test). Root cause demonstrated by B2-B-FU1 (deterministic
  closed repro over a local loopback vendor server, zero external
  network — `tmp_sv2b2bfu1_fx_repro.py` / `tmp_sv2b2bfu1_fx_repro.txt`):
  the 8A-FX-A1 test executes the real pipeline without neutralizing
  the ambient `PI_VENDOR_LOOKUP_BASE_URL`; the 4D-B vendor adapter's
  dedicated cached `OpenerDirector` is outside the test's `urllib.
  request.urlopen` patch, so live mutable vendor data projected the
  extra `VENDOR_API` row (`$6,388.71 USD` — USD pass-through at the
  persisted price's own two-decimal exponent, vendor position before
  the public rows) into one run's replayed compact quote; the recorded
  lists require an ASYMMETRIC live response (one lookup failed / one
  succeeded — repro scenario A reproduces the recorded failure
  byte-for-byte; controls B — env absent — and C — symmetric server —
  pass). The mechanism is PRE-B2-B (the FX test, the orchestration
  vendor / FX steps, the vendor adapter, and the FX modules are
  byte-identical between endpoints 82b67b0 and 0b51e23; the test
  passed in the B2-A-FU1 / B2-A-FU2 full runs) — reported per the
  B2-B-FU1 instruction, not speculatively fixed (test + original
  assertion unchanged).
- ZERO failures among the 75 added / replaced B2-B nodes; ZERO
  failures in any file changed by B2-B.
- The 33 historical environment failures remain UNRESOLVED — a
  comparison reference, not permission to skip.
- `manage.py check` 0 issues (0 silenced); `makemigrations --check
  --dry-run` No changes detected (no model change; no migration).

Failure manifest: `tmp_sv2b2b_full_failed_sorted.txt` (46 nodes).

## 3. Focused end-to-end record (product / authority / Web / replay)

Progress-mark reconciliation of the captured invocations (all from the
same final bytes; this environment's `-q` captures end on the warnings
block — the exit codes + zero F/E marks are the record):

- Web b2 isolation + execution b2 isolation + pure boundary: 92 marks,
  0 F/E, exit 0 (`tmp_sv2b2b_recheck.txt` — web 21 + execution 17 +
  pure 54).
- Pure boundary (new file): 54 marks, 0 F/E, exit 0
  (`tmp_sv2b2b_pure.txt`).
- 16-file frozen-surface batch (B2 confirmation + representation + V1
  review + human review + replay authority x2 + compact quote x3 +
  reviewed aggregation + admission record + candidate production +
  eligibility contract + compact quote report / presentation): 522
  marks, 0 F/E, exit 0 (`tmp_sv2b2b_focus2.txt`).
- 6-file boundary batch (execution b2 + research aggregation /
  identity / admission + runs boundaries + web boundaries): 657 marks
  = 655 passed + 2 failed (`tmp_sv2b2b_focus1.txt`) — the 2 failed =
  the documented load-sensitive WinError 50/6 clean-interpreter Popen
  members (each PASSES in isolated execution — demonstrated;
  `tmp_sv2b2b_iso.txt` untracked scratch record).
- Cross-file contamination check (of record): a combined batch of the
  intake / vendor-refresh web files surfaces 28 pre-existing
  order-sensitive isolation failures whose set is IDENTICAL node-for-
  node on the pristine HEAD worktree (demonstrated); under the
  full-suite ordering they all pass (absent from the full-run failure
  manifest).

## 4. Acceptance coverage (task §10 — where proven)

Positive: (1) U1 — web POST + execution replay + live report;
(2) U2 — web POST (`TestAllAdmittedStates...test_u2_sku_...`);
(3) U3 — web POST (`..._test_u3_partial_boundary_...`); (4) U4 — web
POST (`test_the_web_review_post_confirms_a_u4_candidate_through_the_service`);
(5) U5 in-shape near-miss MATCH — web POST
(`..._test_u5_in_shape_near_miss_match_...`); (6) SUSPECTED_VARIANT —
web + execution (labeled variant offer only); (7) undo / reject — web
POST lifecycle + both replays; (8) V1 historical controls — web
(`TestV1LiveReportControl`) + execution (`TestV1ReplayControl` +
`TestF2MixedPolicyLegacyIsolation`, unchanged); (9) V1/V2
business-projection equivalence — pure suite
(`TestV1V2BusinessProjectionEquivalence` — bucket contents, arithmetic,
exclusions, quote rows; version-envelope metadata excluded); (10)
three-surface replay equivalence + zero live work — execution
(`test_a_confirmed_v2_candidate_reproduces_the_same_review_derived_result`).

Negative: (11) UNREVIEWED HIGH exact-SKU V2 never auto-includes — web
(`test_unreviewed_v2_candidate_is_not_auto_included`); (12) confirmed
variant with V1-compatible assessment never enters same-product
authority — web + execution; (13) V1_FIRST + non-null V2 metadata
refused/isolated — web + execution (unchanged mixed-policy tests);
(14) V2_PRIMARY + null metadata refused — execution
(`TestB2BPartitionRefusals::test_a_v2_primary_confirmed_null_metadata_candidate_is_refused`);
(15) unknown persisted policy refused — web + execution (unchanged);
(16) tampered ledger digest / foreign row ID / wrong adapter /
mismatched assessment evidence — the 26 unchanged B2-A confirmation
nodes (shared verification — ONE rule) + web
(`test_the_web_review_post_refuses_an_unbound_v2_candidate`);
(17) coherent foreign target description — unchanged B2-A-FU1 F3
nodes (same shared verification at read time); (18) missing ledger /
NO_MATCH / UNCERTAIN / RUNTIME_FAILURE — unchanged B1 / B2-A nodes +
execution (`test_an_unconfirmed_v2_candidate_run_derives_no_review_authority`);
(19) hard identity conflicts excluded — execution
(`TestB2BPartitionRefusals::test_a_confirmed_candidate_with_a_hard_conflict_term_is_refused_from_price_authority`
— the genuine ALWAYS_HARD shape is already refused at admission);
(20) caller state / fabricated review state / cached-unsaved objects
cannot bypass the persisted-state service — execution
(`TestB2BPartitionRefusals::test_the_partition_service_refuses_caller_state_and_unsaved_runs`
+ unchanged `test_a_caller_mutated_in_memory_policy_cannot_bypass_the_guard`);
(21) no legacy v1 price-authority function on any V2_PRIMARY path —
execution (`test_the_shared_legacy_derivation_is_refused_for_v2_primary`)
+ the boundary firewalls (unchanged + re-pinned sets); (22) unknown
sales unit never normalized — pure (`TestVariantOfferAndSalesUnit`) +
web/execution variant pins; (23) missing / commercially ineligible
price evidence excluded after confirmation — web
(`test_a_confirmed_candidate_without_price_evidence_is_excluded_truthfully`)
+ pure (`test_a_confirmed_listing_without_a_price_is_excluded_truthfully`);
(24) public replay zero-knowledge — execution
(`test_a_confirmed_v2_candidate_reproduces_the_same_review_derived_result`:
zero vendor rows; the partition reads no ResearchSupplementSnapshot)
+ the unchanged public-replay authority suite; (25) Machine Price /
deterministic authority unchanged — execution (snapshot pinned
byte-identical across confirm + replay) + the unchanged deterministic
suites.

## 5. Changed-file inventory (production)

- NEW `product_intelligence/research/semantic_v2_price_authority.py`
  (the pure versioned boundary + variant offer + partition container)
- NEW `product_intelligence/runs/semantic_v2_price_authority.py`
  (the trusted persisted-state service + the shared verification rule)
- `product_intelligence/runs/__init__.py` (public exports)
- `product_intelligence/runs/ai_assisted_review.py` (confirm guard
  delegates to the shared verification — ONE rule)
- `product_intelligence/research/semantic_v2_review_admission.py`
  (additive single-sourced structural binding
  `v2_candidate_provenance_fields_bind`; check 7 reuses it)
- `product_intelligence/execution/compact_quote_replay.py`
  (version-first dispatch; additive `variant_offers` field)
- `product_intelligence/execution/compact_quote_public_replay.py`
  (same dispatch; zero vendor data; additive `variant_offers` field)
- `product_intelligence/web/views.py` (policy-aware surface + routing)
- `product_intelligence/web/presentation.py` (additive presentation
  fields + variant offer builder)
- `product_intelligence/web/templates/web/research_detail.html`
  (V2 review section + Variant Offers section)
- `product_intelligence/web/templates/web/_ai_candidate_card.html`
  (V2 proposal framing + actions + price note + RAW description)

Changed test files: the two b2 price-isolation suites (authorized
replacements + new nodes), `tests/research/test_semantic_v2_price_
authority.py` (NEW, 54 nodes), `tests/research/test_semantic_v2_review_
admission.py` (firewall re-pins), `tests/runs/test_research_run_
boundaries.py` (allowlist re-pins), `tests/research/test_price_
aggregation_boundaries.py` + `tests/research/test_research_identity_
boundaries.py` (module-scan re-pins), `tests/web/test_web_boundaries.py`
(web import allowlist), `tests/research/test_listing_normalization_
boundaries.py` (Decimal whitelist re-pin — authorized, disclosed).

Docs: `docs/PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT.md`
(R3 amendment, narrow), `docs/PRODUCT_INTELLIGENCE_PLAN.md` (AD-104 +
AD-103 status), `docs/PRODUCT_INTELLIGENCE_STATUS.md` (B2-B section +
B2-A-FU2 status).

## 6. Sensitive-data review

Credential / token / private-key / provider-key scan over every
committed evidence artifact: CLEAN (only sha256 digest-pin values from
the documented CRLF pin class — evidence values already committed in
prior phases).
