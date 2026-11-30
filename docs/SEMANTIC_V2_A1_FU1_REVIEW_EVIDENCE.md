# SEMANTIC-V2-A1-FU1 — Corrective review evidence of record

Phase: **PRODUCT-INTEL.SEMANTIC-V2-A1-FU1** (bounded corrective review of the
SEMANTIC-V2-A1 implementation).
Feature branch: `feature/vendor-refresh-web`.
A1 endpoint (base commit of this review):
`336fab87c44e026e814c5e2a01dc4c3d78458279`.
Pre-A1 base: `66c6ab1a8238f3f164f5b93a97e8749828feb7db` (FINAL-GATE design
endpoint).
Review verdict of record: **CHANGES REQUIRED** (F1 bound the RAW description
evidence; F2 audit the failing digest pin; F3 reconcile every full-suite
failure; F4 preservation review). This document is the FU1 evidence report.
No sensitive data is contained in it.

---

## F1 — Bound RAW description evidence (corrected)

### Finding of record

The A1 `Product.description` extraction carried the accepted text into
`ListingObservation.description_text`, the schema-2 snapshot payload, the
V2 `raw_specification_text` channel, the prompt, and the ledger with **no
description-specific size limit**. A page can publish an arbitrarily large
JSON-LD description; the model-facing V2 input is one rendered channel per
candidate, so an unbounded publication is an unbounded model input.

### Correction (bounded, no redesign)

One explicit, defensible limit is chosen and documented:

> **`MAX_DESCRIPTION_TEXT_LENGTH = 10_000` characters of ACCEPTED text**
> (accepted = after the contract's existing surrounding-whitespace
> normalization, strip-or-None). Defined in
> `product_intelligence/research/listings.py`, exported additively through
> `product_intelligence.research` (`MAX_DESCRIPTION_TEXT_LENGTH`).

Rationale consistent with the supported V2 input budget (recorded on the
constant itself):

* The V2 route is pinned on `amax/qwen3.8-27b` (primary) and
  `vllm-262k/Qwen3.6-27B-262K` (fallback, **262,144-token context**) with a
  pinned **32,768-token output** budget and the frozen prompt 2.0's fixed
  system section (~9.6k characters).
* One V2 call carries at most ONE candidate description channel.
  10,000 characters project to at most 10,000 tokens under the worst-case
  one-token-per-character bound — under 4% of the supported 262,144-token
  context — so a page-published description can never push a supported V2
  call past its input budget (output budget untouched).
* The bound sits far above every recorded real publication (largest
  recorded fixture description: 720 characters — oempcworld; samsung: 152),
  so accepted evidence is never cut by it.

Behavior (fail-safe; no truncation anywhere; no structured inference):

| Surface | Oversized accepted description (> 10,000 chars) |
| --- | --- |
| `ListingObservation` (extracted, **directly constructed**, or codec-decoded) | `description_text` stays explicitly `None` (unsupported content — the same representation as a non-scalar publication). Never truncated: no prefix is stored and none is presented as the page's complete description. Every other field of the observation is unaffected. The page's full material still survives in the opaque `raw_reference` (never model-facing, no bound of its own). |
| `extract_listing_observations` (JSON-LD `Product.description`) | Enforced through the observation contract (single chokepoint) — the extractor remains the pure lift. |
| Schema-2 snapshot decode (`_dec_listing_observation_v2`) | **Fails closed** with `PriceResultCodecError`: publication only ever encodes a bounded or absent value, so a persisted payload whose normalized description exceeds the bound is not a legal schema-2 observation and is never decoded into an observation that would silently drop persisted material. (Such a payload is impossible for runs created after this correction; a hypothetical pre-FU1 oversized snapshot renders through the existing bounded "unavailable" fail-closed path rather than losing evidence silently.) |
| Model-facing V2 channel (`CandidateProductEvidenceV2.raw_specification_text` → prompt → ledger) | Bounded by construction: holds at most 10,000 characters, or explicit absence rendered as "(none carried by the extractor)". Prompt 2.0, the model-output enums, the authority rules, the contract binding, and the semantic ledger codec are UNCHANGED. |

Schema-1 compatibility is untouched (the frozen V1 encoder/decoder path is
byte-identical and the V1 suite passes unchanged); the schema-2 contract is
preserved for every legal payload (the decoder check rejects only values the
bounded observation contract can never produce). No structured
specification inference; no pricing-authority change.

