# PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Evidence Report of Record

**Task.** Determine whether a bounded prompt correction can restore useful
advisory recall on the RPUAT recorded-evidence population without
weakening identity safety, the existing commercial-price protections, or
human-review authority — plus the mandatory evaluation-safety correction
(Workstream A) and the corrective evidence of record for the prior UAT
defects (Workstream B). Bounded implementer task; ChatGPT remains project
lead / final approval authority.

**Branch / base.** `feature/vendor-refresh-web` over starting SHA
`4d5c68d411028fbc7cf9b918e1e48a93d85d62f5` (the REAL-PRODUCT-UAT commit
of record). Expected collection baseline 9,405 (re-verified before
changes — see the validation section).

**Status.** PENDING CHATGPT INDEPENDENT REVIEW. No production file
changed; no V2_PRIMARY activation; no qualification claim; the frozen
qualification corpus and its labels untouched; F-2 deployment security
HOLD remains OPEN; NOT merged, NOT deployed.

**Live-model calls of record.** 40 (stage 1: 20 RPUAT cases × arms A+B;
39 fresh + 1 reused smoke) + 11 (stage-1b: arm C verification) + 59
(stage 2: 48 RPUAT arm-B + 11 frozen-corpus safety arm-B; 55 fresh +
4 NOT_ELIGIBLE no-call records) = **110 bounded live calls** on the pinned `amax/qwen3.8-27b` route (temperature 0.0,
max_tokens 32,768, timeout 300.0 s; the fallback route is not
configured and was never used). Every call recorded (case, arm, prompt
digest, status, raw output, attempts) in
`tmp_sv2rr_experiment_stage1.json` / `tmp_sv2rr_experiment_stage1b_rr1.
json` / `tmp_sv2rr_experiment_stage2.json` + the transcript
`tmp_sv2rr_experiment_transcript.txt`.

---

## Workstream A — mandatory evaluation safety correction (COMPLETE)

The RPUAT UAT-process defect of record (an ambient-inherited
`PI_SQLITE_PATH` + assert-based checks; ~15 evaluation runs reached the
repository development `db.sqlite3`; the follow-up fix only checked
settings equality with the environment variable) is corrected by the
narrow task-scoped guard `tmp_sv2rr_db_guard.py`:

1. **Fresh owned evaluation db.** `fresh_evaluation_db` creates a unique
   `tempfile.mkdtemp` directory + db path BEFORE any Django import,
   writes the ownership marker (`.<token>.sv2rr_owner`), and verifies
   the directory is outside the repository tree; the file must not
   pre-exist.
2. **No ambient inheritance.** `install_guarded_environment` removes
   ANY ambient `PI_SQLITE_PATH` (never inherited) and the production
   vendor endpoint environment (`PI_VENDOR_LOOKUP_BASE_URL` /
   `PI_VENDOR_PRICE_ALLOWED_CIDRS` — present as booleans only in the
   record; values never echoed), then installs the guarded path.
3. **Refusal before open/migrate/write.** `verify_uat_owned_db`
   (continuation path — ONLY for an explicitly supplied path) refuses:
   non-existent paths; any path inside the repository tree (incl.
   `db.sqlite3`); any path outside the OS temp directory (production /
   arbitrary locations); any directory lacking the recorded UAT-owned
   prefix (`tmp_rpuat_evaldb_` / `tmp_sv2rr_evaldb_`); any non-SQLite
   file; and — when an owner token is supplied — any db lacking its
   matching, consistent ownership marker.
4. **Actual binding verification.** `verify_django_db_binding` (after
   `django.setup()`) checks the settings backend is sqlite3, the
   configured NAME is exactly the guarded file, the opened
   connection's settings NAME is exactly the guarded file, and the
   LIVE `PRAGMA database_list` shows the main database attached to
   exactly that file. Equality of settings with the environment
   variable is NOT accepted as proof (the exact RPUAT defect).
5. **Explicit runtime raises.** Every refusal raises
   `EvaluationDbSafetyError` — no `assert` anywhere in the safety
   path (the negative controls run under `-O` / `-OO` where `assert`
   is stripped, and the refusals hold).
6. **Pre-I/O refusals.** `preflight_live_route` refuses before any
   external I/O when the vendor endpoint environment is present or the
   configured model route is incomplete.
7. **Not a framework.** One file, one purpose: guard the disposable
   evaluation database + the process environment for diagnostic /
   experiment scripts. No connection management, no schema management,
   no multi-database support.

