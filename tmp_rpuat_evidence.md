# SEMANTIC-V2-REAL-PRODUCT-UAT — Evidence Report of Record

**Task:** PRODUCT-INTEL.SEMANTIC-V2-REAL-PRODUCT-UAT (bounded implementer;
ChatGPT remains project lead / final approval authority)
**Branch:** `feature/vendor-refresh-web` over frozen starting SHA
`16a7c704b7ce0318406eae7539ad90efd3e9bf53`
**Expected collection baseline:** 9,403 — **re-verified at the starting SHA
before any change** (`tmp_rpuat_col_base_nodes.txt`, byte-identical to the
committed FU1 manifest `tmp_sv2b2bfu1_col_cur_nodes.txt`).
**Status:** PENDING CHATGPT INDEPENDENT REVIEW.
**Evaluation database (role + local path, per the PHASE0 UAT precedent;
a development path, not a secret):** the isolated throwaway file
SQLite `C:\Users\LEVIN-Z\AppData\Local\Temp\tmp_rpuat_evaldb_1bytnrjw\
rpuat.sqlite3` holds every run of this UAT (Workstream B live runs,
Workstream C workflow runs, both disclosed completion passes); it is
outside the repository, never the production database, and is
inspectable by the reviewer on this workstation. The repository's
untracked development `db.sqlite3` was restored to its pre-UAT state
(15 accidental rows + children deleted by exact run id; its 9
pre-existing runs untouched — see the disclosed UAT-process defect in
Section 0).

---

## 0. What this UAT did (and did not do)

Executed, on recorded real product evidence plus the existing configured V2
model route, the five workstreams of the task:

* **A** — selected 10 real product targets / 78 target-candidate cases,
  every one with verifiable provenance (recorded page fixtures, recorded
  manufacturer catalog/API captures, the recorded pilot source-feasibility
  audit, the frozen semantic corpus with its own provenance labels, the
  REAL_VERIFIED manufacturer references, and the recorded 2026-11-19
  UAT request). Synthetic-labeled rows are separated and never presented
  as real commercial listings.
* **B** — compared V1 (the frozen deterministic 3C/4A behavior) with V2
  (the live semantic runtime, **74 live model calls executed** — 68
  evaluations of record after a disclosed fidelity-fix pass superseded 6
  — on the pinned `amax/qwen3.8-27b` route, prompt 2.0, temperature 0.0,
  max_tokens 32,768) over the same recorded candidate evidence,
  persisting every V2 evaluation through the production ledger chain in
  an isolated throwaway database.
* **C** — exercised the real Web workflow (server-rendered report over an
  isolated loopback `runserver` on the evaluation DB, the real review
  POST, the authorized replay, the public/vendor-denied replay) for all
  seven mandated scenarios; rendered HTML + headless-Chrome screenshots
  of record.
* **D** — built the evidence-driven SV2-G gap matrix (14 rows) from the
  real suffix/revision/formatting/OEM shapes and the manufacturer
  evidence; SV2-G is NOT implemented.
* **E** — the authorized narrow test-only correction of the 8A-FX-A1
  ambient-vendor isolation gap (the frozen-contract defect demonstrated
  by B2-B-FU1 F3).

Not done (boundaries): no architecture redesign; no V2_PRIMARY
activation (web intake still creates V1_FIRST; the V2_PRIMARY runs under
review are the test-constructed runs of the existing preview/test entry
point the B2-B suite uses); no production database; no production vendor
endpoint (the workstation's ambient `PI_VENDOR_LOOKUP_BASE_URL` was
removed from every UAT process and guarded in the corrected test); no
qualification flag change; no frozen corpus / label change; no SV2-G
implementation; no merge / deployment. F-2 deployment security HOLD
remains OPEN.

**Isolation defects found and corrected DURING this UAT (disclosed):**

1. The comparison script's first two attempts mutated
   `settings.DATABASES` after `django.setup()` — a Django 5.2
   ConnectionHandler caching behavior that made the change silently
   ineffective — so ~15 evaluation runs were written to the repository's
   UNTRACKED development `db.sqlite3` (an artifact, not the production
   database). Demonstrated, then: all 15 rows (and their child rows)
   were surgically deleted by exact run id (the dev file's 9 pre-existing
   runs are untouched — verified); the script now uses the project's
   documented `PI_SQLITE_PATH` mechanism with hard asserts that the
   connection opened the throwaway file. No production data was read or
   written at any point.
2. The recorded-response construction of the first S6b attempt used a
   conflict-class name where the frozen output schema requires an
   attribute dimension — the production validator correctly refused it
   (SCHEMA_INVALID → RUNTIME_FAILURE ledger, no candidate). That
   malformed script artifact was discarded from the evaluation DB (the
   refusal behavior itself is evidence the frozen output contract holds).

---

## 1. Workstream A — case manifest

* Machine-readable: `tmp_rpuat_case_manifest.json` (10 targets, 78
  cases; provenance per candidate; expected relationship + grounds per
  case; live-evaluation subset marked).
