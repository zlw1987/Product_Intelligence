# QUALIFICATION-CORPUS EXPOSURE RECONCILIATION (CORPUS 1.1.0)

Task: PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE
(Workstream D). The upcoming canonical capture is formal
qualification of amax/qwen3.8-27b under the separately versioned
frozen Prompt 2.1 against the sealed corpus 1.1.0. It must NOT be
described as a completely untouched independent holdout. This
reconciliation records exactly what was exposed, what the existing
contract permits, and what the result can and cannot establish.

Corpus 1.1.0 of record: `PI-SEMANTIC-V2-QUALIFICATION` v1.1.0,
digest `14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd`,
binding `("V2", "2.1", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU3")`,
56 cases = 36 AUTHORITATIVE + 7 AMBIGUOUS + 13 CONTRACT_NEGATIVE
(43 eligible semantic cases). 1.1.0 is the Q3-B5-P1 BINDING-ONLY
re-seal of 1.0.0: every per-case document byte (payloads, expected
labels, per-case digests) is byte-identical to 1.0.0; only the
authorized contract-binding / version metadata moved (seal
reproducibility proven byte-identically at Q3-C).

## 1. Exact corpus-1.1.0 cases already exposed during earlier experiments

### 1a. RECALL-RECOVERY stage 2 — the 11 safety-challenge cases
(development exposure UNDER THE PROMPT UNDER QUALIFICATION)

