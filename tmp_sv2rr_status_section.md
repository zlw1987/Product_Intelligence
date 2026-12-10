## Current state

**PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — bounded prompt A/B
recovery experiment + evaluation-safety correction + corrective UAT
evidence of record — IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW
(feature branch `feature/vendor-refresh-web` over the frozen starting
SHA `4d5c68d411028fbc7cf9b918e1e48a93d85d62f5`; NOT merged, NOT
deployed)**

Bounded task of record over the REAL-PRODUCT-UAT endpoint (AD-106;
B2-B + B2-B-FU1 APPROVED / FROZEN; the 9,405-node collection baseline
re-verified at the starting SHA before any change). Objective:
determine whether a bounded prompt correction restores useful advisory
recall on the 68-case RPUAT population of record without weakening
identity safety, the commercial-price protections, or human-review
authority — plus the mandatory evaluation-safety correction (the RPUAT
dev-DB defect) and the corrective evidence of record for the prior
UAT defects. Evidence of record: `tmp_sv2rr_evidence.md` + the
`tmp_sv2rr_*` artifact set (sensitive-data reviewed: CLEAN).

**Workstream A — evaluation safety correction (COMPLETE; the gate for
all live work).** The narrow task-scoped guard
`tmp_sv2rr_db_guard.py` (NOT a generic database framework): a fresh
unique owned temp directory + db path is created BEFORE any Django
import with an ownership marker (`.&lt;token&gt;.sv2rr_owner`); an
ambient `PI_SQLITE_PATH` is NEVER inherited (removed, then the guarded
path installed); repository / development / production / unverified-
existing database paths are REFUSED before open, migrate or write
(any path inside the repository tree — incl. `db.sqlite3` — refused;
outside-OS-temp refused; no recorded UAT-owned directory prefix
(`tmp_rpuat_evaldb_` / `tmp_sv2rr_evaldb_`) refused; non-SQLite file
refused; guard-created dbs require their matching ownership marker on
continuation); continuation of an earlier evaluation is permitted ONLY
through an explicitly supplied, verified UAT-owned database; after
`django.setup()`, `verify_django_db_binding` checks the actual
binding — settings backend is sqlite3, configured NAME == guarded
file, opened-connection NAME == guarded file, and the live
`PRAGMA database_list` main-attachment == guarded file (equality of
settings with the environment variable is NOT accepted as proof —
the exact RPUAT defect); the production vendor endpoint environment
(`PI_VENDOR_LOOKUP_BASE_URL` / `PI_VENDOR_PRICE_ALLOWED_CIDRS`) is
removed before any import (presence booleans only; values never
echoed); `preflight_live_route` refuses before any external I/O when
the vendor env is present or the model route is incomplete. ALL
refusals are explicit `EvaluationDbSafetyError` raises — no `assert`
in the safety path. The three RPUAT diagnostic scripts are CORRECTED
IN PLACE (original bytes preserved under
`tmp_sv2rr_scripts_preserved/` + SHA-256 manifest):
`tmp_rpuat_compare.py`, `tmp_rpuat_compare_finish.py`,
`tmp_rpuat_web_uat.py` (the ambient-inherit + assert blocks replaced;
the finish script's hardcoded continuation path replaced by the
explicit + ownership-verified `RPUAT_EVAL_DB`). Executable negative
controls (`tmp_sv2rr_negative_controls.py` → transcript JSON):
**13/13 behaved as required in normal, `-O`, AND `-OO` modes** (repo
dev db refused; non-existent refused; non-SQLite refused; arbitrary
db refused; ambient not inherited; vendor removed; marker
continuation accepted / foreign token refused; dev db bytes
unchanged; Django positive control; the RPUAT-defect simulation
(settings==env drift) refused; the ORIGINAL defect simulation
(post-`setup()` mutation with the connection already open) refused by
the live opened-connection/PRAGMA check; vendor-present preflight
refused; route-missing preflight refused). Focused regression: NEW
`tests/test_tmp_sv2rr_eval_db_guard.py` — **7/7 passed**.
Development-DB read-only verification (`tmp_sv2rr_devdb_verification.
py` → JSON; URI `mode=ro`, no write path, NO cleanup performed):
exactly the 9 pre-existing runs, all V1_FIRST, all created
2026-08-17 … 2026-11-19 (before the incident window); 5 snapshots +
79 execution-evidence rows, every child row belonging to one of the 9
(zero orphans); zero rows/children dated 2026-12 or later; zero
semantic-decision records / review candidates; `integrity_check` ok;
file SHA-256 of record. **What is verifiable:** row-level integrity
of the 9 pre-existing runs + absence of the 15 incident runs.
**What is NOT claimed:** complete byte-level restoration — no
pre-incident digest baseline exists in the repository record, so the
snapshot payloads cannot be verified byte-identical to pre-incident.

