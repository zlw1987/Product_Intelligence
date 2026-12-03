# PRODUCT-INTEL.SEMANTIC-V2-B1-FU2 — review evidence (concise)

Bounded corrective review of the B1-FU1 implementation (F1-F5), per the
B1-FU1 independent review of record (verdict: CHANGES REQUIRED).
Base: `99e6f9c55d74d7a9ab7879b81061b1012ad15f19` (branch
`feature/vendor-refresh-web`). Expected collection baseline: 9,116 —
re-verified before any change.

## 1. Persisted-state ownership (F1)

`admit_v2_review_from_persisted_run(run, assessment_index, *,
variant_attestation=None)` in
`product_intelligence/execution/semantic_decision_persistence.py` now
reads NOTHING from the caller instance except its identifier:

1. persisted ResearchRun — `ResearchRun.objects.get(pk=run.id)` (missing
   / unsaved / ghost identity → `SemanticDecisionV2AdmissionError`);
2. its OWN PriceIntelligenceSnapshot — explicit run-bound query
   `PriceIntelligenceSnapshot.objects.get(run_id=persisted_run.id)`
   (never the caller's cached related object), decoded at the recorded
   schema version;
3. the ledger for the SAME (run, assessment_index) —
   `load_semantic_decision` (digest verification + strict codec
   dispatch).

Before any V2-specific record field is accessed, the loaded row is
gated as the decoded V2-PERF record under the SUPPORTED five-axis
V2-PERF contract binding (`_require_v2_perf_record`, shared with the
pure derivation). A coherent V1 row (written through the trusted
service path) fails closed with a bounded `V2ReviewAdmissionError`.
The existing complete candidate evidence binding and pure
classification are reused unchanged. No candidate creation,
confirmation, or price authority.

## 2. Actual integration tests (F2)

Preserved FU1 rule-level nodes (unchanged): `test_missing_run_id_
fails`, `test_cross_run_record_substitution_at_trusted_load_fails`,
`test_a_persisted_record_with_a_foreign_description_fails_at_the_bound_
entry`.

NEW `TestF2TrustedPersistedBoundary` (13 nodes) + 2 packaging nodes —
each calls the ACTUAL entry over real persisted state (isolated test
database; the complete authority boundary is never mocked; out-of-band
surgery confined to the ledger row, the documented tamper path):

| node | negative guarantee (each with a positive mirror) |
| --- | --- |
| `test_unsaved_caller_run_field_modification_is_ignored_by_the_bound_entry` | caller's unsaved run field modification |
| `test_modified_cached_snapshot_payload_is_ignored_by_the_bound_entry` | caller's modified cached snapshot payload |
| `test_foreign_cached_snapshot_association_is_ignored_by_the_bound_entry` | foreign cached snapshot association |
| `test_foreign_cached_snapshot_cannot_fabricate_a_missing_snapshot` | cached association cannot fabricate a missing persisted snapshot |
| `test_an_unsaved_run_identity_fails_closed` | missing expected run identity (unsaved) |
| `test_a_missing_run_identifier_fails_closed` | missing expected run identity (no identifier) |
| `test_a_ghost_run_identity_fails_closed` | missing expected run identity (unresolvable) |
| `test_a_missing_assessment_index_argument_fails_closed` | missing / malformed assessment index |
| `test_wrong_persisted_run_binding_fails_closed` | wrong persisted run binding |
| `test_wrong_persisted_assessment_index_binding_fails_closed` | wrong persisted index binding (sole disagreement) |
| `test_a_coherent_foreign_target_description_record_fails_at_the_persisted_entry` | coherent foreign target-description record at the actual entry |
| `test_a_coherent_foreign_candidate_description_record_fails_at_the_persisted_entry` | coherent foreign candidate-description record at the actual entry |
| `test_a_v1_ledger_record_fails_closed_at_the_persisted_entry` | wrong ledger adapter / contract |
| `test_tray_or_factory_pack_with_unknown_quantity_does_not_ground_packaging_quantity` | recorded kind ≠ recorded quantity (F3) |
| `test_tray_or_factory_pack_with_published_quantity_grounds_packaging_quantity` | published quantity grounds (F3 mirror) |

Firewall strengthened (AST call-site verification,
`_classifier_call_sites`): exactly ONE production call of
`derive_v2_advisory_classification` — inside the bound admission entry
— and ZERO production calls of `is_v2_review_admissible` anywhere;
every original name-presence contract preserved outside the
authorized exception.

## 3. Changed files (complete)

Production (2):
- `product_intelligence/research/semantic_v2_review_admission.py` —
  `_require_v2_perf_record` gate; TRAY_OR_FACTORY_PACK unknown-quantity
  (g2) correction; absent-ledger wording.
- `product_intelligence/execution/semantic_decision_persistence.py` —
  trusted persisted-state ownership + record contract gate in the
  bound entry; docstrings.

Tests (2):
- `tests/execution/test_semantic_v2_b1_persisted_evidence.py` — 15 new
  nodes + helpers (`_place_row_out_of_band`, `_reanchor_record`,
  `_v1_artifact`) + wording corrections.
- `tests/research/test_semantic_v2_review_admission.py` — firewall
  call-site verification (original checks preserved).

Docs (3):
- `docs/PRODUCT_INTELLIGENCE_PLAN.md` — AD-099 wording narrowed + new
  AD-100 of record.
- `docs/PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT.md` —
  §4.1 g2 packaging clause + NO_LEDGER_RECORD clause + §4.3 / P3 /
  guard-17 interpretation clauses (narrow).
- `docs/PRODUCT_INTELLIGENCE_STATUS.md` — FU2 current-state section +
  B1 section wording (narrow) + FU1 evidence correction note.

Evidence artifacts (new; inventory below, all reviewed for sensitive
data — test data only, no keys / credentials / URLs outside
`example.com` fixtures):
- `tmp_sv2b1fu2_full.xml` — full-suite JUnit (same invocation as the
  console).
- `tmp_sv2b1fu2_run.txt` — full-suite console (same invocation;
  cp1252-encoded, as captured by `tee`).
- `tmp_sv2b1fu2_focused.xml` — focused B1 JUnit (187 passed).
- `tmp_sv2b1fu2_col_base_nodes.txt` / `tmp_sv2b1fu2_col_cur_nodes.txt`
  / `tmp_sv2b1fu2_col_final_nodes.txt` — node lists (9,116 / 9,131 /
  9,131).
- `tmp_sv2b1fu2_added_nodes.txt` (15) / `tmp_sv2b1fu2_removed_nodes.txt`
  (empty).
- `tmp_sv2b1fu2_full_failed_sorted.txt` — the 45 failing nodes.
- `tmp_sv2b1fu2_collect_api.py` — collection script (pytest API).
- `tmp_sv2b1fu2_evidence.md` — this document.
- `tmp_sv2b1fu2_commit_msg.txt` — commit message.

Working scratch (NOT committed): `tmp_sv2b1fu2_probe*.txt`,
`tmp_sv2b1fu2_focused0..3.txt`, `tmp_sv2b1fu2_batch_*.txt`,
`tmp_sv2b1fu2_webfiles_probe.txt`, `tmp_sv2b1fu2_winerr_isolated*.txt`,
`tmp_sv2b1fu2_domfile.txt`, `tmp_sv2b1fu2_col_base.txt`,
`tmp_sv2b1fu2_col_base_err.txt`, `tmp_sv2b1fu2_ad100_row.txt`,
`tmp_sv2b1fu2_status_section.txt`.

## 4. FU1 evidence reconciliation (F4)

- `tmp_sv2b1fu1_full.xml`: junit; started 2026-12-02T15:11:17
  (timestamp attribute); 866.459 s (≈ ends 15:25:44); 9,116 testcase
  elements; 33 failures = node-for-node the endpoint `9cee914`
  33-node baseline (verified against `tmp_sv2a2_full_junit.xml`; 0
  missing).
- `tmp_sv2b1fu1_run.txt`: console; 904.87 s; 9,081 passed + 35 failed
  + 63 subtests; mtime 15:40 — consistent with a SECOND run starting
  ≈15:25:45 (right after the junit run ended). The two durations are
  incompatible with a single invocation → the files are from two
  separate runs; the console run is the later one.
- The FU1 handoff (STATUS + commit message) reported them as ONE run
  with "9,072 passed + 35 failed" — 9,072 matches neither file
  (item-level passes: 9,083 in the junit run, 9,081 in the console
  run).
- The 2 extra console failures are NOT the WinError 50/6 subprocess
  class: `test_vendor_refresh_web_fu2.py::TestWrongParentChildBinding
  ::test_tampered_requested_mpn_latest_display_fails_closed` and
  `test_workbench_a1.py::ReportHeaderTests::test_created_header_omits_
  absent_timestamps_and_fabricated_values` — deterministic Django
  TestCase HTTP nodes (no subprocess). No tracebacks were recorded in
  the FU1 console capture, so no root cause is asserted.
- Reproduction in this session: both PASS isolated (2 passed, 0.99 s),
  PASS file-level (49 passed across the two files), and PASS in the
  FU2 full-suite run (both present as PASSED in
  `tmp_sv2b1fu2_full.xml`). No genuine production or frozen-contract
  defect found; no test weakened; no speculative change.
- Neither FU1 file was overwritten or reconstructed.

## 5. Exact collection delta

9,116 → 9,131 (+15; 0 removed / 0 renamed / 0 skipped / 0 xfailed / 0
deselected). Added nodes: the 13 TestF2TrustedPersistedBoundary + 2
TestF3PackagingAgreementGrounding nodes listed in §2. Re-verified
post-doc: 9,131.

## 6. Matching console/JUnit regression (F5)

ONE invocation, console + JUnit together (start 2026-12-02T17:54:51,
846.802 s): 9,194 junit cases (9,131 items + 63 subtests); 9,086
passed + 45 failed + 0 errors + 0 skipped; exit 1. Console FAILED set
== JUnit failure set (verified identical, 45 = 45).

The 45 = the 33-node baseline (node-for-node present; 0 missing) +
12 members of the documented WinError 50/6 subprocess-launch class —
each `OSError: [WinError 6] The handle is invalid` at Popen before any
project code executed:

```
tests/domain/test_domain_boundaries.py::test_domain_imports_without_django_network_or_llm_dependencies
tests/evaluation/test_evaluation_boundaries.py::test_loading_the_corpus_imports_no_framework_or_provider
tests/providers/test_provider_boundaries.py::test_http_pdf_imports_no_third_party_dependency
tests/providers/test_provider_boundaries.py::test_importing_the_page_boundary_pulls_in_no_third_party_dependency
tests/providers/test_provider_boundaries.py::test_importing_the_provider_boundary_pulls_in_no_third_party_dependency
tests/research/test_enterprise_ssd_boundaries.py::test_importing_enterprise_ssd_does_not_load_django
tests/research/test_enterprise_ssd_boundaries.py::test_importing_enterprise_ssd_pulls_in_no_third_party
tests/research/test_listing_normalization_boundaries.py::test_importing_the_research_core_still_pulls_in_no_third_party_dependency
tests/research/test_research_identity_boundaries.py::test_importing_the_research_core_pulls_in_no_third_party_dependency
tests/research/test_specification_boundaries.py::test_importing_specifications_pulls_in_no_third_party_dependency
tests/runs/test_research_run_boundaries.py::test_the_domain_still_imports_without_django_present
tests/scripts/test_preview_fixtures_safety.py::TestSubprocessFailClosed::test_refusal_happens_before_any_database_access
```

Per-run membership of this class varies with workstation state (this
run: 12; the B1 run: 2; the A1 record documents the same variation);
the allowlist is NOT expanded; the 33 baseline failures are a
comparison baseline, not permission to ignore tests. Zero failures
among the 15 added B1-FU2 nodes; zero failures in any file changed by
B1-FU2.

## 7. All exact failing nodes and demonstrated causes

- 33 baseline nodes — pre-existing workstation-class failures
  (24 CRLF raw-byte digest-pin + 9 preview-fixtures), node-for-node
  the endpoint `9cee914` record; unchanged by this phase (no
  digest-pinned file touched).
- 12 WinError 6 nodes (listed above) — demonstrated cause:
  `OSError: [WinError 6] The handle is invalid` in
  `subprocess.Popen._make_inheritable` (handle duplication) at Popen
  time, before any project code executed; the identical subprocess
  form succeeds in a fresh interpreter (verified: 5/5), and
  `tests/domain/test_domain_boundaries.py` alone passes 61/61 — the
  failure is process-handle state / workstation load, not a project
  defect.
- The 2 FU1 web nodes — did NOT fail in this run; see §4.

## 8. Git

- Base (start): `99e6f9c55d74d7a9ab7879b81061b1012ad15f19`
- Branch: `feature/vendor-refresh-web`
- Working-tree status at commit: only the listed production / test /
  docs / evidence files modified or added; no destructive Git command
  used. Commit + push of the bounded correction (SHA recorded in the
  commit message).

## Validation summary (exact)

- Focused B1: pure 122 passed; persisted 65 passed (junit of record
  `tmp_sv2b1fu2_focused.xml`: 187 passed).
- Batches: ledger + codec + replay + persistence 447 passed + 1 failed
  (known CRLF node); V1 review + A1 evidence + authority + contract +
  boundaries 601 passed + 11 failed (all the CRLF pin class); domain +
  web boundaries + runs 849 passed + 41 subtests + 2 failed (WinError 6
  class); V2 runtime + price codec + matching 212 passed; web security
  + review-candidate persistence 119 passed.
- Full suite: as in §6.
- `python manage.py check` — 0 issues (0 silenced).
- `python manage.py makemigrations --check --dry-run` — No changes
  detected.
