# Prompt 2.1 Qualification Readiness Matrix (of record)

**Task:** PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS (Workstream C + D)
**Selected candidate:** provider `amax`, model `qwen3.8-27b`, frozen Prompt 2.1
(canonical system-prompt digest `e2949e7544d26228ac6f5555ae8ebd28019076e1de88ace25e79a5d942d818fc`)
**Status:** readiness assessment of record; NO qualification decision is made here;
NO live call is executed by this task; PENDING CHATGPT INDEPENDENT REVIEW.

## The applicable qualification workflow (exactly one)

The workflow that qualifies the selected Prompt 2.1 candidate is the **Semantic V2
direct-model qualification lineage** (canonical: PLAN §26.28 Q3-A, §26.30 Q3-B,
§26.36 Q3-B5-P1, and the Q3-C policy-governance / decision step named in the Q3-B5-P1
independent-audit finding F-4):

1. digest-sealed corpus bound to the 2.1 contract (corpus 1.1.0, binding
   `("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")`);
2. controlled live DIRECT_MODEL_QUALIFICATION capture of the 43 eligible cases by
   the ONE pinned model (the Q3-B runner, `live_capture.py` — benchmark-only,
   no production routing, no authority);
3. offline replay through the unchanged Q3-A evaluator + eight hard safety gates
   + policy + decision + report (`evaluate-direct` CLI);
4. an APPROVED policy applicable to that corpus version (the policy-governance
   step) — without it the decision is capped at POLICY_PENDING;
5. the qualification decision of record (at most QUALIFIED; the report grants no
   authority — `V2_AUTHORITY_QUALIFIED` stays False until a separate activation).

**Disambiguation of record (mandated):** the "Q3-C" *bundle authority* lineage
(Q3-C-C0 / C1 / C1-FU2..FU4 / C2 / C2-R1-FU1 / C2-FU2 / D1 / D1-FU1..FU3, corpus
family `PI-FU4-BUNDLE-AUTHORITY-QUALIFICATION`, 94-case DRAFT) is a SEPARATE
program that qualifies the FU4 bundle-composition authority (Track A
deterministic + Track B model review-assistance). It does NOT qualify the Prompt
2.1 semantic decision and is listed in Section 4 below only so the two are never
conflated. The semantic family is `PI-SEMANTIC-V2-QUALIFICATION` (versions
1.0.0 / 1.1.0 / 1.2.0 — all sealed).

## 1. Readiness matrix — semantic V2 lineage, Prompt 2.1 candidate