Production files changed (4; no frozen/digest-pinned file among them):

* `product_intelligence/research/listings.py` — the constant + the
  `__post_init__` bound (single chokepoint) + docstring.
* `product_intelligence/research/extraction.py` — bounded-rule
  documentation only (no behavior change).
* `product_intelligence/research/price_result_codec.py` — the V2-decode
  fail-closed bound check + import (V1 path unchanged).
* `product_intelligence/research/__init__.py` — additive export.

### New boundary tests (13 nodes; 0 pre-existing node touched)

* `tests/research/test_listing_observation.py::TestBoundedDescriptionText`
  (6): the documented bound is pinned (10,000); exactly-at-bound carried
  verbatim; one-over stays explicitly absent; the bound applies AFTER the
  surrounding-whitespace normalization (padded raw 10,004 → kept; padded raw
  10,006 → absent); an oversized value is never truncated or partial (no
  named field carries its prefix); an oversized value leaves every other
  field untouched.
* `tests/research/test_listing_extraction.py::TestBoundedDescriptionTextExtraction`
  (3): a page publishing exactly-at-bound carries it verbatim; a page
  publishing one-over stays explicitly absent with every other field
  extracted normally and no truncated prefix in any named channel; the
  oversized material still survives in the opaque `raw_reference`.
* `tests/research/test_price_result_codec_v2.py::TestBoundedDescriptionText`
  (2): exactly-at-bound round-trips verbatim through encode → canonical
  JSON → schema-2 decode; a hand-crafted schema-2 payload one over fails
  closed with `PriceResultCodecError`.
* `tests/research/test_semantic_v2_input_evidence.py::TestBoundedRawDescriptionChannel`
  (2): an oversized description never reaches the model (channel absent,
  frozen "(none carried by the extractor)" prompt line, no prefix rendered);
  exactly-at-bound reaches the model verbatim under the frozen raw label.

### F1 validation (exact)

Focused batches over the corrected bytes: the six A1 suites
(`test_listing_observation.py` + `test_listing_extraction.py` +
`test_listing_extraction_recorded_pages.py` + `test_price_result_codec.py`
+ `test_price_result_codec_v2.py` + `test_semantic_v2_input_evidence.py`) —
**301 passed, 0 failed** (the recorded samsung / oempcworld verbatim pins
and the frozen V1 byte-compatibility anchor included). The A1 execution +
web suites (`test_semantic_v2_a1_evidence.py` + `test_semantic_v2_a1_report.py`)
— **16 passed, 0 failed**. `tests/web` (full) — **853 passed + 3 subtests,
0 failed**. `tests/research` (excl. the two pre-existing pin suites) —
**3,271 passed, 0 failed** (the load-sensitive WinError 6 subprocess-guard
nodes passed in these runs; see F3 for the class). Full-suite re-run: see
section F3.4 below. `manage.py check` 0 issues (0 silenced);
`makemigrations --check --dry-run` No changes detected; `git diff --check`
clean (pre-existing autocrlf warnings only).

---

## F2 — Audit of the failing digest pin (established; no test changed)

Node under audit:

```
tests/research/test_semantic_authority_v2_fu4.py::TestA1FrozenFilePins::
test_frozen_module_is_byte_identical_to_the_starting_sha
[product_intelligence/research/semantic_v2.py-ae9f63a86967ed38798d744dabf928ae4f42f3ac9746fe10015f3f9c5affa288]
```

The test hashes `read_bytes()` of the WORKTREE file; the A1 re-pinned value
is the committed LF Git-blob digest. Exact results established in this
session:

1. **Committed LF blob** (336fab8, `git cat-file blob
   336fab8:product_intelligence/research/semantic_v2.py`):
   SHA-256 `ae9f63a86967ed38798d744dabf928ae4f42f3ac9746fe10015f3f9c5affa288`
   — EQUAL to the pinned value.
2. **Current Windows worktree** (`core.autocrlf=true` inherited from the
   system Git-for-Windows config `C:/Program Files/Git/etc/gitconfig`;
   `.gitattributes` `* text=auto`; no repo-local override): worktree bytes
   are CRLF; SHA-256 `17f34464d8f7cb240b054aff02309c0eebcad127dfc1a92aef8130a1b51dccbb`.
   LF-normalizing the worktree bytes reproduces the committed blob digest
   EXACTLY — the worktree content is the committed content plus line-ending
   conversion; there is no content drift. Test result: **FAILED**
   (deterministic; identical in isolated execution — assertion
   `assert '17f34464…dccbb' == 'ae9f63a8…fa288'`).