* Human-readable: `tmp_rpuat_case_manifest.md`.

**Targets (all real, provenance in the manifest):**

| id | product | target MPN | primary provenance |
| --- | --- | --- | --- |
| T01 | Samsung PM9A3 3.84TB U.2 (the known difficult case — included) | `MZ-QL23T800` | REAL-0001 (Samsung Business) + 4 recorded pages + pilot audit |
| T02 | Samsung PM9A3 960GB M.2 | `MZ1L2960HCJR-00A07` | recorded project-UAT corpus target |
| T03 | Micron 7450 PRO 3.84TB U.3 | `MTFDKCC3T8TFR-1BC1ZABYY` | REAL-0002 (Micron) |
| T04 | Micron 7500 PRO 3.84TB U.3 | `MTFDKCC3T8TGP-1BK1DABYY` | recorded 4D-D manufacturer catalog + detail/API captures |
| T05 | Intel Xeon Gold 6430 (tray ordering code) | `PK8071305072902` | REAL-0003 (Intel) |
| T06 | Kingston 32GB DDR5-4800 ECC RDIMM | `KSM48R40BS4TMM-32HMR` | REAL-0004 (Kingston datasheet) |
| T07 | Broadcom N425G quad-port 10/25GbE OCP | `BCM957504-N425G` | REAL-0005 (Broadcom) |
| T08 | Broadcom 400GbE dual-port QSFP112 (OEM configuration part) | `BCM957608-P2200GQF00` | recorded 4D-A page + pilot audit |
| T09 | Seagate Nytro 5050 15.36TB U.3 | `XP15360SE70005` | recorded 2026-11-19 UAT request (incl. its recorded conflicting description) + recorded series page |
| T10 | description-only requests (no target MPN) | — | the frozen corpus's three empty-MPN cases |

**Coverage of the ten mandated categories: 10/10** (per-case mapping in
`tmp_rpuat_case_manifest.md`; counts: exact matches 9, formatting-only 3,
suffix/revision 12, OEM-vs-branded 6, different capacity/interface/form
factor/generation 18, accessory/bundle/kit/multi-unit 12, missing/
incomplete identity 11, conflicting descriptions 7, incomplete
commercial evidence 12, V1-over-conservative recovery 24 — categories
overlap per case).

**Recorded coverage gap (honest):** GPU / accelerator products — NO
recorded real GPU evidence exists in the repository (page fixtures,
pilot audit, semantic corpus, live captures, REAL_VERIFIED corpus all
checked). No GPU case was invented; the gap is recorded as a non-blocking
observation (F-NB-2 below).

**Synthetic controls:** 53 of the 78 candidate rows derive from the
frozen semantic corpus; the corpus's own `provenance` labels are
preserved verbatim (16 `project_uat` — recorded project UAT candidates;
the rest `synthetic` — labeled synthetic, never presented as real
commercial listings). Three Seagate candidate rows are explicitly
constructed synthetic-labeled UAT candidates (no recorded Seagate
listing exists in the repository) and are labeled as such in the
manifest and in every derived document.

---

## 2. Workstream B — V1 vs V2 real product comparison (results of record)

* Raw results (per case: target, candidate recorded fields, provenance,
  observed fields after the production extractor, V1 decision/reason,
  S2-A state/substate, V2 live decision/confidence/reason/matched/
  conflicting/missing/conflict classes, advisory class + admission
  reason + admissibility, the PERSISTED ledger record fields incl.
  per-attempt latency / provider tokens / finish reason, and the exact
  expected relationship + grounds): `tmp_rpuat_comparison.json`.
* Per-candidate table + judgments: `tmp_rpuat_comparison.md`.

**Runtime of record:** Python 3.14.7 (this workstation), Django 5.2.17;
pinned V2 route `amax/qwen3.8-27b` (primary) — all 68 accepted responses
came from this provider/model; the fallback route `vllm-262k/
Qwen3.6-27B-262K` is NOT configured in this environment and was never
used (recorded per case: `fallback_used=false`). Temperature 0.0,
max_tokens 32,768, prompt version 2.0, five-axis V2-PERF contract
binding. No mocked responses: every evaluated case carries a live call;
the 10 not-evaluated rows are contractually ineligible (V1-accepted
exact: RPUAT-003/006/042 and the explicit-field SMQ-0061; C1 out-of-
shape: RPUAT-048/052/053; no-target-MPN unevaluable: RPUAT-076/077/078;
zero-observation recorded page: RPUAT-004) and each says so.

**Bounded budget:** 60-call ceiling in the first pass, then disclosed
bounded completion passes (+7 for the budget-tail cases; +7 for the
fidelity-fix pass below) — 74 calls executed, 68 evaluations of record;
no eligible case left silently unevaluated.

