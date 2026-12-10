# WORK PLAN — PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY

Bounded implementer task over base 4d5c68d (feature/vendor-refresh-web).
Collection baseline 9,405. No production code change planned; no V2
activation; no qualification claim; F-2 HOLD stays OPEN.

## Deliverables (tmp_sv2rr_* = this task's unique prefix)

### Workstream A — evaluation safety correction (BEFORE any live call)
- [x] A1 tmp_sv2rr_db_guard.py — narrow evaluation-DB safety guard
      (fresh owned temp dir+DB; never inherit ambient PI_SQLITE_PATH;
      reject repo/dev/production/unverified-existing paths BEFORE open;
      continuation only via explicit verified UAT-owned DB; verify Django
      binding incl. backend + actual connection target; explicit raise,
      no assert; vendor env removed; pre-I/O refusal).
- [x] A2 tmp_sv2rr_scripts_preserved/ — original bytes of the 3 diagnostic
      scripts + SHA-256 manifest (preservation of record).
- [x] A3 corrected in-place: tmp_rpuat_compare.py, tmp_rpuat_compare_finish.py,
      tmp_rpuat_web_uat.py (guard replaces the insufficient assert block).
- [x] A4 tmp_sv2rr_negative_controls.py + transcript (incl. python -O / -OO
      runs) — executable refusal evidence.
- [x] A5 tests/test_tmp_sv2rr_eval_db_guard.py — focused nodes.
- [x] A6 tmp_sv2rr_devdb_verification.py — READ-ONLY dev DB verification
      + report (9 pre-existing runs; no cleanup; no restoration claim).

### Workstream C — bottleneck inspection (drives experiment design)
- [x] C1 tmp_sv2rr_bottleneck_analysis.md — prompt 2.0 rule + evidence shape
      + validator + S2-A + B1 analysis; identity-vs-commercial split;
      contract-conflict check; per-class case inspection (exact-title, SKU,
      suffix, bundle, accessory, ambiguous; absent vs conflicting packaging).

### Workstream B — corrective evidence of record (additive, originals preserved)
- [x] B1 tmp_sv2rr_web_marker_audit.py -> tmp_sv2rr_web_markers_corrected.json
      (section-aware detector over saved HTML; positive+negative controls;
      live-vs-constructed labels; S4 correction).
- [x] B2 tmp_sv2rr_denominator_audit.py -> tmp_sv2rr_denominators_corrected.json
      + tmp_sv2rr_comparison_corrected.md (provenance strata; 25 not 29;
      4 different-product abstainers separate; count reconciliations).

### Workstream D — bounded prompt A/B (amax/qwen3.8-27b, temp 0.0, 32768)
- [x] D1 tmp_sv2rr_prompt_ab.py — experiment entry (Django-free: research +
      semantic transport + evaluation parser only; env guard; preflight;
      Q3-B fixed retry policy; per-case prompt digests; NO production ledger
      persistence; B1 semantic decision table applied to recorded responses
      via the frozen research helpers).
- [x] D2 Stage 1: 20-case diagnostic subset x arms A (frozen 2.0 drift
      sample) + B (candidate = the separately versioned Prompt 2.1,
      APPROVED/FROZEN at Q3-B5-P1, digest e2949e75...). Inspect ALL.
- [x] D3 (only if needed) one bounded second revision "2.1-rr1" (experimental
      identity, full text + digest recorded; frozen modules untouched).
- [x] D4 Stage 2: full 68-case RPUAT population (reuse stage-1 where exact
      prompt+config match) + 11-case separately labeled safety challenge
      subset from the frozen qualification corpus 1.0.0 (SYNTHETIC/
      RECORDED_FIXTURE labels preserved — not real product evidence).
- [x] D5 results artifacts + analysis (recall, safety-direction errors,
      drift detection, per-provenance-stratum).

### Governance
- [x] G1 tmp_sv2rr_evidence.md — master report of record.
- [x] G2 STATUS.md new section + PLAN AD-107 (PENDING CHATGPT REVIEW).
- [x] G3 validation: focused batch + collection delta + ONE full run
      (console+JUnit) + manage.py check + makemigrations --check.
- [x] G4 sensitive-data scan of all new artifacts.

## Live-call budget (bounded, disclosed)
Stage 1: 20 (B) + 20 (A drift) = 40.
Stage 2: 48 (B remaining) + 11 (B safety subset) = 59 (A reuses stage 1).
Total ~99; + up to ~20 if a second revision is exercised on the failing
subset. Every call recorded (case, arm, prompt digest, status, raw).


## FINAL STATE (all workstreams complete)

- Workstream A: COMPLETE (guard + 3 corrected scripts + 13/13 negative
  controls in normal/-O/-OO + 7/7 focused nodes + dev-DB read-only
  verification of record).
- Workstream B: COMPLETE (B1 marker re-evaluation — all controls PASS
  on 14 pages; B2 denominators — corrected headline + strata; originals
  preserved).
- Workstream C: COMPLETE (bottleneck analysis of record — the Prompt
  2.0 UNAVAILABLE-channel rule is the sole blocking frozen component;
  the contract already permits the advisory behavior; 2.1 = the
  approved correction; no amendment required).
- Workstream D: COMPLETE (110 live calls; arm A drift = no decision-
  level drift; arm B (Prompt 2.1) = 16/25 recovered (commercial
  stratum 6/6), discrimination 31/33 (improved), 0 false-MATCH in the
  project safety vocabulary, 3 stricter-flag ambiguous-MATCHes all
  B1-refused; safety challenge 11/11 within frozen corpus expected
  sets; arm C (2.1-rr1, the one permitted second revision) = neutral/
  unsuccessful for RPUAT-062, no regressions — recorded).
- Governance: COMPLETE (evidence report; STATUS section + PLAN AD-107;
  collection 9,405 -> 9,412; focused 390 passed; full run 9,475 junit
  (9,412 + 63 subtests) / 33 failed = historical baseline node-for-
  node; check 0 issues; makemigrations no changes; sensitive-data
  CLEAN; zero production file changes).