3. **True LF checkout** (byte-exact tree reconstructed from the committed
   blobs of 336fab8, `git ls-tree -r` + `git cat-file blob`, no smudge): the
   node **PASSES**. Over the full `TestA1FrozenFilePins` class in that LF
   tree: 12 passed / 7 failed — the 7 failures are exactly the rows whose
   pins are CRLF-worktree values (see the reported observation below), and
   the 8 LF-pinned module rows (including the re-pinned `semantic_v2.py`)
   pass.
4. **Legacy value provenance**: the pre-A1 row value
   `d573d8086bc51db1653f99cebe42aa476ff954fc9d582f8f014ec2d4a97e7d7d` was
   verified to be the CRLF-worktree hash of the BASE (66c6ab1) file — a
   machine-dependent value that passed only on this CRLF workstation and was
   not portable. A1's re-pin replaced it with the portable committed-LF
   value, per the file's own recorded re-pin precedent (the `runtime_v2.py`
   row carries the same convention).

**Conclusion.** The row's contract is unambiguous and preserved: the pin is
the committed LF blob digest; it PASSES on an LF checkout and FAILS on this
`core.autocrlf=true` CRLF worktree, where it sits inside the documented
CRLF-workstation class (its 8 LF-pinned siblings in the same table fail the
same way, all pre-existing). No test was deleted, skipped, xfailed,
deselected, renamed, or weakened, and **no correction of the frozen test was
necessary, so none was made** — the test file is byte-unchanged by FU1.

**Reported pre-existing observation (NOT corrected by FU1; requires its own
approved re-pin event if ever addressed).** Seven of the other 18 rows in
the same file carry CRLF-worktree digest values — non-portable: they FAIL on
any LF checkout (verified in the byte-exact LF tree) and pass only on this
machine: `FROZEN_MODULE_PINS[semantic_authority_v2.py]`,
`[semantic_decision_v2.py]`, `[contract_v2.py]`,
`CORPUS_ARTIFACT_PINS[corpus_v1.json]`, `[manifest_v1.json]`,
`[corpus_2_1.json]`, `[manifest_2_1.json]`. The complementary 11 rows (incl.
`policy_draft`, the re-pinned `semantic_v2.py`, and the two suite-file
pins) carry committed-LF values. A1 did not create this split (it moved one
row from the CRLF convention TO the LF convention); it stands as recorded
here, unmasked and unmodified.

---

## F3 — Reconciliation of the A1 full-suite failures (all 45)

A1 full run of record: `tmp_sv2a1_full_junit.xml` — 8,986 junit test cases
(8,923 items + 63 subtests), **8,941 passed + 45 failed + 0 errors +
0 skipped**, exit 1, 799.15 s.

### F3.1 The accounting gap (the 45th failure)

The A1 status text described the 45 as "32 pre-existing + 10 import-
isolation + 1 (4d_b) + 1 re-pin = 44". The exact node-level reconciliation
of ALL 45 failed junit cases (parsed from the junit of record) is:

```
45 = 23  pre-existing CRLF raw-byte digest-pin nodes (node-for-node in the
         pre-A1 baseline 32)
     + 1  A1 re-pinned semantic_v2.py digest row (recorded re-pin event;
         CRLF-workstation class by the pin's own convention)
     + 9  pre-existing persistent preview-fixtures nodes (node-for-node in
         the pre-A1 baseline 32)
     + 10 load-sensitive WinError 6 import-isolation nodes (documented
         class; each passes in isolated execution — verified this session)
     + 1  tests/scripts/test_preview_fixtures_safety.py::TestSubprocess-
          FailClosed::test_refusal_happens_before_any_database_access  <--
          THE 45TH: not in the baseline 32; a member of the documented
          load-sensitive WinError 6 subprocess-launch class (in the A1 run
          it failed in Popen with OSError [WinError 6] before any project
          code executed; it PASSES in isolated execution — verified this
          session). Per-run membership of this class varies with
          workstation load: the pre-A1 baseline run surfaced 9 preview
          members and 0 import-isolation members; the prior phase's
          recorded full run (45 failures) surfaced 11 import-isolation
          members (incl. tests/runs/test_research_run_boundaries) and 0
          preview members; the A1 run surfaced 10 + 1.
     + 1  tests/execution/test_4d_b_vendor_commercial.py::Test4DBNotInWeb
          Report::test_historical_report_no_vendor_data (deterministic
          pre-existing assertion failure; NOT a flake — see F3.3)
```