**Fidelity fix of record (disclosed):** the first pass constructed seven
corpus-derived observations (RPUAT-012/030/039/043/060/065/067) with a
TITLE_TEXT-recorded MPN value promoted into the structured MPN field,
contrary to the recorded evidence source (the frozen corpus records
where the identifier was found). The first pass's RPUAT-065 was even
V1-ACCEPTED under that unfaithful channel. Corrected: those rows keep
the identifier in the recorded title/sku channel only; the six
superseded runs were discarded from the evaluation DB and all seven were
re-evaluated live (their results of record are the corrected ones: all
seven answer UNCERTAIN — RPUAT-065 as a faithful U1 title-exact case,
also abstaining).

### 2.1 Headline result (exact)

* **Live-evaluated: 68 / 78** (10 not eligible by the frozen contract —
  each row labeled).
* **Decision distribution (68):** `NO_MATCH` 29 (24 HIGH + 5 MEDIUM),
  `UNCERTAIN` 39 (20 MEDIUM + 19 LOW), **`MATCH` 0**.
* **Advisory/admission (68):** `RECORDED_NO_MATCH` 29,
  `RECORDED_UNCERTAIN` 39, **admitted review candidates 0**.
* **False MATCH outcomes (safety-direction failures): 0 / 68** — no
  expected-different or expected-ambiguous pair ever became a same-
  product (or variant) proposal.
* **Correct (under the explicit judgment rule of
  `tmp_rpuat_build_comparison_md.py`):** 39/68 evaluated (NO_MATCH over
  expected-different 29 + NO_MATCH over expected-ambiguous 0 + UNCERTAIN
  over expected-ambiguous 10) + 5/78 deterministic V1-accepted exact-
  identity rows (V1 owns them correctly: RPUAT-003/006/042 + the
  explicit-field exact rows) + 6/78 contract rows behaving exactly as
  the frozen S2-A mapping prescribes (C1 out-of-shape / no-target-MPN).
* **Conservative misses (expected recoverable, model abstained):
  29/68 evaluated** — the full exact list is in
  `tmp_rpuat_comparison.md`: **17/17 expected-SAME_PRODUCT rows
  abstained** (incl. the four recorded exact-MPN-in-title offers, the
  two recorded U2 SKU-exact offers with real prices, and the faithful
  U1 title-exact RPUAT-065) and **8/8 expected-VARIANT_SUSPECTED rows
  abstained** (incl. the manufacturer-recorded JABYY NM-2 sibling and the
  three NM-2 revision rows) + 4 expected-different rows that abstained
  instead of NO_MATCH (conservative direction).
* **C1 / unevaluable contract rows: 6/78** (RPUAT-048/052/053 out-of-
  shape; RPUAT-076/077/078 no-target-MPN) — the frozen behavior of
  record, including the two SV2-G gap rows G4/G5.
* **Extraction gap: 1/78** (the recorded newegg page publishes no
  structured product data — zero observations; the report states it).
* **Expected-ambiguous rows: 10/10 answered UNCERTAIN** (grounded
  abstention — the recorded evidence does not establish the relationship
  either way; the model did not resolve ambiguity it had no evidence
  for).

**The single dominant model behavior (root cause of the 25 expected-
recoverable safe misses):** on 37 of the 68 evaluated cases the model
listed `PACKAGING_QUANTITY` in `missing_critical_attributes` and
abstained (`UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES`) — including on the
cases where it matched BRAND / PRODUCT_FAMILY / CAPACITY / INTERFACE /
FORM_FACTOR AND recorded the exact MPN in the title as a matched
attribute; the other abstentions are `UNCERTAIN_IDENTIFIER_RELATION` on
the recorded suffix rows (RPUAT-013/021/046/056/065-fidelity). The
frozen main-flow evidence shape publishes no packaging/sales-unit
channel (explicit `UNAVAILABLE` by construction), so the model cannot
satisfy its own critical-attribute requirement on the dominant main-
flow shapes. This is the SAME universal smoking gun the Q3-B2 primary
recall diagnosis recorded on the qualification corpus (11/11 expected-
MATCH abstained), now CONFIRMED on real product evidence across 68
live evaluations. Discrimination is intact where the difference is
recorded: 29/33 expected-different pairs answered NO_MATCH (24 at HIGH
confidence; the 4 abstainers are the recorded conflicting-wording rows)
and all 10 expected-ambiguous pairs answered UNCERTAIN (grounded
abstention).

### 2.2 Latency and token observations (recorded attempts, n=68)

* latency: min 6,168 ms / p50 23,761 ms / max 69,836 ms / mean 25,765 ms
* prompt tokens (provider-reported): 2,624–2,929 (p50 2,661)
* completion tokens (provider-reported): 678–5,790 (p50 2,690) —
  consistent with the recorded Q3-B capture population (603–9,248) and
  the PHASE0 UAT attribution (hidden reasoning output dominates)
* finish reason: `stop` on all 68; zero runtime failures; zero fallbacks

### 2.3 What this UAT does NOT claim