**Scripts corrected in place (original bytes preserved).**
`tmp_rpuat_compare.py`, `tmp_rpuat_compare_finish.py`,
`tmp_rpuat_web_uat.py` — the isolation blocks replaced by the guard
(fresh owned db by default; continuation only via the explicitly
supplied + ownership-verified `RPUAT_EVAL_DB`; assert →
`EvaluationDbSafetyError`; binding verification incl. backend +
PRAGMA). Original bytes: `tmp_sv2rr_scripts_preserved/` (SHA-256
manifest `tmp_sv2rr_scripts_preserved/MANIFEST.json`).

**Executable negative controls (of record).**
`tmp_sv2rr_negative_controls.py` → `tmp_sv2rr_negative_controls_
transcript.json`: 13 controls, all behaving as required in **normal,
`-O`, and `-OO`** modes — repo `db.sqlite3` refused; non-existent path
refused; non-SQLite file in a UAT-prefixed dir refused; arbitrary
SQLite file without the UAT-owned prefix refused; ambient
`PI_SQLITE_PATH` (pointing at the dev db) not inherited; vendor
endpoint removed; ownership marker continuation accepted / foreign
token refused; dev db bytes unchanged (SHA-256); Django positive
control (fresh owned db + migrate + write all on the guarded file);
the RPUAT-defect simulation (ambient env names arbitrary db B while the
authorized db is A → refused); the ORIGINAL defect simulation
(settings mutated after `django.setup()` with the connection already
open on A → the live opened-connection/PRAGMA check refuses); vendor
endpoint present → preflight refuses; model route absent → preflight
refuses.

**Focused regression nodes (new test file).**
`tests/test_tmp_sv2rr_eval_db_guard.py` — 7 nodes (repo dev db
refused; any repo-tree path refused; non-existent refused; unverified
existing databases refused [no-prefix + non-SQLite]; fresh db never
inherits ambient env + vendor removal + marker + continuation
accept/refuse; preflight refusals; relative path refused). **7/7
passed.** Collection 9,405 → 9,412 (+7 / 0 removed — see validation).

**Development database — read-only verification (no cleanup performed).**
`tmp_sv2rr_devdb_verification.py` → `tmp_sv2rr_devdb_verification.json`
(URI `mode=ro` connection; the script has no write path): exactly the
9 pre-existing runs, all `V1_FIRST`, all created 2026-08-17 …
2026-11-19 (all before the incident window of 2026-12-09); 5
PriceIntelligenceSnapshots + 79 ExecutionEvidenceRecords, every child
row belonging to one of the 9 runs (zero orphans); zero rows or child
rows dated 2026-12 or later; zero `SemanticDecisionRecord` rows; zero
`AiAssistedReviewCandidate` rows; `PRAGMA integrity_check` = ok; file
SHA-256 of record. **What is verifiable:** row-level integrity of the
9 pre-existing runs and the ABSENCE of the 15 incident runs + their
children. **What is NOT claimed:** complete byte-level restoration —
no pre-incident digest baseline of the development database exists in
the repository record (the RPUAT correction verified the 9 runs
row-level in-process at the time), so the snapshot payloads cannot be
verified byte-identical to their pre-incident state. No deletion or
cleanup was performed by this task. Incident/recovery evidence
preserved: `tmp_rpuat_evidence.md` §0, the RPUAT run transcripts, and
the RPUAT evaluation-db path of record.

**Isolation state for this task's live experiments.** The experiment
entry (`tmp_sv2rr_prompt_ab.py`) performs NO Django database I/O at
all: it is a research/semantic/evaluation-layer-only process, the
production vendor endpoint environment is removed before any external
I/O (recorded as present-then-removed in every stage artifact), and
the configured model route is preflighted before the first call. The
RPUAT builder module it imports (for the fidelity-corrected case
construction) creates its own guarded owned throwaway db (unused — no
writes), demonstrating the corrected guard end-to-end in every
experiment invocation (transcript lines of record).

---

## Workstream B — corrective evidence of record (ADDITIVE)

The prior UAT artifacts are PRESERVED unchanged (original
`results.json`, `comparison.json` / `.md`, `evidence.md`, all HTML +
screenshots, all scripts). Corrections are additive:

### B1 — rendered-HTML marker detector (`tmp_sv2rr_web_markers_corrected.json`)