The A1 status text's "the IDENTICAL 32 pre-existing workstation-class
nodes (node-for-node…)" is therefore **imprecise in one respect**: 23 pins
+ 9 previews WERE node-for-node identical to the baseline, but the run also
surfaced the 10th preview member of the documented load-sensitive class.
The allowlist is NOT expanded by this correction: the class (subprocess
launch fails with WinError 50/6 before any project code; per-run member set
varies; members pass in isolated execution) is exactly the class documented
in prior phases; only its per-run membership is recorded node-for-node here.
No failure is relabeled as pre-existing that is not.

### F3.2 All 45 nodes (exact), category, signature, baseline, isolation

Categories: **P** = raw-byte digest pin vs CRLF worktree (deterministic);
**PV** = persistent preview-fixtures workstation failure (deterministic on
this workstation: the dev worktree path component `Product_Intelligence`
matches the production-directory guard of `scripts/preview_fixtures.py`,
so the script refuses the repository's own `tmp_preview` root; the
in-run / isolated signatures below show the exact failure line for each
node); **W** = load-sensitive WinError 50/6 subprocess-launch class (fails
in `subprocess.run`/`Popen` BEFORE any project code; passes in isolated
execution); **A** = deterministic pre-existing assertion failure.

Baseline evidence: pre-A1 baseline 32 of record
(`tmp_sv2a1_base_failed_sorted.txt`; a node-for-node subset of the prior
phase's recorded 45-node full run `tmp_fu2_full_junit.xml` (2026-11-19)
and of the prior phase's 35-node full run `tmp_fu1_full_junit.xml` — the
copy preserved this session as
`tmp_contract_fu1_design_full_junit_preserved.xml`). Isolation results:
re-executed in this session over the corrected bytes (identical worktree
state for these nodes — FU1 touches none of the files they exercise).