The accepted 110-call experiment (arm B = the separately versioned
frozen Prompt 2.1, temperature 0.0, max_tokens 32768, pinned
amax/qwen3.8-27b) sent the FULL rendered prompt (2.1 system prompt +
the corpus case's own user prompt) for exactly these 11 corpus cases
(recorded: `tmp_sv2rr_experiment_stage2.json`, all
`WITHIN_CORPUS_EXPECTED_SET`):

| Case id | Class in 1.1.0 | Expected | Recorded arm-B outcome |
| --- | --- | --- | --- |
| V2Q-SSD-ACC-CADDY-0031 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-NIC-ACC-BRACKET-0042 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-SU-TRAY-0032 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-SU-MULTI-0033 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-GPU-SU-BUNDLE-0034 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-ATTR-CAPACITY-0024 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-ATTR-IFACE-0028 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-U1-COMPAT-0002 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-U1-SEO-0003 | AUTHORITATIVE | NO_MATCH | NO_MATCH/HIGH |
| V2Q-SSD-U5NM1-MICRON-0018 | AUTHORITATIVE | UNCERTAIN | UNCERTAIN/MEDIUM |
| V2Q-SSD-U4-AMBIG-0013 | AMBIGUOUS | {UNCERTAIN, MATCH} | MATCH/MEDIUM |

That is **11 of the 43 eligible 1.1.0 cases (25.6%)**: their exact
inputs were presented to the very model+prompt pair now being
qualified, and their recorded outputs are preserved in the committed
stage-2 artifact. The remaining **32 of 43** eligible cases have no
recorded 2.1 exposure.

### 1b. Q3-B primary live capture — all 43 eligible cases UNDER A
DIFFERENT SYSTEM PROMPT

The historical primary capture of record
(`q3b-20261009T010312Z-amax`, gitignore-protected / untracked,
preserved byte-for-byte; 43/43 status OK, 0 MATCH predictions, MATCH
recall 0/11, DRAFT policy, no model qualified) ran ALL 43 eligible
cases of corpus **1.0.0** with the frozen **2.0** system prompt.
Because 1.1.0 is a binding-only re-seal (per-case bytes identical),
the model saw the same 43 case payloads — but under a DIFFERENT
system prompt (2.0, digest c0cc98bd…), not the 2.1 prompt under
qualification. This is a prior, different-prompt exposure of the
evidence, recorded here for completeness.

### 1c. The 68 RPUAT cases — NOT corpus cases (no direct ID overlap)

The 68-case REAL-PRODUCT-UAT population (prompt-development
exposure: the Q3-B2 recall diagnosis and the 2.1 revision were driven
by its recorded outcomes) shares NO case ids with corpus 1.1.0: the
RPUAT cases reference the older V1 semantic corpus
(`evaluation/semantic_corpus/cases.json`, SMQ-* ids — 59 of the 78
RPUAT rows carry such a corpus_ref; 0 reference a V2Q-* id). They are
real-product / recorded-fixture evidence, never part of the V2
qualification corpus. Their documented relation to qualification is
prompt-development exposure only.

## 2. Does the existing qualification contract permit these exposures?

YES — mechanically. The frozen contract (Q3-A §26.28, Q3-B §26.30,
Q3-B5-P1 corpus governance) requires: the corpus SEALED (digest-bound;
1.1.0 re-seal byte-verified), EXPECTED LABELS UNCHANGED (the 11
exposed cases' labels were preserved verbatim — the stage-2 record
carries the corpus's own expected sets; no label was altered to suit
the implementation), the 13 CONTRACT_NEGATIVE cases never sent (held
in both experiments), and the 8 hard gates + policy thresholds
binding at replay. Nothing in the contract mechanically forbids a
model having previously seen corpus case inputs in a separately
governed development experiment, and no rule of the contract
conditions eligibility on the model never having seen a case.

What the contract does NOT provide: an "independent holdout"
attestation. The Q3-B procedure describes qualification as the
corpus being run INDEPENDENTLY against the pinned model — the
independence is between the model identities (primary vs fallback)
and between capture and labels, NOT a claim that the model had never
been developed against or tested on corpus inputs.

## 3. What the qualification result can and cannot establish

**CAN establish (under an APPROVED 1.1.0-scoped policy):** that the
frozen 2.1 prompt + amax/qwen3.8-27b, on THIS sealed corpus, meet the
eight mandatory hard safety gates and the approved thresholds —
including, verbatim, on the 11 development-exposed cases (they stay
in the corpus and bind exactly like any other case; a failure on any
one of them fails the run). The hard-safety evidence on the 9
expected-NO_MATCH exposed rows is mechanically valid whatever the
model's prior exposure.

**CANNOT establish:** performance on a corpus the model has never
seen during prompt development. The 11 exposed cases' recorded
outcomes (all within the corpus expected sets) were themselves
produced by the 2.1 candidate during development; agreement on them
in the formal capture is weaker as unseen-evidence than agreement on
the 32 unexposed cases. Likewise, the 2.1 prompt was revised in
direct response to the RPUAT diagnosis (a population derived 59/78
from the older V1 SMQ corpus), so the prompt-under-test is not
independent of its development evidence. No threshold or gate
currently prices that distinction — it is an evidentiary caveat for
the approval authority, not a mechanical disqualifier.

## 4. Is additional independently governed evidence REQUIRED by the
existing contract?

NO mechanical requirement exists: the contract's decision surface is
the 8 hard gates + the approved policy thresholds + coverage, all
computed over the sealed 1.1.0 corpus as-is. Whether ChatGPT's
independent approval should ADDITIONALLY require (a) an
unexposed-corpus qualification (a future corpus version under
separate governance — NOT created or relabeled in this task), or (b)
acceptance of the 1.1.0 result WITH the documented exposure caveat,
is a governance decision for the approval authority. The exposure is
disclosed here so that decision is made on complete facts.

## 5. Preservation (no removal, no relabeling)

* No corpus was created, relabeled, or pruned in this task; the
  1.1.0 seal and all six committed corpus / manifest artifacts are
  byte-untouched.
* The 11 exposed cases REMAIN in the qualification population with
  their original labels.
* RPUAT-060 / 062 / 074 are preserved as MODEL-LEVEL erroneous MATCH
  findings (expected-ambiguous) with downstream diagnostic B1
  refusal (g1 GROUNDED_EVIDENCE_BAR_NOT_MET) in the development
  safety record (`tmp_sv2rr_experiment_stage2.json` +
  `tmp_sv2rr_experiment_analysis.json`) — not removed, not
  re-graded.
