# PRODUCT-INTEL.SEMANTIC-V2-B2-A-FU2 — test evidence (reviewable)

Base endpoint of record: `338f4953d1e4953db2292d6608410c7555b72e8e`
(PRODUCT-INTEL.SEMANTIC-V2-B2-A-FU1, branch `feature/vendor-refresh-web`).
Expected collection baseline 9,294 — re-verified against the committed
FU1 final manifest (`tmp_sv2b2afu1_col_cur_nodes.txt`, 9,294 lines).
Installed runtime for every record below: Python 3.14.7, Django 5.2.17,
pytest 9.1.1, in-memory SQLite test database (the project's isolated
suite database via `tests/conftest.py`'s session bootstrap).

## 1. Committed FU1 artifacts (preserved, not overwritten, not reconstructed)

The FU1 evidence of record was untracked in the worktree; it is committed
byte-identical (original names, original mtimes' contents):

| file | role |
| --- | --- |
| `tmp_sv2b2afu1_col_base_nodes.txt` | exact baseline collected-node manifest (9,260 = B2-A endpoint) |
| `tmp_sv2b2afu1_col_cur_nodes.txt` | exact final collected-node manifest (9,294 = FU1 endpoint) |
| `tmp_sv2b2afu1_added_nodes.txt` | exact added-node manifest (34) |
| `tmp_sv2b2afu1_removed_nodes.txt` | exact removed-node manifest (0 bytes — empty) |
| `tmp_sv2b2afu1_full_junit.xml` | JUnit of the FU1 full run of record (ONE invocation) |
| `tmp_sv2b2afu1_full_run.txt` | console of the SAME invocation (the two failure sets verified equal node-for-node, per the FU1 record) |
| `tmp_sv2b2afu1_full_failed_sorted.txt` | exact failed-node manifest (33 nodes) |
| `tmp_sv2b2afu1_full_failed_analysis.txt` | machine-readable reconciliation (33 = 33-node baseline; NEW 0; MISSING 0; console == junit) |
| `tmp_sv2b2afu1_focused.txt` | focused-batch console record (848 passed + 9 subtests) |
| `tmp_sv2b2afu1_collect_api.py` | the collection script that produced the node manifests |

Not committed (scratch, preserved in the worktree):
`tmp_sv2b2afu1_commit_msg.txt` (commit message), `tmp_sv2b2afu1_orig_prod.py`
(pre-FU1 `runs/models.py` backup).

FU1 full-run reconciliation (from the artifacts of record):
- junit `<testsuite tests="9357" failures="33" errors="0" skipped="0"
  time="828.104" timestamp="2026-12-03T17:57:56">`
- junit `<testcase>` elements: 9,294 (= the 9,294 collected items)
- `tests` attribute − elements = **63** = the subtest count
- console: `33 failed, 9261 passed, 14 warnings, 63 subtests passed in
  829.72s`
- 33 failures = the 33-node persistent baseline node-for-node (24 CRLF
  raw-byte digest pins + 9 persistent preview fixtures; 0 new, 0 missing)
  + ZERO load-sensitive WinError 50/6 members surfaced in that run.

Recorded discrepancy (of note, not silently resolved): PLAN entry AD-102
states the FU1 full run as "9,294 junit cases, 9,259 passed + 35 failed …
838.69 s". The committed FU1 artifacts of record carry instead "9,261
passed + 33 failed, 63 subtests passed, 829.72 s" (console) and
`tests="9357" time="828.104"` (junit). The artifacts are authoritative;
AD-102's figures reference a superseded invocation of the same suite.
AD-102 is not rewritten; this note is the reconciliation of record.

## 2. FU2 evidence set (`tmp_sv2b2afu2_*`, committed)

| file | role |
| --- | --- |
| `tmp_sv2b2afu2_col_base_nodes.txt` | exact baseline collected-node manifest (9,294 — copied from the FU1 final manifest) |
| `tmp_sv2b2afu2_col_cur_nodes.txt` | exact final collected-node manifest (9,306) |
| `tmp_sv2b2afu2_added_nodes.txt` | exact added-node manifest (12: 10 F1 + 2 F2) |
| `tmp_sv2b2afu2_removed_nodes.txt` | exact removed-node manifest (0 bytes — empty) |
| `tmp_sv2b2afu2_full_junit.xml` | JUnit of the FU2 full run of record (ONE invocation) |
| `tmp_sv2b2afu2_full_run.txt` | console of the SAME invocation |
| `tmp_sv2b2afu2_full_failed_sorted.txt` | exact failed-node manifest |
| `tmp_sv2b2afu2_full_failed_analysis.txt` | machine-readable reconciliation (baseline comparison; console == junit) |
| `tmp_sv2b2afu2_focused.txt` | focused-batch console record (19 files) |
| `tmp_sv2b2afu2_repro_f1.py` | standalone F1 bypass reproduction (isolated test DB, installed Django) |
| `tmp_sv2b2afu2_repro_f1_before.txt` | PRE-fix behavior record (the four existing-identity UPDATEs accepted and the rows rewritten; phantom + creation controls) |
| `tmp_sv2b2afu2_repro_f1_after.txt` | POST-fix behavior record (every existing-identity change refused by the existing bounded errors; controls unchanged) |
| `tmp_sv2b2afu2_collect_api.py` | the collection script (FU2 output name) |

F1 demonstrated failure cause (pre-fix, exact): over installed Django
5.2.17 the guard `if not self._state.adding:` was the only entry to the
immutable-field checks, and Django's `_save_table` routes a pk-set,
non-force-insert save with `force_update=True` OR a non-empty
`update_fields` to an UPDATE of the claimed row regardless of
`_state.adding` — so a newly constructed instance carrying an existing
row's PK rewrote the persisted `review_engine_policy` (V1_FIRST →
V2_PRIMARY accepted) and the persisted `v2_review_admission`
(value-to-value, NULL-to-value, and value-to-NULL all accepted). F2
demonstrated failure cause (pre-fix, exact): `verify_v2_review_confirmation`
interpreted the record's binding fields (universal binding at check 4,
five-axis equality at check 5) BEFORE the V2-PERF contract gate (check 6)
— a coherent V1 record was misread as a five-axis binding mismatch
instead of the gate refusal, and a record lacking the binding attributes
raised `AttributeError: 'object' object has no attribute 'run_id'`
(unbounded) instead of the bounded refusal.