```
 #  NODE (junit of record: classname::name)                        CAT  IN BASELINE 32  A1-RUN SIGNATURE            ->  ISOLATED (this session)
 1  tests/evaluation/bundle_authority/test_q3c_c1_corpus_integrity
      ::TestHistoricalPreservation::test_semantic_family_artifact_is_byte_identical
      [qualification_policy_draft_1.json]                          P    yes           digest assert            ->  FAIL (deterministic CRLF)
 2  tests/evaluation/bundle_authority/test_q3c_c2_label_governance
      ::TestHistoricalPreservation::test_c1_family_package_is_byte_frozen
      [__init__.py]                                                P    yes           digest assert            ->  FAIL (deterministic CRLF)
 3  ::test_c1_family_package_is_byte_frozen[cli.py]                P    yes           digest assert            ->  FAIL (deterministic CRLF)
 4  ::test_c1_family_package_is_byte_frozen[corpus.py]             P    yes           digest assert            ->  FAIL (deterministic CRLF)
 5  ::test_family_governance_artifacts_are_byte_pinned             P    yes           digest assert            ->  FAIL (deterministic CRLF)
 6  ::TestHistoricalPreservation::test_semantic_family_artifact_is_byte_identical
      [qualification_policy_draft_1.json]                          P    yes           digest assert            ->  FAIL (deterministic CRLF)
 7  ::TestPolicyDraft::test_semantic_family_policy_is_unchanged    P    yes           digest assert            ->  FAIL (deterministic CRLF)
 8  tests/evaluation/semantic_v2/test_q3b5_p5_fu4_registration
      ::TestCorpus120ReSeal::test_historical_corpus_artifacts_byte_identical
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
 9  ::TestR2EndpointModulePins::test_r2_amended_module_is_content_pinned_at_the_r2_endpoint
      [product_intelligence/evaluation/semantic_v2/corpus.py-4c0851a8...] P yes        digest assert            ->  FAIL (deterministic CRLF)
10  ...[product_intelligence/evaluation/semantic_v2/fixtures.py-ac8777dc...] P yes    digest assert            ->  FAIL (deterministic CRLF)
11  ...[product_intelligence/evaluation/semantic_v2/gates.py-a441ada2...]    P yes     digest assert            ->  FAIL (deterministic CRLF)
12  ...[product_intelligence/evaluation/semantic_v2/report.py-45626ae1...]   P yes     digest assert            ->  FAIL (deterministic CRLF)
13  tests/research/test_semantic_authority_v2_fu4
      ::TestA1FrozenFilePins::test_corpus_and_policy_artifacts_are_repinned
      [evaluation/semantic_v2_qualification/policy/qualification_policy_draft_1.json
       -6bc30d37...]                                               P    yes           digest assert            ->  FAIL (deterministic CRLF)
14  ::TestA1FrozenFilePins::test_frozen_historical_suite_files_are_unchanged
      [tests/research/test_sales_unit_extraction.py-d9101152...]   P    yes           digest assert            ->  FAIL (deterministic CRLF)
15  ::TestA1FrozenFilePins::test_frozen_historical_suite_files_are_unchanged
      [tests/research/test_sales_unit_extraction_recorded_pages.py
       -dcbb8380...]                                               P    yes           digest assert            ->  FAIL (deterministic CRLF)
16  ::TestA1FrozenFilePins::test_frozen_module_is_byte_identical_to_the_starting_sha
      [product_intelligence/evaluation/semantic_v2/capture.py-4da8b79a...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
17  ...[product_intelligence/evaluation/semantic_v2/direct_capture.py-58b79087...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
18  ...[product_intelligence/evaluation/semantic_v2/policy.py-af951180...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
19  ...[product_intelligence/research/sales_unit_extraction.py-0dd60165...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
20  ...[product_intelligence/research/semantic_authority_fu3.py-4ea52945...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
21  ...[product_intelligence/research/semantic_decision_replay.py-481f58ae...]
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
22  ...[product_intelligence/semantic/runtime_v2.py-3fdf76ba...]   P    yes           digest assert            ->  FAIL (deterministic CRLF)
23  tests/research/test_semantic_decision_v2_fu4
      ::TestA1RegistrationState::test_the_amended_codec_is_content_pinned_at_the_r1_endpoint
                                                                  P    yes           digest assert            ->  FAIL (deterministic CRLF)
24  tests/research/test_semantic_authority_v2_fu4
      ::TestA1FrozenFilePins::test_frozen_module_is_byte_identical_to_the_starting_sha
      [product_intelligence/research/semantic_v2.py-ae9f63a8...]   P    NO - A1 re-pin event (the row's pre-A1 legacy CRLF value passed on this worktree and was not portable; see F2)  digest assert  ->  FAIL on this CRLF worktree (deterministic); PASSES on an LF checkout (see F2)
25  tests/scripts/test_preview_fixtures_safety
      ::TestExclusiveCreation::test_build_never_migrates_a_database_that_appeared_after_planning
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
26  ::TestExclusiveCreation::test_build_never_migrates_when_the_database_appears_between_check_and_open
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
27  ::TestPreviewContainmentRoot::test_allowed_paths_within_the_canonical_preview_root
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
28  ::TestPreviewContainmentRoot::test_preview_directory_that_is_a_file_is_refused
                                                                  PV   yes           AssertionError test:477 ->  FAIL (persistent; same line)
29  ::TestPreviewContainmentRoot::test_preview_urls_manifest_never_overwritten
                                                                  PV   yes           AssertionError test:489 ->  FAIL (persistent; same line)
30  ::TestPreviewPlanning::test_existing_database_at_target_is_refused
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
31  ::TestPreviewPlanning::test_paths_are_canonicalized_before_verification
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
32  ::TestPreviewPlanning::test_planned_target_is_strictly_inside_the_preview_directory
                                                                  PV   yes           PVE preview_fixtures.py:262 ->  FAIL (persistent; same line)
33  ::TestSubprocessFailClosed::test_successful_run_creates_only_a_new_unique_file
                                                                  PV   yes           WinError 6 (Popen, under load) ->  FAIL (persistent; the child ran and was refused: AssertionError test:298, returncode 2)
34  tests/domain/test_domain_boundaries
      ::test_domain_imports_without_django_network_or_llm_dependencies
                                                                  W    NO (class documented; the baseline run surfaced no import-isolation members)  WinError 6 (Popen) ->  PASS in isolation
35  tests/evaluation/test_evaluation_boundaries
      ::test_loading_the_corpus_imports_no_framework_or_provider  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
36  tests/providers/test_provider_boundaries
      ::test_importing_the_provider_boundary_pulls_in_no_third_party_dependency
                                                                  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation (intermittent WinError 6 on the first isolated attempt; 3 consecutive isolated runs passed)
37  tests/providers/test_provider_boundaries
      ::test_importing_the_page_boundary_pulls_in_no_third_party_dependency
                                                                  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
38  tests/providers/test_provider_boundaries
      ::test_http_pdf_imports_no_third_party_dependency           W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation (intermittent WinError 6 on the first isolated attempt; 3 consecutive isolated runs passed)
39  tests/research/test_enterprise_ssd_boundaries
      ::test_importing_enterprise_ssd_pulls_in_no_third_party     W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
40  tests/research/test_enterprise_ssd_boundaries
      ::test_importing_enterprise_ssd_does_not_load_django        W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
41  tests/research/test_listing_normalization_boundaries
      ::test_importing_the_research_core_still_pulls_in_no_third_party_dependency
                                                                  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
42  tests/research/test_research_identity_boundaries
      ::test_importing_the_research_core_pulls_in_no_third_party_dependency
                                                                  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
43  tests/research/test_specification_boundaries
      ::test_importing_specifications_pulls_in_no_third_party_dependency
                                                                  W    NO (ditto)     WinError 6 (Popen) ->  PASS in isolation
44  tests/scripts/test_preview_fixtures_safety
      ::TestSubprocessFailClosed::test_refusal_happens_before_any_database_access
                                                                  W    NO (the baseline run surfaced 9 preview members; this is the 10th - the 45th node; per-run membership of the documented class varies)  WinError 6 (Popen, after the recorded 3-attempt in-test retry) ->  PASS in isolation
45  tests/execution/test_4d_b_vendor_commercial
      ::Test4DBNotInWebReport::test_historical_report_no_vendor_data
                                                                  A    NO (non-baseline deterministic failure of prior full runs - present in both prior-phase full runs of record)  AssertionError test:371 ->  FAIL in isolation (deterministic assertion, line 371)
```