| # | Required step / gate | Canonical spec reference | Existing implementation | Approval state | Evidence of completion / remaining defect | Exact command / entry point | Authorization required before execution |
|---|---|---|---|---|---|---|---|
| 1 | Frozen 2.1 contract (system prompt, renderer, binding, construction guards) | PLAN §26.36 (Q3-B5-P1), design §26.32/26.33 (Q3-B3-FU2, Q3-B4) | `product_intelligence/semantic/contract_v2_1.py` | **APPROVED / FROZEN** (independent audit `docs/PRODUCT_INTEL_Q3B5_P1_INDEPENDENT_AUDIT.md`, commit `4033f21`, PASS) | VERIFIED THIS TASK (offline): canonical digest `e2949e75…` == module text; 2.0 digest `c0cc98bd…` unchanged; binding `("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")`; route pins amax/qwen3.8-27b, temp 0.0, max_tokens 32,768 — `tmp_sv2q3c_prompt_identity_check.txt` | n/a (no execution) | none |
| 2 | Digest-sealed qualification corpus for 2.1 | PLAN §26.36 (1.1.0 binding-only re-seal); §26.28 (seal discipline) | `evaluation/semantic_v2_qualification/corpus_2_1.json` + `manifest_2_1.json` (1.1.0; 56 cases = 43 eligible + 13 CONTRACT_NEGATIVE; digest `14396eae…`) | **APPROVED / FROZEN** (as part of Q3-B5-P1) | VERIFIED THIS TASK: `cli corpus-build` regenerates ALL SIX committed corpus/manifest artifacts (1.0.0 / 1.1.0 / 1.2.0) byte-identically; digests match the records — `tmp_sv2q3c_corpus_seal_check.txt` | `python -m product_intelligence.evaluation.semantic_v2.cli corpus-build --out-dir <tmp>` (executed, offline) | none |
| 3 | Offline harness (evaluator, 8 hard gates, policy machinery, report, CLI) | PLAN §26.28 (Q3-A), §26.29 (Q3-A-FU1) | `product_intelligence/evaluation/semantic_v2/{evaluator,gates,policy,report,cli,direct_capture}.py` | **APPROVED / FROZEN** (Q3-A + Q3-A-FU1 per the Q3-B operator briefing of record) | VERIFIED THIS TASK: no-capture `evaluate` runs over 1.0.0 / 1.1.0 / 1.2.0 all exit 0 with decision POLICY_PENDING and `v2_authority_qualified=false`; committed baseline reports verify against their corpora (`verify-report` exit 0 ×3) — `tmp_sv2q3c_no_capture_check.txt` | `python -m product_intelligence.evaluation.semantic_v2.cli evaluate --corpus <c> [--policy <p>] --out-dir <d> --generated-utc <ts>`; `… verify-report --report <r> --corpus <c>` (executed, offline) | none |
| 4 | **Live capture of the 43 eligible corpus cases by amax/qwen3.8-27b (2.1)** | PLAN §26.30 (Q3-B), §26.31 (Q3-B-FU1) | `product_intelligence/evaluation/semantic_v2/live_capture.py` (benchmark-only runner; fixed retry policy; append-only artifacts) | **REVIEWED / NOT APPROVED / NOT FROZEN** (Q3-B: the two review blockers were corrected in Q3-B-FU1; Q3-B-FU1: IMPLEMENTED / PENDING FINAL REVIEW) | READY: dry-run of record PASS over corpus 1.1.0 — route role PRIMARY, 43 eligible cases, prompt version 2.1 bound by the corpus, system digest `e2949e7544d2…`, retry policy max_attempts=3/concurrency=1/timeout=300s, "no transport built; no model call made; no artifact written" — `tmp_sv2q3c_live_capture_dryrun_21.txt`. NOT EXECUTED: no 2.1 capture document exists in `semantic_v2_live_captures/` (the only capture of record is 2.0, `q3b-20261009T010312Z-amax`, corpus 1.0.0) | `python -m product_intelligence.evaluation.semantic_v2.live_capture capture --provider amax --model qwen3.8-27b --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --run-id <distinct-run-id> --out-dir semantic_v2_live_captures` | **YES — two missing approvals (the STOP gate of record):** (a) ChatGPT approval of the Q3-B-FU1-corrected capture runner (the Q3-B live-capture PROCEDURE is not APPROVED / FROZEN, so no existing approved procedure explicitly permits these live qualification calls); (b) explicit authorization of the live call + budget. Budget derived from §26.30: **43 eligible cases; nominal 43 model calls; worst case 129 transport invocations** (fixed retry: max 3 attempts/case, transient no-output failures only; definitive outcomes final; 13 CONTRACT_NEGATIVE never sent) |
| 5 | **Approved policy applicable to corpus 1.1.0 (policy-governance step)** | Q3-B5-P1 audit finding F-4 ("2.1 / 1.1.0 evaluations can only decide POLICY_PENDING until Q3-C's policy-governance step"); PLAN §26.28 (policy DRAFT discipline) | `product_intelligence/evaluation/semantic_v2/policy.py` (DRAFT/APPROVED vocabulary + `policy_applies_to` exact (corpus_id, corpus_version) match); artifact `policy/qualification_policy_draft_1.json` | **UNAPPROVED / MISSING for 1.1.0**: the only policy artifact is DRAFT (`approval.approved=false`), scoped to corpus **1.0.0** — mechanically inapplicable to 1.1.0 / 1.2.0 (verified: the no-capture 1.1.0 / 1.2.0 reports carry `policy=null` and "POLICY_PENDING: no approved applicable policy") | REMAINING DEFECT: no approved policy document scoped to the 2.1 corpus version exists in the repository. This task does NOT draft-into-approved any policy (mandated boundary). | governance step (ChatGPT/user): approve (or explicitly re-scope) a policy artifact whose `applicability.corpus_version` matches the qualified corpus and whose `approval` block is genuinely set — the harness will then decide over the capture; until then the decision is capped at POLICY_PENDING | **YES — ChatGPT/user authorization (policy approval is an independent governance act; self-authorization is refused)** |
| 6 | Offline replay + report + decision over the 2.1 capture | PLAN §26.30 step 6 (evaluate-direct) | `cli evaluate-direct` (unchanged Q3-A evaluator path) | APPROVED machinery (row 3) — execution blocked by row 4 (no capture) | Not executed: no 2.1 capture to replay. The committed 2.0 report of record (`semantic_v2_live_captures/reports/q3b-…-report.json`) decided POLICY_PENDING (all thresholds met, DRAFT policy) — the exact shape a 2.1 report will take until row 5 | `python -m product_intelligence.evaluation.semantic_v2.cli evaluate-direct --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --capture <2.1-capture.json> --policy <approved-policy.json> --out-dir <d> --generated-utc <ts>` (the `--policy` argument requires the row-5 artifact) | YES — inherits rows 4 + 5 |
| 7 | Qualification decision of record (Prompt 2.1) | Q3-A decision precedence (§26.28 step 6): NOT_QUALIFIED > POLICY_PENDING > INCOMPLETE_COVERAGE > BELOW_THRESHOLD > QUALIFIED | `gates.py` / `policy.py` / `report.py` decision surface | n/a — a governance outcome | **UNREACHABLE THIS TASK**: rows 4 + 5 unfulfilled; best possible state POLICY_PENDING. `V2_AUTHORITY_QUALIFIED` stays False (both pins verified). | n/a | YES — ChatGPT |
| 8 | Production activation (SEPARATE from qualification — not a qualification step) | B2-B record; AD-105/106/107 invariance; G-HR / G-CUT / G-AP gates | live runtime pinned to 2.0/FU2 (`PRODUCTION_ROUTE` 2.0-only); `CURRENT_REVIEW_POLICY_VERSION = V1_FIRST` | NOT OPENED (separately gated; F-2 HOLD OPEN) | Verified unchanged this task: runtime pin `V2_AUTHORITY_QUALIFIED=False` (research + runtime locations), `CURRENT_REVIEW_POLICY_VERSION=V1_FIRST` (`product_intelligence/runs/models.py:129`), no V2_PRIMARY production activation | n/a | YES — ChatGPT (separate gate) |