## 3. Reconciliation (exact)

- Collected items: **9,294 → 9,306 (+12; 0 removed / 0 renamed /
  0 skipped / 0 xfailed / 0 deselected)** — 10 F1
  `TestF1ExistingIdentitySaveBoundary` nodes + 2 F2
  `TestConfirmationVerifier` gate-ordering nodes.
- The 63-subtest baseline is PRESERVED: the subtests come from six
  unchanged files' `self.subTest(...)` loops (tests/execution/
  test_vendor_refresh_execution.py, test_vendor_refresh_network_boundary.py,
  tests/runs/test_research_run_lifecycle.py,
  test_research_run_row_invariant.py, test_vendor_refresh_claims.py,
  tests/web/test_research_report.py); none is touched by FU2.
- JUnit reporting in this environment: the pytest-junit `tests` attribute
  AGGREGATES the subtests (items + 63) while the `<testcase>` elements
  count items only — demonstrated node-for-node by the B2-A and FU1
  junit of record (`tests="9323"` / 9,260 elements; `tests="9357"` /
  9,294 elements). FU2 full run (ONE invocation, 2026-12-03T19:10:55,
  873.881 s; `tmp_sv2b2afu2_full_junit.xml` + `tmp_sv2b2afu2_full_run.txt`):
  - collected items: **9,306**
  - junit `tests` attribute: **9,369** = 9,306 items + **63 subtests**
    (the 63-subtest baseline preserved)
  - junit `<testcase>` elements: **9,306**
  - junit: 34 failed + 0 errors + 0 skipped
  - console: `34 failed, 9272 passed, 14 warnings, 63 subtests passed
    in 874.46s` (exit 1)
  - console == junit failure sets node-for-node: **True**
  - the 34 = the 33-node PERSISTENT baseline node-for-node (24 CRLF
    raw-byte digest pins + 9 persistent preview fixtures; 0 missing;
    0 new persistent) + **1 load-sensitive WinError 50/6 clean-
    interpreter Popen member**
    (`tests/domain/test_domain_boundaries.py::test_domain_imports_
    without_django_network_or_llm_dependencies` — demonstrated cause:
    `OSError: [WinError 6] The handle is invalid` at `_make_inheritable`
    (subprocess.py:1431), the clean-interpreter Popen before any project
    code; per-run membership of this class varies with workstation
    state — the FU1 full run surfaced 0 of the class, the FU2 focused
    batch surfaced 1 member of the same class; PASSES in isolated
    execution: file-level 61 passed). The 33 historical environment
    failures remain unresolved; they are a comparison reference, not
    permission to ignore or skip tests.
  - zero failures among the 12 added FU2 nodes; zero failures in any
    file changed by FU2.

## 4. Sensitive-data review

Every committed evidence file above was scanned for credential patterns
(long token strings, `api_key`/`password`/`Bearer` assignments, private
key blocks) and contains none; the artifacts carry only test-node
identifiers, pytest/JUnit output, and the two small repro transcripts
(which include random UUIDs of throwaway isolated-DB rows — not
access-control material, per the model's own opacity note). Hostname
strings in the JUnit headers are the workstation name, consistent with
the already-committed B1-FU2 evidence of record.