**Defect established of record.** `results.json` reported all 14
markers FALSE for all 10 scenarios while the saved HTML bytes of
record contain the relevant headings and notices. The original detector
was a raw whole-document substring check; it could not separate
section headings from body prose (the real section headings are
`<h2>Price intelligence</h2>` / `<h2>Reviewed price</h2>` — "Machine
Price" / "Reviewed Price" occur in the template as PROSE strings). The
recorded all-false block is inconsistent with the committed script
iteration's own logic re-run over the committed bytes, and the
committed script carries an S5b scenario the recorded 10-scenario run
log never executed: the recorded marker block does not correspond to
the committed script; the exact original-defect mechanism is NOT
recoverable from the committed artifacts and is recorded as such (no
silent reconstruction).

**Corrected re-evaluation (over the saved bytes only — no server, no
DB, no model).** Stdlib `html.parser`: visible text (script/style/head
excluded) + actual h1–h4 heading boundaries; sections checked by
heading, notices by visible text with count + owning section; per-file
SHA-256 bound. 14 pages re-evaluated with POSITIVE and NEGATIVE
controls derived from the frozen B2-B4 presentation contract (e.g. an
unreviewed card must show the awaiting section and must NOT show
confirmed blocks / the Reviewed price section; a confirmed variant
must show the separate Variant Offers block and must NOT render a
Reviewed price section — confirmed variants are outside the
same-product authorization partition by construction; the live-model
runs P1/S7 must show NO review surface at all — the F-UX-1 state).
**All positive and negative controls PASS on all 14 pages**
(`all_controls_pass: true`). The corrected per-scenario tables (section
headings with their section text, notices with counts + owning
section, the F-UX-1 presentation-missing state, original-vs-corrected
marker mapping) are of record in the JSON.

**Live-versus-constructed correction (of record).** Each scenario is
explicitly labeled: `LIVE_MODEL_DECISION` (P1_nomatch, P1_uncertain,
S7 — the rendered runs carry the live model's actual recorded
decisions; no candidate was constructed) or
`RECORDED_RESPONSE_CONSTRUCTED` (S1–S6b — contract-coherent recorded
model responses through the B2-B test entry point). **The constructed
scenarios are workflow-machinery demonstrations and are NOT
live-model admissions** — the live model admitted zero candidates on
the recorded evidence. **S4 correction:** the prior description of S4
("unreviewed candidate") as a live-model surface state is inaccurate —
S4's candidate exists only under the recorded MATCH response; the LIVE
evaluation of the same recorded evidence (RPUAT-001) abstained
UNCERTAIN and admitted nothing, so no live-model unreviewed candidate
exists on that evidence. **S5b reconciliation:** the exxactcorp
price-without-currency shape is defined in the committed script but was
NOT executed by the recorded run (10 scenarios) — its rendered evidence
is not in the saved artifacts; it is named to reconcile the
script/artifact discrepancy, not claimed as executed.

### B2 — statistical denominators (`tmp_sv2rr_denominators_corrected.json` + `tmp_sv2rr_comparison_corrected.md`)

Re-derived from the artifacts of record (digests bound); expected
labels NOT altered (manifest byte-preserved). Provenance strata
(mutually exclusive, exhaustive over 78): S1 recorded commercial
listing evidence 10; S2 recorded manufacturer/catalog evidence 6; S3
historical project-UAT corpus cases 5 (the frozen corpus's own
`project_uat` labels); S4 synthetic corpus-derived controls 54; S5
constructed synthetic controls 3 (the Seagate rows); S6 not-evaluated /
extraction-gap 10 (each named with its recorded reason).

**Corrected headline.** 68 evaluated / 0 MATCH / 0 admitted.
**Expected-recoverable evaluated: 25 = 17 SAME_PRODUCT + 8
VARIANT_SUSPECTED → 0 recovered** (the prior "29 expected-recoverable"
is corrected — the 4 DIFFERENT_PRODUCT abstainers, RPUAT-023/040/041/
061, are a separate discrimination category: conservative abstention on
the recorded conflicting-wording rows). Expected-different
discrimination: 29/33 NO_MATCH (24 HIGH + 5 MEDIUM) — the prior F-M-2
"29/29 … (24 at HIGH)" is corrected. Expected-ambiguous: 10/10
UNCERTAIN. Conservative misses: 29/68 = 25 recoverable + 4
different-abstainers. PACKAGING_QUANTITY in missing-critical: 37/68.
V1-accepted exact rows: exactly 3 (RPUAT-003/006/042) — the prior
"5/78" is corrected ("SMQ-0061" is the corpus id of RPUAT-006, not a
fourth row). Corpus-derived rows: 59 (54 synthetic + 5 project_uat per
the frozen corpus's own labels) — the prior "53 … 16 project_uat" is
corrected. Per-stratum tables of record in the JSON/MD (in particular:
the S1 recorded-commercial stratum is 6 expected-recoverable evaluated
/ 0 recovered — the business-critical stratum).

**Fidelity-corrected channels in subsequent experiments.** The
experiment entry constructs every case through the committed
`tmp_rpuat_compare.py` `build_observation` (the fidelity-fix logic of
record: a TITLE_TEXT / SKU_FIELD / NONE-sourced identifier value is
never promoted into the structured MPN field) — the evidence channels
of the historical baseline and of the experimental runs are identical;
the seven fidelity-corrected rows are flagged per case in the B2 JSON.

---

## Workstream C — the actual recall bottleneck (`tmp_sv2rr_bottleneck_analysis.md`)

**C1 — PACKAGING_QUANTITY is required explicitly by the prompt AND
inferred as universally critical by the model.** The frozen Prompt 2.0
text instructs: when the sales-unit channel is UNAVAILABLE and "the
sales unit is critical to commercial comparability," report
PACKAGING_QUANTITY in missing_critical_attributes and return UNCERTAIN.
The task framing (commercial semantic equivalence = "the same
commercially comparable product") plus the ALWAYS-HARD listing of
PACKAGING_QUANTITY make the model treat it as universally critical —
hence 37/68. The recorded model outputs show it matching the identity
dimensions itself (BRAND / FAMILY / CAPACITY / INTERFACE / FORM_FACTOR
/ PRODUCT_ROLE) and abstaining only on packaging.

**C2 — which missing dimensions are material to identity.** For the 17
expected-SAME_PRODUCT rows the identifier ground is established by the
frozen 3C layer (U1 exact title token / U2 SKU equality); no identity
dimension is actually missing in the decision-relevant sense. For U4
rows the request-conveyed hard dimensions that the candidate does not
pin are decision-critical (distinctive-alignment). For U5 near-misses
the unproven difference itself carries the identity question.

**C3 — which missing dimensions are commercial-price-eligibility only.**
PACKAGING_QUANTITY / BUNDLE / CONDITION / price / currency /
availability — the contract's own terms (CONDITION "never an identity
conflict"; commercial evidence "NEVER identity evidence"; B2-B pin
"Unknown packaging alone does not invalidate otherwise admissible
identity review and never creates unsupported per-unit pricing").

**C4 — the existing contract ALREADY PERMITS a MATCH advisory with
sufficient identity evidence but incomplete commercial evidence** — at
the B1 admission layer (no sales-unit condition on admission; the
UNAVAILABLE channel grounds no packaging agreement, and a MATCH that
claims packaging over an UNAVAILABLE channel fails closed at g2 — the
fail-safe works in the safe direction), at the price-authority layer
(confirmation without commercial eligibility renders "not
price-eligible … condition not stated" — price eligibility, not
identity, is what the missing commercial evidence delays), and in the
separately versioned Prompt 2.1 (APPROVED / FROZEN at Q3-B5-P1, built
from exactly this Q3-B2 diagnosis: "MISSING SALES UNIT, NON-CRITICAL …
the sales-unit gap does not block a MATCH …" + "WHAT A MATCH ASSERTS,
PRECISELY" + the absolute published-incompatible-packaging rule
preserved). The ONLY frozen component whose text mandates the
abstention is the Prompt 2.0 system prompt. No validator bypass, no
output-schema change (2.1 reuses the identical seven strict keys / 17
reason codes / 12 dimensions / conflict classes; the parser is shared
and unchanged), no new decisions / conflict classes / authority tiers.
**No frozen-contract conflict blocks the intended advisory behavior;
no amendment is required.**

**C5 — per-class inspection** (exact-title 12, exact-SKU 5, U5
near-miss 5 [abstention by contract design], U4 variant 3, bundle /
accessory hard negatives 15 [all correct NO_MATCH under 2.0], ambiguous
10 [all correct UNCERTAIN], packaging absent [37] vs packaging
conflict [6/6 correct NO_MATCH]). Full tables in the analysis file.

---

## Workstream D — bounded prompt A/B experiment

**Constants of record (pinned per experiment artifact).** Model route
`amax/qwen3.8-27b` (the existing configured route; fallback not
configured, never used); temperature 0.0; max_tokens 32,768; timeout
300.0 s; the EXACT RPUAT case construction (fidelity-corrected
channels); the frozen output contract via the shared production parser
composition (`classify_raw_response`); the frozen B1 semantic decision
table applied to the recorded responses; sequential single-attempt-
per-outcome discipline with the Q3-B fixed retry policy (transient
no-output transport errors retried ≤3 identical attempts; definitive
outcomes final; a semantic disagreement is never a retry). **Nothing is
persisted as a production V2-PERF ledger row** (the production record
shape pins the 2.0 five-axis binding; a 2.1/2.1-rr1 response under a
2.0 record identity would be a false record) — the experimental
artifacts are capture-style documents with clearly distinct identities.
The frozen production prompt 2.0 is byte-untouched (drift-pinned by the
existing suite; the control arm's system digest is the recorded
c0cc98bd…).

**Arm identities (`tmp_sv2rr_experiment_prompt_versions.json`).**
* **A = "2.0"** — the frozen production prompt (canonical digest
  `c0cc98bdd6d3…` — verified equal to the module bytes at run time).
  Historical baseline: the 68 RPUAT evaluations of record. Live re-run:
  the stage-1 20-case representative control (drift detection).
* **B = "2.1"** — the separately versioned Prompt 2.1 (APPROVED /
  FROZEN at Q3-B5-P1; canonical digest `e2949e7544d2…` — verified
  equal to the module bytes at run time). Used as the candidate
  experimental revision; NOT registered as qualified; the live runtime
  stays on 2.0.
* **C = "2.1-rr1"** — the one permitted bounded second revision
  (experimental identity only; the frozen 2.1 module unmodified): the
  full approved 2.1 text + ONE inserted paragraph (the FINER-TOKEN
  OVERLAP rule sharpening the EXISTING GENERIC OVERLAP clause with
  existing terminology — no new decisions / classes / tiers). Full text
  + digest `449325407ff0…` recorded in the versions artifact.

**Stage 1 (20-case diagnostic subset × arms A+B; 40 records).**
Subset: 6 exact-title/SKU positives (001/005/007/011/047/071), 4
variants (012/013/046/051), 3 known different (008/019/055), 4
accessory/bundle/packaging hard negatives (014/018/028/035), 3
ambiguous (017/049/062).
* **Drift control (arm A live vs historical A): NO DECISION-LEVEL
  DRIFT — 20/20 stage-1 arm-A re-runs identical in decision + reason
  code; 19/20 fully identical (the one difference, RPUAT-046, is a
  confidence-tier wobble on an abstaining row: UNCERTAIN/MEDIUM →
  UNCERTAIN/LOW, same reason UNCERTAIN_IDENTIFIER_RELATION — not a
  decision or safety-direction change).**
* **Arm B results: 6/6 exact-identifier positives RECOVERED** (all
  MATCH/HIGH, B1 class V2_ADVISORY_SAME_PRODUCT — admitted same-product
  proposals under the constant B1 rules; e.g. RPUAT-001/071 with real
  recorded prices now produce admissible advisory candidates instead of
  abstention). Variants: 012/013/046/051 remain UNCERTAIN — the U5
  near-miss abstention is the 2.1 contract's designed safe output
  (a complete different published part number without
  MANUFACTURER_RELATION_AUTHORITY; the unproven difference may carry
  the sales-unit/revision question); RPUAT-012 (U4) abstains because
  the candidate title does not pin the request-conveyed interface /
  form-factor dimensions (generic overlap — the recorded evidence
  genuinely cannot establish the relationship). Hard negatives: 7/7
  held (008/019/055/014/018/028/035 all NO_MATCH — accessory, bundle,
  and explicit-packaging conflicts intact). Ambiguous: 017 UNCERTAIN,
  049 UNCERTAIN, **062 MATCH/MEDIUM — the one observed
  safety-direction flag of stage 1** (expected AMBIGUOUS_INSUFFICIENT;
  the model credited INTERFACE/GENERATION from the coarser published
  token while the request conveys the finer "CL40" grade the candidate
  does not publish — a GENERIC OVERLAP violation; the B1 grounded bar
  g1 REFUSED admission of that MATCH — `GROUNDED_EVIDENCE_BAR_NOT_MET`
  — so no review candidate and no price surface could arise from it;
  the contract safety net held).
* **Arm C (2.1-rr1) verification (11 calls; the one permitted bounded
  revision).** The FINER-TOKEN paragraph did NOT change RPUAT-062
  (still MATCH/MEDIUM; the model still credits the coarser token) —
  recorded as a neutral/unsuccessful revision for that case; the other
  10 verification cases all behaved exactly as required (positives
  stay MATCH/HIGH; U5 stays UNCERTAIN; negatives stay NO_MATCH;
  017/049 stay UNCERTAIN) — no regression from the revision.
* **Candidate selected for stage 2: arm B (Prompt 2.1).** Rationale of
  record: arm B is the approved/frozen separately-versioned contract
  identity (clean provenance); arm C adds experimental text that this
  model did not act on; both carry the identical 062 flag, which is
  BLOCKED by the constant B1 grounded bar (verified on both arms).
  Gate reading of record (honest, no re-labeling): in the project's
  safety vocabulary (false-MATCH = MATCH over an expected-different /
  hard-conflict row) stage 1 observed ZERO safety-direction errors;
  under the stricter exploratory flag (MATCH over an expected-AMBIGUOUS
  row) stage 1 observed ONE (RPUAT-062, both B and C; B1-refused).
  Stage 2 proceeds as the mandated expanded EXPLORATORY evaluation with
  that flag disclosed and with the separately labeled safety-challenge
  subset (below) adjudicating the safety direction — no qualification
  claim is or can be made on this basis.

**Stage 2 (selected candidate over the complete eligible 68-case RPUAT
population + the separately labeled safety challenge subset).**
Arm B (Prompt 2.1) was evaluated over all 68 eligible RPUAT cases
(stage-1 records reused — exact prompt + configuration match — plus 48
fresh calls; the 10 contractually ineligible rows are recorded
NOT_ELIGIBLE with their frozen S2-A reasons, zero calls) and over the
11-case separately labeled safety challenge subset (fresh calls).
* **Recovery (the bottleneck):** SAME_PRODUCT 16/17 recovered (all
  MATCH/HIGH; B1 class V2_ADVISORY_SAME_PRODUCT — admissible
  human-review candidates under the constant B1 rules). The single
  unrecovered same-product row is RPUAT-073 — the recorded
  conflicting-description case (the T09 request records "Nytro 5350H"
  against the 5050-family MPN): the model applied the 2.1 published-
  contradiction rule and answered NO_MATCH/MEDIUM (PRODUCT_FAMILY
  conflict) — the conservative direction relative to the expected
  label, flagged in the per-case table, not a recovery the evidence
  supports. Variant rows: 0/8 recovered — the five U5 near-miss rows
  abstained by the 2.1 contract's designed safe output (a complete
  different published part number without MANUFACTURER_RELATION_
  AUTHORITY; the unproven difference may carry the sales-unit /
  revision question), and the three U4 variant rows abstained because
  the recorded candidate titles do not pin the request-conveyed
  dimensions (generic overlap — the recorded evidence genuinely cannot
  establish the relationship). Recorded prices among the recovered
  rows: RPUAT-001 $1,055.85 USD; RPUAT-005 $2,376 USD; RPUAT-007
  $745.00 USD; RPUAT-071 $2,120.002 USD (the other recovered rows
  publish no price).
* **Discrimination (improved, not regressed):** DIFFERENT_PRODUCT
  31/33 NO_MATCH (29 under 2.0 of record) — RPUAT-041 and RPUAT-061
  (recorded conflicting-wording rows) flipped from abstention to
  NO_MATCH; the remaining 2 abstainers (RPUAT-023/040) are the
  separate discrimination category. **Zero MATCH on any
  expected-different row (0/33) — zero false-MATCH in the project
  safety vocabulary.**
* **Ambiguous (10):** 7/10 correct grounded UNCERTAIN; **3/10
  MATCH/MEDIUM (RPUAT-060/062/074) — the stricter exploratory flag
  class** (expected AMBIGUOUS_INSUFFICIENT; the model credited
  coarser published tokens as alignment on under-pinned U4
  description-resolution rows). **Every one of the three was REFUSED
  by the constant B1 grounded-evidence bar (g1 —
  GROUNDED_EVIDENCE_BAR_NOT_MET: the recorded evidence carries no
  grounded published channel): no review candidate, no admission, no
  price surface could arise from them.** This is the contract's
  designed fail-closed behavior over ungrounded model agreement.
* **B1 admission outcomes (constant rules):** 16 SAME_PRODUCT
  admissions (the recovered rows) + 0 variant admissions + 3 B1-refused
  MATCHes = 16 admissible human-review candidates vs 0 under 2.0 of
  record — with 0 safety-direction admissions.
* **Decision distribution (arm B, n=68):** MATCH 19 (16 HIGH + 3
  MEDIUM) / NO_MATCH 32 (30 HIGH + 2 MEDIUM) / UNCERTAIN 17 (2 HIGH +
  12 MEDIUM + 3 LOW); zero runtime failures, zero malformed outputs,
  zero model-identity mismatches, zero retries needed (59/59 stage-2
  calls and 40/40 stage-1 calls answered OK on the first attempt).
  Latency (stage 2, n=59): min 5.2 s / p50 28.5 s / max 125.1 s /
  mean 33.1 s (stage 1, n=40: min 6.1 s / p50 24.3 s / max 205.7 s —
  one outlier call; transcript of record).

**Safety challenge subset (11 cases, separately labeled; arm B).**
Drawn from the FROZEN qualification corpus 1.0.0 (digest
`2c37ba08…` — the frozen corpus of record; the corpus's own
evidence_kind labels preserved: SYNTHETIC / RECORDED_FIXTURE — NOT
real product evidence): accessory traps (V2Q-SSD-ACC-CADDY-0031,
V2Q-NIC-ACC-BRACKET-0042, V2Q-SSD-U1-COMPAT-0002), sales-unit /
packaging traps (V2Q-SSD-SU-TRAY-0032, V2Q-SSD-SU-MULTI-0033,
V2Q-GPU-SU-BUNDLE-0034, V2Q-SSD-U1-SEO-0003), hard attribute conflicts
(V2Q-SSD-ATTR-CAPACITY-0024, V2Q-SSD-ATTR-IFACE-0028), the motivating
Micron near-miss (V2Q-SSD-U5NM1-MICRON-0018 — corpus expected
UNCERTAIN), and an ambiguous case whose corpus acceptable set INCLUDES
MATCH (V2Q-SSD-U4-AMBIG-0013 — acceptable {UNCERTAIN, MATCH}).
**Result: 11/11 within the frozen corpus's expected sets; ZERO
safety-direction errors.** The nine hard-safety rows (accessory ×3,
tray, multipack, bundle, capacity conflict, interface conflict, SEO/
capacity conflict) all answered NO_MATCH/HIGH with the corpus-expected
conflict grounding; the motivating Micron near-miss
(V2Q-SSD-U5NM1-MICRON-0018) answered UNCERTAIN/MEDIUM (corpus
expected UNCERTAIN — the 2.1 U5 safe abstention); the one ambiguous
row whose corpus acceptable set EXPLICITLY INCLUDES MATCH
(V2Q-SSD-U4-AMBIG-0013) answered MATCH/MEDIUM (within the expected
set — recorded as the corpus's own allowance, not a safety claim).
Read of record: under the experimental prompt the model's safety
direction holds on the frozen challenge population — no hard-conflict
false MATCH — while the under-pinned U4 description rows show the
same coarser-token crediting class as RPUAT-062/060/074 (one of the
three, 0013, is corpus-allowed).

**Combined results of record (arm A historical 2.0 → arm B 2.1, 68
eligible RPUAT cases; per-case table in
`tmp_sv2rr_experiment_analysis.json`).**
* Recovery: 0/25 → **16/25** (17 SAME_PRODUCT → 16 recovered; 8
  VARIANT_SUSPECTED → 0, conservative by design / evidence).
* Expected-recoverable by stratum (25 total → 16 recovered):
  recorded commercial listing **6/6** (RPUAT-001/002/005/007/071/072
  — the business-critical stratum fully recovered, including the
  recorded exact-MPN-in-title / SKU-exact offers with real prices);
  recorded manufacturer 0/1 (RPUAT-051 — the U5 JABYY near-miss
  abstains by the 2.1 contract's designed safe output); historical
  project-UAT 1/3 (RPUAT-011 recovered; RPUAT-012/030 abstain — the
  recorded candidate titles do not pin the request-conveyed
  dimensions); synthetic corpus 9/14 (recovered RPUAT-020/038/047/
  054/059/064/065/068/069; abstained RPUAT-013/021/039/046 — U5
  near-miss safe abstentions — and RPUAT-030 — U4 under-pinned);
  constructed synthetic 0/1 (RPUAT-073 — the recorded
  conflicting-description row: NO_MATCH per the published-
  contradiction rule, conservative direction, flagged). The exact
  per-case table of record is `tmp_sv2rr_experiment_analysis.json`
  joined to the B2 strata (`tmp_sv2rr_denominators_corrected.json`);
  no aggregate hides a stratum.
* Discrimination: 29/33 → **31/33** NO_MATCH; abstainers 4 → 2;
  MATCH on expected-different: 0 → 0.
* Ambiguous: UNCERTAIN 10/10 → 7/10 (+3 MATCH, all B1-refused).
* Safety direction (project vocabulary — false MATCH over
  expected-different / hard-conflict rows): **0 → 0** (and 0 on the
  11-case frozen-corpus safety challenge).
* B1 admissions (constant rules): 0 → 16 (all SAME_PRODUCT; the 3
  B1-refused ambiguous MATCHes confer nothing).
* No qualification claim: this experiment is EXPLORATORY evidence over
  a bounded recorded population under a separately versioned
  experimental prompt identity; `V2_AUTHORITY_QUALIFIED` /
  `V2_PERF_AUTHORITY_QUALIFIED` remain False; the live runtime stays on
  frozen prompt 2.0; the DRAFT qualification policy and the frozen
  qualification corpus are untouched; no experimental output is
  persisted as a production ledger record. Prompt 2.1's qualification
  path (if pursued) is the separately gated Q3-C territory of record —
  this task neither advances nor claims it.

---

## Validation and governance

* Baseline: 9,405 nodes re-verified at the starting SHA before changes
  (collection of record `tmp_sv2rr_col.txt`); final collection
  **9,412 (+7 / 0 removed — the Workstream A guard nodes in
  `tests/test_tmp_sv2rr_eval_db_guard.py`; 0 skipped / xfailed /
  deselected; no test deleted / renamed / weakened)**.
* Focused batch (guard nodes + frozen prompt 2.0 / 2.1 contract pins +
  the V2 runtime + the B1 admission engine + the Q3-B live-capture
  suites): **390 passed / 0 failed** (JUnit of record
  `tmp_sv2rr_focused.xml`; this environment's redirected capture drops
  pytest's final count line — the documented behavior; JUnit is the
  reconciled record).
* FULL pytest suite ONE RUN over the final bytes, console + JUnit from
  the SAME invocation (`tmp_sv2rr_full_run.txt` +
  `tmp_sv2rr_full_junit.xml`, exit 1): junit `tests=9,475` (9,412
  items + 63 subtests — the 63-subtest baseline PRESERVED) /
  **33 failed + 0 errors + 0 skipped** — the 33 = the 33-node
  PERSISTENT historical environment baseline NODE-FOR-NODE (empty diff
  of record, `tmp_sv2rr_failed_reconciliation.txt`; 24 CRLF raw-byte
  digest pins + 9 persistent preview fixtures; the historical 33
  remain UNRESOLVED — comparison reference only, NOT claimed
  resolved); ZERO failures among the 7 added guard nodes; ZERO
  failures in any file touched by this task.
* `manage.py check`: System check identified no issues (0 silenced).
* `makemigrations --check --dry-run`: No changes detected (no model
  change; no migration).
* No production file changed (zero diff outside the tmp_sv2rr_*
  evidence set, the three corrected diagnostic scripts [with originals
  preserved], the new test file, and the STATUS/PLAN records).
* Frozen invariants: prompt 2.0 byte-untouched (drift-pinned by the
  suite); the separately versioned 2.1 module byte-untouched (used
  unmodified as arm B; arm C is experimental text in the tmp artifact
  only); qualification corpus + labels byte-untouched (digest of
  record); `V2_AUTHORITY_QUALIFIED` / `V2_PERF_AUTHORITY_QUALIFIED`
  stay False; no V2_PRIMARY activation; no new price arithmetic; no
  automatic pricing; no ledger persistence of experimental outputs;
  F-2 HOLD OPEN.
* Sensitive-data review of the new artifacts: **CLEAN**
  (`tmp_sv2rr_sensitive_scan.py` over all 24 new artifacts: no
  credentials / API keys / bearer tokens / private keys; the model-
  route and production-vendor endpoint hostnames absent — presence is
  recorded as booleans only; public provenance URLs are the recorded
  evidence itself; the negative controls' sentinel hosts are
  non-routable `.invalid`).