## 2. The exact STOP gate of record

Formal qualification of the selected Prompt 2.1 candidate **STOPs at row 5 (the
policy-governance gate), reached through row 4 (the capture-authorization gate)**:

* **Which approval is missing:** (a) an APPROVED policy scoped to corpus 1.1.0
  (the DRAFT policy is 1.0.0-scoped and `approval.approved=false` — mechanically
  inapplicable to any 2.1 corpus version), and (b) approval of the Q3-B-FU1-
  corrected live-capture runner (the Q3-B live-qualification PROCEDURE is
  REVIEWED / NOT APPROVED / NOT FROZEN — no existing approved procedure
  explicitly permits 2.1 qualification live calls).
* **Why execution cannot lawfully proceed:** the task boundary forbids
  self-authorizing missing policy approval or capture permission, and forbids
  additional exploratory live model calls; formal qualification live calls are
  authorized only to the extent an existing APPROVED procedure explicitly
  permits them — no such procedure exists for 2.1. Even if a capture were
  executed now, the decision is capped at POLICY_PENDING (row 5) — no
  qualification could result.
* **Existing artifacts that are ready:** the frozen 2.1 contract (row 1,
  digest-verified); the sealed 1.1.0 corpus (row 2, byte-reproducibility
  verified); the approved offline harness with reproducible POLICY_PENDING
  baselines (row 3, executed); the live-capture runner passing its full
  preflight dry-run over the 1.1.0 corpus (row 4, evidence of record); the
  accepted RECALL-RECOVERY experiment (development evidence only — NOT
  qualification evidence: it used the diagnostic transport + a B1 table
  reproduction, not the production persistence / price-authority chain, and its
  68 RPUAT cases + 11 safety-challenge cases are development-exposed data, not
  an untouched independent holdout).
* **Exact next authorized execution command** (after row 4 approval):
  `python -m product_intelligence.evaluation.semantic_v2.live_capture capture --provider amax --model qwen3.8-27b --corpus evaluation/semantic_v2_qualification/corpus_2_1.json --run-id <distinct-run-id> --out-dir semantic_v2_live_captures`
* **Estimated total cases / model-call budget (from §26.30):** 43 eligible
  cases sent (13 CONTRACT_NEGATIVE never rendered / sent / recorded); nominal
  43 model calls; worst case 43 × 3 = 129 transport invocations (fixed retry
  policy: transient no-output failures only, identical request, max 3 attempts
  per case; every definitive outcome final after one call).