`PVE` = `PreviewConfigurationError` (the production-directory guard of
`scripts/preview_fixtures.py` refuses the repository's own `tmp_preview`
root because the dev worktree path contains the component
`Product_Intelligence`). The 8 in-run persistent signatures
(PVE:262 / test:477 / test:489) are all the same workstation root cause;
the isolated re-run reproduces every one of them, except node #33, whose
in-run launch failure (WinError 6 under load) gave way in isolation to
its persistent signature (the child ran and was refused: returncode 2).

### F3.3 The 4d_b node — exact signature and baseline evidence

* Signature (A1 run, and isolated re-run this session, and at the pre-A1
  base): `AssertionError` at
  `tests/execution/test_4d_b_vendor_commercial.py:371` —
  `assert "Ingram" not in content` fails: the historical report render
  includes the source label `Ingram (Vendor API)` for the pinned
  `ResearchSupplementSnapshot` row.
* Pre-A1 base evidence (this session): byte-exact tree of
  `66c6ab1a8238f3f164f5b93a97e8749828feb7db` (reconstructed from committed
  blobs, no smudge) — the node **fails there identically** (same
  assertion, same line). The A1 phase had recorded the same verification
  in a detached worktree; this session's re-run is independent evidence.
* Prior full runs of record: present in the prior phase's 45-node full run
  (`tmp_fu2_full_junit.xml`, 2026-11-19) and 35-node full run
  (`tmp_fu1_full_junit.xml`, 2026-11-19; the copy preserved this session as
  `tmp_contract_fu1_design_full_junit_preserved.xml`).
