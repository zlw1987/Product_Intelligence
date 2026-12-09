# SEMANTIC-V2-B2-B-FU1 — Evidence report (sensitive-data reviewed)

Phase: PRODUCT-INTEL.SEMANTIC-V2-B2-B-FU1 — bounded corrective review
of the B2-B implementation (F1–F3; the B2-B independent review of
record, verdict CHANGES REQUIRED — the B2-B architecture, policy
dispatch, shared persisted-state verifier, partition design and Web
workflow are substantially accepted — not redesigned).
Base: `0b51e232d8fbe173b9ba9c56feb6b8aeec718716` (B2-B endpoint of
record, branch `feature/vendor-refresh-web`; parent `82b67b0904d8ecd11268ef44fa03bb304bc1c71c`
is the B2-A-FU2 endpoint).
Runtime of record: Python 3.14.7, Django 5.2.17, pytest 9.1.1,
isolated test DB (in-memory SQLite for the suite; throwaway file
SQLite for the diagnostic repro scripts).

## 1. Collection manifests (independently accessible, exact)

| Artifact | Contents |
| --- | --- |
| `tmp_sv2b2b_col_final_nodes.txt` | the 9,381 base manifest of record (B2-B final — RE-VERIFIED as this phase's baseline; not regenerated) |
| `tmp_sv2b2bfu1_col_cur_nodes.txt` | 9,403 sorted node IDs (final FU1 code) |
| `tmp_sv2b2bfu1_added_nodes.txt` | 23 added node IDs |
| `tmp_sv2b2bfu1_removed_nodes.txt` | 1 removed node ID (the F2 authorized replacement of record — the half-recorded-price refusal pinned by the defective B2-B contract) |
| `tmp_sv2b2b_collect_api.py` | the collection script (reused read-only: `python tmp_sv2b2b_collect_api.py <out>`) |

Delta: 9,381 → 9,403 (+22 net; 23 added / 1 removed; 0 skipped / 0
xfailed / 0 deselected). Added: 9 F1 pure binding nodes
(`TestAuthorizationCalculationBinding`) + 3 F2 pure nodes (replacing 1)
+ 7 execution nodes (2 F2 real-DB + 5 F1 consumer-equivalence) + 4 web
nodes (2 F2 real-DB + 2 F1 live-surface).

## 2. Full regression (ONE invocation — console and JUnit from the SAME run)

- Start 2026-12-09T00:54:07Z; 851.79 s; exit 1.
- `tmp_sv2b2bfu1_full_run.txt` (console) + `tmp_sv2b2bfu1_full_junit.xml`
  (JUnit from the same invocation).
- JUnit: tests attr 9,466 = 9,403 items + 63 subtests (the 63-subtest
  baseline PRESERVED); testcase elements 9,403 = the collected items;
  failures 33, errors 0, skipped 0.
- Console: 9,370 passed + 33 failed + 63 subtests passed. NOTE OF
  RECORD: this environment's redirected capture drops pytest's final
  count line (demonstrated on small runs — the line is absent from
  redirected stdout/stderr while it is present in the B2-B terminal
  capture of record); a reconciliation line, clearly labeled as derived
  from the JUnit of the SAME invocation, is appended to the console of
  record.
- Reconciliation: 9,403 − 33 = 9,370 ✓; 9,370 + 33 + 63 = 9,466 ✓.
- The 33 failed = the 33-node PERSISTENT baseline of the B2-A-FU1 era
  NODE-FOR-NODE (24 CRLF raw-byte digest pins + 9 persistent preview
  fixtures; `diff` vs `tmp_sv2b2afu1_full_failed_sorted.txt` empty
  modulo CRLF; 0 missing; 0 new persistent) + 0 WinError members
  (the documented load-sensitive WinError 50/6 Popen class did not
  surface under this run's workstation load — per-run variability, the
  documented class; the B2-B run surfaced 13 members, this run 0).
  The FX test `test_usd_equivalent_identical_live_vs_cache_hit` PASSED
  in this run (consistent with the F3 demonstrated root cause — its
  failure is state-dependent on the live vendor server, not code-
  deterministic).
- The 33 historical environment failures remain UNRESOLVED — a
  comparison reference, not permission to skip.
- ZERO failures among the 23 added / 1 replaced FU1 nodes; ZERO
  failures in any file changed by FU1.
- `manage.py check` 0 issues (0 silenced); `makemigrations --check
  --dry-run` No changes detected (no model change; no migration).

Failure manifest: `tmp_sv2b2bfu1_full_failed_sorted.txt` (33 nodes).

## 3. Focused end-to-end record (authority / variant / FX / Web / replay)

- 9-file focused batch (pure boundary + both b2 isolation suites + FX
  cache authority + both replay authority suites + compact quote public
  replay + B2 confirmation + B2 representation): **251 passed** (one
  invocation).
- 14-file boundary + product batch (web boundaries + runs boundaries +
  aggregation / identity / listing-normalization boundaries + review
  admission + human review + replay authority x2 + compact quote public
  replay + candidate production + B1 persisted evidence + the two b2
  isolation suites + the pure boundary): **820 passed + 1 failed** —
  the 1 failed = `tests/runs/test_research_run_boundaries.py::
  test_the_domain_still_imports_without_django_present`, the documented
  load-sensitive WinError 50/6 clean-interpreter Popen member (PASSES
  in isolated execution — demonstrated in the same session).

## 4. F1 — the authorization-to-calculation binding (demonstrated)

- The pure boundary now reuses the existing B1/B2 complete evidence-
  binding and classification rules (single-sourced in
  `research/semantic_v2_review_admission`: `_verify_record_binding` +
  `_verify_complete_evidence_binding` + `derive_v2_advisory_
  classification`) — the same rules the confirm guard and the trusted
  partition apply (ONE verification rule preserved).
- Negative coverage (9 pure nodes): identical structural fields with a
  different price (commercial evidence binding refused); identical
  structural fields with a different candidate raw description (product
  evidence binding refused); a different request description and an
  absent request description (the artifact's persisted target
  description binds the supplied request — joint absence is agreement);
  an incompatible ledger decision (NO_MATCH + ALWAYS_HARD PRODUCT_
  FAMILY — re-derives to a bounded refusal); variant ledger content
  (MATCH + REVIEWABLE REVISION_OR_SUFFIX — re-derives to VARIANT_
  SUSPECTED); duplicate authorization indices in the aggregation and in
  the QUOTE PROJECTION (the new refusal — previously a silent
  `sorted()` dedup would have projected two rows for one listing); and
  the positive control (the bound artifact over its own recorded
  observation + the bound request still passes — the R3-AS-AMENDED
  property preserved: internal consistency + input binding is not
  proof of database authenticity; the pinned fabrication-property tests
  are unchanged and passing).
- Three-surface coverage: the live web report, the authorized / vendor
  replay, and the public / vendor-denied replay each hand their own
  freshly loaded snapshot (row + decoded result — the pair) into the
  trusted partition service; the service establishes the COMPLETE
  EQUIVALENCE with its own verified load (run binding, row identity,
  schema version, raw payload, publication instant, decoded result
  equality, request identity) — any disagreement fails the whole
  invocation closed; the v2 calculation runs over the partition's
  verified decoded result (`verified_price_result`). Demonstrated:
  equivalence proven and carried (positive); partial pair refused;
  foreign row refused; a stale consumer decode (same request, different
  assessment price) refused on BOTH replays (bounded error — never a
  mixed calculation) and failing the V2 price surface closed on the
  live report (200 — never a 500; no Reviewed Price; no verified
  contribution). No legacy V1 fallback (the V2 paths refuse; unknown
  persisted policies fail closed — unchanged).

## 5. F2 — the incomplete variant commercial evidence (demonstrated)

- `tmp_sv2b2bfu1_f2_repro.py` / `tmp_sv2b2bfu1_f2_repro.txt` — the
  reproduced pre-fix failure over REAL persisted CONFIRMED suspected-
  variant candidates (throwaway file SQLite; the pre-fix producer +
  class bytes extracted READ-ONLY from `0b51e23` via `git show` and
  patched into the throwaway process for the demo only):
  * price without currency → PRE-FIX `ValueError: price_amount and
    price_currency must be both present or both absent (no half-
    recorded price evidence)` on ALL THREE surfaces (authorized replay,
    public replay, live web report — the unbounded ValueError is a 500
    on the live report);
  * currency without a valid numeric price (`price_text="on request"`)
    → the same PRE-FIX crash on all three surfaces;
  * POST-FIX: the offer preserves the independently recorded channels
    (`Decimal("1500")` + `None`; `None` + `"USD"`), both replays
    succeed, the live report renders 200 with the truthful labels
    (`1500 (currency not recorded)` / `USD (amount not recorded)`),
    the snapshot publication instant is labeled `Price snapshot
    recorded` (never `Retrieved`), and the variant contributes nothing
    to same-product pricing (no HUMAN_CONFIRMED / AI rows; the Machine
    Price snapshot stays byte-identical — pinned in the committed real-
    DB integration tests: 2 execution nodes + 2 web nodes).
- The normalizer's independent-missing support is demonstrated in the
  same record (price-only → `price_amount=1500, currency_code=None, no
  normalization issue`; currency-only → `price_amount=None,
  currency_code=USD`; invalid price text → `price_amount=None` with the
  bounded `INVALID_PRICE` issue + the recorded currency).

## 6. F3 — the FX "regression" (root cause demonstrated; frozen-
contract defect STOP + REPORTED)