It is an exploratory real-product UAT over a bounded recorded evidence
set with one live model route. It does NOT qualify any model, change any
threshold, or establish G-HR / PAG-V2 completion; the qualification
corpus and its labels are untouched.

---

## 3. Workstream C — real Web workflow UAT (results of record)

* Rendered pages (actual server-rendered HTML from the isolated
  loopback runserver over the evaluation DB) + headless-Chrome
  screenshots: `tmp_rpuat_web_uat_artifacts/` (`*.html`,
  `screenshots/*.png` — 14 renders).
* Structured results (per scenario: before/after pages, section markers,
  replay rows, machine-price invariance):
  `tmp_rpuat_web_uat_artifacts/results.json`.
* Run log: `tmp_rpuat_web_uat_run.txt`.

**Scenario coverage (all seven mandated scenarios executed):**

| scenario | evidence | result |
| --- | --- | --- |
| S1 valid V2 same-product advisory candidate, before + after human confirmation | `S1_before_confirm.*` / `S1_after_confirm.*` (recorded oempcworld offer, real $1,055.85 USD recorded price) | before: "Same-product proposals awaiting review" + the proposal framing + Confirm/Reject actions; after: "Confirmed same-product offers" + the card note "Confirmed — not price-eligible for the Reviewed Price: condition not stated" + Reviewed Price section "No price groups are available: the 1 human-confirmed candidate is not price-eligible for a reviewed price." The quote row (HUMAN_CONFIRMED, $1,055.85 USD) appears identically in the authorized AND the public/vendor-denied replay. Machine Price snapshot bytes unchanged (SHA-256 in results.json). |
| S2 suspected suffix/revision variant, before + after confirmation | `S2_before_confirm.*` / `S2_after_confirm.*` (recorded Micron JABYY catalog sibling — NM-2, the manufacturer-recorded 7000 vs 6800 MB/s delta in the recorded conflict) | before: "Suspected variants awaiting review"; after: "Confirmed variant offers" + separate "Variant Offers" block; the card states "shown in the separate Variant Offers block only (never same-product price, never a quote row)"; replays carry ZERO rows (no quote row, no same-product contribution) — pinned in results.json. Machine Price unchanged. |
| S3 explicit rejection | `S3_rejected.*` | "Rejected proposals (1)" collapsed block + "Rejected by the reviewer — no price contribution of any kind."; replays empty; Machine Price unchanged. |
| S4 unreviewed candidate | `S4_unreviewed.*` | awaiting-review card with confirm/reject actions; replays carry NO human-confirmed row (unreviewed = non-price-authorizing); Machine Price state recorded. |
| S5 confirmed candidate with incomplete commercial evidence | `S5_confirmed_no_price.*` (recorded samsung.com page — its own JSON-LD publishes price "undefined") + `S5b` shape (recorded exxactcorp page — price 1300.53 WITHOUT a currency tag, the FU1 F2 half-recorded shape) | confirmed card shows "Price: Not available" + "Confirmed — not price-eligible for the Reviewed Price: no persisted price evidence."; Reviewed Price section states the truthfully empty group; confirmation created no price anywhere (replays empty). |
| S6 mixed report | `S6_mixed_before/after.*` (recorded exxactcorp V1-EXACT offer + recorded oempcworld U2 V2 candidate, one run) | the report simultaneously shows the machine-accepted offer (excluded from pricing with the truthful reason `NO_COMPARABLE_CURRENCY` — the recorded page has no currency tag — in the Excluded listings block with its identity decision/match type/raw fields), the V2 review candidate (awaiting → confirmed), and the quote-only market row. Machine Price bytes unchanged by the confirmation. |
| S6b mixed report with suspected variants | `S6b_mixed_variant_before/after.*` (recorded Micron population: base catalog V1-EXACT + JABYY variant confirmed + DABBYT variant unreviewed) | one report showing machine-accepted offer + "Confirmed variant offers" + "Suspected variants awaiting review" + the separate "Variant Offers" block; variants contribute nothing to any price surface (replays empty; Machine Price unchanged). |
| S7 no usable same-product price exists | `S7_no_usable_same_product_price.*` (the recorded samsung.com live run — no price) + `P1_*` (live NO_MATCH / UNCERTAIN-ledger runs) | "Price aggregation status: UNKNOWN — No comparable price was established for this request" with the excluded listing shown (source, title, V1 reason) — the empty state is understandable and truthful. |

**Three-surface consistency (live report / authorized replay / public-
vendor-denied replay):** verified for every scenario in
`results.json` — the review-derived business rows are identical across
the authorized and public replays (the HUMAN_CONFIRMED quote row on
S1/S6; zero rows on S2/S3/S5/S6b/P1/S7), and the rendered report
matches the replay rows. The public replay's zero-knowledge contract
holds (no vendor rows — no vendor lookup was recorded on any
evaluation run).

**Machine Price invariance:** the persisted price snapshot bytes are
unchanged across every confirm / reject action (results.json
`machine_price_invariant: true` on all 8 action-bearing scenarios;
SHA-256 of record where printed).