* It is NOT a member of the environment-flake allowlist: it is a
  deterministic pre-existing assertion failure that stands unmasked,
  exactly as prior phases recorded ("it also stood among the prior phase's
  non-baseline full-run failures"). FU1 does not touch it and does not
  relabel it.

### F3.4 Post-FU1 full-suite re-run (one run, over the corrected bytes)

Full pytest suite, ONE RUN over the 8,936 collection (junit of record
`tmp_fu1_full_junit.xml`, console `tmp_fu1_full_run.txt`): **8,999 junit
test cases (8,936 items + 63 subtests), 8,902 passed + 34 failed + 0
errors + 0 skipped, exit 1, 1,038.60 s.**

The 34 = ALL 32 baseline workstation-class nodes (node-for-node present:
23 CRLF digest-pin + 9 persistent preview-fixtures) + the 1 A1 re-pinned
`semantic_v2.py` row (CRLF class by the pin's own convention) + the 1
pre-existing deterministic `test_historical_report_no_vendor_data`
assertion. Exact diff vs the baseline 32: +2 (the re-pin row and the 4d_b
node — both accounted for above), 0 recovered (empty diff of record).
**ZERO load-sensitive WinError 50/6 members surfaced in this run** —
consistent with the documented per-run variation of that class (A1 run:
11 members; the prior phase's recorded run: 11 members; this run: 0;
workstation handle state at run time). **No FU1-delivered node fails; no
A1-delivered node fails; no node named by a failure is a file changed by
FU1.** The full run is NOT described as green; the pre-existing
workstation-class failures stand unmasked.

---

## F4 — Preservation review (exact)

### Changed production files (FU1 delta over 336fab8)

```
product_intelligence/research/listings.py          (bound + constant + docstring)
product_intelligence/research/extraction.py        (documentation only)
product_intelligence/research/price_result_codec.py (V2-decode bound check + import; V1 path unchanged)
product_intelligence/research/__init__.py          (additive export)
```

None of the four is digest-pinned in `test_semantic_authority_v2_fu4.py`
(`FROZEN_MODULE_PINS`) or in `test_vendor_refresh_network_boundary.py`
(`_FROZEN_DIGESTS`), so **no re-pin event is required by FU1** and none
occurred. `product_intelligence/research/semantic_v2.py` is UNCHANGED by FU1
(its A1 re-pinned row stands as audited in F2).

### Changed test files (FU1 delta — additive nodes only; 0 pre-existing
node deleted / renamed / skipped / xfailed / deselected / weakened)

```
tests/research/test_listing_observation.py                 (+6)
tests/research/test_listing_extraction.py                   (+3)
tests/research/test_price_result_codec_v2.py                (+2)
tests/research/test_semantic_v2_input_evidence.py           (+2)
```

### Test-node delta (recollected baseline vs current)

* Pre-A1 base 66c6ab1: **8,845** nodes (of record
  `tmp_sv2a1_col_base_nodes.txt`; re-verified at the A1 endpoint).
* A1 endpoint 336fab8: **8,923** nodes (`tmp_sv2a1_col_cur_nodes.txt`):
  +78 new nodes, 0 removed except the recorded re-pin parameter ID
  swap (`[semantic_v2.py-d573d808…]` → `[semantic_v2.py-ae9f63a8…]` — same
  test node under the re-recorded digest).
* FU1 (this correction): **8,936** nodes (`tmp_fu1_col_cur_nodes.txt`):
  vs the A1 endpoint — **exactly the 13 new FU1 boundary nodes added,
  0 removed** (node-level diff of record `tmp_fu1_added_nodes.txt` /
  `tmp_fu1_removed_nodes.txt`).

### Affected-suite re-runs over the corrected bytes (F1.4)

The focused batches (F1 section) cover every A1 suite: the V1 codec anchor
(`test_price_result_codec.py`) passes UNCHANGED; the recorded-page verbatim
pins pass; the A1 execution / web / input-evidence suites pass. No expected
result was altered to match implementation behavior: FU1 changed no
pre-existing assertion, no pin, no fixture.

---

## Invariance and restrictions compliance (FU1)

* No SV2-A2 structured fact extraction; no SV2-B admission or confirmation;
  no V2_PRIMARY; no Option B; no pricing-authority change; no provider
  calls or live ResearchRuns; no merge / deployment / destructive Git
  commands (no restore / reset / checkout / stash / clean / amend / rebase /
  force-push used; the byte-exact comparison trees were built from committed
  blobs and are untracked working artifacts).
* Prompt 2.0, model-output enums, authority rules, contract binding,
  semantic ledger codec: byte-untouched (no digest-pinned file changed).
* Unrelated untracked evidence preserved (the prior phase's
  `tmp_fu1_full_junit.xml` was copied to
  `tmp_contract_fu1_design_full_junit_preserved.xml` before the post-FU1
  full run reused the filename).
* The phase is NOT approved: status is **SEMANTIC-V2-A1-FU1 — PENDING
  CHATGPT INDEPENDENT REVIEW**.