- The committed B2-B full-run JUnit of record (`tmp_sv2b2b_full_junit.
  xml` — PRESERVED UNCHANGED) records
  `tests/execution/test_fx_cache_authority.py::TestAuthorityInvariance::
  test_usd_equivalent_identical_live_vs_cache_hit` as a BUSINESS
  assertion failure: `AssertionError: assert ['$1,858.780000 USD'] ==
  ['$6,388.71 U...8.780000 USD']` (test line 313) — NOT a WinError
  subprocess failure. The B2-B record's attribution of this node to the
  load-sensitive WinError 50/6 Popen class ("incl. the FX member proving
  no FX regression") was INACCURATE — the JUnit's 13 WinError members
  are exactly the 13 subprocess / import-boundary Popen tests (domain
  1, evaluation 1, providers 3, research 4, runs 1, scripts
  SubprocessFailClosed 2); the persistent-baseline composition in that
  run was 24 CRLF pins + 8 preview fixtures + this FX assertion (one of
  the 9 preview nodes, SubprocessFailClosed::test_refusal_...,
  manifested as a WinError member in that run). The correction of record
  is applied in the STATUS B2-B section and in `tmp_sv2b2b_evidence.md`
  (the original XML / console unchanged).
- `tmp_sv2b2bfu1_fx_repro.py` / `tmp_sv2b2bfu1_fx_repro.txt` — the
  DETERMINISTIC closed reproduction (zero external network — a local
  loopback vendor server answering a canned bounded section body, the
  same PROD-FIX1/FU3 wire template the 4D-B integration tests prove
  usable, with the FX test's fixture MPN and the recorded price):
  * Scenario A (asymmetric live response — lookup #1 HTTP 500 / lookup
    #2 200 with the canned 6388.71 USD body): reproduces the recorded
    failure BYTE-FOR-BYTE — live `['$1,858.780000 USD']` vs hit
    `['$6,388.71 USD', '$1,858.780000 USD']`; the extra row is a
    `VENDOR_API` row at price 6388.71 USD (the USD pass-through at the
    persisted price's own two-decimal exponent, in the vendor-row
    position before the public rows) from the run's persisted
    `ResearchSupplementSnapshot`;
  * Scenario B (env absent): zero vendor calls, the assertion PASSES;
  * Scenario C (symmetric server): both runs carry the identical vendor
    row, the assertion PASSES — the failure requires ASYMMETRIC live
    responses, i.e. mutable external vendor data, not a code defect.
- Root cause (demonstrated): the 8A-FX-A1 test executes the REAL
  pipeline (`execute_research_run`) WITHOUT neutralizing the
  workstation's ambient `PI_VENDOR_LOOKUP_BASE_URL` (set on this
  machine to the production vendor endpoint — the recorded F-2
  deployment security HOLD territory); the 4D-B vendor adapter performs
  its one network call through a dedicated cached `OpenerDirector`
  (`_get_vendor_opener`) that the test's `urllib.request.urlopen` patch
  does NOT cover — so live mutable vendor data can enter one run's
  persisted supplement and project a quote row into the replayed
  compact quote.
- Pre-B2-B mechanism (the "reproduce against the approved pre-B2-B
  endpoint" requirement): `git diff 82b67b0 0b51e23` over the FX test,
  the orchestration vendor / FX steps, the vendor adapter, and the FX
  modules is EMPTY — the mechanism is byte-identical at the approved
  pre-B2-B endpoint; the test PASSED in the B2-A-FU1 and B2-A-FU2 full
  runs of record (`tmp_sv2b2afu1_full_junit.xml` /
  `tmp_sv2b2afu2_full_junit.xml` — preserved unchanged), and the
  ordered pre-execution-subset run of this phase
  (`tmp_sv2b2bfu1_fx_repro1.txt` — the 15 execution files before the FX
  file + tests/domain, ambient env as-is) PASSES the FX test with 1
  failed = the documented WinError Popen member — the failure is state-
  dependent on the live vendor server, and isolation passing alone was
  NOT accepted as root cause (the deterministic repro above is the
  demonstration).
- Per the review instruction the frozen-contract defect is STOP +
  REPORTED: NO change to the test or its original assertion in this
  phase; the defect awaits its own authorized correction (a future
  bounded task — neutralize the ambient vendor environment in the
  8A-FX-A1 test / assert its absence, consistent with the F-2 HOLD
  boundary on ambient all-address vendor access).

## 7. Changed-file inventory (production + tests)

Production (6): `product_intelligence/research/semantic_v2_price_
authority.py`, `product_intelligence/runs/semantic_v2_price_authority.
py`, `product_intelligence/web/views.py`, `product_intelligence/web/
presentation.py`, `product_intelligence/execution/compact_quote_replay.
py`, `product_intelligence/execution/compact_quote_public_replay.py`.
Tests (3): `tests/research/test_semantic_v2_price_authority.py` (+12
net: 9 F1 + 3 F2 replacing 1 — the 1 removed node is the authorized F2
replacement of record; no other test deleted / renamed / weakened /
skipped / xfailed / deselected), `tests/execution/test_semantic_v2_b2_
price_isolation.py` (+7), `tests/web/test_semantic_v2_b2_price_
isolation.py` (+4).
Docs: `docs/PRODUCT_INTELLIGENCE_STATUS.md` (this section + the B2-B
attribution correction + the B2-B status / Next updates), `docs/
PRODUCT_INTELLIGENCE_PLAN.md` (AD-105 + the AD-104 status / B2-B3 spec-
note corrections), `tmp_sv2b2b_evidence.md` (the B2-B evidence report
attribution correction of record — the original XML / console
unchanged).
Evidence (committed, unique `tmp_sv2b2bfu1_*` names — no previous
artifact overwritten): the collection manifests (9,403 current; 23
added; 1 removed), the ONE full invocation's console + JUnit, the
33-node failed manifest, the F3 repro script + transcript + the ordered
subset transcript, the F2 repro script + transcript, and this report.
No migration (no model change).

## 8. Sensitive-data review

Credential / token / private-key / provider-key scan over every FU1
evidence artifact: CLEAN (the only hits are test-node names — the
frozen capability-token contract classes and the Serper api-key
behavior tests — and record-keeping words; no credentials, no keys,
no hostnames). The F3 repro transcripts contain ONLY the loopback
server address class (127.0.0.1 + an ephemeral port — never even
printed), the canned synthetic vendor body (explicitly synthetic
sentinel vendor name / warehouse — no real upstream metadata), the
fixture MPN, and the recorded display strings; the reproduction was
closed-network (zero external HTTP). The workstation's ambient
`PI_VENDOR_LOOKUP_BASE_URL` literal value is deliberately NOT committed
anywhere in this evidence set (the production vendor endpoint is the
F-2 HOLD subject); the repro uses a loopback substitute that
demonstrates the identical mechanism. The B2-B evidence of record
(re-attributed, not rewritten) contains only the previously committed
sha256 digest-pin values.

## 9. Original evidence accessibility (independent review)

The original B2-B artifacts of record — `tmp_sv2b2b_full_junit.xml` /
`tmp_sv2b2b_full_run.txt` (the preserved, unchanged full-run pair),
`tmp_sv2b2b_full_failed_sorted.txt`, `tmp_sv2b2b_evidence.md` (the
corrected report), `tmp_sv2b2b_col_*.txt`, `tmp_sv2b2b_isolated11.txt`
/ `tmp_sv2b2b_isolated12.txt`, `tmp_sv2b2b_focus1.txt` /
`tmp_sv2b2b_focus2.txt`, `tmp_sv2b2b_pure.txt`, `tmp_sv2b2b_recheck.txt`,
`tmp_sv2b2b_collect_api.py` — are committed in the repository root and
directly accessible; the B2-A-FU1 / FU2 full-run JUnit of record
(`tmp_sv2b2afu1_full_junit.xml`, `tmp_sv2b2afu2_full_junit.xml`) remain
committed and unchanged (the pre-B2-B FX test PASS records cited in §6).