## 3. Model-level false MATCH vs downstream refused admissions (of record)

Per the task mandate, reported separately:

* **Model-level (Prompt 2.1, accepted experiment — development evidence):**
  ZERO MATCH on any expected-different row (0/33); ZERO safety-direction
  errors on the 11-case frozen-corpus safety challenge (11/11 within the
  corpus expected sets). The only model-level MATCHes on expected-AMBIGUOUS
  rows were RPUAT-060 / 062 / 074 (3 model MATCH outcomes).
* **Downstream (the constant B1 grounded-evidence rule, the diagnostic
  application of record):** all three of RPUAT-060 / 062 / 074 were REFUSED
  (g1 GROUNDED_EVIDENCE_BAR_NOT_MET) — 0 admissions; the three cases REMAIN
  in the development safety record (`tmp_sv2rr_experiment_stage2.json` +
  `tmp_sv2rr_experiment_analysis.json`) and do not disappear.

## 4. The separate Q3-C bundle-authority lineage (NOT the Prompt 2.1 qualification)

Recorded so the two "Q3-C" programs are never conflated (mandated distinction):

* Family: `PI-FU4-BUNDLE-AUTHORITY-QUALIFICATION` (corpus_v1.json seal ABSENT —
  94-case DRAFT population; `evaluation/fu4_bundle_authority_qualification/`).
* State of record (C1-FU4 + C2-FU2 endpoint): C2 DRAFT ACCEPTED / FINAL HOLD;
  NO independent reviewer signoff (every label `reviewer: null` /
  `review_status: DRAFT`); NO corpus / manifest seal; family policy DRAFT;
  NO Track A / Track B execution; NO model calls; C3 / E1 / E2 / P1 / Q1 /
  W1 not executed; findings F-R6 + F-R2 OPEN for the independent reviewer's
  re-verification.
* Role: it qualifies the FU4 BUNDLE COMPOSITION authority (deterministic
  derivation + model review-assistance) under the 2.1/FU4 binding — it is NOT
  the workflow that qualifies the Prompt 2.1 semantic decision, and its
  (future) Track B model scoring is "review assistance only" (gate MB-3: never
  constructs an attestation).
* The semantic family (`PI-SEMANTIC-V2-QUALIFICATION` 1.0.0–1.2.0) was NOT
  extended / modified / reinterpreted by that lineage (byte-pinned by its
  suites) — and nothing in this task seals, signs, or qualifies the bundle
  corpus.

## 5. Six-state distinction of record (mandated)

1. **Already approved and frozen contracts:** the 2.1 contract + 1.1.0 corpus
   re-seal (Q3-B5-P1, audit PASS); the Q3-A / Q3-A-FU1 offline harness + 1.0.0
   corpus; the Q3-B4 decision + FU3 firewall (Q3-B4-FU1/FU2, ratified /
   approved); the 2.0 frozen contract.
2. **Implemented but not independently approved components:** the Q3-B live
   capture runner (REVIEWED / NOT APPROVED / NOT FROZEN); Q3-B-FU1 runner
   security correction (PENDING FINAL REVIEW); the FU4 line
   (Q3-B5-P2 / P2-FU1 / P4 / P4-FU1 / P4-FU2 / P5-R1 / R1-FU1 / R2 / R2-FU1 —
   PENDING review); the Q3-C bundle-authority implementation C0..C1-FU4 +
   C2-FU2 (PENDING review; F-R6 / F-R2 open).
3. **Unexecuted qualification stages:** 2.1 live capture (row 4); 2.1
   replay / report / decision (rows 6–7); the bundle family's C3 / E1 / E2 /
   P1 / Q1 / W1 (Section 4).
4. **Unapproved policy or corpus gates:** the semantic-family policy for
   1.1.0 / 1.2.0 (row 5 — DRAFT is 1.0.0-scoped, unapproved); the bundle-
   family policy (DRAFT) + the bundle corpus seal (FINAL HOLD) — Section 4.
5. **Actual blockers preventing formal qualification:** rows 4 + 5 (the exact
   STOP gate — Section 2).
6. **Production activation gates (separate from qualification):** row 8 —
   V2_AUTHORITY_QUALIFIED=False (both pins), CURRENT_REVIEW_POLICY_VERSION=
   V1_FIRST, G-HR / G-CUT / G-AP not opened, F-2 HOLD OPEN.