**Workstream B — corrective evidence of record (ADDITIVE; all prior
artifacts preserved unchanged).** B1 — the rendered-HTML marker
defect: `results.json` of record reported ALL 14 markers FALSE for
ALL 10 scenarios although the saved HTML of record contains the
relevant headings and notices (the original detector was a raw
whole-document substring check; it cannot separate section headings
from body prose — the real headings are `Price intelligence` /
`Reviewed price`, while "Machine Price" / "Reviewed Price" are
template PROSE strings; the recorded all-false block is inconsistent
with the committed script iteration — the committed script even
carries an S5b scenario the recorded 10-scenario run log never
executes; the exact original-defect mechanism is NOT recoverable from
the committed artifacts and is recorded as such). Corrected
re-evaluation (`tmp_sv2rr_web_marker_audit.py` →
`tmp_sv2rr_web_markers_corrected.json`): stdlib `html.parser` visible-
text + actual h1–h4 heading boundaries; sections by heading, notices
by visible text with count + owning section; per-file SHA-256 bound;
POSITIVE + NEGATIVE controls per scenario derived from the frozen
B2-B4 presentation contract (unreviewed card must NOT show confirmed
blocks / Reviewed price section; confirmed variant must show the
separate Variant Offers block and must NOT render a Reviewed price
section — variants are outside the same-product authorization
partition by construction; the live-model runs P1/S7 must show NO
review surface — the F-UX-1 state). **All positive and negative
controls PASS on all 14 pages** (`all_controls_pass: true`). Every
scenario explicitly labeled `LIVE_MODEL_DECISION` (P1/S7) or
`RECORDED_RESPONSE_CONSTRUCTED` (S1–S6b) — the constructed scenarios
are workflow-machinery demonstrations, **NOT live-model admissions**
(live admissions on the recorded evidence: zero). S4 corrected: it is
a CONSTRUCTED scenario — the live evaluation of the same recorded
evidence (RPUAT-001) abstained UNCERTAIN, so no live-model unreviewed
candidate exists on that evidence. S5b reconciled: defined in the
committed script but NOT executed by the recorded run (its rendered
evidence is not in the saved artifacts; named, not claimed).
B2 — denominators (`tmp_sv2rr_denominator_audit.py` →
`tmp_sv2rr_denominators_corrected.json` +
`tmp_sv2rr_comparison_corrected.md`; re-derived from the artifacts of
record; input digests bound; expected labels NOT altered): provenance
strata mutually exclusive + exhaustive over 78 — recorded commercial
listing 10 / recorded manufacturer 6 / historical project-UAT 5 /
synthetic corpus 54 / constructed synthetic 3 / not-evaluated 10
(each reason named). **Corrected headline: 68 evaluated / 0 MATCH / 0
admitted; EXPECTED-RECOVERABLE evaluated = 25 (17 SAME_PRODUCT + 8
VARIANT_SUSPECTED), NOT 29 — the 4 DIFFERENT_PRODUCT abstainers
(RPUAT-023/040/041/061) are a separate discrimination category**;
different-discrimination 29/33 NO_MATCH (24 HIGH + 5 MEDIUM) — the
prior F-M-2 "29/29 (24 at HIGH)" corrected; ambiguous 10/10
UNCERTAIN; conservative misses 29/68 = 25 + 4; PACKAGING_QUANTITY
missing-critical 37/68; V1-accepted exact rows exactly 3
(RPUAT-003/006/042) — the prior "5/78" corrected (SMQ-0061 is the
corpus id of RPUAT-006, not a fourth row); corpus-derived rows 59
(54 synthetic + 5 project_uat per the frozen corpus's own labels) —
the prior "53 … 16 project_uat" corrected. The fidelity-corrected
evidence channels of record (the 7 re-evaluated rows flagged per
case) are the exact construction reused by every subsequent
experiment (the experiment entry imports the committed builder).

**Workstream C — the actual recall bottleneck
(`tmp_sv2rr_bottleneck_analysis.md`).** PACKAGING_QUANTITY is required
EXPLICITLY by the frozen Prompt 2.0 text (the UNAVAILABLE-channel rule
mandates reporting it + UNCERTAIN when "the sales unit is critical to
commercial comparability") AND inferred as universally critical by the
model (37/68; incl. every exact-identifier row where the model itself
recorded the identity agreements). Missing dimensions material to
identity: none on the 17 expected-SAME_PRODUCT rows (the identifier
ground is established by the frozen 3C layer; the model recorded the
agreements); for U4, the request-conveyed hard dimensions unpinned by
the candidate (distinctive alignment); for U5, the unproven
difference itself. Missing dimensions that are commercial-price-
eligibility only: PACKAGING_QUANTITY / BUNDLE / CONDITION / price /
currency / availability (CONDITION is "never an identity conflict" in
both prompts). The existing contract ALREADY PERMITS a MATCH advisory
with sufficient identity evidence but incomplete commercial evidence:
B1 admission has no sales-unit condition (the UNAVAILABLE channel
grounds no packaging agreement — a MATCH claiming packaging over an
UNAVAILABLE channel fails closed at g2, the fail-safe working in the
safe direction); the price layer defers price eligibility, not
identity ("Confirmed — not price-eligible … condition not stated" of
record); and the separately versioned Prompt 2.1 (APPROVED / FROZEN at
Q3-B5-P1, built from exactly this Q3-B2 diagnosis) is the contract's
own correction. The ONLY frozen component whose text mandates the
abstention is the Prompt 2.0 system prompt; **no frozen-contract
conflict blocks the intended advisory behavior; no amendment is
required; no validator is bypassed.**

**Workstream D — bounded prompt A/B experiment (110 live calls on the
pinned `amax/qwen3.8-27b` route; temperature 0.0; max_tokens 32,768;
the fallback route not configured, never used).** Constants: model,
evidence inputs (the exact RPUAT fidelity-corrected case
construction), sampling configuration, output schema, parser +
validator (the shared production composition), and the B1 advisory
classification rules. Arms (clearly distinct identities; frozen 2.0
byte-untouched; nothing registered as qualified; NOTHING persisted as
a production V2-PERF ledger row — the production record shape pins
the 2.0 five-axis binding): **A = "2.0"** (frozen production prompt;
canonical digest c0cc98bd… verified at run time; historical baseline
= the 68 evaluations of record + a live 20-case drift control);
**B = "2.1"** (the separately versioned Prompt 2.1, APPROVED /
FROZEN at Q3-B5-P1, canonical digest e2949e75… verified at run time —
used as the candidate experimental revision, NOT registered as
qualified); **C = "2.1-rr1"** (the one permitted bounded second
revision, exercised after the stage-1 observation; experimental
identity only, full text + digest 44932540… recorded; the frozen 2.1
module unmodified). Stage 1 (20-case diagnostic subset × A+B; 40
records): **drift control — NO DECISION-LEVEL DRIFT (20/20
decision+reason identical; one confidence-tier wobble on an
abstaining row)**; arm B: **6/6 exact-identifier positives RECOVERED
(all MATCH/HIGH; B1-admitted V2_ADVISORY_SAME_PRODUCT)**; 7/7 hard
negatives held (accessory / bundle / explicit-packaging / different —
all NO_MATCH); variants 0/4 recovered (U5 near-miss abstention is the
2.1 contract's designed safe output; the U4 row's candidate title
genuinely under-pins the request-conveyed dimensions); ambiguous:
**RPUAT-062 MATCH/MEDIUM — the one observed stricter-exploratory
flag** (expected AMBIGUOUS_INSUFFICIENT; the model credited
INTERFACE/GENERATION from the coarser published token while the
request conveys the finer "CL40" grade — a GENERIC OVERLAP violation;
**the constant B1 grounded-evidence bar REFUSED that MATCH (g1 —
GROUNDED_EVIDENCE_BAR_NOT_MET): no review candidate, no admission, no
price surface**). Arm C verification (11 calls): the FINER-TOKEN
paragraph did NOT change RPUAT-062 (still MATCH/MEDIUM, still
B1-refused); all 10 other verification cases exactly as required —
the revision is recorded as neutral/unsuccessful for that case; arm B
selected for stage 2 (the approved contract identity; no additional
experimental text). Stage 2 (arm B over the complete 68-case
population — 48 fresh calls + 20 stage-1 reuse on exact prompt +
config match; the 10 ineligible rows recorded NOT_ELIGIBLE, zero
calls — + the 11-case separately labeled SAFETY CHALLENGE subset from
the FROZEN qualification corpus 1.0.0, digest 2c37ba08… of record;
the corpus's own evidence_kind labels preserved — SYNTHETIC /
RECORDED_FIXTURE controls, NOT real product evidence): **SAME_PRODUCT
16/17 recovered** (the unrecovered row RPUAT-073 is the recorded
conflicting-description case — the model applied the 2.1
published-contradiction rule and answered NO_MATCH/MEDIUM, the
conservative direction, flagged); VARIANT_SUSPECTED 0/8 (conservative
by design / evidence); **DIFFERENT_PRODUCT 31/33 NO_MATCH (improved
from 29/33 — RPUAT-041/061 flipped from abstention to NO_MATCH; the
2 remaining abstainers are the separate category); ZERO MATCH on any
expected-different row (0/33) — zero false-MATCH in the project
safety vocabulary**; AMBIGUOUS 7/10 UNCERTAIN + 3/10 MATCH/MEDIUM
(RPUAT-060/062/074 — the stricter flag class; **all three REFUSED by
the B1 grounded bar — 0 admissions**); **SAFETY CHALLENGE 11/11
within the frozen corpus's expected sets — zero safety-direction
errors** (nine hard-safety rows all NO_MATCH/HIGH; the Micron
motivating near-miss UNCERTAIN as corpus-expected; the one corpus-
allowed ambiguous MATCH within its explicit acceptable set). Arm B
decision distribution (n=68): MATCH 19 (16 HIGH + 3 MEDIUM) /
NO_MATCH 32 (30 HIGH + 2 MEDIUM) / UNCERTAIN 17 (2 HIGH + 12 MEDIUM +
3 LOW); zero runtime failures / malformed outputs / identity
mismatches / retries. B1 admissions under the constant rules: **16
admissible human-review candidates vs 0 under 2.0 of record** —
including the recorded offers with real prices (RPUAT-001
$1,055.85 USD; RPUAT-005 $2,376 USD; RPUAT-007 $745.00 USD;
RPUAT-071 $2,120.002 USD). By stratum: recorded commercial listing
6/6 recovered; recorded manufacturer 0/1 (U5 by design); project-UAT
1/3; synthetic corpus 9/14; constructed 0/1 (recorded contradiction).
**No qualification claim**: exploratory evidence over a bounded
recorded population; `V2_AUTHORITY_QUALIFIED` /
`V2_PERF_AUTHORITY_QUALIFIED` stay False; the live runtime stays on
frozen prompt 2.0; the DRAFT qualification policy + frozen
qualification corpus untouched; Prompt 2.1's qualification path
(if pursued) is separately gated Q3-C territory.

**TEST-NODE DELTA (exact).** Collection **9,405 → 9,412 (+7; 7 added /
0 removed — the Workstream A guard nodes; 0 skipped / 0 xfailed / 0
deselected; no existing test deleted / renamed / weakened)**.

**VALIDATION (exact).** Focused batch (guard nodes + frozen prompt
2.0/2.1 contract pins + V2 runtime + B1 admission engine + Q3-B live-
capture suites): **390 passed / 0 failed** (JUnit of record
`tmp_sv2rr_focused.xml`; this environment's redirected capture drops
pytest's final count line — the documented behavior). FULL pytest
suite ONE RUN over the final bytes, console + JUnit from the SAME
invocation (`tmp_sv2rr_full_run.txt` + `tmp_sv2rr_full_junit.xml`,
exit 1): junit `tests=9,475` (9,412 items + 63 subtests — the
63-subtest baseline PRESERVED) / **33 failed + 0 errors + 0 skipped**
— the 33 = the 33-node PERSISTENT historical environment baseline
NODE-FOR-NODE (empty diff of record,
`tmp_sv2rr_failed_reconciliation.txt`; the historical 33 remain
UNRESOLVED — comparison reference only). `manage.py check` 0 issues
(0 silenced); `makemigrations --check --dry-run` No changes detected.

**CHANGED FILES (exact).** Production: NONE. Tests: 1 NEW file
(`tests/test_tmp_sv2rr_eval_db_guard.py` — 7 guard nodes). Corrected
in place (mandated Workstream A; original bytes preserved under
`tmp_sv2rr_scripts_preserved/`): `tmp_rpuat_compare.py`,
`tmp_rpuat_compare_finish.py`, `tmp_rpuat_web_uat.py`. Docs: this
document + the PLAN AD-107 entry. Evidence (the `tmp_sv2rr_*` set —
guard + negative controls + transcript, dev-DB verification,
bottleneck analysis, marker audit + corrected JSON, denominator audit
+ corrected JSON/MD, experiment entry + rr1 verification entry +
stage/analysis artifacts + transcript + prompt-versions registry,
full-run console + JUnit + failed manifest + reconciliation, focused
JUnit, collection record, sensitive-data scan + report, work plan,
preserved original scripts + manifest).

**INVARIANCE (exact).** The accepted B2-B + FU1 architecture UNCHANGED;
no production file changed (zero diff outside the corrected
diagnostic scripts + docs + the new test file + evidence); frozen
Prompt 2.0 byte-untouched (canonical digest of record re-verified at
run time; drift-pinned by the suite); the separately versioned 2.1
module byte-untouched (used unmodified as arm B; arm C is
experimental text in the tmp artifact ONLY); the frozen qualification
corpus + its labels byte-untouched (digest of record); no V2_PRIMARY
production activation (CURRENT_REVIEW_POLICY_VERSION stays V1_FIRST);
no new price arithmetic; no automatic V2 pricing; no qualification-
flag change; no experimental output persisted as a production ledger
record; no database schema / migration change; no production database
or production vendor endpoint used (the workstation's ambient vendor
endpoint removed from every experiment process — recorded; the F-2
HOLD territory untouched); the 33-node historical environment failure
baseline stands unmasked (comparison reference only); no destructive
Git command used; F-2 deployment security HOLD remains OPEN; NOT
merged, NOT deployed.

**Remaining blockers / unexecuted / scope deviations (exact).**
Release blockers: the F-2 HOLD (standing, OPEN — not closed by this
task) and the 33-node persistent environment baseline (standing,
unresolved). Model-level observations carried for ChatGPT scoping
(NOT resolved by this task — the prompt-qualification territory): (1)
the coarser-token crediting class on under-pinned U4 description rows
(RPUAT-060/062/074 — all B1-refused; the bounded second revision did
not move them); (2) the U5 near-miss conservative abstention remains
the contract's designed safe output (the 0/8 variant recovery is by
design / evidence, not a defect); (3) RPUAT-073's recorded
conflicting description makes its expected label unreachable under
any contract-faithful prompt. Scope deviations: none beyond the
disclosed live-call budget (110 calls; stage 1 40 + stage-1b 11 +
stage 2 59 — every call recorded).

**Next.** ChatGPT independent review of SEMANTIC-V2-RECALL-RECOVERY
over this commit of record. On approval: this becomes the record for
the F-M-1 recall-path resolution — the separately versioned Prompt 2.1
restores advisory recall on the recorded evidence (16/25; recorded
commercial stratum 6/6) with the B1 grounded bar refusing every
observed over-claim and zero false-MATCH in the project safety
vocabulary; any qualification of Prompt 2.1 for production use
remains the separately gated Q3-C territory of record (frozen corpus
qualification capture + policy governance), NOT claimed here; the
G-HR / G-CUT / G-AP gates, SV2-C / SV2-A2 / SV2-E / SV2-G and all
later SV2 phases remain future gated work; the F-2 HOLD remains OPEN.

---

**PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT — Real product UAT of the