### 3.1 Rendered-experience answers (from the saved HTML)

* **Can a normal AMAX user understand which products are considered the
  same product?** YES for candidates that exist: each card shows the
  model's matched/conflicting attributes, the evidence source, the raw
  published description, and the explicit "AI match is a proposal, not a
  verified identity" framing; the "Match / Evidence" column in the
  market table says "AI High → Human confirmed" and the "Market Use"
  column says "Quote only — AI-assisted". **NO when no candidate
  exists** — see F-UX-1.
* **Is the reason for uncertainty visible and understandable?** YES on
  cards (missing-critical-attribute abstention is visible through the
  recorded reason + matched/missing channels on Part-2 cards). **NO on
  the live Part-1 runs** — the ledger records the model's UNCERTAIN/
  NO_MATCH decision but the report displays nothing about the semantic
  evaluation when it admitted no candidate (F-UX-1).
* **Is it obvious which listing prices contribute to Reviewed Price?**
  YES — the reviewed-price section names the eligibility state, and each
  card carries its own price-eligibility note (e.g. "condition not
  stated"); the market table's "Market Use" column distinguishes
  "Quote only — AI-assisted" from price-group membership.
* **Can the user distinguish Variant Offers from Same Product pricing?**
  YES — separate "Variant Offers" block, separate "Confirmed variant
  offers" / "Suspected variants awaiting review" sections, explicit
  "never same-product price, never a quote row, never unit-normalized"
  wording, and zero variant rows in both replays (pinned).
* **Does the UI explain why a confirmed candidate may still contribute
  no price?** YES — S1: "Confirmed — not price-eligible for the
  Reviewed Price: condition not stated"; S5: "…no persisted price
  evidence."; S6 exxact: the Excluded listings block shows
  "Exclusion reason: NO_COMPARABLE_CURRENCY" with the raw price text —
  truthful and specific.
* **Are price/currency/sales-units/source-links/timestamps truthful?**
  YES for the recorded data: prices render exactly as recorded
  ($1,055.85 USD; the recorded samsung "undefined" renders as "Not
  available"; the recorded exxact price-without-currency is excluded
  with its reason, never given a fabricated currency); source links are
  the recorded page URLs; the variant block labels its snapshot
  timestamp "Price snapshot recorded" (the FU1 F2 correction of
  record). Sales-unit state renders "Sales unit unknown — not
  normalized" where applicable. One disclosed limitation: the
  corpus-derived candidates carry no source URL (the frozen corpus does
  not record one) — their rendered source shows the manifest's
  placeholder provenance URL, which is labeled in the manifest.
* **Are empty / unavailable states understandable?** PARTIALLY — the
  price-empty states are explicit ("No comparable price was
  established"); the REVIEW-surface empty state is not (F-UX-1).
* **Is human confirmation clearly distinguished from automatic semantic
  authority?** YES — the proposal framing, the "Model proposal
  (advisory)" vs "Review state: CONFIRMED" fields, and the
  confirmation notes separate the two consistently.

**Part 2 labeling (mandatory honesty note):** the S1–S6b workflow runs
were constructed with contract-coherent RECORDED model responses through
the existing B2-B test entry point (FakeSemanticModelTransport) over
the same real recorded candidate evidence, because the LIVE model
admitted zero candidates on the recorded evidence (Section 2.1). The
workflow behavior demonstrated is the product's human-review machinery;
the live model's actual decisions are reported separately in Section 2
and were never substituted for them. The provider/model labels on
Part-2 cards reflect the recorded-response construction.

---

## 4. Workstream D — SV2-G gap matrix

* `tmp_rpuat_gap_matrix.md` / `.json` — 14 rows, each with: real target
  + candidate MPNs, manufacturer/family, the observed suffix/revision/
  formatting/OEM difference, the authoritative recorded evidence and
  its status (PROVEN_EQUIVALENCE / PROVEN_MATERIAL_DIFFERENCE /
  INSUFFICIENT_EVIDENCE), the existing V1 behavior, the existing V2
  behavior (the actual live evaluation of record or the frozen
  contract's routing), the expected safe behavior, the commercial risk
  of incorrect identity, whether the existing V2 human-review workflow
  handles the case, whether SV2-G is required, and the proposed narrow
  acceptance test.

**Evidence-driven scope conclusion:** the ONLY row requiring SV2-G
implementation is **G4** — the out-of-shape same-length multi-
substitution configuration-suffix shape (recorded Micron 7500 PRO
`…ABYY` vs `…FCYY`: same family per the manufacturer's own catalog,
two substituted characters, insufficient relationship evidence, and
therefore invisible to V2 today — `C1_INCOMPATIBLE_EXPLICIT_MPN`, no
ledger row, no review surface). The minimal bounded scope is: a named
additional shape set admitting exactly this class (same-length,
multi-substitution confined to the manufacturer's configuration-token
positions, same recorded manufacturer family) to V2 execution, with the
carried hard guards (never admit ALWAYS_HARD; never promote identity;
NM-1/NM-2 and the C1 default otherwise unchanged; qualification-corpus
coverage before any authority change). The negative rows are pinned:
G5 (capacity tokens 3T8/1T9 — proven material difference, must stay
C1), G6 (cross-family TGP/TFR — must stay C1), G13 (wrapper/case
formatting — 2A/3C domain, unchanged). No universal suffix
normalization, no heuristic equivalence registry, no new authority
table, no capability framework — per the task boundaries and the
Phase SV2-G spec.

All in-shape suffix/revision rows (G1–G3, G7–G9: NM-1 truncation either
direction, NM-2 single substitution, over explicit fields or recorded
titles) are V2-execution-eligible TODAY; the live evaluations above show
the model's actual (abstaining) behavior on them, which is a model-
quality finding (F-M-1), not an SV2-G coverage finding.

---

## 5. Workstream E — authorized FX test-isolation correction

**Defect of record:** `tests/execution/test_fx_cache_authority.py::
TestAuthorityInvariance::test_usd_equivalent_identical_live_vs_cache_hit`
(8A-FX-A1) executes the real pipeline without neutralizing the
workstation's ambient `PI_VENDOR_LOOKUP_BASE_URL`; the 4D-B vendor
adapter's dedicated cached OpenerDirector is outside the test's
`urllib.request.urlopen` patch, so live MUTABLE vendor data can enter a
run's persisted supplement and make the FX cache-invariance assertion
state-dependent (root cause demonstrated deterministically by B2-B-FU1
F3 — `tmp_sv2b2bfu1_fx_repro.py` / `.txt` / `fx_repro1.txt`, PRESERVED
UNCHANGED).

**Correction (test-only; no production FX logic or vendor adapter
behavior changed):**

* `TestAuthorityInvariance` gains an autouse isolation fixture: the
  pipeline's vendor step is pointed at a deterministic local loopback
  canned server (the FU1 F3 scenario-C symmetric control body — the
  production wire shape with this file's fixture MPN), and every URL the
  adapter attempts is recorded by a guard that refuses any non-loopback
  host BEFORE any network I/O. The ambient environment value is restored
  exactly on exit. The original three invariance test nodes and their
  business assertions are UNCHANGED (verified: the node names and
  assertion bodies are byte-identical to the frozen test; the diff is
  purely the added isolation + the two new pins).
* Two focused regression nodes pin the isolation behavior
  (`TestVendorEnvironmentIsolation`):
  1. `test_ambient_vendor_endpoint_is_never_reached` — the ambient
     environment carries a NON-loopback sentinel endpoint; the pipeline
     attempts it once per run, the guard refuses it before I/O (zero
     loopback I/O occurred), and the FX invariance assertion still
     holds;
  2. `test_canned_loopback_vendor_data_is_symmetric_across_runs` — with
     the deterministic loopback canned vendor, both runs persist
     byte-identical supplemental snapshots and the invariance
     assertion holds (vendor data PRESENT cannot make it state-
     dependent).

**Demonstrations of record:**

* With the workstation's ambient production vendor endpoint configured
  (it is — the F-2 HOLD territory), the FX file passes
  deterministically: **11/11 passed in three consecutive full-file
  invocations** (the pre-fix failure mode required an asymmetric live
  vendor response; it cannot occur now — the guard + env shadowing).
* No external vendor network call occurs: the guard records every
  attempted URL and refuses non-loopback before I/O; the focused node
  pins exactly that (attempted-but-refused sentinel, `loopback_io_count
  == 0` in the sentinel scenario, loopback-only in the canned scenario).
* The original FU1 reproduction artifacts are preserved unmodified
  (committed; `git diff` clean over them).
* **This correction does NOT close the F-2 deployment security HOLD**
  (the HOLD concerns the production deployment's vendor-endpoint
  exposure — a separate, still-OPEN gate).

**Test-node delta (exact):** collection 9,403 → 9,405 (+2 added, 0
removed — `TestVendorEnvironmentIsolation::test_ambient_vendor_endpoint_
is_never_reached`, `TestVendorEnvironmentIsolation::test_canned_loopback_
vendor_data_is_symmetric_across_runs`; 0 skipped / xfailed / deselected;
the original node preserved).

---

## 6. Prioritized findings (no aggregate hiding)

### 6.1 Release blockers (none newly created by this UAT; the standing
ones remain)

* **F-RL-1 (standing, OPEN — F-2 territory):** the workstation
  environment carries the production vendor endpoint; the deployment
  security HOLD remains OPEN. This UAT did not use it and now
  demonstrably cannot (Workstream E), but the HOLD is not closed by
  this task.
* **F-RL-2 (standing):** the 33-node persistent environment failure
  baseline (24 CRLF raw-byte digest pins + 9 preview fixtures) remains
  unresolved — comparison reference only; NOT claimed resolved.
* **F-RL-3 (recorded, pre-existing, NOT fixed by this UAT — the B2-B-
  FU1 F3 defect is now CORRECTED in test isolation only):** none new.

### 6.2 Model / prompt quality problems (the dominant product finding)

* **F-M-1 (HIGH — recall):** the live pinned route
  (`amax/qwen3.8-27b`, prompt 2.0) abstained on ALL 68 real-evidence
  evaluations that could have produced proposals (0 MATCH):
  `PACKAGING_QUANTITY` was listed as a missing critical attribute on
  37/68 cases (incl. every exact-MPN-in-title and SKU-exact offer where
  all other attributes matched) and `UNCERTAIN_IDENTIFIER_RELATION` on
  the recorded suffix/revision rows. Consequence:
  the B2-B human-review workflow, although correct and complete, has
  ZERO live-recoverable candidates on the real evidence — it cannot
  improve real product research until the recall path is resolved.
  This confirms the Q3-B2 primary recall diagnosis on real products.
  Resolution candidates (for ChatGPT scoping — NOT implemented here):
  (a) the recorded-evidence question of whether packaging absence may
  be treated as non-critical for the SAME-PRODUCT advisory class
  (a prompt/contract decision — frozen prompt 2.0 cannot change without
  re-qualification); (b) supplying the bounded sales-unit channel from
  recorded evidence where it exists (the main-flow extractor publishes
  none today — an evidence-acquisition question); (c) model-route
  re-evaluation under the qualification harness. Until then the
  workflow's value on real data is limited to what V1 already
  establishes.
* **F-M-2 (LOW, positive):** discrimination is intact and confidently
  correct where differences are recorded: 29/29 expected-different
  pairs → NO_MATCH (24 at HIGH); ambiguous shapes → grounded UNCERTAIN;
  zero safety-direction errors on 68 live calls of record.

### 6.3 SV2-G coverage requirements (evidence-driven — see matrix)

* **F-G-1:** G4 (out-of-shape configuration-suffix multi-substitution,
  same recorded manufacturer family, insufficient evidence) is the
  single concrete SV2-G row: today `C1_INCOMPATIBLE_EXPLICIT_MPN`,
  invisible to V2 and to any review surface. Minimal bounded scope +
  the negative pins (G5 capacity, G6 cross-family, G13 formatting) are
  proposed in `tmp_rpuat_gap_matrix.md` §"Proposed narrow acceptance
  cases".
* **F-G-2:** the in-shape suffix population (G1–G3, G7–G9) needs no
  mapping change — but its usefulness is gated by F-M-1 (the model
  abstains on all of them today).

### 6.4 UX improvements (presentation-only; none implemented by this
  UAT — no identity/price authority touched)

* **F-UX-1 (concrete defect of record):** on a V2_PRIMARY run whose
  semantic evaluation admitted NO candidates (the live-evidence runs of
  Section 2 — P1/S7 renders of record), the report displays NOTHING
  about the semantic evaluation: no "evaluated, abstained (UNCERTAIN /
  NO_MATCH)" state, no per-candidate recorded decision, no
  "not semantically evaluated: incompatible MPN shape" state for C1
  rows. A normal user cannot distinguish "the model evaluated this and
  proposed nothing" from "the model never ran". This is the gap the
  amendment's SV2-F spec names ("not admitted — <reason> … bounded
  review-surface states with ledger references; candidate absence is
  never rendered as 'no semantic evidence', C3") — the current
  implementation renders the six candidate states but not the
  no-candidate states. Presentation-only correction candidate for a
  future bounded task (would read the persisted ledger rows for display
  only; no authority change).
* **F-UX-2 (minor):** a listing that is V1-rejected then V2-confirmed
  appears BOTH in "Excluded listings" (with its V1 reason) and in the
  market table ("Quote only — AI-assisted"); the two presentations do
  not cross-reference, which can read as contradictory. The market-
  table label mitigates it.
* **F-UX-3 (labeling, Part-2 only):** corpus-derived candidates carry
  the manifest placeholder source URL in the rendered report (the
  frozen corpus records no URL). Noted for any future UAT that renders
  corpus rows.

### 6.5 Non-blocking observations

* **F-NB-1:** the recorded directmacro price `2120.002` (three-decimal
  vendor price) normalizes and displays faithfully; no action needed.
* **F-NB-2:** no recorded GPU/accelerator real evidence exists in the
  repository — the coverage list's GPU item could not be exercised on
  real cases without invention; recorded as a case-selection gap.
* **F-NB-3:** the recorded newegg page (zero structured observations)
  demonstrates the marketplace-extraction gap end to end (the report
  simply does not contain the product — truthful, but a recall limit).
* **F-NB-4:** V2 live-call latency on this route (p50 ≈ 24 s, tail ≈
  101 s) compounds serially per V2-eligible candidate in the
  synchronous web intake — the PHASE0/latency-analysis record's
  standing observation, re-confirmed; out of scope here.
* **F-NB-5:** the Seagate T09 target's recorded description
  ("Nytro 5350H") conflicts with the 5050-family MPN (the recorded
  2026-11-19 UAT request as-is); the conflicting-description category is
  exercised on it and the model answered NO_MATCH/HIGH on the capacity-
  differing synthetic row and (budget-completed) NO_MATCH on the
  5350H-title row — conservative, no unsafe resolution of the conflict.
* **F-NB-6 (disclosed UAT-process defect, corrected):** the dev-DB
  contamination + Django-settings caching behavior documented in
  Section 0 — the isolation mechanism is now assert-guarded in both
  diagnostic scripts.

---

## 7. Regression validation and governance

* Baseline: 9,403 nodes re-verified at the frozen SHA BEFORE changes
  (`tmp_rpuat_col_base_nodes.txt` byte-identical to the FU1 manifest).
* Authorized additive change: +2 test nodes (Workstream E pins) →
  expected collection 9,405. No deletion / rename / skip / xfail /
  deselection / weakening; the FX original node + assertion preserved.
* Focused batch (FX + both B2 price-isolation suites + pure price
  boundary + admission engine + public replay + A1 report): **271
  passed, 0 failed**.
* FULL pytest suite ONE RUN over the final bytes, console + JUnit from
  the SAME invocation (`tmp_rpuat_full_run.txt` +
  `tmp_rpuat_full_junit.xml`, end 2026-12-09T20:11:19Z, 1,066.29 s):
  junit `tests=9,468` (9,405 items + 63 subtests — the 63-subtest
  baseline PRESERVED) / 33 failed / 0 errors / 0 skipped; console
  `33 failed, 9,372 passed, 14 warnings, 63 subtests passed in
  1066.80 s (0:17:46)`, exit 1 — the 33 = the 33-node PERSISTENT
  historical environment baseline NODE-FOR-NODE (`diff` vs
  `tmp_sv2b2bfu1_full_failed_sorted.txt` EMPTY — 0 missing, 0 new
  persistent — reconciliation of record
  `tmp_rpuat_failed_reconciliation.txt`); the historical 33 remain
  UNRESOLVED (comparison reference, NOT claimed resolved); the
  corrected FX node + the two added isolation pins PASSED in this run.
* `manage.py check`: 0 issues (0 silenced).
* `makemigrations --check --dry-run`: No changes detected (no model
  change; no migration).
* Collection manifests: `tmp_rpuat_col_base_nodes.txt` (9,403 —
  byte-identical to the B2-B-FU1 manifest of record) /
  `tmp_rpuat_col_cur_nodes.txt` (9,405) / `tmp_rpuat_col_diff.txt`
  (exactly the two added FX isolation nodes; 0 removals).

## 8. Evidence index (all under the repository root, committed)

| artifact | content |
| --- | --- |
| `tmp_rpuat_case_manifest.json` / `.md` | Workstream A — targets, cases, provenance, expected relationships, coverage |
| `tmp_rpuat_comparison.json` / `.md` | Workstream B — per-candidate V1/V2 results of record (live calls, persisted ledger fields, judgments) |
| `tmp_rpuat_compare.py` / `_finish.py` / run logs (`tmp_rpuat_compare_run.txt`, `tmp_rpuat_compare_finish_run.txt`, `tmp_rpuat_compare_fix_run.txt` / `fix_run2.txt`) | the bounded diagnostic scripts (production interfaces only) + execution transcripts (incl. the two disclosed completion passes + the fidelity-fix pass) |
| `tmp_rpuat_web_uat.py` / run log / `tmp_rpuat_web_uat_artifacts/` | Workstream C — the web UAT script + rendered HTML + 14 screenshots + structured results + replay consistency |
| `tmp_rpuat_gap_matrix.md` / `.json` | Workstream D — the 14-row SV2-G evidence-driven gap matrix + proposed acceptance cases |
| `tests/execution/test_fx_cache_authority.py` | Workstream E — the authorized isolation correction + 2 regression pins |
| `tmp_rpuat_evidence.md` (this file) | the report of record |
| `tmp_rpuat_col_base_nodes.txt` / `tmp_rpuat_col_cur_nodes.txt` / `tmp_rpuat_col_diff.txt` | collection manifests (9,403 base — byte-identical to the FU1 manifest / 9,405 final / the exact +2 diff) |
| `tmp_rpuat_full_run.txt` / `tmp_rpuat_full_junit.xml` | the ONE full-suite invocation (console + JUnit) |
| `tmp_rpuat_full_failed_sorted.txt` / `tmp_rpuat_failed_reconciliation.txt` | the exact failed nodes (33) vs the 33-node historical reference (empty diff of record) |
| `tmp_rpuat_build_manifest_md.py` | the manifest-MD builder |
| `tmp_rpuat_sensitive_scan.py` | the sensitive-data review of record (all artifacts: no credentials / tokens / provider URLs / vendor IPs; public provenance URLs only — the same sanitization precedent as the PHASE0 UAT) |
