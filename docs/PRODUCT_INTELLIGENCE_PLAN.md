# Product Intelligence — Canonical Architecture and Roadmap

This is the canonical long-form design document for Product Intelligence.
Read it before implementing anything.

**Status labels used throughout this document**

| Label | Meaning |
| --- | --- |
| `IMPLEMENTED` | Exists in the repository today and is exercised by tests or checks. |
| `APPROVED / PLANNED` | Agreed direction, scheduled in the roadmap, not built yet. |
| `DEFERRED` | Explicitly not being built until a phase demonstrates a concrete need. |
| `UNDECIDED` | Open question. Do not silently pick an answer; raise it. |

Nothing in this document describes future functionality as if it already
works. If you find such a claim, it is a bug in the document — fix it.

---

## 1. Product mission

Given a manufacturer part number (MPN) and a product description, Product
Intelligence researches observable market pricing, identifies comparable
products, preserves the evidence behind both, and presents the result as a
browser-based report.

The value of the product is **defensible answers**, not fast answers. A price
range the user cannot trace back to real listings is worse than no answer.

Status: `PARTIALLY IMPLEMENTED` — isolated research primitives through 4A
exist, the 4B price intelligence report is implemented, 4C-A/B/B-FU/C
implement execution ownership, backend orchestration, deduplication, and
web execution/retry integration, FU3A/FU3B implement semantic qualification
and semantic execution integration, and HUMAN-REVIEW implements human review
for AI-assisted semantic matches. The web form creates a run, triggers
execution synchronously, and redirects to the report with the full result.
PRODUCT-INTEL.4D (Customer Quote Research Expansion) is
IMPLEMENTED / APPROVED / FROZEN / COMPLETE: 4D-B is APPROVED/FROZEN,
4D-C-A is APPROVED/FROZEN, 4D-C-SEC is APPROVED/FROZEN, 4D-C is
APPROVED/FROZEN, 4D-D-PRE1 is APPROVED/FROZEN and 4D-D-PRE2 is
APPROVED/FROZEN (evidence SHA 1cb65a3d6002006af9e1c77906a6de6b5a3fd42c),
and 4D-D (including 4D-D-FU1) is APPROVED/FROZEN (v1 scope: Micron 7500
SSD only; frozen SHA 065320180c17b89c7460164326a0c9f49e01fe3b; frozen
baseline 5097 collected; final acceptance 5097 passed, 0 failed, 0
skipped, 0 xfailed, 0 deselected, +39 subtests passed).
PRODUCT-INTEL.PILOT-RELEASE-2 (4D Customer Requirement Deployment &
UAT) is DEPLOYED / ACCEPTED: the frozen 4D customer requirements are
deployed on the internal production/pilot Windows server (deployed
runtime SHA 065320180c17b89c7460164326a0c9f49e01fe3b — the
independently reviewed and frozen PRODUCT-INTEL.4D-D-FU1 runtime SHA;
deployment is Git-managed and exact-approved-SHA based), migrations
through 0010_research_micron_alias_snapshot are deployed, and the
production smoke test passed on 2026-09-23. The later commits c6ad6ae
and 7ff0ab7 are docs-only project-state closures; production does not
need to move merely to obtain those documentation edits, and 7ff0ab7
is not the production runtime SHA. The 8A (Caching & Freshness) series
is in progress: PRODUCT-INTEL.8A-PRE (Caching & Freshness Architecture
Audit) is APPROVED / COMPLETE (read-only / design-first audit
delivered; no TTL values approved there), the 8A-FX design lineage
(8A-FX-DESIGN, 8A-FX-DESIGN-FU1) is APPROVED / FROZEN as design, and
PRODUCT-INTEL.8A-FX-A1 (Canonical ECB Observation Cache) is
IMPLEMENTED / PENDING FINAL REVIEW (canonical spec §26.18; AD-064):
the first safe caching slice — cross-run reuse of the canonical
production ECB daily FX observation set, acquisition-only, with a
proof-instant + Europe/Brussels weekend-closure freshness policy (no
numeric TTL). Later planned work
includes 5A (Structured external API, PLANNED / NON-BLOCKING), 8B
(Research history), and 8C (Production hardening); none of them is
NEXT, and authentication/session remains outside the current priority.

## 2. Problem statement

Pricing and sourcing decisions are currently made by a person manually
searching the web for a part number, eyeballing a handful of listings, and
forming an unrecorded judgement. That process is slow, inconsistent between
people, impossible to audit afterwards, and produces no reusable record.

The specific difficulties the system must respect:

* **Part numbers are unforgiving.** `ABC1234-A` and `ABC1234-B` may be
  different products at different prices. Near-matches are a trap.
* **Listings are noisy.** Accessories, lots, refurbished units, wrong
  quantities, and unrelated products all surface for the same query.
* **Descriptions are ambiguous.** Free-text descriptions from an order line
  are abbreviated, inconsistent, and sometimes wrong.
* **Confident wrong answers are expensive.** A fabricated match that looks
  authoritative causes worse decisions than an explicit "unknown".

Status: `IMPLEMENTED` as a shared understanding recorded here.

## 3. Scope

Product Intelligence is an independent web application that:

1. Accepts an MPN plus a product description from any of several intake
   mechanisms.
2. Resolves, as far as the evidence allows, what product that identifies.
3. Researches observable market pricing from public listings.
4. Finds and assesses comparable products.
5. Preserves the evidence behind every conclusion, including rejected
   evidence and the reason for rejection.
6. Presents a durable report addressable by URL in a browser.

The application is a product in its own right. It is usable by a person with
a browser and no other system involved.

Status: `APPROVED / PLANNED`.

## 4. Non-goals

Product Intelligence is **not**:

* an ERP module, an extension of any order-entry system, or a component that
  requires one to function;
* a procurement, quoting, or purchasing system;
* a real-time price feed or a guarantee of current market price;
* an authoritative catalog or a system of record for product data;
* a general-purpose chat assistant;
* a system that guesses when it does not know.

Status: `IMPLEMENTED` as a binding constraint on all later phases.

## 5. System architecture

```text
Standalone Web UI ─────────┐
                           │
Legacy desktop launcher ───┤
                           │
Structured REST/API ───────┼──> Intake Layer
                           │
Future ERP launcher ───────┤
                           │
Other future clients ──────┘
                                  │
                                  v
                        Canonical Research Request
                                  │
                                  v
                       Product Intelligence Core
                                  │
              ┌───────────────────┼────────────────────┐
              │                   │                    │
              v                   v                    v
       Product Resolver     Price Intelligence    Comparable Research
              │                   │                    │
              └───────────────────┼────────────────────┘
                                  v
                             Evidence Store
                                  │
                                  v
                              Web Report
```

Layer responsibilities:

| Layer | Owns | Must not know about |
| --- | --- | --- |
| Intake | Transports, URL parameters, encodings, defensive parsing, caller metadata, redirects | Research logic |
| Execution (`execution/`) | Orchestration, pipeline coordination, run lifecycle transitions | Callers, vendors, transports, presentation, evidence decisions |
| Core (`research/`) | Deterministic research primitives: resolution, pricing, comparables, evidence decisions | Callers, vendors, transports, persistence, providers, network |
| Domain (`domain/`) | Contracts and controlled vocabularies | Callers, vendors, transports, frameworks, I/O |
| Providers (`providers/`) | Vendor adapters, credentials, vendor payload shapes | Business rules |
| Web report | Presentation of a completed or in-progress run | Which caller started the run, execution logic |

The **caller is only an intake mechanism**. No business rule may branch on
which client produced a request.

Repository layout:

```text
/
├── CLAUDE.md                               durable operating instructions
├── README.md                               developer orientation
├── docs/PRODUCT_INTELLIGENCE_PLAN.md       this document
├── docs/PRODUCT_INTELLIGENCE_STATUS.md     volatile current-state
├── manage.py                               Django entry point
├── config/                            Django project configuration
├── evaluation/                        benchmark data + its README (0B)
│   └── corpus/                        real_verified.json, synthetic.json
├── product_intelligence/
│   ├── domain/                        contracts + vocabularies (0A)
│   ├── evaluation/                    corpus contracts, validation, loader (0B)
│   ├── runs/                          persisted run lifecycle + migration (1A) +
│   │                                  price intelligence snapshot (4B)
│   ├── research/                      part-number comparison (2A) +
│   │                                  raw listing extraction (3A) +
│   │                                  listing normalization (3B) +
│   │                                  MPN matching + rejection (3C) +
│   │                                  price aggregation (4A) +
│   │                                  versioned codec (4B)
│   ├── providers/                     search boundary (2B) + Serper (2C) +
│   │                                  page-fetch boundary and fetcher (3A)
│   ├── execution/                     research orchestration (4C-B implemented)
│   └── web/                           standalone form + price report (1B, 4B)
└── tests/                             focused deterministic tests
```

Repository documents, by ownership:

| Document | Role |
| --- | --- |
| `CLAUDE.md` | Durable repository-level agent operating contract |
| `docs/PRODUCT_INTELLIGENCE_STATUS.md` | Volatile current-state snapshot |
| `docs/PRODUCT_INTELLIGENCE_PLAN.md` | Canonical long-form architecture, roadmap, phase specifications, and decisions |
| `README.md` | Human/developer orientation |

The evaluation corpus sits outside the Python package deliberately: it is
reviewable reference data, not application code and not runtime state. Only its
loader and validation live in the package, so later phases can import them.

`runs/` is the persistence layer, and it is deliberately a fourth box rather
than a file inside an existing one (AD-025). It is the only package containing
a Django model:

| Layer | Owns | Must not know about |
| --- | --- | --- |
| `runs/` | The durable `ResearchRun` record, its lifecycle, its migration, `PriceIntelligenceSnapshot` (4B), `ExecutionEvidenceRecord` (4C-A), `AiAssistedReviewCandidate` (HUMAN-REVIEW) | Callers, vendors, transports, research semantics |

`web/` became a Django application in 1B, holding the intake form, report view, retry endpoint, review endpoints, routes, and templates. It contains no model: a run outlives the request that created it and belongs to no caller, so the lifecycle stays in `runs/` (AD-025, AD-032). `web` imports `domain` and `runs`, and a guard test fails if any inner layer imports `web`. 4C-C wired the web form to the execution layer, and HUMAN-REVIEW permits narrow read-side research imports through a symbol-level allowlist enforced by `tests/web/test_web_boundaries.py`.

`execution/` is the research orchestration layer (4C-B implemented). Real research
orchestration must coordinate provider I/O, the deterministic research primitives
in `research/`, and the `runs/` lifecycle — and `research/` is intentionally
pure and forbidden from depending on providers, persistence, or network. Neither
`research/` nor `web/` can own orchestration: `research/` cannot import the
dependencies it would need, and `web/` must not carry research semantics. The
execution layer sits between them, allowed to import `domain`, `research`,
`providers`, and `runs`, but forbidden from importing `web`. `web/` invokes
execution via the public API (`execute_research_run`), and execution must not
know which transport or client requested the run. This preserves the caller-independence boundary
(AD-001) without weakening the pure-research boundary (AD-013). See AD-051.

Status: `IMPLEMENTED` for the layout, the domain layer, the evaluation corpus
layer, the run-persistence layer, the Django project, the standalone web intake
and report shell, the deterministic part-number comparison primitive inside the
core (§12.1), the search-provider boundary (§13.1), its first real adapter
(§13.5), the page-fetch boundary and its standard-library fetcher (§13.6),
deterministic raw listing extraction (§16.1), deterministic listing
normalization (§16.2), deterministic MPN matching + rejection (§16.3),
isolated deterministic price aggregation (§16.4), and the 4B persisted
read-only price intelligence report. The listed isolated research primitives
and the 4B report are implemented; and (4C-B) end-to-end execution/
orchestration is implemented; web execution/retry integration (4C-C) is
implemented and frozen; semantic integration (FU3B) is implemented and frozen;
human review (HUMAN-REVIEW) is implemented and frozen. Still-not-implemented:
structured API (5A). 6A/6B/6C are implemented and frozen (product specification
framework, Enterprise SSD category schema, specification evidence extraction
and resolution). 7A/7B/7C are implemented and frozen (comparable-product
candidate discovery, similarity scoring, comparison presentation). 4D
(Customer Quote Research Expansion) is IMPLEMENTED / APPROVED / FROZEN /
COMPLETE. PILOT-RELEASE-2 (4D Customer Requirement Deployment & UAT;
deployment/UAT phase, not a feature-development phase) is DEPLOYED /
ACCEPTED (deployed runtime SHA
065320180c17b89c7460164326a0c9f49e01fe3b; production smoke passed
2026-09-23). The 8A (Caching & Freshness) series is in progress: 8A-PRE
(Caching & Freshness Architecture Audit) is APPROVED / COMPLETE (read-only
/ design-first audit delivered; no TTL values approved there), the 8A-FX
design lineage is APPROVED / FROZEN as design, and 8A-FX-A1 (Canonical
ECB Observation Cache) is IMPLEMENTED / PENDING FINAL REVIEW (the first
safe caching slice; canonical spec §26.18; AD-064). 5A remains PLANNED /
NOT IMPLEMENTED / NON-BLOCKING
for the current FoxPro/browser workflow, and 8B/8C remain later
planned; none of them is NEXT.

## 6. Multi-interface intake design

All intake mechanisms normalize into the same `ResearchRequest` before the
core sees anything. Planned mechanisms:

| Mechanism | Shape | Phase |
| --- | --- | --- |
| Standalone web form | HTML form POST | 1B — `IMPLEMENTED` |
| Structured API | `POST /api/v1/research` with a structured body | 5A |
| Constrained launcher | `GET /research/new?mpn=<encoded>&description=<encoded>` | 5B |
| Batch | not designed | `UNDECIDED` |

Capability levels are progressive: a capable client uses the structured API, a
constrained client percent-encodes its two values and opens the GET entry point
in a browser, and both end up at the same canonical request. Adding a client
means adding an adapter at the intake boundary — never a change to the core.

Encoding is the constrained client's own responsibility, and §7.2 explains why:
a query string cannot carry arbitrary unencoded text losslessly, so no intake
implementation may be specified as though it could.

Caller metadata (which client, which user, which order line) is an
**intake-boundary** concern. It may be recorded alongside a run for audit
purposes in a later phase, but it is never part of product identity and never
reaches resolution, pricing, or comparison logic.

Status: `IMPLEMENTED` for the standalone web form (1B) and the constrained FoxPro launcher GET contract (5B). `APPROVED / PLANNED` for the structured API (5A). Downstream research primitives exist through 4A, and 4C-C wired the web form so that submission triggers full execution rather than leaving the run as CREATED.

## 7. Legacy desktop client compatibility strategy

The current production sales-order system runs on Microsoft Visual FoxPro 5.0
(1996). It is treated as a **highly constrained legacy client**, and it sets
the floor for what the intake boundary must tolerate.

Do **not** assume Visual FoxPro 5 has usable support for:

* modern REST clients
* JSON
* OAuth
* modern TLS libraries
* modern HTTP libraries
* sophisticated Unicode handling
* modern JavaScript or browser integration

**Its only required role is: build a URL and open the default browser.**

The minimum viable integration is conceptually:

```text
/research/new?mpn=ABC123&description=PRODUCT_DESCRIPTION
```

followed by the operating system opening that URL in the user's browser. The
server responds with the research page, or redirects to a report URL.

### 7.1 What the legacy client must be able to do

Exactly three things:

```text
string construction
    + a minimal percent-encoding helper we write
    + browser launch
```

A small compatibility helper was shipped in 5B, conceptually similar to:

```text
UrlEncodeLegacy(value)
```

percent-encoding a query-parameter value sufficiently for a browser GET
launcher. It is a few dozen lines of FoxPro string work over a character
table — not an HTTP client. 5B delivered the server-side GET prefill contract
and the FoxPro client integration (outside this repository); localhost UAT
passed.

### 7.2 Arbitrary unencoded text is not a lossless transport

An earlier draft of this document promised that the web layer would tolerate
arbitrary plain, unencoded parameter values — including `&`, `#`, `%`, `?`,
`=`, `+`, quotes and non-ASCII bytes — without silent corruption. **That
promise was impossible and has been withdrawn.**

```text
/research/new?mpn=ABC&description=SSD & NVMe # New
```

* `&` begins another query parameter, so the description splits into fragments
  that were never distinguishable as one value;
* `#` begins a fragment identifier, which a browser normally does not send to
  the server at all — those bytes never arrive;
* `%`, `+`, `?` and `=` are reserved and may be reinterpreted before Django
  sees the request.

No server-side parsing can reconstruct information the browser or the URL
parser already discarded or reinterpreted. Claiming otherwise would be a
correctness bug in the architecture, not a robustness feature.

### 7.3 The capability hierarchy, in order of reliability

| Level | Mechanism | Guarantee |
| --- | --- | --- |
| Preferred | `POST /api/v1/research` with structured data (5A) | Lossless; for clients that can do it |
| **Reliable legacy** | Percent-encode with the minimal helper, then launch the browser (5B) | Lossless for the values the helper encodes |
| Last resort | Raw, unencoded query values | **Best-effort only**, for URL-safe characters; no guarantee |

The last-resort path exists so a hand-typed or crudely built URL still works
when it happens to contain nothing reserved. It is explicitly not a supported
contract for arbitrary text, and 5B must not be designed as though it were.

### 7.4 Remaining binding consequences

* **GET must be enough.** No POST body, no custom headers, no cookies, no
  content negotiation may be required.
* **No secrets in the client, ever.** Search API keys, LLM keys, tokens, and
  credentials live in the server environment. The launcher is not an AI
  client, and no key is ever embedded in a legacy application, a URL, or a
  desktop configuration file.
* **No result parsing in the client.** The launcher does not read, parse, or
  render results. The browser does. A client that cannot parse JSON is never
  asked to.
* **Long descriptions must degrade gracefully.** URL length limits are a real
  constraint; description truncation / URL-length policy remains UNDECIDED; 5B did not establish a general truncation policy.
* **TLS is a deployment question, not a core question.** If the legacy client
  cannot negotiate modern TLS for the initial launch, that is solved at
  deployment (for example, an internally reachable endpoint), not by weakening
  the application.

None of this reaches the core. The core sees an MPN and a description.

Status: `APPROVED / PLANNED` as a constraint. No launcher code, no encoding
helper, and no FoxPro-side code of any kind exists in this repository — the
FoxPro client is maintained in the existing Visual FoxPro sales-order
application. 5B implemented the server-side GET prefill contract; the client
integration was delivered outside this repository and localhost UAT passed.

## 8. Standalone web interface strategy

A person must be able to open Product Intelligence in a browser, type an MPN
and a description into a form, and start research — with no ERP, no legacy
client, and no integration of any kind present.

This standalone page is simultaneously:

* a real, supported, first-class user interface;
* the integration-independent fallback if any client is unavailable;
* the development and testing interface used throughout the roadmap.

Binding rule: **ERP integration must never be required for the core
application to function.** If a change would make the standalone path depend
on an integration, the change is wrong.

Planned flow:

```text
Open Product Intelligence
        ↓
Enter MPN + Description
        ↓
Start Research
        ↓
Browser report
```

### 8.1 What 1B implemented

```text
GET  /research/new       the form (a GET never creates anything)
POST /research/new       ResearchRequest -> ResearchRun (CREATED) -> redirect
GET  /research/<uuid>    the durable report shell
GET  /                   redirect to /research/new
```

The routes are named `research-new` and `research-detail`, and they live in
`product_intelligence/web/`. Post/Redirect/Get is the shape: a valid submission
creates exactly one run through
`ResearchRun.objects.create_from_request(...)` and answers with a redirect, so
reloading the report cannot submit anything twice. An invalid submission
re-renders the form with the reason and creates nothing.

The form does not validate intake itself. Both fields are individually optional
and keep their submitted text (`strip=False`); the "at least one of them" rule
and all whitespace handling come from constructing a `ResearchRequest` and
reporting what it says, so there is one validation policy rather than two that
can drift (AD-032). No part-number normalization happens at the boundary —
that is 2A/3C work, and inventing a version of it in a form would put a
matching decision in the one layer forbidden to make one.

**The shell executes research and presents the result (4C-C implemented).**
A submitted run transitions from `CREATED` to `RUNNING` to `COMPLETED`
(or `PARTIALLY_COMPLETED` / `FAILED`) through the backend executor. The report
shows the full result: state, MPN, description, timestamps, and — if a
`PriceIntelligenceSnapshot` exists — the complete price intelligence evidence.
Human review candidates are presented for completed runs with semantic matches.
Research retry is available for failed runs.

A GET creates nothing whatever query parameters it carries. The launcher entry
point that turns `?mpn=…&description=…` into a prefilled form (no side effect) belongs to 5B; 1B reserved the launcher concern for 5B; 5B resolved it as prefill-only GET, preserving no-side-effect GET semantics (AD-033); a GET
that created records would let a prefetch, a crawler, or a refresh start
research.

MPN and description are untrusted input from every intake, so they are rendered
through ordinary Django auto-escaping and never marked safe. CSRF protection is
enabled on all POST write endpoints (submission, retry, review). The identifier
in a report URL is still not access control
(§19): report visibility remains `UNDECIDED`, so this shell is for local
development and trusted internal use, not public deployment.

Status: `IMPLEMENTED` (1B) for the form, the report shell, the routes, and the
run creation between them. `IMPLEMENTED` (4B) for the report shell extended
with persisted price-result presentation: the report reads an optional
`PriceIntelligenceSnapshot`, decodes it through the versioned codec, validates
request provenance, and renders buckets, contributing evidence, and excluded
listings. Corrupt payload or provenance mismatch fails closed with zero
aggregate numbers. **As of 4C-B, backend research EXECUTION exists:** the
`execution/` package implements the full orchestration pipeline from
`claim_execution` through search, fetch, extraction, normalization, matching,
and aggregation to snapshot persistence. **4C-C is implemented (frozen):** the
web form creates a `CREATED` run, triggers execution via
`execute_research_run()`, and redirects to the report with the full result.
On execution failure, the run transitions to `FAILED` and the report shows
the failure state. Research retry is available for failed runs.

## 9. Future ERP integration strategy

A future ERP (SAP is the expected successor to the current system) will
integrate the same way any other client does: as an intake mechanism.

```text
ERP
 ↓
same Product Intelligence intake boundary
 ↓
same core engine and browser report
```

Because the core accepts only an MPN and a description, replacing the legacy
launcher with an ERP launcher means writing one adapter at the intake
boundary. Resolution, pricing, comparison, evidence handling, and reporting
are untouched. The application must survive that replacement without a
redesign — that is the test of whether the boundary is real.

The same rule about secrets applies: an ERP client is a launcher, not an AI
client, and holds no provider credentials.

Status: `APPROVED / PLANNED` as an architectural constraint. No ERP-specific
code exists. Not scheduled before the phases marked "Future".

## 10. Core domain concepts

Defined in `product_intelligence/domain/`, standard library only.

**`ResearchRequest`** — the canonical input. Two fields:
`manufacturer_part_number` and `description`. Surrounding whitespace is
stripped; at least one field must be non-empty; the interior of a value is
never rewritten. It carries no caller, transport, or audit fields, and the
core cannot tell which intake produced it.

**`ProductIdentity`** — what the system believes the product is:
manufacturer, part number, normalized part number, product name, family,
category, plus `match_type` and `confidence`. Every descriptive field is
optional and defaults to absent. An unknown manufacturer stays unknown.

One structural invariant (AD-019): an identity may not claim a
part-number-level match it has no part number for. `EXACT` requires a
`manufacturer_part_number`; `NORMALIZED_EXACT` requires that plus the
`normalized_part_number` that distinguishes it from `EXACT`. Weaker match
types are unconstrained. This is a rule about what the type may *represent* —
no comparison, normalization, or match decision happens in the domain.

**`EvidenceReference`** — one attributable observation: source, source URL,
retrieval timestamp, raw content reference, normalized value, accept/reject
decision, reason, and confidence. Rejected evidence must carry a reason.
Timestamps must be timezone-aware and are always supplied by the caller, never
generated inside the domain.

**Vocabularies** — `IdentityMatchType`, `ConfidenceLevel`,
`VerificationStatus`, `EvidenceDecision`, `ResearchRunState`.

Status: `IMPLEMENTED` — as contracts with contract-level validation only.
The persistence layer (§15) stores and rebuilds a `ResearchRequest`.
The research core (§12–§16) consumes `ResearchRequest`, `IdentityMatchType`,
and `EvidenceDecision`: 2A reads the part number a request carries;
3C uses `EvidenceDecision` and `IdentityMatchType` for accept/reject/undecided
outcomes. Nothing in the domain compares, normalizes, or aggregates.

Listings, normalized listings, and identity assessments are research-layer
contracts (`product_intelligence.research`), not domain-layer contracts. The
domain owns the request and the vocabulary enums; the research core owns the
observation and assessment types.

## 11. Evidence model principles

1. **Every reported fact is attributable.** A market price or product fact
   the report shows must trace to preserved evidence.
2. **Rejected evidence is retained, with its reason.** What was excluded and
   why is part of the answer. "We found 40 listings and used 6" is only
   credible if the other 34 are inspectable.
3. **Raw and normalized values are both kept.** Normalization must be
   reviewable against what was actually observed.
4. **Retrieval time is recorded.** Prices are observations at a moment, not
   standing truths.
5. **No conclusion without support.** The system must not present a precise
   market price derived from nothing. Insufficient evidence produces
   `UNVERIFIED` or `UNKNOWN`, not a number.

Status: `APPROVED / PLANNED` as principles; `IMPLEMENTED` only as the
`EvidenceReference` contract. There is no complete standalone evidence store.
Price-result evidence *is* persisted inside `PriceIntelligenceSnapshot` (4B):
nested `ListingObservation`, `NormalizedListingObservation`, and
`ListingIdentityAssessment` values are serialized as opaque JSON. However,
no standalone Django model exists for those contracts — they live only as
nested values inside the snapshot payload, and are not independently
queryable.

## 12. Deterministic vs LLM responsibilities

**Deterministic application code owns**, and remains solely authoritative
for:

* exact part-number matching
* normalized part-number matching
* all arithmetic
* price aggregation, median / min / max
* unit-price calculation
* currency handling
* deduplication mechanics
* thresholds
* validation
* timestamps
* database persistence

**An LLM may assist with** semantic work only: existing FU3A/FU3B production semantic runtime assists with narrowly eligible semantic identity cases; future work includes:

* interpreting ambiguous product descriptions
* product-category classification
* specification extraction
* search-query generation
* explaining differences between compared products
* summarizing already-verified results

**The binding rule:** an LLM is never the sole authority for exact product
identity, and never produces a number that the report presents as fact. LLM
output that affects a conclusion must be checkable against deterministic
rules or evidence.

### 12.1 The deterministic part-number comparison (2A, corrected in 2A-FU1)

Phase 2A implemented the first two items on the deterministic list — exact and
normalized part-number matching — as one small primitive in
`product_intelligence/research/identity.py`. It is a pure function of two
strings: no I/O, no database, no provider, no model, no benchmark data. 2A-FU1
corrected its normalization, which was too permissive; §12.3 records what was
withdrawn and why.

**The public surface.**

```text
normalize_part_number(value)                     -> the comparison key
compare_part_numbers(requested, candidate)       -> PartNumberMatchAssessment
compare_request_to_candidate(request, candidate) -> PartNumberMatchAssessment
```

**The normalization profile, in full.**

1. Surrounding whitespace is removed — `str.strip()`, the same Unicode-aware
   operation `ResearchRequest` already applies, so a request that arrived
   through the canonical contract is unchanged.
2. A value carrying nothing but structural characters keys to the empty string:
   there is no part number in it.
3. ASCII `a-z` folds to `A-Z`. Nothing else is case-mapped.
4. Each run of **internal ASCII whitespace** becomes one canonical separator,
   written `-`.
5. Every other character is kept, in place.

The key therefore **preserves the identifier's structure**. `ABC-123` keys to
`ABC-123`, `abc 123` keys to `ABC-123`, and `ABC123` keys to `ABC123` — the
first two are the same identifier written two ways, and the third is a different
identifier that happens to share its alphanumerics.

The characters that count as structure rather than content are:

```text
whitespace   space, tab, newline, carriage return, form feed, vertical tab
separators   -   _   /   .
```

"Structure" here means only that a value built purely from them contains no part
number. It does **not** mean they are interchangeable. **The one approved
formatting equivalence is: an internal ASCII-whitespace run and a hyphen at the
same boundary are the same boundary.** `_`, `/`, and `.` are preserved verbatim
and are never rewritten as a hyphen or as each other.

Nothing else is rewritten. No separator is deleted, repeated punctuation is not
collapsed (`ABC--123` keeps both hyphens), characters and tokens are not
reordered, letters and digits are never dropped, `O`/`0` and `I`/`l`/`1` are
never interchanged, nothing is truncated, no prefix or suffix is guessed, and
there is no fuzzy matching, edit distance, similarity score, embedding, or model
call anywhere in it. A one-character alphanumeric difference stays a difference.

Two exclusions are deliberate rather than accidental:

* **"Remove every non-alphanumeric character" was rejected.** It is the obvious
  one-liner and it silently erases characters that distinguish real products —
  and it widens by itself every time an unfamiliar character appears. `+`, `#`,
  `@`, `:`, parentheses, and arbitrary punctuation are therefore *data*, and
  `ABC+123` does not match `ABC123`.
* **No broad Unicode compatibility transform runs.** A part number is an
  identifier, and NFKC-style folding merges code points whose identity
  equivalence no phase has approved. Non-ASCII characters *inside* the
  identifier are preserved exactly — surrounding whitespace is the one
  exception, and it follows `ResearchRequest` / `str.strip()` semantics, which
  are Unicode-aware. This is also why case folding is an explicit ASCII table
  rather than `str.upper()`: that method expands and rewrites characters in ways
  that are correct for prose and wrong for an identifier. The cost is stated in
  §12.2.

**The outcomes.** Only three, drawn from the existing `IdentityMatchType`:

| Result | Meaning |
| --- | --- |
| `EXACT` | Both sides carry part-number content and are character-for-character equal after surrounding whitespace is removed. |
| `NORMALIZED_EXACT` | Both sides carry part-number content and their normalized keys are equal — they describe the same identifier structure and differ only by ASCII case and by how a boundary was written. |
| `UNKNOWN` | Part-number identity was not established. |

Worked examples:

```text
abc-123          vs  ABC-123          NORMALIZED_EXACT   ABC-123  / ABC-123
ABC 123          vs  ABC-123          NORMALIZED_EXACT   ABC-123  / ABC-123
bcm957504 n425g  vs  BCM957504-N425G  NORMALIZED_EXACT   BCM957504-N425G (both)
ABC123           vs  ABC-123          UNKNOWN            ABC123   / ABC-123
AB-C123          vs  ABC-123          UNKNOWN            AB-C123  / ABC-123
ABC123           vs  A-B-C-1-2-3      UNKNOWN            ABC123   / A-B-C-1-2-3
ABC_123          vs  ABC-123          UNKNOWN            ABC_123  / ABC-123
ABC--123         vs  ABC-123          UNKNOWN            ABC--123 / ABC-123
```

`UNKNOWN` covers everything else, including a missing part number on either
side, which returns a result rather than raising: "identity could not be
established" is a research outcome, and only a structurally invalid argument
type is a caller defect. Two values consisting purely of structural characters
can never match — their keys are both empty, and an established identity
requires part-number content on both sides, so normalization cannot manufacture
a match out of nothing.

`CONFLICT` is never returned: it means evidence is incompatible, and two
different strings do not support that wider claim. `PARTIAL` is never returned
either — containment is not identity, `MTFDKCC3T8TFR` does not establish
`MTFDKCC3T8TFR-1BC1ZABYY`, and classifying partial overlap belongs to 3C.
Widening identity to raise recall is the trade this design refuses.

**A comparison is not a resolution.** An `EXACT` part-number comparison says the
two supplied strings are the same part number and *nothing else*: not that the
manufacturer is right, that the description agrees, that a listing belongs to
the product, or that the source is trustworthy. When a request's part number
matches while its description names a different product, this primitive still
truthfully reports `EXACT` — detecting that cross-evidence disagreement needs
evidence it does not have, and the corpus case for it (SYN-0006) expects the
*system* to report a conflict, which is a conclusion drawn from both sides.

**It holds no catalog and invents no facts.** No part number is mapped to a
manufacturer, product, family, or category. Those mappings exist in the
evaluation corpus as benchmark truth, and moving them into runtime resolution
would be test leakage. The result carries no `ConfidenceLevel` and no numeric
score either: `EXACT` is not a synonym for `HIGH`, because confidence is a
judgement about evidence quality and a string comparison is not one.

**The result is auditable.** `PartNumberMatchAssessment` is a frozen dataclass
exposing both values as compared, both normalized keys, and the match type, so a
reviewer can re-derive the decision from the result alone. Because the keys keep
the identifier's structure, the audit trail distinguishes the two cases that
matter: `bcm957504 n425g` and `BCM957504-N425G` both key to `BCM957504-N425G`
and matched, while `AB-C123` keys to `AB-C123` against `ABC-123` and did not.
It is not persisted, is not a model, and no logging infrastructure was added
for it.

**Historical note:** At the end of phase 3C, the primitive was not yet wired into execution. As of 4C-B, the matching primitive is fully wired into the orchestration pipeline; 4C-C wired web execution; and HUMAN-REVIEW later added narrow approved read-side research imports. The primitive supplies a comparison; it discovers
no candidates itself. 3C consumes it with explicit listing MPN candidates
extracted from pages. A guard test asserts that `runs/` and `evaluation/` do not import the research core, while `web/` may import only the explicitly approved Human Review read-side research symbols (enforced by `tests/web/test_web_boundaries.py`) (AD-036).

### 12.2 Known limits of the profile

Stated rather than left to be discovered:

* **`_`, `/`, and `.` are data.** A part number written `ABC_123` does not match
  `ABC-123`. If a real manufacturer writes one part number both ways, that is
  evidence for a further equivalence — recorded and approved per separator, not
  assumed for the class (§12.3).
* **Non-ASCII separators are data.** A part number written with a non-breaking
  space or an en dash does not normalize onto its ASCII-hyphen equivalent.
* **Padded and repeated punctuation does not collapse.** `ABC - 123` and
  `ABC--123` each keep every boundary they were written with, so neither matches
  `ABC-123`. A whitespace *run* collapses because it is one boundary a typist
  spaced out; extending that to punctuation would be a new equivalence.
* **The profile is one fixed set, not per-manufacturer.** Some manufacturers
  treat a separator as meaningful. Nothing here knows which, because nothing here
  knows the manufacturer.
* **Comparison is symmetric and unranked.** There is no notion of a better or
  worse candidate, and no ordering over several candidates. Selecting among
  candidates needs evidence, which is 3A-3C.

Every one of these fails toward abstention. That is the intended direction: a
missed normalized match costs a re-query, and a false exact costs a wrong price
on a real order.

### 12.3 What 2A-FU1 withdrew, and why

2A's first implementation removed every structural character wherever it
appeared. That deleted separator *position*, not just separator spelling, and
the consequences were reproduced before the fix:

```text
AB-C123  vs  ABC-123      -> NORMALIZED_EXACT   (both keyed to ABC123)
ABC123   vs  ABC-123      -> NORMALIZED_EXACT   (both keyed to ABC123)
ABC123   vs  A-B-C-1-2-3  -> NORMALIZED_EXACT   (both keyed to ABC123)
ABC_123  vs  ABC-123      -> NORMALIZED_EXACT   (both keyed to ABC123)
ABC--123 vs  ABC-123      -> NORMALIZED_EXACT   (both keyed to ABC123)
```

Each of those is a false exact — the failure mode this system exists to avoid —
and the first is the worst of them: the same characters with the boundary in a
different place are not the same identifier by any reading.

Two equivalences were withdrawn:

* **Deleting separators.** Replaced by canonicalizing them: an internal
  whitespace run is written as a hyphen, and nothing is removed. Whether a
  boundary exists, and where, is now preserved.
* **Treating `-`, `_`, `/`, and `.` as one interchangeable class.** The corpus
  evidences exactly one substitution — SYN-0008's `bcm957504 n425g` for
  `BCM957504-N425G`, whitespace against a hyphen — and five verified part numbers
  cannot show that every manufacturer treats every separator as decorative. The
  evidence supported one equivalence; the implementation had generalized it to
  four.

Nothing was withdrawn from `EXACT`, which was already character-for-character
after boundary handling. No corpus expectation was changed: SYN-0008 still
resolves as `NORMALIZED_EXACT`, and it is the case that justifies the one rule
that survived.

Status: `IMPLEMENTED` (2A, corrected in 2A-FU1) for the comparison primitive
described in §12.1. `APPROVED / PLANNED` for the rest of the responsibility
split. The 2A comparator itself uses no LLM and no prompt. FU3A/FU3B later introduced a separate frozen semantic runtime.

## 13. Search-provider boundary

A `SearchProvider` abstraction sits between the research core and any external
search or listing source.

* Business logic depends on the boundary, never on a vendor.
* Vendor names, payload shapes, rate limits, retries, and credentials stay
  inside the adapter.
* Provider results are converted into internal types at the adapter edge; no
  vendor-shaped data reaches the domain or the core.
* Credentials come from the server environment only.

The first search-provider selection is settled as of 2C: Serper, ordinary
Google Search only (§13.5). Additional providers — a second search vendor, or
Google Shopping as a distinct mode of this one — remain `DEFERRED` until a
phase demonstrates a concrete need; multiple *simultaneous* providers are
`DEFERRED` under the same rule.

### 13.1 What 2B implemented

`product_intelligence/providers/search.py` — one synchronous operation and
three immutable provider-neutral contracts:

```text
SearchQuery  ->  SearchProvider.search(query)  ->  SearchResponse
                                                     |- SearchResult, ...
```

```python
class SearchProvider(Protocol):
    def search(self, query: SearchQuery) -> SearchResponse: ...
```

| Contract | Fields |
| --- | --- |
| `SearchQuery` | `text` |
| `SearchResult` | `source_url`, `title`, `snippet`, `price_hint_text`, `part_number_hint`, `raw_reference` |
| `SearchResponse` | `provider_id`, `query`, `retrieved_at`, `results`, `raw_response_reference` |

`SearchQuery` is deliberately **not** a `ResearchRequest` (AD-038). A research
request is a person's input, MPN plus description; a query is one string sent to
one external service. One request may later produce several queries, and
deciding which is query *generation* — research-core work that does not exist.
A provider handed a `ResearchRequest` would have to make that decision itself,
which is how a transport adapter acquires research semantics. Query text is
stripped of surrounding whitespace and must be non-empty. There is no category,
locale, result limit, search mode, pagination cursor, or shopping flag: each is
a policy no phase has taken, and 2C needs none of them.

`SearchResult` records one observation and interprets nothing. `source_url` is
the only required field, because an observation nobody can re-open is not
evidence; it must be an absolute `http`/`https` URL with a host, so
`javascript:`, `data:`, `file:`, other schemes, and relative or scheme-relative
values are refused at the boundary rather than stored and later rendered. The
URL is then kept exactly as observed. That is one narrow rule, not a URL-security
subsystem — it judges no host, no redirect, and no content.

`price_hint_text` is **not a price** (AD-039). It is whatever price-shaped text
the provider displayed — `"$399.99"`, `"$399.99 - $449.99"`, `"from $399"`,
`"EUR 320"`, `"$33/mo"` — and it stays a string: never a `Decimal`, never
assigned a currency, never resolved between a sale price, a shipping charge and
a monthly payment, and never used in arithmetic. The contract has **no numeric
price field at all**, and a test asserts the exact field list, because a numeric
price on a search result would present a snippet as a verified market
observation. Extraction (3A), normalization (3B), and aggregation (4A) exist
precisely because that conversion is a decision with rules rather than a cast.

`part_number_hint` is an **unverified** candidate part number, present only when
a provider explicitly publishes such a field. It is stored exactly as published:
not normalized, not compared, not called a match. A part number *inferred* from
a title, a snippet, or a URL is not this field — that is extraction from noisy
text (3A/3C), and blurring the two would let a guess enter the system under the
name of a published value.

`SearchResponse` carries provenance. `provider_id` is a non-empty string an
adapter supplies for attribution; it is runtime data, never an enumeration, and
no business rule may branch on it — the generic boundary contains no list of
vendors. `retrieved_at` must be timezone-aware and is always supplied by the
adapter, never generated inside the contracts (AD-015). `results` is an
immutable tuple, and **zero results is a valid answer**: a provider finding
nothing is information, and raising instead would push a legitimate outcome into
the failure path.

`SearchProviderError` is the boundary's single failure concept. A taxonomy of
timeout / quota / auth / rate-limit / parse errors would be designed against
imagined failures before a real provider has produced one; 2C sees the real
error surface and may justify a small hierarchy then. Invalid construction of a
contract is a caller defect and raises `TypeError` or `ValueError` instead.

Deliberately absent: provider registry, factory, plugin discovery, dependency
injection, provider manager, fallback chain, multi-provider fan-out, retries,
rate-limit scheduling, circuit breakers, and async. One provider arrives in 2C;
the boundary is designed for replaceability, not simultaneity.

### 13.2 Raw provider material

Real providers return more than these contracts carry, and some of it will
matter. The rule is neither "widen the contract until it holds everything" nor
"pass the payload through so the core can look inside" (AD-040):

```text
provider adapter  ->  normalized SearchResult / SearchResponse fields
                  +   an opaque raw reference
```

Business logic reads the normalized fields. `SearchResult.raw_reference` and
`SearchResponse.raw_response_reference` preserve what the provider actually
returned so a human or a test can re-inspect it. They are opaque strings, kept
verbatim, and nothing in this project parses them. A provider-shaped `dict` is
deliberately not the type: it would invite a research rule to read a
vendor-specific key, and the vendor would be in the business logic from that
moment on.

### 13.3 Recorded fixtures

From 2C onward, provider adapters are regression-tested against **sanitized
recorded responses** — real provider output with credentials, tokens, request
secrets, and personal or customer information removed (AD-041). A recording
should preserve enough of the real response to reproduce an adapter mapping
failure, and nothing more.

* Live calls: only in an explicit, manually run integration or smoke check.
* The normal automated suite: no network, no credentials.
* Regression tests: recorded fixtures.

No such fixture exists yet, and 2B deliberately did not invent one. A fabricated
"real response" would be a guess about a provider that has not been chosen, and
it would pass regardless of what the real one does. Synthetic fakes are
sufficient for testing the interface itself, and that is all 2B's tests use.

### 13.4 What the first real provider (2C) must do

Recorded here so the phase begins with its obligations rather than deriving
them:

* integrate **exactly one** real provider behind this boundary;
* make real search calls only in an explicit or manual integration path;
* capture sanitized real responses as recorded fixtures, and map them to these
  contracts in tests;
* expose traceable search evidence — provider, URL, retrieval time, preserved
  raw material;
* use the deterministic 2A comparison early, whenever a result carries an
  explicit candidate part number;
* **not** accept a result as a listing merely because it contains a price.

If the selected provider is metered or paid per request, basic duplicate
external-call protection must be addressed before it is used as normal
application behaviour — see §18, which distinguishes that narrow concern from
general caching.

A future **internal or distributor price source** does not automatically enter
through this same boundary. The earlier 2B-era direction anticipated it generically
as another provider; 4D-B refines that direction based on the now-known real
structured Vendor API: a structured internal/distributor commercial source does
NOT have to use `SearchProvider` when the `SearchProvider` contract
(`SearchQuery` → URLs/search results) is semantically wrong. 4D-B uses a
provider-neutral commercial-source boundary for structured commercial
observations, with vendor-specific payload/transport logic in adapters and
core/business rules remaining vendor-neutral. Internal commercial pricing and
public market pricing are distinct classes of evidence and MUST NOT automatically
share an aggregate (§16); exposing internal pricing through a report also makes
report access control a blocker rather than a deferred question (§19, §26.3).

Status: `IMPLEMENTED` (2B) for the boundary — the contracts, the protocol, the
one exception, and their guards; `IMPLEMENTED` (2C) for the first real
provider. §13.5 records what 2C added; vendor selection is settled as Serper
(ordinary Google Search), and the boundary itself is unchanged.

### 13.5 What 2C implemented

One adapter, `product_intelligence/providers/serper.py`: `SerperSearchProvider`,
constructible directly (`SerperSearchProvider(api_key=...)`, for tests) or from
the server environment (`SerperSearchProvider.from_environment()`, reading
`SERPER_API_KEY` — the only place in the adapter that touches `os.environ`).
`search()` sends one bounded-timeout HTTPS POST to Serper's ordinary Google
Search endpoint (`https://google.serper.dev/search`), with the credential in
the `X-API-KEY` header Serper documents — never the URL. Google Shopping is a
different endpoint and was deliberately not implemented.

Mapping is direct and narrow: an `organic` item's `link` becomes `source_url`,
`title` becomes `title`, `snippet` becomes `snippet`. `price_hint_text` and
`part_number_hint` are always `None` — ordinary Google Search publishes
neither field, and the real recorded fixture confirms it: several snippets
contain price-shaped text (`"$2,135.00 $2,700.00"`), and none of it is
extracted, because that conversion is 3A/3B's decision with rules, not this
adapter's guess. An item with no usable absolute `http`/`https` link is
discarded rather than fabricated; the surrounding raw response text still
preserves it. The adapter never calls `product_intelligence.research.identity`
— a provider observes, and 2A's exact/normalized comparison is unchanged.

Real provider material stays opaque exactly as AD-040 requires: each mapped
`SearchResult.raw_reference` is that one `organic` item's JSON, and
`SearchResponse.raw_response_reference` is the full response body text.
Neither is parsed anywhere outside the adapter.

Errors are translated to the single `SearchProviderError` the 2B boundary
already defines: HTTP failure status, transport/network failure, timeout,
invalid JSON, and a structurally unusable top-level response are all covered,
and no credential-bearing material ever enters an exception message.

One real, sanitized fixture was recorded —
`tests/fixtures/providers/serper/real_verified_mz_ql23t800_organic_search.json`,
Serper's ordinary-search response for the public MPN `MZ-QL23T800` (evaluation
corpus case `REAL-0001`) — and is the only thing
`tests/providers/test_serper_provider.py` exercises the real mapping code
against; the rest of that file's tests use small synthetic payloads for
malformed-item and error-path coverage, with `urllib.request.urlopen`
monkeypatched so the automated suite makes zero network calls. A separate,
explicitly manual script, `scripts/serper_live_smoke.py`, makes one real call
on request and prints a safe summary only — provider id, query, result count,
public titles and URLs, never the credential. Two live calls were made during
2C's development: one to record the fixture, one to validate the shipped
smoke script.

**Historical note:** At the end of phase 2C, nothing was wired to the Serper
adapter. `runs/` and `web/` imported no part of `product_intelligence.providers`,
and the guard test that checks this also covered `providers/serper.py`. A
submitted run remained `CREATED`, and research execution was not connected.
Duplicate-call protection (§18.1) was identified as a live exposure for the
future phase that would wire the adapter into execution.

**As of 4C-B:** The Serper adapter IS wired into the execution pipeline.
Duplicate paid-call protection IS implemented via atomic `claim_execution`
which ensures at most one paid search call per ResearchRun. A new ResearchRun
created for retry cannot share evidence or snapshot with any prior run.

**Real-response observations**, classified for what they mean to later phases:

* Organic results consistently carried a usable `link` — all ten results in
  the recorded fixture mapped cleanly. *Relevant now*: confirms the
  discard-don't-fabricate policy has a real fixture behind it, not just a
  synthetic one.
* Snippets routinely contain price-shaped text, star ratings
  (`rating`, `ratingCount`), and tracking query parameters
  (`srsltid=...`) inside otherwise-valid URLs. *3A/3B concern*: extraction
  and normalization will have to decide what, if anything, to do with a price
  seen in a snippet, and whether to canonicalize or ignore tracking
  parameters — this adapter does neither.
* No `organic` item published a structured part-number field, only free text
  containing the queried MPN. *Confirms an existing decision*: `part_number_hint`
  staying `None` for ordinary search is not a gap, it is what real ordinary
  search results actually look like.
* Serper additionally returned `relatedSearches` and per-response `credits`.
  *Irrelevant now*: neither maps to any 2B contract field, and both are simply
  part of the preserved `raw_response_reference`.
* The 2B contracts fit the real payload without needing a change — every field
   `SerperSearchProvider` populates already existed, and the adapter never
  needed to store anything the opaque references could not hold.

### 13.6 The page-fetch boundary and what real pages taught us (3A)

2C ended with real candidate URLs and no way to read what was on the other end
of one. 3A opened them.

Three observations are now kept strictly apart, and the layering is the point:

```text
SearchResult        what a search provider said about a URL
FetchedPage         what that URL actually returned
ListingObservation  what the returned document publishes about one offer
```

A snippet is a third party's description of a page; the page is the page; and
neither is a market listing. Collapsing any two of them would let a search
summary be reported as page evidence, or let a page's text be reported as a
price.

**`product_intelligence/providers/page.py`** holds the generic boundary:
`PageFetchRequest` (one field, `url`), `FetchedPage`, the `PageFetcher`
protocol, `PageFetchError`, and one subclass, `UnsafeFetchTargetError`. It is
stdlib contracts only — no network, no vendor, no credential, no configuration
— and it is scanned by the same guards as `search.py`.

The one subclass earns its place, and it is the only taxonomy this boundary
gets. Every other failure is something the outside world did — a timeout, a
403, a malformed response. `UnsafeFetchTargetError` is a decision *this code*
made: the destination was refused before, or instead of, being contacted. A
caller that cannot tell "we declined to go there" from "the site was down"
cannot report either honestly, and the two have opposite implications for
whether a retry could ever succeed.

`FetchedPage` keeps `requested_url` and `final_url` separately and requires
both, because a redirect is evidence: a listing reached at a different address
than the one a search result advertised is a fact a reviewer needs.

**`product_intelligence/providers/http_page.py`** holds the one concrete
fetcher, `HttpPageFetcher`, built on `urllib.request`. It is self-hosted and
free: no crawler service, no browser, no browser farm, no proxy pool, and no
per-page fee. That was deliberate method rather than thrift — part of what 3A
existed to establish is whether any of that is *needed*, and buying it in
advance would have answered the question by assumption.

Bounds, all defaults and all documented next to the code that enforces them:

| Bound | Default | Why |
| --- | --- | --- |
| Timeout | 10.0 s per hop | One unresponsive host cannot hold a caller open. |
| Redirects | 3 | Enough for `http`→`https`, apex→`www`, and canonical-slug hops; short enough that a loop ends quickly. |
| Response size | 5 MiB | Real retail pages run well past 1 MiB of markup. The limit **refuses rather than truncates**: a document cut mid-element would be parsed as though it were whole, and a parser silently reporting fewer listings because bytes went missing is worse than a fetch that failed loudly. |
| Content type | `text/html`, `application/xhtml+xml` | This fetcher retrieves a document for HTML extraction. Sniffing past a server's own declaration would be guessing. |

Destination safety, because a URL reaching this fetcher may have come from an
external search provider and is therefore untrusted:

* scheme, host presence, and absence of embedded credentials are enforced by
  the `PageFetchRequest` contract itself. A request that *cannot hold* a
  credential is a stronger guarantee than a fetcher that promises to strip one;
* the host is resolved with `socket.getaddrinfo`, and **every** address it
  resolves to must be publicly routable. One private address among several
  refuses the whole host — which address a later connection picks is not this
  code's decision to make;
* loopback, private, link-local (including the cloud metadata address
  `169.254.169.254`), unspecified, multicast, and reserved destinations are
  refused, as are IPv4-mapped and 6to4-embedded forms of them;
* **redirects are not followed by `urllib`.** The fetcher follows them itself
  and puts every hop through the identical URL and address checks. A public host
  redirecting to `http://127.0.0.1/` is the ordinary shape of this attack, and a
  library quietly following it would defeat the checks on the only hop that
  matters — the last;
* the opener is assembled by hand from HTTP and HTTPS handlers only. `urllib`'s
  `build_opener()` installs a `FileHandler`, an `FTPHandler`, an
  `UnknownHandler`, and a `ProxyHandler`; each is a way for a URL — or an
  ambient environment variable — to send this code somewhere other than the
  public page it was asked for;
* no cookie processor, no `Authorization` header, and no application or
  provider credential exists in this module to send. Three request headers are
  sent: `User-Agent`, `Accept`, `Accept-Encoding`;
* the method is GET, no form is submitted, and no JavaScript is executed.

**What this does not amount to, stated rather than implied.** These are
application-level checks and they are not network isolation. Two gaps are real:

1. **DNS time-of-check/time-of-use.** The name is resolved once for validation
   and `urllib` resolves it again when it connects. A DNS answer that changes
   between those moments — classic rebinding — is not prevented. Closing it
   means owning the socket: resolving once, connecting to the pinned address,
   and carrying the original hostname through TLS verification and the `Host`
   header. That is a change to how the connection is made, and it belongs to a
   phase hardening deployment (8C), not one learning what pages contain.
2. **Egress is otherwise unrestricted.** Anything this process can reach, it can
   still reach if a name resolves to a public address fronting something
   internal.

The durable answer to both is network-level — an egress allowlist or an
outbound proxy in the deployment. 3A makes the ordinary mistakes hard and says
plainly what it does not solve.

**Politeness.** The User-Agent identifies this application honestly, does not
impersonate a browser, and is never rotated. No bot-detection measure is worked
around. A 403 or a 429 is recorded as what the site said and is not retried
against — respecting it is both correct and the cheapest way to learn which
sources need a different approach.

#### What the real sample found

Seven public URLs were fetched, once each, on 2026-08-17. They were selected
from the ten organic results already recorded in
`tests/fixtures/providers/serper/real_verified_mz_ql23t800_organic_search.json`
— **no new search call was made in 3A**. One further live fetch was made to
validate the shipped smoke script: **eight live page requests in total, and
zero search-provider calls.**

| Source | Role | Outcome |
| --- | --- | --- |
| `www.samsung.com` | Manufacturer | `STATIC_FETCH_OK` — JSON-LD `Product` |
| `oempcworld.com` | Retailer | `STATIC_FETCH_OK` — JSON-LD `Product` + `Offer` |
| `www.exxactcorp.com` | Retailer | `STATIC_FETCH_OK` — no JSON-LD; full record in flat meta |
| `www.newegg.com` | Marketplace | `STATIC_FETCH_OK`, then `JS_SHELL_OR_NO_USEFUL_STATIC_DATA` |
| `www.fusionww.com` | Distributor | `OTHER` — soft block: HTTP 200 access-restricted interstitial |
| `www.serversupply.com` | Retailer | `BLOCKED_403` |
| `www.ebay.com` | Marketplace | `BLOCKED_403` |

Five of seven returned a document; three of seven yielded usable structured
product data. Both hard blocks were marketplaces or high-traffic retail, and
both were respected rather than worked around.

Five findings, classified by what they mean:

* **A published price can be broken and still be published.** The manufacturer
  page serves `"price": "undefined"` inside a well-formed `schema.org` `Offer` —
  a template that failed. *Relevant now, and decisive*: an extractor converting
  to `Decimal` at this layer would raise on a live page or silently drop the
  offer, and neither outcome is visible to a reviewer. This single observation
  is the strongest evidence for the phase's central rule that values stay text.
* **Structured data is not the same as complete data.** The manufacturer puts
  the MPN in `sku` and publishes no `mpn`. One retailer publishes `sku` as its
  own internal number (`501489`) and no `mpn` at all, with the part number
  present only inside the product title. Another publishes `mpn` as
  `"mpn:MZ-QL23T800"`, prefix included, and no currency anywhere on the page.
  *3B/3C concern*: reconciling those is normalization and matching, with
  recorded reasons — and 3A's job is to make sure the raw strings survive
  intact to be reconciled.
* **Flat meta tags are not a legacy curiosity.** One retailer page carries **no
  JSON-LD at all** and publishes its entire product record — `mpn`, `sku`,
  `brand`, `price`, `availability` — in `<meta name=...>` tags. *Relevant now*:
  this is the evidence that justified implementing the META path. Without it, a
  page plainly stating its part number and its price would have produced
  nothing.
* **One page can publish one offer twice.** A storefront carries `"1055.85"` in
  a JSON-LD `Offer` and `"1,055.85"` in `og:price:amount`. *Relevant now*: this
  is why meta extraction runs only when JSON-LD produced nothing. Running both
  would turn one offer into two observations, and 4A counts observations.
* **A block can arrive as a success.** One distributor returned **HTTP 200**
  with an "Access Restricted" interstitial whose JSON-LD is a `WebAPI` node
  telling an automated reader to call a different service instead of crawling.
  *Two consequences*: a classifier reading only status codes would have called
  this a successful fetch of a product page; and the content is **data, not
  instruction** (§19) — it was read, classified, recorded as a fixture, and the
  advertised API was not called.

#### Static-HTTP sufficiency: recommendation A

**Static HTTP is sufficient for initial 3A coverage. A browser fallback is not
yet justified**, and specifically must not be bought on the strength of one
blocked marketplace.

The evidence: three independent sources — one manufacturer and two retailers —
yielded complete raw observations through a plain, free, standard-library GET.
That is enough distinct sources to build 3B and 3C against. The two hard blocks
were `www.serversupply.com` and `www.ebay.com`; browser rendering would not
obviously help with either, because a 403 at the HTTP layer is an access
decision rather than a rendering problem, and defeating it means the
bot-evasion this project does not do. `www.newegg.com` is the one case a
headless browser plausibly *would* fix — it returned 200 and renders its product
data client-side — and one fixable source is not a reason to acquire browser
infrastructure, a dependency, and a deployment surface.

Recorded so a later phase does not have to rediscover it: if browser rendering
is ever justified, the evidence to look for is *client-rendered pages*
(`JS_SHELL_OR_NO_USEFUL_STATIC_DATA`) accumulating across sources, not blocks.
A free self-hosted headless browser would be the first thing to try, behind the
existing `PageFetcher` protocol, which is designed to accept one without
changing anything above it. There is no evidence at all yet for a paid managed
scraping provider.

## 14. LLM-provider boundary

An `LLMProvider` abstraction will sit between the research core and any model
vendor, with the same rules as the search boundary: no vendor names in
business logic, credentials from the server environment, and adapter-edge
conversion into internal types.

Additional constraints specific to LLM use:

* Every LLM-assisted step declares which of the semantic responsibilities in
  §12 it is performing.
* LLM output is treated as a *proposal* subject to deterministic checking,
  not as a result.
* An LLM failure or timeout degrades the run to a partial result. It never
  fabricates one.

Vendor selection for *generic* LLM provider integration is `UNDECIDED`. Model
orchestration across several models is `DEFERRED`.

**A. Existing frozen semantic runtime (FU3A/FU3B).** A production semantic
runtime already exists under `product_intelligence/semantic/`. FU3A defined
the contract, transport, and runtime with a pinned qualified model route
(amax/nemotron-3-super primary, vllm-262k/Qwen3.6-27B-262K fallback,
temperature=0.0, max_tokens=32768). FU3B wired that runtime into the research
execution pipeline for narrowly eligible identity candidates. This is not a
generic `LLMProvider` abstraction — it is a specific, frozen, production
semantic qualification runtime.

**B. Future generic LLM provider abstraction.** The `LLMProvider` boundary
abstraction described above — a generic, replaceable LLM provider interface
analogous to `SearchProvider` — is not yet implemented. It is the planned
boundary for future specification evidence extraction (6C), comparable-product
semantics (7A-7C), and any other LLM-assisted capability beyond the existing
frozen semantic runtime.

Status: `APPROVED / PLANNED` for the generic `LLMProvider` abstraction (B).
generic LLMProvider is not part of 6A or 6B. Earliest specification-extraction
evaluation is 6C, and even there only if recorded evidence demonstrates
deterministic extraction is insufficient. `IMPLEMENTED (FROZEN)` for the
specific semantic runtime (A) under FU3A/FU3B.

## 15. Research-run lifecycle

A research attempt is a first-class record with its own identity, so that a
report is durable, addressable, and re-openable. Phase 1A built exactly that
record and nothing more: it persists *that* research was requested and how the
attempt ended. It performs no research.

### 15.1 Where it lives

`product_intelligence/runs/` — a small Django application whose 1A model was
`ResearchRun` (AD-025). 4B added a second model, `PriceIntelligenceSnapshot`,
which persists the price intelligence result as opaque versioned JSON
(AD-050). Later phases added `ExecutionEvidenceRecord` (4C-A) and `AiAssistedReviewCandidate` (HUMAN-REVIEW). All four models live in `runs/` — the persistence package — so that no other layer carries a Django model. The reasoning is the layer table in §5:

* `domain/` is stdlib-only contracts, and a model there would break both the
  rule and the guard test that enforces it;
* `research/` is the caller-independent engine and stays free of persistence,
  so it can be reasoned about and tested without a database;
* `web/` is transport and presentation. A run outlives the request that created
  it and belongs to no caller, so the lifecycle is not the web layer's to own.

The dependency runs one way: `runs` imports `domain`, never the reverse.

### 15.2 What is persisted

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | UUID, primary key | Opaque durable identifier |
| `manufacturer_part_number` | text, may be empty | Canonical MPN from the request |
| `description` | text, may be empty | Canonical description from the request |
| `state` | text, from `ResearchRunState` | Lifecycle state |
| `created_at` | timestamp | When the run was recorded |
| `started_at` | timestamp or absent | When it began |
| `finished_at` | timestamp or absent | When it reached a terminal state |

Both text fields hold exactly what `ResearchRequest` produced — surrounding
whitespace already stripped, interior untouched — and neither carries a length
limit, because the canonical contract imposes none and persistence must not
invent a rule the contract has not agreed to. The description truncation / URL-length policy remains UNDECIDED; 5B did not establish a general truncation policy, where URL length limits actually bite.

A run is always first stored in `CREATED`; the state/timestamp shape of every
stored row is a database constraint (§15.5, AD-030).

There are **no caller fields**: no calling application, no order number, no
customer, no user, no transport metadata, and no provider. A persisted record is
precisely where caller-independence would quietly stop being true — one
"just for audit" column at a time — so a guard test asserts the complete field
list.

A run is created from a `ResearchRequest` and can rebuild one, so later phases
consume the contract rather than the database row.

### 15.2b The 4B snapshot model (PriceIntelligenceSnapshot)

4B added `PriceIntelligenceSnapshot` as the second model in `runs/`. It is a
run one-to-one primary key (AD-050):

| Field | Type | Meaning |
| --- | --- | --- |
| `run` | one-to-one to `ResearchRun` | The owning run (PK = FK; the ResearchRun UUID serves as snapshot identity) |
| `schema_version` | small int, >= 1 | Codec version for the payload |
| `payload` | JSONField | Opaque versioned `PriceAggregationResult` dict |
| `created_at` | timestamp | When the snapshot was persisted |

The `payload` is opaque: `runs/` stores it but does not interpret its
structure. The codec in `research/price_result_codec.py` transforms the
research-layer contract to and from JSON. `runs/` imports no part of
`research/`.

`PriceIntelligenceSnapshot.created_at` is persistence time — it records
when the price result was stored, not when any source was fetched.
4B does NOT establish or persist source retrieval time through
`ListingObservation`. Execution/fetch provenance and any execution-level
retrieval timestamps remain part of 4C's evidence-persistence design.

Cascade delete: deleting the `ResearchRun` deletes its snapshot.

### 15.3 Identity

The primary key is a random (version 4) UUID generated by the application. One
identifier serves both the database and the planned report URL: a second
"public id" alongside a sequential key would buy nothing the UUID does not
already provide, and two identifiers means keeping two things consistent. It is
assigned at construction and never rewritten, so `/research/<id>` stays valid
for the life of the record.

**UUID opacity is not access control.** An unguessable identifier resists
casual enumeration; it authenticates nobody, authorizes nothing, and does not
stop a leaked or shared URL from working for whoever holds it. Report
visibility and authentication remain `UNDECIDED` (§19). Nothing in 1A settled
them.

### 15.4 States and transitions

The vocabulary is the existing `ResearchRunState`; the persisted choices are
*generated* from it, so a second, drifting list of states cannot come into
existence.

| From | May become |
| --- | --- |
| `CREATED` | `RUNNING` |
| `RUNNING` | `COMPLETED`, `PARTIALLY_COMPLETED`, `FAILED` |
| `COMPLETED` | — |
| `PARTIALLY_COMPLETED` | — |
| `FAILED` | — |

`PARTIALLY_COMPLETED` is deliberate: a run that found pricing but no
comparables is a useful, honest result and must be representable.

Terminal means terminal. There is no retry, reopen, or resume — a re-run is a
new run, and inventing reopen semantics now would answer a question no phase
has asked.

One method, `transition_to(target_state, at=None)`, is the supported way to
move. An illegal move raises `InvalidResearchRunTransition` and changes
nothing — not the state, not a timestamp, not the row. Nothing is coerced to a
"closest legal" state, because a caller that believes a run progressed when it
did not is the same fabricated certainty the rest of the system forbids
(AD-009). Assigning `state` on a saved run and calling `save()` raises
`UnsupportedResearchRunStateChange`, so the rule is enforced rather than merely
documented (AD-014).

A run is also created only in `CREATED`: persisting one directly in `RUNNING`
or a terminal state raises `InvalidInitialResearchRunState`, and a run that has
never been stored cannot transition at all. A lifecycle that can be entered
halfway is not a lifecycle (AD-030).

### 15.5 Timestamps

| State | `created_at` | `started_at` | `finished_at` |
| --- | --- | --- | --- |
| `CREATED` | present | absent | absent |
| `RUNNING` | present | present | absent |
| terminal | present | present | present |

`started_at` is written at most once — structurally, because `RUNNING` is
reachable only from `CREATED` and `CREATED` is reachable from nowhere, not
because a guard compensates.

That table is not merely a description of what the application does; it is the
stored shape of every row, enforced by one check constraint,
`research_run_state_matches_timestamps`:

```sql
(finished_at IS NULL     AND started_at IS NULL     AND state = 'CREATED')
OR (finished_at IS NULL     AND started_at IS NOT NULL AND state = 'RUNNING')
OR (finished_at IS NOT NULL AND started_at IS NOT NULL AND state IN
        ('COMPLETED', 'FAILED', 'PARTIALLY_COMPLETED'))
```

One rule rather than several overlapping ones, so there is a single place to
read what a valid row is and no gap between rules to fall through. Because
every branch names a state, it also confines `state` to the five values in the
vocabulary — `choices` is validation, not storage. It replaced the narrower
1A rule "finished implies started", which admitted most invalid shapes; the
two are not kept side by side (AD-030, migration `0002`).

### 15.6 Who guarantees what

The database and the application answer different questions, and neither is
asked to answer the other's:

| | Guarantees | Cannot guarantee |
| --- | --- | --- |
| **Database** | A stored row is structurally self-consistent, for every write that reaches the table | That the row arrived by a legal route |
| **Application** (`transition_to`, `save`) | An allowed transition path was followed, and a run begins in `CREATED` | Anything about writes that never call it |

A check constraint sees one row, not the sequence of rows that preceded it, so
no constraint can prove a `COMPLETED` row was ever `RUNNING`. Proving that
needs triggers or a history table, and both are deliberately out of scope
(AD-028).

The consequence is stated rather than left to be discovered: **`QuerySet.update()`
and raw SQL bypass the application entirely**, so a direct write can move a run
along a route the transition table forbids. What such a write cannot do is
leave a structurally impossible row behind. Closing the provenance gap
completely is not 1A work; knowing exactly where it sits is, and a test asserts
both halves.

Time enters at the application layer, from Django's timezone utilities, and
never inside the domain (AD-015). `transition_to` accepts the moment
explicitly, which is what keeps the tests deterministic without freezing a
global clock.

No event or history table exists. Three timestamps audit the only lifecycle
there is, and a per-transition log is not built on speculation (8B is where
research history belongs). `FAILED` likewise carries no failure detail: it is a
state, not a stack trace, and exception persistence waits for a phase that
actually produces failures worth recording.

### 15.7 Known limitation: transitions are not atomic across processes

`transition_to` reads the state on the in-memory instance, checks it against the
table, and writes. Two processes holding the same run could both observe
`RUNNING`, both consider a terminal move legal, and both write — last write
wins, silently.

This is recorded rather than papered over, and it is not a live risk today:
as of 4C-B, execution orchestration exists but there is no background processing,
no queue, and no worker, so no second writer exists for a single run. The honest
fix — a conditional update, row locking, or both — belongs to the phase that
first introduces a concurrent writer and can test it. Adding locking now would
guard against a scenario the system cannot yet produce.

Status: `IMPLEMENTED` (1A) for the record, its identity, its state machine, its
timestamps, and its migration; (1B) for the report at `/research/<id>`, which
reads a run and renders it; (4C-B) for the execution orchestration layer
that moves a run from CREATED through the full pipeline to COMPLETED or FAILED;
and (4C-C) for web execution wiring so the web form triggers execution
synchronously. The report view is read-only (GET only): it starts nothing,
transitions nothing, and writes no timestamp. Review actions (confirm/reject/undo)
are POST endpoints handled by the runs-owned review service. The web form
creates a `CREATED` run, calls `execute_research_run()`, and redirects to the
report.

## 16. Price-intelligence direction

Planned pipeline, all deterministic:

1. **Listing extraction** (3A) — fetch a candidate URL safely and extract raw
   listing observations from what it publishes (§13.6, §16.1). `IMPLEMENTED`.
2. **Normalization** (3B) — price, currency, condition, availability, seller
   (§16.2). `IMPLEMENTED`. Quantity, pack size, and unit price remain
   unimplemented: no recorded fixture publishes raw evidence for them (§16.2).
3. **Match and reject** (3C) — classify each listing with an
   `IdentityMatchType`, using the deterministic part-number comparison from
   §12.1 for the exact and normalized cases; record every rejection with a
   reason. Partial-overlap classification is 3C's own work — 2A does not
   attempt it.
4. **Aggregation** (4A) — count, low, median, high, and an observed
   low/high market range (when count >= 3), computed from accepted
   listings only.
5. **Orchestration** (4C) — coordinate one `ResearchRun` end-to-end: query
   generation, candidate selection, search invocation, page fetching,
   extraction, normalization, matching, aggregation, result persistence,
   lifecycle transitions, failure semantics, and duplicate paid-call
   protection. `IMPLEMENTED` (4C-B). Web form wiring `IMPLEMENTED` (4C-C).
6. **Report** (4B) — persist the `PriceAggregationResult` as a
   `PriceIntelligenceSnapshot` and present the numbers together with the
   listings and the rejections that produced them. `IMPLEMENTED`.

Rules:

* Only accepted, part-number-level matches contribute to a price conclusion
  unless a documented rule says otherwise.
* A small sample yields a low confidence and says so; it does not yield a
  narrow-looking range.
* Zero accepted listings yields `UNKNOWN`, never an estimate.
* Every displayed number is reproducible from the retained evidence.

Which aggregate constitutes "market price" remains `UNDECIDED` — no global
market-price selection or cross-bucket policy exists. Outlier handling is
settled: 4A has no automatic outlier removal; extreme but accepted prices
expand the observed low/high. A more advanced outlier policy remains deferred.

Isolated deterministic primitives through 4A are implemented and answer
steps 1 through 4. Aggregation computes bucket-level observed statistics:
count, low, median, high, and (when count >= 3) market range, per
exact currency and known condition. No automatic outlier removal exists,
and no global market-price is selected. The execution orchestration that
connects these steps, persists the result, and transitions the run lifecycle
is 4C (AD-051). The read-only web report that presents a persisted result
is 4B (AD-050) and is now implemented.

Binding constraints on the phases above, recorded in 2B so each phase starts
with them rather than rediscovering them:

**3A — extraction may be source-specific, business rules may not.** Generic
extraction over search results will not be enough for every source. Once real
recorded fixtures (§13.3) *show* that, 3A may add narrowly scoped
source-specific extraction strategies alongside the generic path. They stay
outside the domain and outside business rules: a strategy knows how one site
writes a price, and nothing else. None of it may be written before fixtures
justify it. A price hint from a provider (§13.1) is an observation and not an
extraction result — the two must not be conflated.

*Outcome (3A):* **no source-specific strategy was written.** No recorded fixture
justified one — the page that defeated generic JSON-LD was covered by adding a
generic *meta* path, which serves any page using that convention rather than one
site, and the pages that yielded nothing publish no static product data that any
per-source selector could reach. The permission stands unused and the bar is
unchanged: a real fixture first, then a strategy (§16.1).

**3B — normalization is not conversion.** 3B explicitly normalizes price,
currency representation, condition, availability, and seller. "Normalize
currency" means recording that an observation is in EUR in a consistent form;
it is **not** converting EUR to USD. No implicit FX conversion happens
anywhere, in 3B or later: a rate is a market observation of its own, with its
own source and its own retrieval time, and silently applying one would
manufacture a number no evidence supports.

*Outcome (3B):* implemented as described (§16.2), with one narrowing found
during the phase rather than assumed going in. Quantity, pack size, and unit
price were **not** normalized: no recorded 3A fixture publishes raw evidence
whose semantics mean "this offer sells N units for this price" — inventory
counts, minimum-order quantities, and capacity figures are not pack size, and
none of the five fixtures publishes anything else in that shape either.
`ListingObservation` was not speculatively extended to carry fields nothing
produces, and no quantity is guessed from a title. The absence is recorded as
a finding, not hidden as an oversight (§16.2).

**4A — aggregation requires demonstrable comparability.** An aggregate over
observations that are not comparable is a wrong number with a confident
presentation. At minimum:

* mixed currencies may not silently share one aggregate;
* a multi-pack total price may not be compared with a single-unit price without
  unit normalization;
* new, used, refurbished, and unknown-condition offers may not be blindly mixed
  into one market band.

The same rule governs classes of evidence: internal or distributor pricing and
public market pricing are different observations of different things and do not
automatically belong in one aggregate (§13.4).

4A is IMPLEMENTED; §16.4 records the implementation.

### 16.1 What 3A implemented

The first step of the pipeline, and only the first step: **a real public URL
becomes raw listing observations**, with the page preserved in between.

```text
recorded search fixture  ->  HttpPageFetcher  ->  FetchedPage
                                                     |
                                                     v
                                        extract_listing_observations()
                                                     |
                                                     v
                                        ListingObservation, ...
```

The fetch half is §13.6. This section is the extraction half, which lives in the
research core: `product_intelligence/research/listings.py` (the contract) and
`product_intelligence/research/extraction.py` (the extractor).

**The two halves do not import each other.** `extract_listing_observations`
takes a document *string* and a `source_url`, not a `FetchedPage`. The research
core therefore stays free of the provider layer exactly as the 2A guards
require, opens no socket, and can be exercised with a string literal; the
fetcher knows nothing about listings. They meet only in code that holds both —
today, one manual script.

#### The raw contract

`ListingObservation` is frozen, and every field except `source_url` and
`extraction_method` is optional **raw text**:

| Field | What it is |
| --- | --- |
| `source_url` | Where the observation came from — required |
| `extraction_method` | `JSON_LD` or `META`, provenance only |
| `product_title` | As published |
| `manufacturer_part_number_text` | The MPN *field* a page published, verbatim |
| `sku_text` | The SKU field, verbatim |
| `brand_text` | Brand name, from a string or a nested `name` |
| `price_text` | Characters a page published in a price position |
| `currency_text` | As published — never inferred |
| `availability_text` | As published — no vocabulary |
| `condition_text` | As published — no vocabulary |
| `seller_text` | As published |
| `offer_url_text` | A URL the offer itself published, if any |
| `raw_reference` | The structured node, preserved opaquely (AD-040) |

A test asserts the exact field list. There is **no numeric price field**, and
that absence is the safeguard — the same argument that kept one off
`SearchResult` in 2B (AD-039). There is also no accepted/rejected flag, no
rejection reason, no score, and no confidence: 3C decides, with a reason.

`offer_url_text` is present because a page can price several variants at
several addresses; without it, two observations from one page are
indistinguishable in their traceability. Fields the contract deliberately does
*not* carry — a GTIN, a category, a description, a price-valid-until date — all
survive inside `raw_reference`, which is how the contract stays small without
discarding evidence.

`ExtractionMethod` has exactly two members because two mechanisms exist. A
third, for a narrowly scoped per-source strategy, is described below and is
deliberately **not declared**: a vocabulary member nothing produces is a
placeholder for unbuilt behaviour. Provenance is also not trustworthiness — a
JSON-LD price is still one page's claim, and the manufacturer fixture proves it
by publishing `undefined` in exactly that position.

#### What the extractor reads

**JSON-LD first.** `application/ld+json` blocks are located with an
`HTMLParser` rather than a regular expression — a regular expression over HTML
gets the easy cases right and then mis-slices a page with a `</script>` inside a
string literal. `schema.org` `Product` nodes are found through the three real
shapes (a bare object, a top-level list, an `@graph` wrapper), and their
`Offer` / `AggregateOffer` children are mapped.

**Flat meta second, and only when JSON-LD produced nothing.** The
`name="price"` / `mpn` / `sku` / `brand` / `availability` family and the
OpenGraph `og:price:amount` / `og:price:currency` pair. Both were added against
real pages that publish them, not in anticipation.

**Never arbitrary rendered text, and never may be.** There is no scan of
visible HTML for currency-shaped substrings. The recorded storefront fixture
contains fourteen distinct dollar amounts: a free-shipping threshold, financing
plan bounds, a per-instalment amount (`price_per_term: $527.92`), four
recommended products in *markup identical* to the product's own price element,
and — somewhere among them — the real price. A first-match rule, a
lowest-match rule, and a largest-match rule each return a wrong number from that
page with complete confidence. The same reasoning already excluded snippet
prices in 2C: the recorded search response carries
`"$2,135.00 $2,700.00 You Save: $565.00"` and `"$2,145.00 As low as $102.98/mo"`,
where a current price, a struck-through list price, a saving, and a monthly
instalment are four different numbers and nothing in the text says which is
which.

**Never a number.** JSON is parsed with `parse_float=str` and `parse_int=str`,
so a price written as the JSON number `1055.85` arrives as the text `"1055.85"`
rather than as a float that has already discarded its representation. A guard
test forbids the extraction module from importing `decimal`, `statistics`, or
`math` at all.

**Never a decision.** No listing is accepted or rejected, no observation is
deduplicated or ranked, and the 2A comparator is **not called** — an extractor
that decided identity would be judging its own evidence. That the raw published
MPN *could* later be handed to the comparator is demonstrated in a test, and
nowhere in the extraction code.

#### Deliberate refusals, each with a real reason

* **An `AggregateOffer` yields no `price_text`.** A low and a high across
  sellers is a range, not this product's price; picking either end would be the
  lowest-wins rule wearing a schema name. The node survives in `raw_reference`.
  If it publishes its own concrete offers, those are read — that is reading, not
  inference.
* **Several offers do not collapse into one.** A page publishing three offers is
  publishing three; collapsing them would silently reduce a count 4A depends on.
* **A `Product` with no offer still yields an observation.** A manufacturer page
  publishing a part number and no price is exactly what a manufacturer page
  should contribute, and dropping it would leave only retailers.
* **Mixed currencies are recorded side by side and never combined.** No rate, no
  conversion, no blending — in this phase or any later one (§16).
* **A malformed JSON-LD block is skipped and its siblings are unaffected.**
  Losing a page's data to someone else's typo would be an outage.
* **A non-`Product` node is ignored rather than guessed at.** The sampled pages
  carry `Organization`, `BreadcrumbList`, `ImageObject`, and `WebAPI` nodes.
* **Traversal is depth- and count-bounded.** Untrusted JSON nests as deeply as
  its author likes.
* **Zero observations is a valid answer**, and it is the right one for the two
  sampled pages that publish nothing readable. A page this extractor cannot read
  is recorded as unreadable, never filled in from a search snippet.

#### No source-specific extractor was added

§16 permits a narrowly scoped per-source strategy *once a real fixture shows the
generic path is insufficient*. No fixture showed that. The one page that
defeated generic JSON-LD (`www.exxactcorp.com`) was fully covered by adding the
generic **meta** path, which serves any page using that convention rather than
one site. The two pages that yielded nothing publish no static product data at
all, which no per-source selector can fix. Writing one anyway would have been
line count without evidence, so the permission stands unused and the option
stays open.

#### Recorded fixtures

Five, under `tests/fixtures/pages/`, each derived from one live fetch and
documented in that directory's README with its source, date, outcome, what was
retained, and what was removed. Four are **reduced**: the live documents run
from 198 KB to 850 KB and are almost entirely navigation, styling, scripts, and
marketing copy. Each reduction was verified by running the extractor over the
full document and over the reduced fixture and confirming the observations are
identical — 1.85 MB of real pages became 14 KB of test evidence with no change
in behaviour. The fifth is kept in full because it is 1.9 KB and reducing it
would remove the point.

Synthetic edge cases live in a separate file, written inline and labelled, so a
recording and a fake can never be confused (AD-041).

#### What 3A explicitly did not do

* **No normalization (3B).** No `Decimal`, no currency vocabulary, no quantity
  or pack-size parsing, no unit price, no condition or availability taxonomy, no
  shipping arithmetic, no seller normalization, and no FX of any kind.
* **No matching or rejection (3C).** No listing is compared to a request,
  accepted, or rejected, and no rejection reason is recorded.
* **No aggregation (4A).** No count, low, median, high, or range. **No market
  price is computed anywhere.**
* **No integration (at 3A).** `runs/` and `web/` imported no part of `providers/` or of
  the extraction core. A submitted run was `CREATED` and the report page
  stated research execution was not connected. *(4C-B later implemented backend
  orchestration; 4C-C later connected the web form to the executor.)*
* **No caching, no LLM, no Google Shopping, and no search call.**

Status: `IMPLEMENTED` (3A) for safe static page fetching, deterministic raw
listing extraction, and the recorded real-page fixtures. `IMPLEMENTED` (3B) for
deterministic listing normalization, described in full below. **No market
price works, and none is claimed.**

### 16.2 What 3B implemented

The second step of the pipeline, and only the second: **one raw
`ListingObservation`'s commercial attributes become a deterministic,
comparable representation — or a recorded reason they could not.**

```text
ListingObservation  ->  normalize_listing_observation()  ->  NormalizedListingObservation
```

The contract and the function both live in the research core:
`product_intelligence/research/normalization.py`. Like extraction (3A), it
takes the 3A contract directly rather than a `FetchedPage`, imports nothing
from `providers/`, and performs no I/O — the same guard tests that scan every
file under `research/` for stdlib-only imports, no network or filesystem
access, and no persistence/provider/benchmark import cover this module by
construction, and were extended with 3B-specific guards proving `decimal` is
used here and nowhere else in the core (`tests/research/
test_listing_normalization_boundaries.py`).

#### The normalized contract

`NormalizedListingObservation` is frozen and carries:

| Field | What it is |
| --- | --- |
| `observation` | The exact raw `ListingObservation` this was built from — a reference, never a copy |
| `price_amount` | `Decimal \| None` |
| `currency_code` | `str \| None` — an ISO-style three-letter code, never converted |
| `availability` | `NormalizedAvailability` — a small controlled vocabulary, `UNKNOWN` included |
| `condition` | `NormalizedCondition` — a small controlled vocabulary, `UNKNOWN` included |
| `seller_name` | `str \| None` — whitespace-normalized only |
| `normalization_issues` | `tuple[NormalizationIssue, ...]` |

A reviewer can always get from a normalized field back to the raw text that
produced it, including when that raw text produced nothing:
`normalized.price_amount` may be `None` while `normalized.observation
.price_text` is `"undefined"`, and `normalization_issues` explains the gap.
There is no `accepted`, `rejected`, `valid_listing`, `identity_match`,
`confidence`, `should_use_for_price`, or `aggregate_eligible` field, and no
`min`/`max`/`median`/`average`/`estimate` — a test asserts the exact field
list is free of every one of them. 3B decides nothing about whether an
observation belongs to the requested product, and computes no statistic over
more than one. The constructor carries one narrow invariant beyond type
checks: a non-`None` `currency_code` must be one of the codes this module's
own currency logic can produce — a value this module could not itself have
normalized to (a lowercase code, an unmapped symbol) is a caller defect, not
a state the type should be able to represent silently.

`NormalizationIssue` (`field`, `code`, `raw_value`, `reason`) explains one
field's failure to normalize, never the listing's. Its vocabulary,
`NormalizationIssueCode`, has exactly six members —
`INVALID_PRICE`, `AMBIGUOUS_PRICE`, `UNRECOGNIZED_CURRENCY`,
`CONFLICTING_CURRENCY`, `UNRECOGNIZED_AVAILABILITY`,
`UNRECOGNIZED_CONDITION` — because those are the six kinds of abstention this
module actually produces. `CONFLICTING_CURRENCY` covers the one case where two
*present* pieces of evidence — a currency embedded in `price_text` and a
separately published `currency_text` — disagree, distinct from
`UNRECOGNIZED_CURRENCY`'s single unmapped value. `INVALID_QUANTITY`,
`INVALID_PACK_SIZE`, and `UNIT_PRICE_NOT_COMPUTABLE` are deliberately absent:
nothing in this module computes a quantity, a pack size, or a unit price
(below), and a vocabulary member nothing produces is a placeholder for
unbuilt behaviour — the same rule `ExtractionMethod` (3A) already established
for its own vocabulary.

#### Price: a conservative, single-amount grammar

Raw `price_text` becomes a `Decimal` only when it names one unambiguous
amount, optionally wrapped by a currency symbol (`$ € £ ¥`) or a known
three-letter code (`EUR 1055.85`), with comma-grouping accepted **only** in
exact groups of three digits:

```text
1055.85       valid  ->  Decimal("1055.85")
1300.53       valid  ->  Decimal("1300.53")
1,055.85      valid  ->  Decimal("1055.85")
10,055.85     valid  ->  Decimal("10055.85")
$1,055.85     valid  ->  Decimal("1055.85")   (symbol stripped to locate the amount)
EUR 1055.85   valid  ->  Decimal("1055.85"), embedded currency EUR
1055.85 EUR   valid  ->  Decimal("1055.85"), embedded currency EUR
```

Everything else abstains rather than guessing, classified into one of two
issue codes: `AMBIGUOUS_PRICE` when the text names a range, a discount, or a
recurring payment (`"from $399"`, `"$399 - $449"`, `"$33/mo"`, `"You save
$565"`, `"20% OFF"`) — checked by a small set of marker phrases and by
counting how many amount-shaped tokens the text contains — and
`INVALID_PRICE` otherwise (`"undefined"`, `"N/A"`, `"Call for price"`,
`"1.055,85"`, `"1,00,055"`). Neither a US-style nor a European-style reading
is ever guessed at: a period used as a thousands separator and a grouping
that is not exactly three digits both fail to parse rather than being
silently reinterpreted, and `"undefined"` becomes `None` plus a recorded
issue, never `Decimal("0")`. Money is `Decimal` throughout; a guard test
parses the module's own AST and asserts it never calls `float(...)`.

A currency decoration may appear on **one side only**. Text decorated on both
sides (`"EUR 100 USD"`, `"$100 EUR"`) also classifies `AMBIGUOUS_PRICE` —
`price_amount` stays `None` — whether or not the two decorations happen to
agree, because accepting it would mean either picking a side or inferring an
agreement the text does not structurally establish.

#### Currency: conservative mapping, reconciled evidence, explicitly no FX

A small fixed set of ISO-style codes (`USD`, `EUR`, `GBP`, and sixteen
others actually exercised by tests) normalizes case-insensitively to its
uppercase form; `€` and `£` map to `EUR`/`GBP` because each names one
currency unambiguously. **`$` and `¥` are never mapped** — both are shared by
several live currencies, and mapping either would be exactly the inference
the phase instructions forbid, embedded in `price_text` or published
separately. A price and its currency normalize independently: `price_amount`
can be set with `currency_code` absent (a real 3A fixture case — no currency
published anywhere on the page), and either can be `None` while the other is
not.

Independent does not mean **contradictory evidence is silently ignored**. A
single-sided currency decoration inside `price_text` is real evidence and is
reconciled against `currency_text`: if only one source names a currency, it is
used; if both name the same one, it is used; if they name *different*
currencies (`price_text="EUR 100"`, `currency_text="USD"`), neither is chosen
— `currency_code` stays `None` and a `CONFLICTING_CURRENCY` issue records the
disagreement, and `price_amount` still normalizes, because the amount and its
comparability are separate questions. No conversion rate, live or hardcoded,
exists anywhere in this module; two observations in different currencies stay
two observations in different currencies; nothing compares, sorts, or picks a
minimum or maximum between them.

#### Availability and condition: small vocabularies, `UNKNOWN` on anything unmapped

`NormalizedAvailability` (`IN_STOCK`, `OUT_OF_STOCK`, `PREORDER`,
`BACKORDER`, `LIMITED`, `DISCONTINUED`, `UNKNOWN`) and `NormalizedCondition`
(`NEW`, `USED`, `REFURBISHED`, `DAMAGED`, `UNKNOWN`) map the `schema.org`
enumeration values (with or without the `http(s)://schema.org/` prefix) and a
small set of conservative plain-text spellings. Both maps deliberately
**exclude** `"true"` / `"false"` and prose like `"open box"` or `"like new"`:
a real 3A fixture publishes `availability_text="false"`, which is no
`schema.org` term and is not evidence of any particular stock state, and
guessing it into `OUT_OF_STOCK` would be exactly the fabricated certainty
this phase exists to avoid. Unmapped text produces `UNKNOWN` plus a recorded
`UNRECOGNIZED_AVAILABILITY` / `UNRECOGNIZED_CONDITION` issue; text absent
from the raw observation produces `UNKNOWN` with **no** issue, because
nothing was published to fail to normalize.

#### Seller: representation cleanup only, never entity resolution

Surrounding whitespace is removed and an internal whitespace run collapses to
one space. Nothing else changes — no case folding, no punctuation removal,
and no decision that `"Amazon.com"` and `"Amazon"` name one seller. Deciding
that is entity resolution, which this phase does not attempt.

#### Quantity, pack size, and unit price: an evidence gap, not an oversight

The roadmap describes 3B eventually normalizing quantity, pack size, and unit
price. An audit of every field in every one of the five recorded 3A fixtures
(`tests/fixtures/pages/`) found no structured field on any of them whose
semantics mean "this offer sells N units for this price" — no inventory
count, minimum-order quantity, or capacity figure (`"3.84TB"`) is pack size,
and `ListingObservation` itself carries no raw `quantity_text` or
`pack_size_text` field for a normalizer to read. Per the phase instructions,
that absence is not solved by guessing: `ListingObservation` was **not**
speculatively extended, no quantity is inferred from a product title, and
`NormalizedListingObservation` carries no `quantity`, `pack_size`, or
`unit_price` field. The finding — not the guess — is what 3B contributes on
this point, and it is 3C or a later phase's to revisit if a fixture ever
shows the evidence.

#### What 3B explicitly did not do

* **No identity comparison.** The published MPN and SKU fields are untouched
  — not normalized, not stripped of a prefix, not compared. `identity.py` is
  not imported (§24 of the phase instructions; a guard test asserts it).
* **No listing acceptance or rejection (3C).** No `accepted` field, no
  rejection reason, no match type, no score. A normalized price does not
  imply a valid listing.
* **No aggregation (4A).** No count, low, median, high, range, or estimate,
  and no cross-currency comparison of any kind.
* **No integration (at the end of 3B).** `runs/` and `web/` imported no part of
  `research`'s new module — the existing guard that checks the whole
  `product_intelligence.research` namespace already covered it. At the end of
  3B, a submitted run was still `CREATED`. *(4C-B later implemented backend
  orchestration; 4C-C later connected the web form to the executor.)*
* **No quantity, pack size, or unit price** — see above.
* **No live call of any kind.** Every test runs against the same recorded 3A
  fixtures or inline synthetic text; the normal `pytest` run makes zero
  network requests, exactly as before.

Status: `IMPLEMENTED` (3B) for deterministic price, currency, availability,
condition, and seller normalization, and for the quantity/pack-size evidence
audit. 3C (next) accepts or rejects listing identity. No aggregation or
market price exists yet.

### 16.3 What 3C implemented

The third step of the pipeline, and only the third: **each normalised listing
is classified against the requested part number, and a decision is recorded**.

```text
ResearchRequest  +  NormalizedListingObservation
        ↓
  evidence detection + deterministic MPN comparison
        ↓
  ACCEPTED / REJECTED / UNDECIDED  +  match type  +  reason
```

The contract and the function live in the research core:
`product_intelligence/research/matching.py`.

#### `ListingIdentityAssessment`

Frozen, auditable dataclass carrying:

* `normalized_listing` — the exact `NormalizedListingObservation` (which itself
  carries the raw `ListingObservation`).
* `requested_part_number` — the MPN the request was looking for.
* `candidate_part_number_raw` — the raw candidate identifier from the listing.
* `candidate_part_number_compared` — the candidate text after any wrapper
  cleanup (may differ from raw).
* `candidate_evidence_source` — `EXPLICIT_MPN_FIELD`, `SKU_FIELD`,
  `TITLE_TEXT`, or `NONE`.
* `match_type` — `EXACT`, `NORMALIZED_EXACT`, `PARTIAL`, or `UNKNOWN`.
* `decision` — `ACCEPTED`, `REJECTED`, or `UNDECIDED`.
* `rejection_reason` — `NO_REQUESTED_MPN`, `NO_EXPLICIT_MPN_EVIDENCE`,
  `MPN_MISMATCH`, or `PARTIAL_MPN_ONLY` (always present for `REJECTED` /
  `UNDECIDED`; always `None` for `ACCEPTED`).

#### Constructor invariants

The dataclass carries a `__post_init__` that enforces the 3C state invariants
on *any* construction, not just the builder:

* `ACCEPTED` requires `EXPLICIT_MPN_FIELD` evidence, `EXACT` or
  `NORMALIZED_EXACT` match type, and no rejection reason.
* `REJECTED` requires a non-`None` rejection reason.
* `UNDECIDED` requires `UNKNOWN` match type and `NO_REQUESTED_MPN` reason.
* `PARTIAL` match type must always pair with `REJECTED` decision and
  `PARTIAL_MPN_ONLY` reason.

Impossible combinations raise `ValueError` at construction. No override
framework exists.

#### Acceptance policy

A listing is `ACCEPTED` **only** when:

1. An explicit manufacturer-part-number field exists on the listing.
2. After narrow `mpn:` wrapper cleanup, the existing 2A comparator returns
   `EXACT` or `NORMALIZED_EXACT`.

No other evidence source — SKU, title text, URL — automatically establishes
identity. Unknown beats fabricated certainty.

#### Narrow `mpn:` wrapper cleanup

One recorded fixture (`exxactcorp_pm9a3_mz_ql23t800.html`) publishes its MPN as
`"mpn:MZ-QL23T800"`. The literal `mpn:` prefix is a field-label wrapper, not
part of the identifier. A narrow cleanup strips this prefix (case-insensitively)
from an explicit MPN field only — never from a SKU, never from title text, never
generalized to arbitrary `key:` stripping. The 2A normalizer is unchanged.

#### Empty / structure-only explicit MPN

When the explicit MPN field carries no part-number content after cleanup
(e.g. `"mpn:"` yielding `""`, or a structure-only value like `"---"`), the
candidate is classified as `UNKNOWN` with `REJECTED` /
`NO_EXPLICIT_MPN_EVIDENCE` — not `MPN_MISMATCH`, because there is no
different candidate MPN to mismatch against.

#### SKU and title text

SKU field (`REJECTED` with `NO_EXPLICIT_MPN_EVIDENCE`) and title text
(`REJECTED` with `NO_EXPLICIT_MPN_EVIDENCE`) are recorded for auditability but
never produce `ACCEPTED`. Even if a SKU equals the requested MPN
character-for-character, it stays rejected — the two are semantically distinct
fields.

#### PARTIAL boundary rule

When the requested MPN and the candidate MPN are not `EXACT` or
`NORMALIZED_EXACT` but one is a strict prefix of the other at a preserved
identifier boundary (`-`, `_`, `/`, `.`) — e.g. `MTFDKCC3T8TFR` vs
`MTFDKCC3T8TFR-1BC1ZABYY` — the match type is `PARTIAL` and the decision is
`REJECTED` with `PARTIAL_MPN_ONLY`. A mid-alphanumeric-token prefix
(`ABC123` vs `ABC1234`) is not classified as partial; it stays `UNKNOWN`.
PARTIAL is explicitly rejected — it is not price-eligible identity evidence.

#### Description-only request

When the request carries no MPN, the decision is `UNDECIDED` with
`NO_REQUESTED_MPN` — not `REJECTED`, because there is nothing to reject
against.

#### Rejected evidence remains reachable

Every assessment holds the full `NormalizedListingObservation`, which holds the
raw `ListingObservation`. A reviewer can trace the raw MPN text, the compared
text, the evidence source, the match type, the decision, and the rejection
reason back through the full chain to the raw page HTML.

#### Commercial normalization issues do not decide identity

Price, currency, availability, condition, and seller issues are not identity
reasons. `IdentityRejectionReason` carries no `BAD_PRICE`, `WRONG_CURRENCY`,
or `UNRECOGNIZED_CONDITION` member.

#### What 3C did not do

* **No LLM call.** All decisions are deterministic string comparisons against
  the existing 2A comparator. No model, no prompt, no embedding.
* **No persistence.** No model, no migration. The assessment is a pure function
  result.
* **No orchestration (at the end of 3C).** No search, no fetch, no extraction,
  no normalization, no run transition. It takes values it is handed. *(4C-B
  later implemented backend orchestration wiring 3C into the pipeline;
  4C-C later connected the web form to the executor.)*
* **No aggregation (4A).** No count, low, median, high, or range.
* **No integration (at the end of 3C).** `runs/` and `web/` import no part of
  `providers/` or of the matching core. A submitted run was still `CREATED`.
* **No description semantics.** The description field is carried but never
  read. 6A itself does not interpret request descriptions. Any future
description/category/comparable semantic interpretation belongs to a later
explicitly approved phase.
* **No manufacturer trust rules.** No per-manufacturer normalization profiles.
* **No fuzzy matching, edit distance, or character-confusion tables.**
  `O`/`0` and `I`/`l`/`1` are never interchanged.

Status: `IMPLEMENTED` (3C) for deterministic MPN matching and listing rejection
against the five recorded real-page fixtures plus synthetic and adversarial edge
cases. `IMPLEMENTED` (4A) for isolated deterministic price aggregation.
`IMPLEMENTED` (4B) for price-result persistence via `PriceIntelligenceSnapshot`
and the read-only web report that presents the full result: buckets, contributing
evidence, and excluded listings. `IMPLEMENTED` (4C-B) for backend orchestration:
the `execution/` package connects search through extraction, normalization,
matching, and aggregation with atomic final publication. **4C-C is IMPLEMENTED
(frozen):** the web form creates a `CREATED` run, triggers execution via
`execute_research_run()`, and redirects to the report with the full result.

### 16.4 What 4A implemented

4A added `product_intelligence/research/aggregation.py`: the deterministic
price aggregation over identity-accepted listings, together with its canonical
contracts and regression test suite.

**Input**: a `ResearchRequest` and a tuple of `ListingIdentityAssessment`
objects produced by 3C.

**Output**: a single `PriceAggregationResult` containing zero or more
`PriceAggregateBucket` objects, zero or more `PriceAggregationExclusion`
objects, and a `VerificationStatus`.

**What aggregation is**: Given N assessed listings, determine which ones
belong to the same comparable price pool and compute statistics over that pool.
Not price intelligence, not market analysis, not recommendation — just
deterministic arithmetic over a validated, auditable, frozen input.

**What aggregation is not**: market intelligence, price recommendation, buyer
advice, competitive analysis, price monitoring, or vendor comparison.

*Outcome (4A):* implemented as described below. 4A computes arithmetic over
supplied normalized offer prices — bucket-level count, low, median, high, and
market range — but performs no research, orchestrates no pipeline, and chooses
no global market price. No run transitions — a submitted run is still `CREATED`.
The aggregation function is pure, deterministic, and auditable; every input
appears in exactly one bucket or exclusion.

#### 4A Contracts

`aggregate_listing_prices(request, assessments)` — takes a `ResearchRequest` and
a tuple of `ListingIdentityAssessment` objects. Returns a
`PriceAggregationResult`. Input must be a `tuple` (not a list); a
`ResearchRequest` (not a plain tuple).

`PriceAggregationResult` — immutable container holding:
* `request` — the `ResearchRequest` this aggregation was performed for.
* `assessments` — the input tuple, echoed verbatim.
* `buckets` — zero or more `PriceAggregateBucket` objects, one per distinct
  `(currency_code, condition)` group.
* `exclusions` — zero or more `PriceAggregationExclusion` objects, each
  explaining why one input assessment is not in a bucket.
* `verification_status` — `UNKNOWN` (zero buckets), `VERIFIED` (exactly one
  bucket), `AMBIGUOUS` (more than one bucket).

Every input assessment appears in exactly one bucket or exclusion, enforced
at construction with `Counter` (not `set`) so that multiplicity errors —
the same object appearing twice in output — are caught.

**Request provenance**: every assessment's `requested_part_number` must equal
the result's `request.manufacturer_part_number` exactly.

**Unique bucket keys**: at most one bucket per exact
`(currency_code, condition)` in a result.

`PriceAggregateBucket` — one comparable price group. Fields:
* `currency_code` — non-empty string (e.g. `"USD"`, `"EUR"`).
* `condition` — `NormalizedCondition` (never `UNKNOWN` — unknown condition is
  excluded, not grouped).
* `assessments` — tuple of accepted `ListingIdentityAssessment` objects.
* `count` — `int` (not `bool`) equal to `len(assessments)`.
* `low`, `median`, `high` — `Decimal`, recomputed from assessment prices.
* `market_range_low`, `market_range_high` — both `None` (count < 3) or both
  `Decimal` (count >= 3). Never one-sided.
* `confidence` — `ConfidenceLevel`: `LOW` (count 1-2), `MEDIUM` (count >= 3).

**Type enforcement**: `count` must be `int` (not `bool`); `low`, `median`,
`high` must be `Decimal`; `market_range_low`, `market_range_high` must be
`Decimal` or `None` (paired); `confidence` must be `ConfidenceLevel`.

Statistics are recomputed from `assessments` in `__post_init__` and compared
against supplied values. Mismatch raises `ValueError`.

`PriceAggregationExclusion` — one explanation for a missing assessment.
Fields: `assessment`, `reason` (`PriceAggregationExclusionReason`).

`PriceAggregationExclusionReason` — ordered enum:
1. `IDENTITY_NOT_ACCEPTED` — decision was `REJECTED` or `UNDECIDED`.
2. `NO_NUMERIC_PRICE` — accepted but no parseable `Decimal` price.
3. `NO_COMPARABLE_CURRENCY` — accepted, has price, but no currency.
4. `UNKNOWN_CONDITION` — accepted, has price and currency, but condition is
   `UNKNOWN` (not confidently mapped).

A listing with multiple ineligibilities is excluded for the first matching
reason (precedence order).

* **`DUPLICATE_SUSPECT` is not implemented.** Exact duplicate INPUT VALUES
  (two `ListingIdentityAssessment` objects equal by value) are refused at the
  input boundary with `ValueError`. No broad market-listing deduplication
  exists — genuinely different assessments with the same price, currency, and
  condition are not duplicates because their evidence (source, seller,
  observation) differs.

#### 4A Decision Rules

Eligibility for a bucket (fixed precedence):
1. `IDENTITY_NOT_ACCEPTED` if decision is not `ACCEPTED`.
2. `NO_NUMERIC_PRICE` if accepted but `price_amount` is `None`.
3. `NO_COMPARABLE_CURRENCY` if accepted, has price, but no currency.
4. `UNKNOWN_CONDITION` if accepted, has price and currency, but condition is
   `UNKNOWN`.
5. Eligible — enters the `(currency_code, condition)` bucket.

Exact duplicate input values: two `ListingIdentityAssessment` objects that
compare equal by value (frozen dataclass `__eq__`) raise `ValueError`.
The check is **value-based**, not identity-based. A dataclass with identical
fields from two separate constructor calls is still a duplicate.

No other deduplication exists — genuinely different assessments with the same
price, currency, and condition are both valid evidence.

Median: custom exact Decimal midpoint. For even count N, takes the two middle
values and computes `(v1 + v2) / 2` using Decimal arithmetic. No
`statistics.median` dependency.

Market range: present only when bucket count >= 3, where
`market_range_low == low` and `market_range_high == high`.

Confidence: `LOW` for count 1-2, `MEDIUM` for count >= 3. 4A never produces
`HIGH` or `VERY_HIGH`.

Verification status from bucket count: `UNKNOWN` (0 buckets), `VERIFIED`
(1 bucket), `AMBIGUOUS` (>1 buckets).

#### 4A What stays out

**No FX conversion** — prices in different currencies stay in different
buckets. No currency lookup, no historical rates, no cross-bucket aggregation.

**No outlier removal** — an extreme price (5000 when others are 100, 110) is
retained in its bucket and counted in statistics. It is not trimmed, winsorized,
or flagged.

**No global "market price"** — aggregation produces bucket-level statistics,
never a single number summarizing all comparable prices.

**No unit-price inference** — quantity / pack-size normalization and
unit-price calculation remain deferred pending actual listing evidence and
a separately approved responsibility; they are NOT part of the 6A
product-specification framework. Aggregation operates on the published
price as-is.

**No LLM confidence** — confidence is derived from count, not guessed. No
model, no prompt, no embedding.

**No persistence** — no model, no migration. Aggregation is a pure function.

**No orchestration (at the end of 4A).** No search, no fetch, no extraction,
no normalization, no matching, no run transition. It takes values it is
handed. *(4C-B later implemented backend orchestration; 4C-C later connected
the web form to the executor.)*

**No integration (at the end of 4A).** `runs/` and `web/` import no part
of the aggregation module. A submitted run was still `CREATED`.

**No availability eligibility rule** — 4A does not check normalized
availability or normalization issues. An `UNKNOWN` availability is irrelevant
for price aggregation.

Status: `IMPLEMENTED` (4A) for deterministic price aggregation over
identity-accepted listings.

### 16.5 What 4B implemented

4B implemented price-result persistence and the read-only web report.
No orchestration was added.

**Snapshot model.** `PriceIntelligenceSnapshot` in `runs/`: one-to-one to
`ResearchRun`, storing `schema_version`, opaque versioned JSON `payload`,
and `created_at`. The payload holds the full `PriceAggregationResult` as
versioned JSON. Cascade delete on run deletion.

**V1 codec.** `research/price_result_codec.py`: pure module (stdlib + domain
+ research contracts only, no Django, no I/O). `encode_price_aggregation_result`
produces a JSON-serialisable dict with canonical assessment-index references
(assessments stored once, referenced by index in buckets and exclusions).
`decode_price_aggregation_result` reconstructs all nested contracts through
normal constructors. Schema-version gate rejects unknown versions. Decimal
preserved as strings, enums as explicit strings, strict schema (no extra keys,
no missing keys, no type coercion). Fail-closed decode: all nested constructor
failures — `ResearchRequest`, `ListingObservation`, `NormalizationIssue`,
`NormalizedListingObservation`, `ListingIdentityAssessment`,
`PriceAggregateBucket`, `PriceAggregationExclusion`, and
`PriceAggregationResult` — are wrapped as `PriceResultCodecError`.

**Canonical assessment-index references.** The encoder maps each distinct
assessment VALUE to a canonical integer index. Bucket and exclusion membership
references assessments by index. The decoder resolves indexes back to the
assessment objects. Hash collisions are handled correctly: the mapping uses
assessment objects as dict keys (hash + equality), not `hash(assessment)`.

**Request provenance.** The decoded result's `ResearchRequest` is compared
to the run's request. A mismatch shows the snapshot as unavailable — zero
numbers rendered.

**Read-only GET.** `/research/<uuid>` reads the snapshot, decodes it,
validates provenance, and renders. Multiple GET requests change no state.
No run transitions, no timestamp writes.

**UNKNOWN / VERIFIED / AMBIGUOUS presentation.** The report renders all three
verification statuses. UNKNOWN shows no buckets but shows excluded listings
with their 3C rejection evidence. VERIFIED shows buckets with contributing
evidence and any excluded listings. AMBIGUOUS shows multiple non-comparable
price groups.

**Contributing + excluded evidence.** Each contributing listing shows:
source URL (hyperlinked when safe), product title, seller, normalized price,
condition, evidence source, raw MPN, compared MPN, match type, raw price text.
Each excluded listing shows the same plus: 3C rejection reason, exclusion
reason, identity decision, and match type.

**URL hyperlink validation.** External page URLs are validated before
hyperlinking: absolute `http`/`https` with non-empty hostname, no embedded
credentials, no HTML-breaking characters. Malformed URLs (e.g. bad IPv6)
return False rather than raising. No network request, no URL rewriting.

**Snapshot timestamp is persistence time.** The `created_at` on the snapshot
model records when the price result was stored, not when any source was
fetched. 4B does not persist source retrieval time; execution/fetch
provenance and retrieval timestamps are part of 4C's evidence-persistence design.

**No orchestration (at the end of 4B).** A submitted run stayed `CREATED`.
Nothing ran automatically. No pipeline connected search through extraction,
normalization, matching, and aggregation. *(4C-B later implemented backend
orchestration; 4C-C later connected the web form to the executor.)*

## 17. Comparable-product direction

Planned after pricing, because comparison depends on identity and
specifications being trustworthy first:

1. **Candidate discovery** (7A) — find plausible alternatives.
2. **Similarity scoring** (7B) — score against extracted specifications.
3. **Comparison report** (7C) — present candidates with compatibility notes
   and, critically, the important *differences*.

Rules:

* A comparable is never presented as equivalent. Differences are shown as
  prominently as similarities.
* Similarity is explicitly *not* identity — see §10 and `IdentityMatchType`.
* A comparison must state what it could not verify.

The product specification framework (6A), the first category-specific
schema (6B), and specification evidence extraction and resolution (6C)
precede this work. Enterprise SSD is finalized and implemented as the
first 6B category.

Status:
    7A — IMPLEMENTED / APPROVED / FROZEN
    7B — IMPLEMENTED / APPROVED / FROZEN
    7C-A — IMPLEMENTED / APPROVED / FROZEN
    7C-B — IMPLEMENTED / APPROVED / FROZEN
    7C-C — IMPLEMENTED / APPROVED / FROZEN

## 18. Caching / freshness direction

Different classes of information decay at different rates:

| Information | Freshness window |
| --- | --- |
| Market prices | short-lived |
| Comparable products | medium-lived |
| Product specifications | longer-lived |

Rules for whenever this is built (8A):

* Cache policy belongs to the core, keyed on the canonical request. It is
  never coupled to a calling system, and no client dictates freshness.
* A user must be able to force a refresh.
* A report must show how old its evidence is; stale data presented as current
  is a correctness bug.

### 18.1 Paid-call protection is a different problem from caching

8A is not moved and no new caching phase is invented. What is clarified here is
that two distinct concerns have been getting one name (AD-041's sibling concern,
recorded in 2B):

| Concern | What it is | When |
| --- | --- | --- |
| Duplicate paid-call protection | Not paying twice for effectively the same immediate research operation | With the metered provider that creates the exposure (2C, if the selected provider is paid per request) |
| General caching (8A) | Price / specification / comparable freshness windows, explicit refresh, invalidation policy across information classes | 8A |

The first is narrow and operational: one research operation should not issue the
same external request twice because a page was reloaded or a step retried. It is
**not** permission to introduce Redis, Celery, a cache platform, or a freshness
policy — all of which remain `DEFERRED` per §23. The second is a design problem
about how long an answer stays true, and it needs the answers to exist first.

**Historical note:** At the end of 2C, neither caching nor paid-call protection
was implemented. 2C integrated Serper, which is metered and paid
per request, but wired it into nothing at that time: `search()` was only
ever called from an explicit manual script or from tests, so no call happened
as a side effect of ordinary application use.

Status: **As of 4C-B, duplicate paid-call protection IS IMPLEMENTED.**
Atomic `claim_execution` ensures at most one paid search call per ResearchRun.
A new ResearchRun created for retry cannot share evidence or snapshot with any
prior run. General caching/freshness remains `DEFERRED` to 8A.

8A-PRE (Caching & Freshness Architecture Audit) — the selected next
delivery as of the PILOT-RELEASE-2 closure — is APPROVED / COMPLETE
(read-only / design-first audit delivered; it authorized no
implementation and no TTL values, and it changed no production code).
The 8A-FX design lineage (8A-FX-DESIGN, 8A-FX-DESIGN-FU1) is APPROVED /
FROZEN as design. The first bounded caching slice, 8A-FX-A1 (Canonical
ECB Observation Cache), is IMPLEMENTED / PENDING FINAL REVIEW: cross-run
reuse of the canonical production ECB daily FX observation set,
acquisition-only, under a proof-instant + Europe/Brussels
weekend-closure freshness policy (no numeric TTL; §26.18, AD-064).
General caching beyond the 8A-FX slice (page/vendor/semantic/search,
negative caching, retention) remains DEFERRED to later 8A decisions.

## 19. Security boundaries

* **Secrets live in the server environment only.** Never in the repository,
  never in a URL, never in a client, never in a desktop configuration file.
* **Clients hold no credentials.** Every launcher is a URL builder.
* **All input from any intake is untrusted**, including input from an
  internal ERP. It is validated and normalized at the boundary before use.
* **Untrusted external content stays data.** Text retrieved from search
  results or web pages is evidence to be analysed, never instructions to be
  followed — this is a live risk once an LLM is involved.
* **Report URLs are not an access-control mechanism.** A run's identifier is a
  random UUID (§15.3), which resists enumeration and does nothing else: it
  authenticates nobody and authorizes nothing. For the current restricted
  internal pilot deployment, the project-lead decision is that people who can
  reach the internal pilot server are currently considered authorized for this
  pilot; PILOT-RELEASE-2 introduces no application authentication, no
  login/session identity, no OAuth, and no per-user authorization. Whether
  reports need authentication, and what visibility they have, remains to be
  settled before any deployment beyond a trusted internal network (8C
  production hardening). Choosing the identifier scheme in 1A did not answer
  that question and must not be read as having answered it.
* **`DEBUG` off and a real `SECRET_KEY`** are required for any deployment.
  The repository default is explicitly development-only.

Authentication and authorization are `DEFERRED`; no phase before 8C assumes
them. **They stop being deferrable at a specific, foreseeable point**, recorded
in 2B so it is not discovered at deployment: the moment a report can expose
internal commercial or vendor pricing (§13.4), report access control becomes a
blocker rather than an open question. Public market pricing shown to an internal
audience is a different exposure from a distributor's negotiated price shown to
whoever holds a URL. Launcher URLs remain URL builders throughout and never
carry provider or authentication secrets (AD-005).

The current security posture has three distinct layers, kept separate in this
documentation so they are not conflated: (1) the current restricted internal
deployment assumption — the pilot server itself has restricted access, and
people who can reach this internal server are currently considered authorized
for this pilot; (2) the existing frozen vendor-price network gate — 4D-C-SEC
`REMOTE_ADDR` / `PI_VENDOR_PRICE_ALLOWED_CIDRS` (unchanged by
PILOT-RELEASE-2); and (3) future broader production-hardening concerns —
full application authentication, login/session identity, OAuth, and
per-user authorization, which remain `DEFERRED` to 8C and are NOT part of
PILOT-RELEASE-2. The report UUID is never access control, and no
session-based authorization is introduced.

**4D-B is the phase that triggers this gate.** Before 4D-B vendor/customer
commercial prices are exposed in the report, deployment MUST verify or
establish trusted-corporate-network / VPN / approved-subnet access restriction.
Full application authentication is NOT required for this documentation — 8C
remains the formal production-hardening/authentication phase. Report UUID is
never access control.

Consequence for the 1B web shell, stated plainly rather than discovered at
deployment time: **anyone who can reach the server can open any report whose
identifier they hold, and can submit a request.** That is acceptable for local
development and a trusted internal network, and it is not acceptable on a public
address. The open question is access control, not the identifier scheme — a
longer UUID would change nothing. CSRF protection is enabled on all POST write endpoints (submission, retry,
human review confirm/reject/undo) and ordinary output escaping is applied to
untrusted intake text.

Status: `APPROVED / PLANNED` for §19 security practices. 4D-C-SEC is
`APPROVED / FROZEN` (SHA 75bfbe3d1b4a8abc12d655cc903298f08e06a8f0,
frozen baseline 4693 collected).

### 4D-C-SEC — Vendor Commercial Price Access Gate (PRODUCT-INTEL.4D-C-SEC)

**APPROVED / FROZEN.** Frozen SHA: 75bfbe3d1b4a8abc12d655cc903298f08e06a8f0.
Frozen test baseline: 4693 collected.

**Intent:** Establish a server-side network access gate before vendor
commercial prices may be rendered in the browser. This protects internal
commercial vendor price visibility. It does not grant identity authority,
pricing authority, or modify any research logic.

**Configuration:**

```
PI_VENDOR_PRICE_ALLOWED_CIDRS
```

Example deployment value (never hardcoded):

```
10.0.0.0/8,192.168.50.0/24,172.16.8.0/21
```

The deployment value belongs in the server environment, not source code.
Absence or blank means **DENY** (fail-closed default).

**Accepted client-address source:**

```
request.META["REMOTE_ADDR"]
```

The following are explicitly NOT trusted:

```
X-Forwarded-For
HTTP_X_FORWARDED_FOR
X-Real-IP
HTTP_X_REAL_IP
Forwarded
query parameters
cookies
Host header
report UUID
arbitrary request headers
```

No proxy-aware client IP handling is implemented. A future deployment that
introduces a reverse proxy and needs forwarded-client-IP processing requires
a separately reviewed trusted-proxy contract (§26.6).

**CIDR semantics:**

- IPv4 and IPv6 supported
- Comma-separated, whitespace tolerated around entries
- Empty entries between commas are ignored safely
- One malformed entry -> entire configuration fails-closed (deny all)

**Decision table:**

| Condition | Result |
|---|---|
| No configured CIDRs | DENY |
| Malformed CIDR config | DENY |
| Missing REMOTE_ADDR | DENY |
| Invalid REMOTE_ADDR | DENY |
| IP outside all networks | DENY |
| IP inside at least one network | ALLOW |

**4D-C browser rendering is gated on this approval.** 4D-C-SEC is now
approved and frozen; PRODUCT-INTEL.4D-C implements the browser rendering
behind this gate. The security branch is server-side and occurs before any
vendor supplemental artifact access: ALLOWED requests use the frozen 4D-C-A
historical replay (complete projection); DENIED requests use a public-only
replay that never reads ResearchSupplementSnapshot. The authorization boolean
may remain in the template context for neutral messaging, but denied context
contains no vendor rows — the boolean is never the row-hiding mechanism.

**Implementation location:** `product_intelligence/web/commercial_access.py`.
Not in `research/`, `providers/`, or `domain/` — this is HTTP request
authorization at the presentation boundary, not research semantics.

Full application authentication is deferred to 8C.

## 20. Testing strategy

Principles:

* **Deterministic by default.** No test depends on the network, on a live
  vendor, or on model output.
* **Contracts are tested at the contract level.** Validation rules that the
  whole system relies on get direct tests.
* **Architecture invariants are tested mechanically, not just documented.**
  `tests/domain/test_domain_boundaries.py` fails if the domain gains a
  non-stdlib import, a calling-system concept, or a vendor name.
  `tests/runs/test_research_run_boundaries.py` fails if a research run gains a
  caller-shaped or provider-shaped column, if the domain or research core gains
  a Django import, or if Django models appear outside `runs/` (the approved
  models are `ResearchRun`, `PriceIntelligenceSnapshot`, `ExecutionEvidenceRecord`,
  and `AiAssistedReviewCandidate`).
  `tests/web/test_web_boundaries.py` fails if an inner layer imports the web
  layer, if the web layer gains a model, a vendor name, a provider import, a
  network client, or a call to `transition_to`. It enforces an explicit
  symbol-level allowlist for research imports (price_result_codec, aggregation,
  matching — specific symbols only) and rejects bare execution package imports,
  execution submodules, and research/identity. `research/identity` is banned
  (research decision logic, not display).
  `tests/research/test_research_identity_boundaries.py` fails if the research
  core gains a non-stdlib import, a persistence / provider / benchmark / web
  import, a network or filesystem module, or a vendor name; if the domain
  imports the research core; or if `runs`, `web`, or `evaluation` wires itself
  to the identity primitive before a phase supplies candidates.
  `tests/providers/test_provider_boundaries.py` fails if a generic boundary
  module (`providers/__init__.py`, `providers/search.py`, and — from 3A —
  `providers/page.py`) gains a non-stdlib import, a vendor name, a
  calling-system concept, a network or configuration module, a model, or a
  third-party dependency; if the provider layer imports persistence, the
  research core, the web layer, or the benchmark; if any inner layer wires
  itself to either boundary; or if the project declares a crawler,
  browser-automation, or managed-scraping dependency — 3A established with a
  plain HTTP client that none is needed, and acquiring one later would answer
  that question by assumption. The vendor-name scan is scoped to the *generic*
  boundary modules, because an adapter is the one place a vendor name belongs.
  Two further 3A guards assert the permitted direction so the network scans
  cannot pass vacuously: `http_page.py` *must* reach the network, and `page.py`
  must not.
  `tests/research/test_research_identity_boundaries.py` additionally fails if
  the 3A extractor imports `decimal`, `statistics`, or `math` — 3A observes text
  and converts nothing — or if `identity.py` acquires a parser it has no reason
  to hold.
* **The browser workflow is tested through the Django test client**, which
  exercises the real URLs, views, forms, templates, and database — no browser
  automation dependency, and nothing mocked between the form and the row. Tests
  cover: web execution (POST creates a run, triggers execution via
  `execute_research_run()`, redirects to report); retry (POST on a failed run
  creates a new run and executes it); Human Review GET/POST behaviour (review
  candidates presented, confirm/reject/undo actions with binding validation);
  Machine Price (deterministic-only buckets) vs Reviewed Price (deterministic
  + human-confirmed); fail-closed snapshot binding (corrupt payload or
  provenance mismatch shows snapshot as unavailable); CSRF protection on all
  POST write endpoints; and the cross-layer authority regression of
  REJECTED -> semantic MATCH -> human CONFIRM. The honest-reporting rules are
  tested as behaviour: that opening a report via GET transitions nothing, and
  that script-like input arrives escaped rather than interpreted.
* **The database is set up without a plugin.** `tests/conftest.py` configures
  Django and creates an in-memory SQLite test database for the session. The
  suite therefore exercises the real migration, stays offline and
  deterministic, and leaves no file behind — and the project keeps its rule
  that a dependency arrives with the phase that needs it.
* **Refusals are tested as hard as happy paths.** For a state machine that is
  most of the value: a lifecycle exercised only along its legal route is
  indistinguishable from an attribute assignment.
* **No placeholder tests for unbuilt behaviour.** A test for search
  behaviour that does not exist is noise.
* **Provider interactions use recorded fixtures, never live calls**, so the
  suite stays offline and deterministic. 2B established the policy (§13.3) with
  synthetic fakes only; 2C added the first real, sanitized recording
  (`tests/fixtures/providers/serper/`) and tests the actual adapter mapping
  against it, offline; 3A added five recorded real pages
  (`tests/fixtures/pages/`) under the same rule. A live call belongs only to an
  explicit, manually run check — `scripts/serper_live_smoke.py` and
  `scripts/page_extract_smoke.py` — never to `pytest`. **The normal suite makes
  zero network requests and consumes zero search credits**, and a guard test
  fails if anything under `tests/` so much as references the manual fetch
  script.
* **The evaluation corpus is validated as data.** Its invariants have direct
  tests, and mutation-style tests break one field at a time to prove the
  validator rejects what it claims to. A validator that only ever sees valid
  data is indistinguishable from one that returns `True`.
* **The corpus is also test input, never a runtime dependency.** From 2A, the
  part-number comparison is exercised against real corpus cases — every verified
  part number against itself, the punctuation variant, the near miss, the
  truncation, the description-only requests, and every identity a case forbids
  as an answer. The loader is imported by those tests, and a guard test asserts
  the research core does not import it.
* **A fetcher is judged by what it declines to open.** The 3A fetcher tests
  run offline — `socket.getaddrinfo` and the opener are both replaced, so the
  suite makes no DNS query and opens no connection — and most of them are
  refusals: loopback, private, link-local, metadata, multicast, reserved, and
  IPv4-mapped destinations; a host resolving to one public *and* one private
  address; a redirect to a private address, to a non-web scheme, or carrying
  credentials; an oversized response; a non-HTML content type; and a redirect
  loop. A safety rule exercised only along its happy path is indistinguishable
  from no rule at all.
* **Extraction is regression-tested against real recorded pages** in
  `tests/fixtures/pages/`, through the real extractor, with synthetic edge cases
  kept in a separate file and labelled (§16.1, AD-041). The negative half is the
  important half: that a page's visible dollar amounts never become a price,
  that a part number in a title or a URL never becomes a published part number,
  that an `AggregateOffer` yields no price, and that a page publishing nothing
  readable yields zero observations rather than a guess.
* **A deterministic primitive is tested hardest on what it must refuse.** Most
  of the 2A suite is negative: near misses, truncations, containment,
  punctuation outside the profile, and — after 2A-FU1 — moved and missing
  structural boundaries. A comparator is only as good as the matches it
  declines, and a widened normalization profile fails those tests first. The
  2A-FU1 defect is covered by tests asserting what a normalized *key* looks
  like, not only which pairs collide: a key assertion fails the moment structure
  starts being discarded again, whereas a collision assertion can pass for the
  wrong reason.

Status: `IMPLEMENTED` for the domain contracts, the evaluation corpus, the run
lifecycle, the web shell, the part-number comparison, the search-provider
boundary, the Serper adapter's offline fixture-based regression tests, the
page-fetch boundary and its fetcher, raw listing extraction against recorded
real pages, deterministic listing normalization, deterministic MPN matching
and listing rejection, and the architecture guards.

## 21. Evaluation strategy

Testing proves the code does what it says. Evaluation proves the *answers*
are good — these are different problems, and research quality needs the
second one.

The corpus lives in `evaluation/`, with its contracts, validation, and loader
in `product_intelligence/evaluation/`. `evaluation/README.md` is the detailed
reference; this section records what binds the rest of the roadmap.

### 21.1 Real versus synthetic

Every case is `REAL_VERIFIED` or `SYNTHETIC`, and the two are kept in separate
files with the distinction enforced by validation.

`REAL_VERIFIED` means the expected identity is backed by a recorded
manufacturer-controlled source: source name, URL, verification note, and
verification date. `SYNTHETIC` means the case was constructed to exercise a
behaviour, and it carries a construction note **instead of** source-shaped
provenance — a fabricated citation is worse than none, because a later reviewer
would trust it.

A case derived from a real part number is still synthetic: a one-character
mutation of a verified part number is an evaluation construction, not a claim
that such a product exists. Wholly fictitious part numbers carry an `EVAL-`
prefix so they cannot be misread as real.

### 21.2 What the corpus records

Truth, never implementation. Expectations may record the expected
manufacturer, canonical part number, product and family text, whether an exact
identity should be resolvable at all, and identities that must **not** be
accepted. They may not record a required search query, provider, prompt,
ranking, similarity threshold, or numeric confidence — those are later phases'
decisions, and a benchmark that pre-decided them would measure obedience rather
than correctness. The broad family label is for human understanding; it is not
a category taxonomy, which remains phase 6 work.

Expected answers use a four-value evaluation vocabulary — `EXACT_IDENTITY`,
`AMBIGUOUS`, `CONFLICT`, `UNKNOWN` — deliberately separate from
`IdentityMatchType`. The runtime enum answers "by what mechanism was this
matched?"; an expectation answers "what class of answer is correct?" Reusing
the runtime enum would smuggle a matching design into the benchmark.

### 21.3 Metrics

Defined now, computed by nothing yet, because no resolver exists to score:

* **identity accuracy** — of the cases where an identity should be resolvable,
  how many resolved to the expected one;
* **false-confidence rate** — how often the system confidently resolves to an
  identity the corpus says is wrong or forbidden. This is the metric that
  matters most; scoring well on accuracy and badly here is worse than answering
  less often;
* **abstention correctness** — whether `AMBIGUOUS` / `CONFLICT` / `UNKNOWN`
  cases are correctly *not* forced into an exact identity;
* **false-exact rate** — how often exactness is claimed where the corpus does
  not support it, independent of whether the chosen product happened to be
  right.

**No pass/fail threshold is set.** Thresholds must be earned empirically once
there is something to measure, and they remain `UNDECIDED` — including the ones
§16 defers to this corpus.

### 21.4 Price evaluation is a snapshot problem

The corpus contains no price, and no expected price will be added to it. A
market price is an observation at a moment, not a property of a product;
freezing one into the benchmark would make it stale within weeks and would fail
a correct implementation for running later.

Price evaluation must instead work against preserved, timestamped listing
snapshots:

```text
recorded listings at time T  ->  deterministic aggregation  ->  expected
aggregate for that snapshot
```

The expectation is then about the arithmetic and the accept/reject decisions
over a fixed set of observations, which stays true, rather than about the
market, which does not. Those snapshots belong with 3A–4A. The same reasoning
is why real cases record no stock status and no lifecycle state.

### 21.5 Change discipline

Evaluation truth must not move when an implementation changes. A change to an
expected answer must state whether (A) the old expectation was factually wrong,
(B) authoritative source information changed, (C) the case definition was
ambiguous, or (D) the product behaviour requirement intentionally changed.

**"The new implementation failed this case" is not a valid reason.** A corpus
edited to match whatever the code now does measures nothing.

### 21.6 Growing the corpus

Five verified identities is a deliberate floor. The intended expansion is real,
representative MPN and description pairs from the company's sales-order
workflow — the actual product lines and the actual abbreviated, inconsistent
descriptions people type, which no invented case reproduces. Those cases must
be curated and verified before becoming benchmark truth, and must carry no
customer names, order numbers, prices, quantities, or other sensitive business
data. None exists yet, and none is invented.

Status: `IMPLEMENTED` for the corpus, its contracts, validation, and loader
(0B). `APPROVED / PLANNED` for every measurement described above: nothing
computes a metric, and no threshold is chosen. 2A used the corpus as *test
input* for the part-number comparison and changed no expected answer; that is
not evaluation, because a comparison primitive with no candidate source resolves
nothing to score.

## 22. Approved phased roadmap

```text
PRODUCT-INTEL.0A   Architecture + domain contracts              IMPLEMENTED
                   0A-FU1 contract correctness cleanup          IMPLEMENTED
PRODUCT-INTEL.0B   Evaluation corpus                            IMPLEMENTED
PRODUCT-INTEL.1A   ResearchRun lifecycle                        IMPLEMENTED
                   1A-FU1 persistence invariant hardening       IMPLEMENTED
PRODUCT-INTEL.1B   Basic standalone web research/report shell   IMPLEMENTED
PRODUCT-INTEL.2A   Deterministic product identity model         IMPLEMENTED
                   2A-FU1 structure-preserving normalization    IMPLEMENTED
PRODUCT-INTEL.2B   Search provider abstraction                  IMPLEMENTED
PRODUCT-INTEL.2C   First real search provider (Serper)          IMPLEMENTED
PRODUCT-INTEL.3A   Market listing extraction                    IMPLEMENTED
PRODUCT-INTEL.3B   Listing normalization                        IMPLEMENTED
PRODUCT-INTEL.3C   MPN matching + rejection                     IMPLEMENTED
PRODUCT-INTEL.4A   Price aggregation                            IMPLEMENTED
PRODUCT-INTEL.4B   Price Intelligence result persistence +
                   read-only web report                         IMPLEMENTED
PRODUCT-INTEL.4C   Research execution orchestration
                   FU3A  Production semantic runtime contract  IMPLEMENTED
                   FU3B  Semantic execution integration       IMPLEMENTED

----- PRICE MVP + SEMANTIC + HUMAN REVIEW -----

PRODUCT-INTEL.5A   Structured external intake API             PLANNED
PRODUCT-INTEL.5B   Visual FoxPro 5 launcher integration       IMPLEMENTED
PRODUCT-INTEL.HUMAN-REVIEW  Human review for AI-assisted matches  IMPLEMENTED
PRODUCT-INTEL.PILOT-RELEASE-1  Internal pilot deployment          DEPLOYED / ACCEPTED

----- PILOT-RELEASE-2 DEPLOYED / ACCEPTED — 8A SERIES IN PROGRESS -----

PRODUCT-INTEL.4D-PRE  Preferred Source Feasibility Audit         APPROVED / FROZEN
PRODUCT-INTEL.4D-A    Source Acquisition Optimization            APPROVED / FROZEN
PRODUCT-INTEL.4D-B    Internal Vendor Commercial Evidence        APPROVED / FROZEN
PRODUCT-INTEL.4D-C-A  ECB FX + Compact Quote Projection          APPROVED / FROZEN
PRODUCT-INTEL.4D-C-SEC Vendor Commercial Price Access Gate        APPROVED / FROZEN
PRODUCT-INTEL.4D-C    Compact Quote Summary (browser rendering)  APPROVED / FROZEN
PRODUCT-INTEL.4D-D-PRE1 Early 4D-D authority feasibility review  APPROVED / FROZEN
PRODUCT-INTEL.4D-D-PRE2 Micron official authority evidence capture
                                                                APPROVED / FROZEN
PRODUCT-INTEL.4D-D    Micron Packaging Alias Retrieval (incl. 4D-D-FU1)
PRODUCT-INTEL.VREF-R0  Vendor refresh persistence + lifecycle
                   claims (VREF-R0 / R1-1 / R1-2 / R1-3)
                   IMPLEMENTED
PRODUCT-INTEL.VENDOR-REFRESH-WEB  User-facing Refresh Vendor
                   Prices action (web POST trigger)
                   IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW
PRODUCT-INTEL.VENDOR-REFRESH-WEB-FU1  Status truthfulness + last
                   usable vendor quote (F1-F3 corrective)
                   IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW
                                                                APPROVED / FROZEN

----- PRODUCT-INTEL.4D — Customer Quote Research Expansion: COMPLETE -----

PRODUCT-INTEL.PILOT-RELEASE-2  4D Customer Requirement Deployment
                   & UAT                                        DEPLOYED / ACCEPTED
PRODUCT-INTEL.8A-PRE  Caching & Freshness Architecture Audit
                   (READ-ONLY / DESIGN-FIRST)                   APPROVED / COMPLETE
PRODUCT-INTEL.8A-FX-DESIGN  FX lookup identity & freshness
                   design                                       APPROVED / COMPLETE
PRODUCT-INTEL.8A-FX-DESIGN-FU1  Freshness proof & canonical-feed
                   eligibility closure                         APPROVED / FROZEN
PRODUCT-INTEL.8A-FX-A1  Canonical ECB Observation Cache
                   (first safe caching slice)                   IMPLEMENTED / PENDING FINAL REVIEW

----- PRODUCTION-PRIORITY PUBLIC RESEARCH RECALL -----

PRODUCT-INTEL.PUBLIC-RESEARCH-RECALL-FU1  Exact-MPN recall defect
                   + Micron 7500 SSD policy applicability        IMPLEMENTED / PENDING FINAL REVIEW

----- FOXPRO MVP + HUMAN REVIEW -----

PRODUCT-INTEL.6A   Product specification framework            IMPLEMENTED
PRODUCT-INTEL.6B   First category-specific schema (Enterprise SSD v1)  IMPLEMENTED
PRODUCT-INTEL.6C   Specification evidence extraction and
                   resolution                                 IMPLEMENTED
PRODUCT-INTEL.6D   Authoritative datasheet specification      
                   enrichment                                 IMPLEMENTED / APPROVED / FROZEN
PRODUCT-INTEL.7A   Comparable-product candidate discovery     IMPLEMENTED / APPROVED / FROZEN
PRODUCT-INTEL.7B   Similarity scoring                         IMPLEMENTED / APPROVED / FROZEN
PRODUCT-INTEL.7C-A  Comparable research results + codec      IMPLEMENTED / APPROVED / FROZEN
PRODUCT-INTEL.7C-B  Comparable research orchestration         IMPLEMENTED / APPROVED / FROZEN
PRODUCT-INTEL.7C-C  Comparable web trigger + presentation     IMPLEMENTED / APPROVED / FROZEN

----- COMPARABLE MVP -----

PRODUCT-INTEL.8A   Caching / refresh strategy                   IN PROGRESS (8A-PRE complete; 8A-FX-A1 pending final review)
PRODUCT-INTEL.8B   Research history
PRODUCT-INTEL.8C   Production hardening

Future:
  SAP launcher integration
  additional clients
  additional product-category schemas
  additional search providers
  additional LLM providers
```

**Roadmap (current state):**

```
DEPLOYED / ACCEPTED:
  PILOT-RELEASE-1  Internal pilot deployment (pilot_check PASS, Waitress,
                   remote browser, real Serper, AMAX/nemotron-3-super primary
                   semantic, human review, comparable research, persistent
                   SQLite, Windows service)

COMPLETE — PRODUCT-INTEL.4D (Customer Quote Research Expansion):
  IMPLEMENTED / APPROVED / FROZEN / COMPLETE
  4D-PRE  Preferred Source Feasibility Audit (approved / frozen)
  4D-A    Source Acquisition Optimization (approved / frozen)
  4D-B    Internal Vendor Commercial Evidence (approved / frozen)
  4D-C    Compact Quote Summary (4D-C-A + 4D-C-SEC + 4D-C, approved / frozen)
  4D-D    Micron Packaging Alias Retrieval (incl. 4D-D-FU1; approved /
          frozen at SHA 065320180c17b89c7460164326a0c9f49e01fe3b,
          baseline 5097 collected, final acceptance 5097 passed)

DEPLOYED / ACCEPTED — PRODUCT-INTEL.PILOT-RELEASE-2 (4D Customer
Requirement Deployment & UAT)
  Deployed runtime SHA: 065320180c17b89c7460164326a0c9f49e01fe3b (the
  independently reviewed and frozen PRODUCT-INTEL.4D-D-FU1 runtime
  SHA; deployment is Git-managed and exact-approved-SHA based).
  Production smoke test passed: 2026-09-23. 4D is deployed; migrations
  through 0010_research_micron_alias_snapshot are deployed (4D
  migrations 0008 / 0009 / 0010). Production environment details
  (application path, persistent SQLite, service ID / WinSW wrapper,
  Waitress, port, health endpoint, 4D preferred-source configuration,
  Vendor API configuration) are recorded in the operational Confluence
  references and are not duplicated here. The recorded representative
  4D production smoke validation covered: a normal customer quote flow
  exercising current Price Intelligence / Compact Quote behavior;
  Micron 7500 R/T packaging-alias behavior. The previously planned
  broader UAT matrix (direct-source acquisition via a viable
  preferred-source case; normal Serper fallback; real Vendor API
  commercial evidence; compact quote rendering; non-USD vendor evidence
  + persisted ECB USD equivalent; Micron 7500 packaging-alias BASE/R/T
  behavior; a non-eligible MPN proving alias abstention; Visual FoxPro
  launcher -> browser prefill against the deployed server; historical
  report reload causing zero new Search/Vendor/ECB/Micron/Semantic live
  work; vendor-price access behavior under the existing frozen network
  gate (4D-C-SEC, unchanged)) remains a validation reference; the
  production records do not claim that every matrix case was separately
  executed and evidenced during the 2026-09-23 cutover.
  Authentication: current restricted internal pilot deployment assumption
  (reachability = authorized for this pilot); full application
  authentication remains a deferred 8C production-hardening concern; the
  frozen 4D-C-SEC REMOTE_ADDR / PI_VENDOR_PRICE_ALLOWED_CIDRS gate is
  unchanged; report UUID is not access control.
  Runtime-vs-docs: the later commits c6ad6ae and 7ff0ab7 are docs-only
  project-state closures; production does not need to move merely to
  obtain those documentation edits; 7ff0ab7 is not the production
  runtime SHA.

8A SERIES — IN PROGRESS (Caching & Freshness):
  8A-PRE  Caching & Freshness Architecture Audit
        APPROVED / COMPLETE (read-only / design-first audit delivered;
        authorized no implementation and no TTL values; it distinguished
        at minimum: market/public prices (short freshness); Vendor
        commercial observations (short freshness); ECB FX rates (tied to
        persisted official observation date); product specifications
        (longer freshness); comparable research (medium freshness);
        deterministic identity/authority evidence (not automatically
        equivalent to market-price freshness); user/operator forced
        refresh; historical reports (immutable replay, NEVER refreshed
        merely by GET)).
  8A-FX-DESIGN / 8A-FX-DESIGN-FU1  FX lookup identity, content identity,
        and freshness design (incl. the corrected proof-instant +
        Europe/Brussels weekend-closure predicate and the canonical-
        default eligibility declaration)
        APPROVED / FROZEN as design
  8A-FX-A1  Canonical ECB Observation Cache (first safe caching slice;
        acquisition-only; FX remains DISPLAY-SUPPLEMENTAL; no numeric
        TTL; §26.18; AD-064)
        IMPLEMENTED / PENDING FINAL REVIEW

IMPLEMENTED (frozen):
  4C-A  Execution ownership/lifecycle/evidence primitives
  4C-B  Backend research execution (orchestration pipeline)
  4C-B-FU  Exact duplicate observation deduplication
  4C-C  Web execution/retry integration
  FU3A  Production semantic runtime contract
  FU3B  Semantic execution integration
  HUMAN-REVIEW  Human review for AI-assisted semantic matches
  SEMANTIC-QWEN38-PRODUCTION-PROMOTION-B1  Production semantic PRIMARY
        route promotion (amax/qwen3.8-27b primary; frozen fallback
        vllm-262k/Qwen3.6-27B-262K unchanged; PLAN §26.17)
        IMPLEMENTED / PENDING FINAL REVIEW

PLANNED:
  5A    Structured external API (not a blocker for current workflow)
  8B    Research history
  8C    Production hardening

DELIVERED:
  5B    Visual FoxPro 5 launcher (server-side + client integrated outside repo)
  6A    Product specification framework (implemented / approved / frozen)
  6B    Enterprise SSD category schema (12-field v1 / approved / frozen)
  6C    Specification evidence extraction and resolution (implemented / approved / frozen)

DELIVERED (frozen):
  7A    Comparable-product candidate discovery (implemented / approved / frozen)

DELIVERED (approved / frozen):
  7B    Enterprise SSD similarity scoring (implemented / approved / frozen)

IMPLEMENTED (frozen):
  6D    Authoritative datasheet specification enrichment
        (6D IS the candidate-specification enrichment; implemented / approved / frozen)

DELIVERED (frozen):
  7C-A  Comparable research results + codec (implemented / approved / frozen)
  7C-B  Comparable research orchestration
        (frozen primitives composed into one bounded execution pipeline;
         implemented / approved / frozen)
  7C-C  Comparable web trigger + presentation
        (web trigger route, pure presentation, CSRF, boundary guards;
         implemented / approved / frozen)

FUTURE:
  SAP   SAP launcher integration
```

**6C IMPLEMENTED AND FROZEN.**
**7A IMPLEMENTED AND FROZEN.**
**7B IMPLEMENTED / APPROVED / FROZEN.**
**7C-A IMPLEMENTED AND FROZEN.**
**7C-B IMPLEMENTED / APPROVED / FROZEN.**
**7C-C IMPLEMENTED / APPROVED / FROZEN (web trigger + presentation).**

6A is IMPLEMENTED AND FROZEN. 6B is IMPLEMENTED AND FROZEN (with
approved evidence-backed corrective addition: "2.5in" -> "2.5-inch").
6C is IMPLEMENTED AND FROZEN.

6A defines the product specification framework: specification definition,
specification value, specification observation (raw evidence), normalized
specification observation, specification resolution, category schema,
and product specification set. It is a pure, deterministic,
caller-independent framework: no Django model, no persistence, no network
access, no extraction, no LLM call, no category-specific fields, and no
reuse of the frozen FU3A/FU3B semantic runtime.

6A distinguishes source authority (AUTHORITATIVE vs SECONDARY) from
extraction authority. Source authority is supplied explicitly by the
evidence-acquisition policy, not auto-classified by hostname or URL.
An authoritative source does not make an LLM interpretation authoritative.

6A defines the binding deterministic resolution policy:
- UNKNOWN — zero usable canonical values
- VERIFIED — exactly one unique canonical value supported by at least one
  AUTHORITATIVE observation
- UNVERIFIED — exactly one unique canonical value with SECONDARY-only
  support
- CONFLICT — more than one unique canonical value

No majority voting: evidence multiplicity does not vote truth into
existence.

Enterprise SSD is finalized and implemented as the first 6B category.
6C is implemented with specification evidence extraction and resolution.
6C acquires specification evidence from approved sources, extracts raw
specification observations, preserves source provenance, normalizes using
the 6B category schema, and feeds normalized evidence into the 6A
deterministic resolver to produce ProductSpecificationSet results.
6C uses only the demonstrated structural mechanism:
`var supportSpecsData = JSON.parse('...')` embedded in `<script>` tags.
Samsung PM9A3 remains a source-specific static-HTML evidence gap.
Seagate Nytro 5050 demonstrates that deterministic static structured
extraction is sufficient for the minimum real 6C vertical slice.
Current evidence therefore does not justify an LLM extractor.

7B is IMPLEMENTED / APPROVED / FROZEN. 7C (Comparable-Product Presentation) is IMPLEMENTED / APPROVED / FROZEN.
6D (authoritative datasheet specification enrichment) is IMPLEMENTED / APPROVED / FROZEN and IS the candidate-specification enrichment that was the subject
of the prior delivery-decision question. 7C (web presentation) is frozen: all
three sub-phases (7C-A, 7C-B, 7C-C) are implemented and approved.

7B (similarity scoring) computes deterministic field-level similarity evidence
between target and candidate specifications. VERIFIED-only scoring, 12-field
equal weight, DECIMAL min/max ratio, TEXT/ENUM/BOOLEAN exact equality.
Execution-owned EnterpriseSsdSimilarityResult with 7A source binding,
retained source outcomes, and provenance audit. Evidence sparsity (1/12
coverage per candidate under current 6C extraction) means candidate
specification enrichment is needed before useful 7C presentation.

7C (comparison web report) depends on 7B freeze and candidate specification
enrichment.

### 22.0 Product Specification Framework — 6A Phase Contract

The following is the binding canonical contract for 6A implementation.
Planned implementation lives in:

    product_intelligence/research/specifications.py

6A is:

- **pure** — no side effects, no state beyond its inputs
- **deterministic** — same inputs always produce the same outputs
- **caller-independent** — no knowledge of which client or transport produced the data
- **Django-independent** — no model, no migration, no ORM, no framework
- **persistence-free** — no database, no file I/O, no storage
- **provider-free** — no provider interface, no vendor adapter
- **network-free** — no HTTP, no DNS, no socket, no external call
- **category-neutral** — no SSD-specific, CPU-specific, or any category-specific fields

It defines seven canonical contracts and one deterministic resolver concept.
No unnecessary Python syntax or constructor signatures are frozen here;
semantics are frozen, not incidental implementation style.

#### 22.0.1 SpecificationDefinition

Answers: *"What specification is this?"*

It is a definition/schema concept, NOT a product's actual value.

A SpecificationDefinition semantically includes:

- a stable machine key
- a human-readable label
- a value kind
- an optional canonical unit (where applicable)
- allowed values (where applicable for ENUM)

Initial supported value kinds are EXACTLY:

| Value kind | Meaning |
| --- | --- |
| `TEXT` | Free-text canonical value (e.g. interface connector name) |
| `DECIMAL` | Numeric canonical value using `Decimal` — never `float` |
| `BOOLEAN` | True/false canonical value |
| `ENUM` | One value from a defined allowed set |

Do NOT add `RANGE`, `LIST`, `SET`, `OBJECT`, or `FORMULA` unless a later
real category demonstrates need.

No SSD-specific definition keys belong in 6A. Those enter through 6B.

**Definition/value compatibility.** A canonical SpecificationValue is
usable ONLY when it is valid for the SpecificationDefinition it belongs to:

- `TEXT` -> any canonical text value
- `DECIMAL` -> `Decimal`, never `float`
- `BOOLEAN` -> boolean value
- `ENUM` -> value must be a member of the definition's allowed values

A DECIMAL definition may declare a canonical unit. A normalized DECIMAL value
for that definition is interpreted in that canonical unit. 6A performs NO unit
conversion — conversion of raw source units into the definition's canonical unit
belongs to category normalization downstream (6B semantics + 6C execution).

A value of the wrong kind, wrong ENUM member, or otherwise incompatible with
the definition is NOT usable canonical evidence.

#### 22.0.2 SpecificationValue

A SpecificationValue is a CANONICAL value. It is not raw external text.

Example:

- Source text: `"3,840 GB"`
- Canonical representation: `Decimal("3.84")` with canonical unit `"TB"`

Or simply:

- `"U.3"`
- `True`

6A defines what canonical values can represent.
6A does NOT define how a web page, PDF, LLM, or source string is converted
into that value. That belongs downstream (6C).

A SpecificationValue is only usable when it is valid for its associated
SpecificationDefinition (see §22.0.1 definition/value compatibility rules).

#### 22.0.3 SpecificationObservation — Raw Evidence

A SpecificationObservation means:

    "A source published this raw information about this specification."

It does NOT mean:

    "Therefore this value is true."

**Product identity binding.** A SpecificationObservation must semantically bind
to:

- one established `ProductIdentity`
- one `SpecificationDefinition`

An identity is established exactly according to the existing
`ProductIdentity.is_established` semantics. 6A reuses that authority; it does
NOT invent a new semantic identity tier for specifications. Specifications do
NOT establish identity.

An observation bound to an unestablished `ProductIdentity` is invalid.

This binding is the mechanism that makes cross-product evidence
(Product A identity + Product B evidence) mechanically rejectable.

Product identity is not inferred from source URL, hostname, raw text, or LLM
output. 6C must supply evidence already associated with the established
identity it is researching.

The observation contract preserves semantic provenance sufficient to
audit the statement, including:

- product identity binding
- specification key / definition binding
- source name
- source URL
- retrieval timestamp
- raw value
- raw reference / locator (when available)
- source authority

Raw evidence remains raw.

A raw reference/locator is for audit provenance and is not parsed by generic
business logic merely because it exists.

#### 22.0.4 Source Authority

Initial source-authority vocabulary:

| Authority | Meaning |
| --- | --- |
| `AUTHORITATIVE` | Manufacturer-controlled or otherwise explicitly authoritative product source |
| `SECONDARY` | Retailer / distributor / marketplace / other supporting source |

6A does NOT infer this tier from hostname or URL.
A later evidence-acquisition policy supplies the authority classification.

**Binding orthogonality rule: source authority != extraction authority.**

An authoritative source does not make an extraction mechanism authoritative.
Example: a manufacturer datasheet is an AUTHORITATIVE source, but an LLM's
interpretation of that datasheet is not thereby an authoritative interpretation.
An extraction mechanism never inherits truth authority merely from the
document it reads.

#### 22.0.5 NormalizedSpecificationObservation

Mirrors the project's existing evidence-first 3A → 3B pattern:

    SpecificationObservation
        ->
    NormalizedSpecificationObservation

The normalized contract preserves the ORIGINAL observation, including:

- product identity binding
- specification definition binding
- source provenance
- source authority

It carries either:

- a valid canonical SpecificationValue (which MUST be valid for the original
  SpecificationDefinition per §22.0.1 compatibility rules)

or:

- no canonical value + explicit normalization issue/reason

An ambiguous or unparseable raw value does NOT silently become a fact.
Issue-only observations are preserved as evidence; they are never silently
discarded, and no canonical value is guessed.

Example:

- `"3.84 TB"` -> canonical `Decimal("3.84")` TB
- `"up to 7.68 TB depending on model"` -> no canonical value,
  explicit ambiguous normalization issue

6A defines this generic contract.
6B owns category-specific definitions and normalization meaning.
6C performs real extraction and normalization.

#### 22.0.6 SpecificationResolution — Four-State Deterministic Resolver

**Usable canonical observation.** A usable canonical observation is a
`NormalizedSpecificationObservation` that:

1. preserves an original `SpecificationObservation`;
2. therefore remains bound to one established `ProductIdentity`;
3. remains bound to one `SpecificationDefinition`;
4. contains a canonical `SpecificationValue` valid for that definition.

An issue-only normalized observation is preserved as evidence but is NOT a
usable canonical observation for value resolution.

The deterministic resolver operates on usable canonical observations.

**Self-auditing invariants.** A SpecificationResolution represents resolution
of exactly one established `ProductIdentity` plus exactly one
`SpecificationDefinition` from an exact collection of
`NormalizedSpecificationObservation` evidence.

- Every input normalized observation belongs to the SAME established
  `ProductIdentity` as the resolution.
- Every input normalized observation belongs to the SAME
  `SpecificationDefinition` as the resolution.
- Cross-product evidence is invalid.
- Cross-specification evidence is invalid.
- The resolution preserves the evidence collection from which it was derived.
- Issue-only observations remain preserved even though they do not vote on the
  canonical value.
- No evidence is silently dropped merely because it conflicts or failed
  normalization.

The exact Python field names/signature remain implementation work.

**Resolution states and value consistency.** Exactly four resolution states.
All usable values must already be valid for the same `SpecificationDefinition`.

| State | Condition |
| --- | --- |
| `UNKNOWN` | Zero usable canonical values. Resolved value = none. May still preserve issue-only normalized observations. |
| `VERIFIED` | Exactly one unique usable canonical value AND >= 1 AUTHORITATIVE usable observation supports it. Resolved value = that value. |
| `UNVERIFIED` | Exactly one unique usable canonical value AND all usable support is SECONDARY. Resolved value = that value. |
| `CONFLICT` | More than one unique usable canonical value. Resolved value = none. |

**No majority voting.** Evidence multiplicity does not vote truth into
existence. No source-count weighting. No "authoritative source automatically
wins conflict."

Worked examples:

```
AUTHORITATIVE  3.84 TB
SECONDARY      3.84 TB
    -> VERIFIED 3.84 TB

SECONDARY      U.3
SECONDARY      U.3
    -> UNVERIFIED U.3

AUTHORITATIVE  3.84 TB
SECONDARY      7.68 TB
    -> CONFLICT

9 SECONDARY     3.84 TB
1 AUTHORITATIVE 7.68 TB
    -> CONFLICT   (not 9-to-1 voting)
```

#### 22.0.7 CategorySchema

A CategorySchema is a versioned grouping of definitions for one product
category. Semantic identity includes:

- stable schema id
- schema version
- human-readable label
- specification definitions

6A defines only the category-neutral mechanism.
6B creates the first real category schema.
No enterprise-SSD fields belong in 6A.

**Unique definition keys.** A CategorySchema's SpecificationDefinition keys
must be unique within that schema. No two definitions in one schema may claim
the same stable machine key.

The framework must allow a later second category without redesigning the
fundamental contract.

#### 22.0.8 ProductSpecificationSet — Identity First

A ProductSpecificationSet represents the COMPLETE resolved state for:

    one established ProductIdentity
        under
    one CategorySchema

**Identity comes FIRST.** Specifications do not establish product identity.

A ProductSpecificationSet must bind fail-closed to an ESTABLISHED
`ProductIdentity` (using existing established-identity semantics; do NOT
redefine `IdentityMatchType`) rather than to an arbitrary free-form product
label.

**Completeness invariants:**

A. Exactly ONE `SpecificationResolution` exists for EVERY
   `SpecificationDefinition` in the `CategorySchema`. Specifications with no
   usable evidence appear explicitly as `UNKNOWN` resolutions.

B. No resolution may exist for a definition outside the `CategorySchema`.

C. No duplicate resolution for the same definition key.

D. Every resolution's `ProductIdentity` must equal the `ProductSpecificationSet`'s
   `ProductIdentity`.

E. Every resolution's `SpecificationDefinition` must correspond to the exact
   definition represented by that `CategorySchema` key.

An omitted resolution does NOT silently mean `UNKNOWN`. `UNKNOWN` must be
explicit.

**Cross-product/specification failure modes.** All of the following fail
closed:

- Product A identity + Product B resolution/evidence
- a `capacity` resolution placed under the `form_factor` definition
- duplicate resolutions for the same specification key
- a schema definition missing its resolution entirely
- a resolution for a specification not in the schema

This is the mechanical meaning of:

    Product A identity + Product B specification evidence must be rejected.

6A does not solve persistence or acquisition of that identity.
6C must consume/provide evidence consistently with this identity binding;
it must not weaken the identity-first invariant.

#### 22.0.9 Evidence-First Audit Chain

Every `SpecificationResolution` remains auditable back through:

    SpecificationResolution
        ->
    NormalizedSpecificationObservation(s)
        ->
    SpecificationObservation(s)
        ->
    source/raw provenance

and every link in that chain remains bound to the same established
`ProductIdentity` and `SpecificationDefinition`.

A `ProductSpecificationSet` must never contain a resolved fact whose evidence
chain cannot be traced. This extends the evidence-first principles of §11
to specification resolution.

#### 22.0.10 6A Explicit Non-Scope

The following are NOT part of 6A and must not appear in its implementation:

- Django model, migration, or persistence
- snapshot codec
- web view, template, or URL
- execution wiring
- SearchProvider change
- provider call
- network access
- page fetching
- HTML extraction
- PDF extraction
- specification extraction
- LLM call
- FU3A/FU3B semantic-runtime reuse
- LLM/model qualification
- product-category classifier
- SSD-specific specification fields
- comparable candidate discovery
- similarity weights
- compatibility rules
- similarity score
- comparison report

Do not add placeholder production types for 6B/6C/7A-7C behaviour.

Do not
execute a later phase while working on an earlier one.

**The next phase is the priority.** 4A turned 3C's accepted listings into
deterministic bucket-level price statistics: eligibility with ordered exclusion
reasons, currency+condition grouping, exact Decimal median, derived confidence
(LOW/MEDIUM), exact-duplicate input refusal by value, multiplicity preservation
with Counter, request provenance validation, and canonical bucket keys. No FX
conversion, no outlier removal, no global market-price selection, no LLM call,
no persistence, no orchestration. 4B — persisting the `PriceAggregationResult`
as a `PriceIntelligenceSnapshot` and presenting it at `/research/<uuid>` as a
read-only price intelligence report — is what makes the result durable and
reviewable by URL. 4C — orchestrating the full research pipeline from
`ResearchRequest` through search, fetch, extraction, normalization, matching,
and aggregation, then persisting the result — is what connects the isolated
primitives into an end-to-end research run. 4B does not execute research: it
renders what already exists and says honestly when nothing is there.

### 22.1 Enterprise SSD Category Schema — 6B Phase Contract

The following is the binding canonical contract for 6B implementation.
Implementation lives in:

    product_intelligence/research/enterprise_ssd.py

6B is:

- **pure** — no side effects, no state beyond its inputs
- **deterministic** — same inputs always produce the same outputs
- **caller-independent** — no knowledge of which client or transport produced the data
- **Django-independent** — no model, no migration, no ORM, no framework
- **persistence-free** — no database, no file I/O, no storage
- **provider-free** — no provider interface, no vendor adapter
- **network-free** — no HTTP, no DNS, no socket, no external call
- **representation-only** — normalizes raw values to canonical form;
  does not extract, resolve, or infer authority
- **category-generic** — Enterprise SSD generic rules, no manufacturer-specific
  normalizers (SamsungNormalizer, MicronNormalizer, etc. forbidden)

6B imports only:

    standard library
    product_intelligence.research.specifications (frozen 6A contracts)

It does not import any other research submodule, domain, or framework module.

#### 22.1.1 Enterprise SSD Schema V1

Schema identifiers:

| Attribute | Value |
| --- | --- |
| `schema_id` | `enterprise-ssd` |
| `schema_version` | `1.0` |
| `label` | `Enterprise SSD` |
| `definitions` | exactly 12 SpecificationDefinitions |

The 12-field set (ordered by definition):

| # | Key | Label | Kind | Canonical Unit |
| --- | --- | --- | --- | --- |
| 1 | `capacity` | Capacity | DECIMAL | TB |
| 2 | `storage_protocol` | Storage Protocol | ENUM | — |
| 3 | `pcie_generation` | PCIe Generation | ENUM | — |
| 4 | `pcie_lane_count` | PCIe Lane Count | DECIMAL | — |
| 5 | `physical_form_factor` | Physical Form Factor | ENUM | — |
| 6 | `interface_connector` | Interface / Connector | TEXT | — |
| 7 | `sequential_read` | Sequential Read | DECIMAL | MB/s |
| 8 | `sequential_write` | Sequential Write | DECIMAL | MB/s |
| 9 | `random_read_iops` | Random Read IOPS | DECIMAL | IOPS |
| 10 | `random_write_iops` | Random Write IOPS | DECIMAL | IOPS |
| 11 | `endurance_dwpd` | Endurance | DECIMAL | DWPD |
| 12 | `power_loss_protection` | Power Loss Protection | BOOLEAN | — |

#### 22.1.2 Enum Vocabularies

**storage_protocol**: NVMe, SATA, SAS

**pcie_generation**: PCIe 3.0, PCIe 4.0, PCIe 5.0

**physical_form_factor**: 2.5-inch, M.2, E1.S, E3.S

U.2 and U.3 are NOT valid physical_form_factor values (they are connectors).

#### 22.1.3 Normalization Contract

6B normalization is representation-only:

- Input: SpecificationObservation already bound to an established
  ProductIdentity and one SpecificationDefinition from this schema.
- Output: NormalizedSpecificationObservation with exactly one of:
    canonical SpecificationValue, or normalization issue.
- The original observation is preserved with full provenance.
- Source authority is never changed or inferred.
- No resolution (VERIFIED/UNVERIFIED/CONFLICT/UNKNOWN) is performed.
- No ProductIdentity is created or modified.
- No resolve_specification() is called.

Normalization issue vocabulary:

| Issue code | Meaning |
| --- | --- |
| MISSING_OR_EMPTY_VALUE | No parseable content |
| UNRECOGNIZED_FORMAT | Value does not match expected pattern |
| UNSUPPORTED_UNIT | Unit is explicitly unsupported (e.g. TiB for capacity) |
| OUT_OF_RANGE_OR_NON_POSITIVE | Value is zero, negative, or non-finite |
| AMBIGUOUS_VALUE | Multiple possible readings (ranges, "up to", etc.) |

#### 22.1.4 Key Normalization Rules

**capacity**: decimal-SI only (TB, GB). 1000 GB = 1 TB. TiB/GiB rejected.
Unitless rejected.

**storage_protocol**: case-insensitive exact match. Composite values
rejected (e.g. "PCIe 4.0 x4 NVMe").

**pcie_generation**: narrow exact equivalents (PCIe 4.0, Gen4, PCI Express
4.0, etc.). Bare "PCIe" rejected.

**pcie_lane_count**: positive whole number. "x4", "4", "4 lanes". Fractions
and zero rejected.

**physical_form_factor**: narrow spellings only. U.2/U.3 explicitly
rejected (connector types, not form factors).

**interface_connector**: TEXT — narrow canonical spellings for U.2/U.3/M.2.
Other non-empty values abstain rather than invent a taxonomy.

**sequential_read/write**: decimal-SI throughput (MB/s, GB/s × 1000).
MiB/s/GiB/s rejected.

**random_read/write_iops**: explicit IOPS token required; optional K
(×1000) or M (×1,000,000) SI multipliers; unitless numeric/K/M forms
abstain.

**endurance_dwpd**: plain numeric or explicit DWPD. TBW/PBW not derived.

**power_loss_protection**: explicit boolean tokens only. Prose rejected.

**Numeric values with comma grouping**: strict thousands-grouping semantics
enforced. Comma-separated integer portions must use exact three-digit groups
after the first group (e.g. 1,000 accepted; 1,000,00 rejected; 3,84 rejected).
Malformed comma grouping abstains. Punctuation is never blindly stripped.

#### 22.1.5 Schema Versioning Rule

Incompatible field meaning changes or enum semantic changes require a
schema version bump. Adding a field is a version bump. Removing a field
is a version bump. Renaming a field is a version bump.

#### 22.1.6 Relationship to 6A and 6C

6A (frozen) defines the specification framework: definitions, values,
observations, normalized observations, resolutions, category schemas,
and the resolver. 6B uses only CategorySchema and the normalization
primitive — it does not call resolve_specification().

6C (now IMPLEMENTED / APPROVED / FROZEN) owns evidence acquisition and extraction:
it acquires specification evidence from approved sources, extracts raw
specification observations, preserves source provenance, normalizes
using the 6B category schema, and feeds normalized evidence into the
6A deterministic resolver. 6B does not do any of this.

No LLM model or provider is selected in 6B.

#### 22.1.7 Evidence-Backed Corrective Addition (APPROVED / FROZEN)

Real Seagate Nytro 5050 manufacturer evidence demonstrated "2.5in" (no space
between number and unit) as an exact formatting equivalent of the existing
2.5-inch canonical form for `physical_form_factor`.

Correction applied to `_FORM_FACTOR_MAP`:
    "2.5in" -> "2.5-inch"

No schema version bump because:
- field meaning unchanged
- canonical value unchanged ("2.5-inch")
- enum allowed_values unchanged
- only accepted lexical representation expanded by real evidence

This is a narrow, evidence-backed, corrective modification of frozen 6B.
Approved by project lead and re-frozen.


### 22.2 Specification Evidence Extraction & Resolution — 6C Phase Contract

**IMPLEMENTED / APPROVED / FROZEN**

Implementation lives in:

    product_intelligence/research/enterprise_ssd_extraction.py
    product_intelligence/execution/specification_evidence.py

6C is:

- **explicit approved sources** — no source discovery or search
- **deterministic structured extraction** — embedded JavaScript JSON product data arrays
- **no arbitrary text mining** — TB, NVMe, GB/s in prose is not extracted
- **pure research extraction** — receives document text, produces observations
- **provenance preservation** — raw values, locators, source URLs, timestamps
- **frozen 6B normalization** — reuse of normalize_enterprise_ssd_observation()
- **frozen 6A resolution** — reuse of resolve_specification()
- **complete ProductSpecificationSet** — all 12 definitions present, UNKNOWN explicit
- **source outcomes auditable** — EXTRACTED, NO_OBSERVATIONS, FETCH_FAILED, SOURCE_REFUSED
- **requested_url removed** — always source.source_url (one source of truth)
- **provenance trace** — every normalized obs traces to an EXTRACTED outcome
- **evidence consistency** — resolution.evidence equals normalized obs per definition
- **no LLM** — deterministic-first; LLM extraction may be evaluated later
- **no persistence/web** — in-memory auditable result only
- **no identity leakage** — extraction module imports no evaluation module

#### 22.2.1 Source Acquisition Model

6C does NOT discover sources. It receives EXPLICITLY APPROVED source descriptors
via the `SpecificationEvidenceSource` contract:

- `product_identity` — must be established (existing `is_established` semantics)
- `source_name` — human-readable source name
- `source_url` — absolute http(s) URL (validated by `require_fetchable_url`)
- `source_authority` — `SourceAuthority.AUTHORITATIVE` or `SourceAuthority.SECONDARY`

Authority is SUPPLIED EXPLICITLY. It is NEVER inferred from hostname, URL,
manufacturer name, or document content.

Cross-product source input (source's product_identity ≠ target identity)
fails closed BEFORE acquisition. The page is never fetched.

#### 22.2.2 Existing PageFetcher Reuse

6C reuses the existing PageFetcher protocol, PageFetchRequest, FetchedPage,
PageFetchError, and UnsafeFetchTargetError. No new HTTP client is created.

Observation source_url is set to `FetchedPage.final_url` (where evidence
came from). Observation `retrieved_at` comes from `FetchedPage.retrieved_at`.
Source outcomes preserve the source descriptor; the requested URL is always
`outcome.source.source_url` (no duplicate field).

#### 22.2.3 Deterministic Structured Extraction

`extract_enterprise_ssd_specification_observations()` is a PURE function:
receives document text + provenance parameters, produces raw
`SpecificationObservation` values only.

It searches for specification data in one structured format:

1. **Embedded JavaScript JSON product data arrays** — The demonstrated
   structural marker is `var supportSpecsData = JSON.parse('...')` in
   `<script>` tags. Only this exact variable name is accepted (real
   manufacturer evidence: Seagate Nytro 5050). Contains arrays of product
   records with `skuNumber` and `features[]`. Exact `skuNumber` match to
   target MPN. Each feature's `title` is resolved to an ENTERPRISE_SSD_SCHEMA
   definition key via the `_RAW_LABEL_TO_SCHEMA_KEY` mapping.
   Unrelated JSON.parse targets (e.g. `var unrelatedData = JSON.parse(...)`)
   produce zero observations.

REMOVED mechanisms (no real manufacturer evidence ever demonstrated):
- JSON-LD Product additionalProperty/PropertyValue pairs
- HTML specification tables (label + value rows)
- HTML definition lists (dt + dd pairs)

Arbitrary visible text is NOT mined. Composite values are NOT split.
Unknown field labels are ignored, not guessed. A malformed JSON block
does not poison sibling blocks.

Only labels demonstrated by real manufacturer fixtures are mapped:
- "Form Factor" -> physical_form_factor (Seagate Nytro 5050)

#### 22.2.4 Real Manufacturer Evidence

Seagate Nytro 5050 NVMe SSD (XP15360SE70005):
- **Source**: https://www.seagate.com/support/enterprise-storage/solid-state-drives/nytro-5050/
- **Accessible via static HTTP**: YES (200 OK, 796 KB)
- **Structure**: Embedded JavaScript JSON variable (`var supportSpecsData = JSON.parse('...')`)
  in a `<script>` tag. Contains an array of 81 product records.
  Each record has `skuNumber`, `title`, `features[]`.
  Features are title/value/order triples.
- **Target record (XP15360SE70005)**:
  - Form Factor: "2.5in"
  - Interface: "PCIe<sup>®</sup> Gen4 x4 NVMe "
  - Encryption: "Standard Model"
- **Extraction result**: 1 observation (Form Factor -> physical_form_factor)
- **Normalization**: "2.5in" (no space) normalizes to "2.5-inch" via
  evidence-backed 6B correction. Resolution state: VERIFIED.
- **Composite Interface value**: "PCIe Gen4 x4 NVMe" is preserved as-is.
  It is NOT split into storage_protocol, pcie_generation, pcie_lane_count
  per 6B rules.

Samsung PM9A3 (MZ-QL23T800) product page:
- **Source**: https://www.samsung.com/us/business/memory-storage/nvme-ssd/pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800/
- **Accessible via static HTTP**: YES (200 OK, retrieved 2026-09-04)
- **JSON-LD Product data**: YES (name, sku, brand, offers, color)
- **Specification data in structured format**: NO
  - No embedded JSON product data arrays
  - No JSON-LD additionalProperty
  - No HTML specification tables (0 tables in body)
  - No definition lists (0 dl in body)
  - `__NEXT_DATA__` payload inspected (2026-09-04): valid JSON but contains
    only product variant metadata (model codes, titles, images) and UI
    rendering configuration. NO specification label/value records exist.
  - Spec table is rendered by Next.js React components — not accessible via
    static HTTP extraction
- **Extraction result**: NO_OBSERVATIONS

**EVIDENCE STATUS**: The real Seagate Nytro 5050 page produces one raw
specification observation (Form Factor = "2.5in") through embedded JSON
extraction. After the evidence-backed 6B correction ("2.5in" -> "2.5-inch"),
the full pipeline produces VERIFIED resolution for physical_form_factor.

Samsung PM9A3 remains a source-specific static-HTML evidence gap.
Seagate Nytro 5050 demonstrates that deterministic static structured
extraction is sufficient for the minimum real 6C vertical slice.
Current evidence therefore does not justify an LLM extractor.

#### 22.2.5 Resolution Completeness

Every ENTERPRISE_SSD_SCHEMA definition receives a `SpecificationResolution`:
- UNKNOWN when no usable evidence
- VERIFIED when one value with AUTHORITATIVE support
- UNVERIFIED when one value with SECONDARY-only support
- CONFLICT when >1 distinct usable values

No majority voting. No authoritative-wins-conflict. All 12 resolutions
always exist in the `ProductSpecificationSet`.

#### 22.2.6 Source Outcome Vocabulary

| State | Meaning |
| --- | --- |
| EXTRACTED | Fetch succeeded, ≥1 observation extracted |
| NO_OBSERVATIONS | Fetch succeeded, no structured spec data found |
| FETCH_FAILED | PageFetchError prevented acquisition |
| SOURCE_REFUSED | UnsafeFetchTargetError refused acquisition |

Normal PageFetchError: bounded external failure — preserve outcome,
continue with other approved sources.

#### 22.2.7 Architecture Boundaries

**Research extraction module** (`enterprise_ssd_extraction.py`):
- MAY import: stdlib, `product_intelligence.domain`, `product_intelligence.research.*`
- MUST NOT import: providers, execution, web, django, semantic, evaluation, network

**Execution module** (`specification_evidence.py`):
- MAY import: domain, providers.page, research.*
- MUST NOT import: web, django, semantic/FU3 runtime, evaluation, provider concrete adapters
- Depends on PageFetcher protocol, NOT HttpPageFetcher concrete implementation


### 22.3 Comparable-Product Candidate Discovery — 7A Phase Contract

7A implements candidate discovery from approved manufacturer-catalog sources.

**7A answers**: "What evidence-backed products are candidates for later comparison?"
**7A does NOT answer**: "Which candidate is most similar/compatible/better?"

A CANDIDATE means only: a distinct product identity discovered from accepted
source evidence and eligible to proceed to later similarity research (7B+).
Candidate != comparable. 7B owns all similarity/compatibility scoring.

**Production modules:**
    research/comparable_candidates.py (Observation, Source, Assessment, Candidate)
    research/enterprise_ssd_candidate_extraction.py (pure extraction)
    execution/comparable_discovery.py (execution + result audit)

**Key contracts:**
- ComparableCandidateObservation: raw catalog record (exact MPN preserved verbatim, optional title preserved verbatim)
- ComparableCandidateSource: approved source descriptor (AUTHORITATIVE in v1)
- ComparableCandidateAssessment: observation assessed vs target (2A-derived disposition; stores exact ProductIdentity type target_identity; __post_init__ re-derives disposition; rejects subclasses of ProductIdentity)
- ComparableCandidate: deduplicated candidate (normalized-key grouping, all evidence preserved; all evidence inside one candidate must bind to the exact same target_identity object; cross-target evidence is rejected)
- ComparableCandidateDiscoveryResult: self-validating; enforces exact observation->assessment binding, exact target_identity binding, AUTHORITATIVE-only result invariant; foreign assessments in candidate evidence are rejected

**Why ProductIdentity was NOT reused:**
Frozen ProductIdentity represents the requested product's identity.
7A must not manufacture ProductIdentity(match_type=EXACT) for catalog rows.

**Source strategy (v1):**
- Explicitly approved manufacturer catalog sources only.
- No SearchProvider, Serper, search snippets, LLM, embeddings, fuzzy identity.
- AUTHORITATIVE required; SECONDARY rejected before fetch.

**Mechanism:**
- var supportSpecsData = JSON.parse('...') (same structural anchor as 6C)
- Extracts skuNumber + title; ignores features/capacity/performance (that is 7B)
- Bounded JS string decoder (handles JS escapes without corrupting literal non-ASCII Unicode)

**Target-self exclusion:** frozen 2A compare_part_numbers()
**Deduplication:** frozen 2A normalize_part_number() semantics only

**Result audit:** ComparableCandidateDiscoveryResult self-validates all invariants.

**Real vertical slice:** Seagate 81 records -> 81 observations -> 1 TARGET_SELF -> 80 candidates.

### 22.4 Enterprise SSD Similarity Scoring — 7B Phase Contract

**Status: IMPLEMENTED / APPROVED / FROZEN**

7B answers:
    "Given verified specification evidence for the target and candidate,
     how similar are their observable specifications?"

7B does NOT answer:
    "Is this drive guaranteed compatible?"
    "Can this drive replace the target?"
    "Which one should the user buy?"
    "Which candidate is best?"

Similarity != compatibility certification.

No score, rank, recommendation, or compatibility label is produced.
Only auditable field-level similarity evidence.

#### 22.4.1 Input Authority

Uses ONLY frozen contracts:
    ProductSpecificationSet
    ENTERPRISE_SSD_SCHEMA
    ComparableCandidate
    ComparableCandidateDiscoveryResult

A field may contribute to similarity ONLY when:
    target resolution.state == VERIFIED
    AND
    candidate resolution.state == VERIFIED

Do NOT score:
    UNKNOWN
    UNVERIFIED
    CONFLICT

These mean evidence is unavailable/non-authoritative/conflicting.
They are NOT mismatches.

#### 22.4.2 Candidate ProductIdentity Bridge

7A deliberately did NOT reuse ProductIdentity for discovered candidates.
7B requires candidate ProductIdentity because frozen 6C specification
extraction/resolution requires ProductIdentity.

`establish_candidate_product_identity(candidate: ComparableCandidate) -> ProductIdentity`:
    - manufacturer_part_number = candidate.manufacturer_part_number
    - normalized_part_number = candidate.normalized_part_number
    - match_type = IdentityMatchType.EXACT
    - manufacturer = None (NOT guessed)
    - product_name = None (NOT inferred from titles)

The EXACT match_type means "the candidate's own MPN is established by
authoritative evidence." It does NOT mean the candidate equals the target.

The bridge requires EXACT ComparableCandidate type (not isinstance).
Subclasses of ComparableCandidate are rejected. This is an exact-type
contract: `type(candidate) is not ComparableCandidate` raises TypeError.

The bridge rejects non-AUTHORITATIVE evidence. ComparableCandidate itself
enforces AUTHORITATIVE-only, and the bridge re-checks explicitly.

#### 22.4.3 ComparableCandidateSpecificationProfile

Immutable contract binding:
    - candidate (ComparableCandidate, exact type)
    - candidate_identity (ProductIdentity, exact type, from bridge)
    - specification_set (ProductSpecificationSet)

Self-validating:
    - candidate_identity must be the EXACT output of
      establish_candidate_product_identity(candidate)
    - caller may not enrich the identity with manufacturer/product_name/
      category metadata
    - spec set must use the candidate identity (object identity)
    - schema must be ENTERPRISE_SSD_SCHEMA

#### 22.4.4 Field Comparison Contract

`SpecificationSimilarityFieldAssessment` binds:
    definition
    target_resolution
    candidate_resolution
    comparison_state
    field_similarity (Decimal in [0, 1], only when SCORED)

`comparison_state` vocabulary:
    SCORED — both sides VERIFIED, similarity computed
    TARGET_NOT_VERIFIED — target not VERIFIED
    CANDIDATE_NOT_VERIFIED — candidate not VERIFIED
    BOTH_NOT_VERIFIED — neither side VERIFIED

No "mismatch" state for missing evidence.

**Field score self-validation:** When SCORED, the constructor recomputes
the actual field similarity from the raw target and candidate resolutions
using `_compute_field_similarity()`. The supplied `field_similarity` value
is never trusted — it must equal the re-derived score. A caller cannot
supply a wrong-but-in-range value (e.g. 0.73 instead of 0.5 for
3.84 vs 7.68) because the constructor detects the mismatch.

#### 22.4.5 Field Similarity Rules

Uses frozen `SpecificationDefinition.value_kind`:

TEXT:
    canonical exact equality -> 1 if equal, 0 if not

ENUM:
    exact canonical enum equality -> 1 if equal, 0 if not

BOOLEAN:
    exact equality -> 1 if equal, 0 if not

DECIMAL:
    For positive values: min(target, candidate) / max(target, candidate)
    Examples: 3.84 vs 3.84 -> 1, 3.84 vs 7.68 -> 0.5, 7000 vs 6300 -> 0.9

No arbitrary tolerance, no rounding into match buckets, no field-specific
weighting. Invalid/non-positive DECIMAL values propagate as contract errors.

#### 22.4.6 Equal Field Weights

7B v1 has NO domain-business weights.
Every definition in ENTERPRISE_SSD_SCHEMA contributes one possible unit.
No field may be omitted merely because it is currently UNKNOWN in real data.

#### 22.4.7 Aggregate Contract

`EnterpriseSsdCandidateSimilarity`:
    candidate_profile
    target_specification_set
    field_assessments (exactly 12)
    scored_field_count (int, exact type — bool/float rejected)
    evidence_coverage (Decimal, exact type — int rejected)
    observed_similarity (Decimal or None, exact type — float rejected)
    evidence_weighted_similarity (Decimal or None, exact type — bool rejected)

evidence_coverage = scored_field_count / 12
observed_similarity = sum(scored similarities) / scored_field_count (None if 0)
evidence_weighted_similarity = sum(scored similarities) / 12 (None if 0)

Mechanically: evidence_weighted_similarity == observed_similarity * evidence_coverage
(subject only to exact Decimal arithmetic).

No quantization/rounding in the research layer.
No ranking field. No ordinal bucket. No recommendation.

Self-validating: constructor re-derives all computed fields from raw resolutions.
Exact scalar types enforced (bool/int/float substitutes rejected even when
numerically equal). A caller cannot fabricate a higher score, fake coverage,
drop a mismatch field, or substitute resolutions.

#### 22.4.8 Batch Result

`EnterpriseSsdSimilarityResult` is OWNED BY THE EXECUTION LAYER
(`execution/comparable_similarity.py`). It is NOT in the research layer.

Fields:
    discovery_result (frozen ComparableCandidateDiscoveryResult, exact type)
    source_outcomes (tuple of ComparableSimilaritySourceOutcome)
    candidate_profiles (one per candidate)
    similarities (one per profile)

Self-validating:
    - discovery_result must be EXACTLY a ComparableCandidateDiscoveryResult
      (no duck typing, no subclasses)
    - source_outcomes retained in result (not discarded)
    - **7A source binding:** canonical EXTRACTED source descriptors are
      derived from the frozen 7A result (same dedup semantics as the
      pipeline: ComparableCandidateSource value equality, first-seen wins).
      Each 7B source outcome.source must be the exact same object
      (object identity: `outcome.source is canonical_7a_source`).
      Copied/value-equal substitutes are rejected.
      Count and order must match exactly.
    - final_url is structurally validated by `require_fetchable_url()`
    - Exact candidate object identity binding
    - Order exactly matches discovery_result.candidates order
    - Every similarity targets discovery_result.target_specification_set
    - No missing candidate, no foreign candidate, no duplicate candidate
    - No ranking/top-N field

**Candidate spec provenance audit:** For every candidate profile,
for every SpecificationResolution, for every observation in resolution.evidence,
the provenance audit verifies:
    - observation.product_identity is profile.candidate_identity
    - A FETCHED 7B source outcome exists where:
        observation.source_name == outcome.source.source_name
        observation.source_authority is outcome.source.source_authority
        observation.source_url == outcome.final_url
        observation.retrieved_at == outcome.retrieved_at
    - Evidence from FETCH_FAILED, SOURCE_REFUSED, foreign URL, wrong timestamp,
      wrong source, wrong authority, another candidate, or unaccounted source
      fails closed.
    - Zero evidence is legal (UNKNOWN resolution with empty evidence).

#### 22.4.9 Execution

`research_and_score_enterprise_ssd_candidates(discovery_result, page_fetcher)`:
    1. Validate discovery_result is EXACTLY ComparableCandidateDiscoveryResult
       (TypeError BEFORE any fetch)
    2. Identify EXTRACTED source outcomes from frozen 7A result
    3. Fetch each unique EXTRACTED source exactly ONCE
       (deduplicated by source descriptor, not by outcome identity)
    4. For each candidate:
       a. establish_candidate_product_identity (7B bridge)
       b. extract_enterprise_ssd_specification_observations (frozen 6C)
          from each fetched document (reuse in memory, no refetch per candidate)
       c. normalize_enterprise_ssd_observation (frozen 6B)
       d. resolve_specification (frozen 6A)
       e. Build ComparableCandidateSpecificationProfile
    5. Score each candidate via score_enterprise_ssd_candidate_similarity
    6. Return self-validating EnterpriseSsdSimilarityResult with:
       - retained source_outcomes
       - one FETCHED/FAILED outcome per unique source
       - provenance-audited candidate profiles

Does NOT rediscover candidates. Does NOT use SearchProvider.
One fetch per unique source (not one fetch per candidate).

7B source outcome states:
    FETCHED — page fetched, final_url + retrieved_at present
    FETCH_FAILED — PageFetchError caught, final_url=None, retrieved_at=None
    SOURCE_REFUSED — UnsafeFetchTargetError caught, final_url=None, retrieved_at=None

7B source outcomes are RETAINED in the result, not discarded.

#### 22.4.10 Architecture Boundaries

`research/enterprise_ssd_similarity.py` may import:
    stdlib, domain, research specifications, research enterprise_ssd,
    research comparable_candidates, Decimal

Must NOT import:
    providers, execution, runs, web, django, SearchProvider, semantic,
    evaluation, filesystem, environment

`execution/comparable_similarity.py` may import:
    domain, providers.page (including require_fetchable_url), frozen research
    contracts, frozen 6C extractor/normalizer/resolver, frozen 7A contracts,
    7B similarity research contracts

Must NOT import:
    providers.search, providers.serper, HttpPageFetcher concrete,
    semantic, evaluation, web, Django, persistence/runs

**EnterpriseSsdSimilarityResult is execution-owned.** The research layer
contains only the pure scoring logic and candidate identity bridge.

#### 22.4.11 Real Seagate Coverage Result

Under current frozen 6C extraction capability (only "Form Factor" label
mapped), real Seagate Nytro 5050 fixture produces:
    - 81 observations -> 1 TARGET_SELF -> 80 candidates
    - Each candidate: 1 scoreable field (physical_form_factor)
    - evidence_coverage = 1/12 for all candidates
    - observed_similarity = 1 (same form factor across siblings)
    - evidence_weighted_similarity = 1/12 for all candidates
    - 1 fetch per source (not 80)
    - source_outcomes retained with exact 7A source descriptor binding
    - candidate spec evidence provenance traced to FETCHED 7B outcomes

Current candidate specification evidence is too sparse for useful
differentiation. This is a limitation of frozen 6C extraction capability,
not a 7B failure. Candidate specification enrichment is required before
useful 7C presentation.

### 22.5 Corrective follow-up phases

Three follow-ups (0A-FU1, 1A-FU1, 2A-FU1) each corrected a real contract- or
data-integrity defect before its phase was frozen, and each was worth its cost.
From 2B onward, a *standalone* follow-up phase carries a higher bar and should
normally be reserved for a defect that materially threatens one of:

* false confidence or a false exact match,
* data integrity,
* security,
* provider cost,
* a hard architectural boundary.

Everything else — minor cleanup, wording, speculative future-proofing, and
theoretical edge cases — should be folded into the next phase, recorded as known
debt, or deferred until real provider evidence shows whether it matters at all.

This is not a severity framework and not a process to administer. It exists for
one reason: the cost of architecture latency is now higher than the cost of a
small imperfection carried forward for one phase.

## 23. Explicit deferred items

Not to be introduced until a specific phase demonstrates a concrete
requirement. "It is an AI project" is not a requirement.

`DEFERRED`: React · Next.js · any separate SPA frontend · LangChain · agent
frameworks · Celery · Redis · vector databases · Kubernetes · message brokers
· multi-model orchestration · multiple simultaneous search providers ·
background job processing · authentication · caching · scraping
infrastructure · dashboards · polished UI work · production deployment
tooling.

Deferred specifically around the run lifecycle (1A), so that later phases do
not read their absence as an oversight: reopen / resume semantics on an
existing run · a per-transition event or history table · persisted failure
diagnostics · distributed locking · a server database in place of development
SQLite. *(Note: 4C-C implements `retry_run` which creates a NEW run from a
failed run's request and executes it. This is not the same as reopening the
existing run — the old run remains in FAILED state.)*

**4C-A implements atomic execution claim and terminal transition using a
database-level compare-and-set pattern (conditional UPDATE) instead of
`SELECT FOR UPDATE`.** The atomicity is portable across SQLite, PostgreSQL,
and MySQL. The decision to persist evidence relationally in `runs/` was
recorded in 4C-A and is stable for the MVP.

Also deferred as capability, per the roadmap rather than per this list: real
product lookup, generic LLM provider abstraction (the `LLMProvider` boundary
interface — not the existing FU3A/FU3B semantic runtime), prompt engineering
for future generic LLM phases, global market-price selection and reporting,
similarity scoring (7B), and the research API. FoxPro launcher
server-side GET contract is implemented (5B); FoxPro-side client is maintained
outside this repository. Real web search exists as of 2C, real page
fetching plus raw listing extraction as of 3A, deterministic listing
normalization as of 3B, deterministic MPN matching and listing rejection as
of 3C, and deterministic price aggregation (bucket-level statistics) as of 4A
— all five can be called directly. *As of 4C-B, backend orchestration is
implemented:* the `execution/` package calls `search()`, `fetch()`,
`normalize_listing_observation()`, and `aggregate_listing_prices()` as part of
the ordinary backend research pipeline. *As of 4C-C (frozen), the web form
calls these through the backend executor.* *No API calls these* — that is 5A.
*As of 7A, comparable-product candidate discovery is implemented*
(evidence-backed, from approved manufacturer catalog sources only).
Similarity scoring and comparison reporting remain deferred to 7B/7C.

Deferred specifically around page fetching and extraction (3A), so that a later
phase does not read their absence as an oversight: browser-rendered fetching of
any kind (headless browser, browser farm, managed scraping service) ·
bot-detection evasion, user-agent rotation, and proxies · retry policy and
backoff · robots/politeness scheduling · crawling, link traversal, and sitemap
discovery · asset fetching · page or response caching · a standalone Django model for
`FetchedPage` or a `ListingObservation` · a source-specific extraction strategy
(permitted by §16 once a fixture justifies one; none did) · microdata and RDFa
parsing · visible-text price extraction of any kind (permanently excluded, not
deferred) · MPN inference from a title, snippet, or URL · DNS pinning and
connection-level SSRF hardening (§13.6, deployment-level, 8C).

Deferred specifically around listing normalization (3B), so that a later phase
does not read their absence as an oversight: quantity and pack-size
normalization and unit-price calculation (no recorded fixture publishes raw
evidence for any of the three — §16.2) · currency conversion of any kind, live
or hardcoded · seller entity resolution · condition or availability inference
from marketing prose (`"like new"`, `"open box"`) · a standalone Django model
for `NormalizedListingObservation` · any acceptance, rejection, confidence, or
aggregate field on the normalized contract.

Deferred specifically around MPN matching and listing rejection (3C), so that
a later phase does not read their absence as an oversight: fuzzy or
edit-distance matching over part numbers · character-confusion tables
(`O`/`0`, `I`/`l`/`1`) · semantic matching from description text ·
per-manufacturer normalization profiles or trust rules · SKU-as-MPN inference
rules · listing acceptance on description-only matches · confidence scoring on
the assessment · a standalone Django model for `ListingIdentityAssessment` · any aggregation
over accepted listings. `PARTIAL` classification exists and is explicitly
rejected — it is informative but not price-eligible identity evidence.

Deferred specifically around part-number identity (2A), so that a later phase
does not read their absence as an oversight: partial or fuzzy part-number
matching of any kind · edit distance and similarity scoring over part numbers ·
character-confusion tables (`O`/`0`, `I`/`l`/`1`) · Unicode compatibility
normalization · per-manufacturer normalization profiles · candidate ranking ·
a runtime product catalog · persistence of a comparison result.

Deferred specifically around the search-provider boundary (2B), so that a later
phase does not read their absence as an oversight: provider registry · provider
factory · plugin discovery · dependency-injection container · provider manager ·
fallback chain · multi-provider orchestration or fan-out · retry policy ·
rate-limit scheduling · circuit breakers · async provider interface · a provider
error taxonomy beyond one base exception · pagination and result-limit policy ·
locale and category query parameters · query generation · persistence of search
results · a numeric price field on a search result.

Deferred specifically around the Serper adapter (2C), so that a later phase
does not read their absence as an oversight: Google Shopping · a second search
provider · duplicate-paid-call protection (required before, not at, the phase
that first calls it from ordinary execution — §18.1; *deferred at the end of
2C, later resolved by 4C-A via atomic `claim_execution`*) · query generation
from a `ResearchRequest` · automatic invocation from `runs/` or `web/` (*deferred
at the end of 2C; later resolved by 4C-B/4C-C backend orchestration and web
execution wiring*) · page fetching or crawling of any kind · MPN inference from
a title, snippet, or URL · price extraction from snippet text · a provider
error taxonomy beyond the existing single `SearchProviderError`.

Open questions currently `UNDECIDED`: LLM vendor · report
access control (the identifier scheme was settled in 1A as a random UUID, which
is explicitly not access control) · which aggregate represents
"market price" · advanced outlier policy (4A has settled: no automatic
outlier removal; extreme but accepted prices expand the observed low/high) ·
description truncation policy for URL
length limits · first product category · cache storage mechanism · batch
intake design · every evaluation pass/fail threshold (§21.3) · the recorded
listing-snapshot format for price evaluation (§21.4). Search vendor is settled
as of 2C: Serper, ordinary Google Search only.

## 24. Current repository status

The volatile current implementation snapshot is maintained in:

    docs/PRODUCT_INTELLIGENCE_STATUS.md

STATUS.md owns:
- latest completed phase
- next planned phase
- concise implemented-capability snapshot
- current blockers/debt
- latest validation baseline

This canonical plan does not duplicate that operational snapshot.

§22 remains the canonical phased roadmap and implementation-history record.

## 25. Architecture decision log

| # | Decision | Rationale | Status |
| --- | --- | --- | --- |
| AD-001 | The core is caller-independent; all intake normalizes to one `ResearchRequest`. | The calling system will be replaced. The research engine should not notice. | Accepted |
| AD-002 | The canonical request is MPN + description only. | Anything more lets callers diverge and leaks caller concepts into product identity. | Accepted |
| AD-003 | The legacy desktop client is a URL-building launcher and nothing more. | Visual FoxPro 5 predates modern HTTP, JSON, and TLS tooling. Assuming otherwise would make the integration undeliverable. | Accepted |
| AD-004 | **Superseded by AD-018.** Originally: the intake layer tolerates plain, unencoded URL parameters. | The intent — worst-case legacy behaviour must degrade rather than crash — stands. The guarantee did not: it promised recovery of bytes that never reach the server. | Superseded |
| AD-018 | Arbitrary raw query-string values are **not a lossless transport**. The approved Visual FoxPro 5 fallback is **minimal percent-encoding plus browser launch**, not REST/JSON client functionality. | A query string reserves characters: `&` starts the next parameter, so one description becomes several values with no record that they were ever one; `#` starts a fragment identifier that a browser normally does not transmit, so those bytes never arrive at all; `%`, `+`, `?` and `=` may be reinterpreted in transit. Defensive server-side parsing cannot reconstruct information discarded before the request existed, so tolerance is the only honest promise and encoding is where correctness actually comes from. Percent-encoding two values is a character table and string concatenation — within reach of a 1996 desktop client, unlike an HTTP/JSON/TLS stack — so the legacy path stays reliable without weakening the launcher-only boundary. Raw values remain accepted best-effort for URL-safe characters. | Accepted (0A-FU1) |
| AD-005 | No client ever holds secrets. | Keys in a 1996 desktop application cannot be rotated or protected. | Accepted |
| AD-006 | Standalone web use is a first-class interface, not a fallback. | Guarantees the product works with zero integration, and gives development a real UI. | Accepted |
| AD-007 | Evidence-first: conclusions trace to preserved evidence, rejections included. | An untraceable price is not a defensible answer. | Accepted |
| AD-008 | Deterministic code owns identity and arithmetic; LLMs assist with semantics only. | Exact part-number identity and money must be reproducible and auditable. | Accepted |
| AD-009 | Uncertainty is representable and preferred over fabricated certainty. | A confident wrong match is the most expensive failure mode. | Accepted |
| AD-010 | Semantic similarity is never treated as exact identity. | One character can mean a different product. | Accepted |
| AD-011 | External vendors sit behind `SearchProvider` / `LLMProvider` boundaries. | Vendors will change; business logic should not. | Accepted |
| AD-012 | Django with server-rendered HTML; no SPA. | The UI is a form and a report. An SPA would add infrastructure without a requirement. | Accepted |
| AD-013 | Domain contracts are plain stdlib dataclasses; no modelling framework. | Keeps the domain importable without a framework and testable without infrastructure. Revisit only if serialization needs justify it. | Accepted |
| AD-014 | Architecture invariants are enforced by tests, not documentation alone. | Documents drift; tests fail. | Accepted |
| AD-015 | The domain never generates timestamps. | Caller-supplied time keeps behaviour deterministic and testable. | Accepted |
| AD-016 | No `ResearchRun` entity or database schema in 0A. | Modelling persistence before the behaviour exists guesses wrong. | Accepted |
| AD-017 | The supported baseline is **Python 3.12**, declared as `requires-python = ">=3.12"`; code avoids version-specific syntax. The project virtual environment in use is **Python 3.14.7**, which satisfies the baseline. | The declared baseline is the contract, and an installed interpreter only has to satisfy it. An earlier revision of this entry recorded a development machine running 3.10.1 — that environment gap no longer exists and the wording was corrected in 1A. The baseline itself is unchanged: it is not lowered to match whichever interpreter is installed, and provisioning a supported one is an environment task rather than an architecture change. | Accepted (wording corrected 1A) |
| AD-019 | An established `ProductIdentity` must carry the part-number evidence its match type claims: `EXACT` requires a part number, `NORMALIZED_EXACT` requires both a part number and the normalized form. | The type could otherwise represent a state that cannot exist — a character-for-character match against no part number, reporting itself established at high confidence. That is precisely the fabricated certainty AD-009 forbids, expressed as a data structure. Enforcing it at construction keeps `is_established` a report rather than a compensation, and the rule uses only fields already in the contract, so it adds no matching or normalization logic. Weaker match types stay unconstrained: `DESCRIPTION_ONLY` *means* no part-number evidence. | Accepted (0A-FU1) |
| AD-020 | The evaluation corpus is reference data outside the runtime domain: JSON under `evaluation/`, loader and validation under `product_intelligence/evaluation/`, never a Django model and never persisted. | Evaluation asks whether answers are *good*; the domain describes what the system *is*. Mixing them would put benchmark concepts into runtime contracts and make expected answers part of application state — where a migration, a fixture load, or a research run could change them. Keeping the data outside the package also keeps it reading as the reviewable document it is. The dependency runs one way only: evaluation imports the domain to prove every case input is a valid `ResearchRequest`, so the corpus and the intake boundary cannot drift apart. | Accepted (0B) |
| AD-021 | Every case is `REAL_VERIFIED` with authoritative provenance, or `SYNTHETIC` with a construction note — enforced, separately filed, and never blended. A synthetic case may not carry source-shaped provenance. | A benchmark is only as trustworthy as its weakest citation. An invented part number presented as a real product would silently teach later phases to expect a thing that does not exist, and a fabricated source is worse than no source because a reviewer would trust it. Cases derived from real part numbers stay synthetic: the mutated request is an evaluation construction, not a claim about a product. | Accepted (0B) |
| AD-022 | Expected answers use an evaluation-only vocabulary (`EXACT_IDENTITY`, `AMBIGUOUS`, `CONFLICT`, `UNKNOWN`) rather than reusing `IdentityMatchType`, and record no query, provider, prompt, ranking, threshold, or numeric score. | The two vocabularies answer different questions: `IdentityMatchType` says by what mechanism something matched, an expectation says what class of answer is correct. A case asserting that a formatting variant resolves to a known part number is deliberately silent about whether a resolver gets there by exact comparison or by normalization — that is 2A/3C's design decision, and encoding it now would make the benchmark measure obedience to a guess instead of correctness. | Accepted (0B) |
| AD-023 | No price, stock, or lifecycle claim enters the corpus. Price evaluation will operate against preserved timestamped listing snapshots: recorded listings at time T → deterministic aggregation → expected aggregate for that snapshot. | A market price is an observation at a moment, not a property of a product. "This SSD should cost $430" would be stale within weeks and would then fail a *correct* implementation for the crime of running later — a benchmark that punishes correctness is worse than none. An expectation about arithmetic over a fixed set of recorded observations stays true permanently, and it tests what the system actually owns: the aggregation and the accept/reject decisions. | Accepted (0B) |
| AD-024 | An expected answer may be changed only with a stated reason of kind A (factually wrong), B (source changed), C (ambiguous case definition), or D (requirement changed). A failing implementation is explicitly not a valid reason. | Without this rule the corpus decays into a record of what the code already does, which measures nothing. The failure mode is quiet and rational-looking at each step — one case adjusted per phase, each time to unblock work — so the prohibition has to be written down rather than assumed. | Accepted (0B) |
| AD-025 | Persistence lives in its own Django application, `product_intelligence/runs/`, holding the project's models. The domain and the research core stay database-free, and the web layer does not own the lifecycle. 4B added `PriceIntelligenceSnapshot` as a second model (see AD-050); both live in `runs/` so no other layer carries a Django model. | Each of the three alternatives breaks something specific. A model in `domain/` would make the contracts require Django to import, contradicting AD-013 and failing the guard that enforces it. A model in `research/` would tie the engine to a database, so no part of it could be reasoned about or tested without one — and the engine is the piece most likely to be exercised in isolation. Ownership in `web/` would make a run's existence a property of the transport that created it, which is exactly the caller-coupling AD-001 exists to prevent; a run outlives its request and belongs to no client. A fourth package costs one directory and keeps the dependency arrow pointing one way: `runs` imports `domain`, never the reverse. | Accepted (1A) |
| AD-026 | A run's primary key is an application-generated random UUID, serving as both the database key and the public report identifier. Opacity is explicitly **not** access control. | The report URL `/research/<id>` has to be durable and non-enumerable, and a UUID primary key gives both without a second identifier to keep in sync — a separate public id alongside a sequential key would add a consistency obligation for no capability. Generating it in the application rather than the database means the identity exists before the first write, so nothing has to round-trip to learn it. The second half of the decision matters more than the first: unguessability is not authorization, and writing it down here is what stops a later phase from treating "the URL is hard to guess" as a security answer. Report visibility stays `UNDECIDED` per §19. | Accepted (1A) |
| AD-027 | Transitions go through one method against an explicit table; terminal states are terminal; an illegal move raises and changes nothing; assigning `state` on a saved run and calling `save()` is refused. | Two failure modes are worth engineering against. The first is silent coercion — clamping an illegal move to the nearest legal state would tell a caller a run progressed when it did not, which is AD-009's fabricated certainty wearing a state machine's clothes. The second is the bypass: a convention that says "use `transition_to`" is obeyed until the first hurried caller, and then the lifecycle rules are advisory forever. AD-014 says invariants are enforced by tests rather than documents; the same logic applies to the API itself, and the guard costs a handful of lines. Retry and reopen stay out because no phase has asked for them and a re-run is honestly a new run. | Accepted (1A) |
| AD-028 | A run records three timestamps and nothing else about its history. No event table, and no persisted failure diagnostics. | `created_at` / `started_at` / `finished_at` fully audit a lifecycle with four edges — a history table would record the same three facts in a shape justified only by transitions that do not exist. `FAILED` is a state, not a stack trace: nothing currently executes a run, so any diagnostics schema would be designed against imagined failures and would be wrong in the specific ways that matter. Research history is 8B, and the phase that first produces real failures is the one that can see what is worth keeping. | Accepted (1A) |
| AD-029 | Cross-process transition atomicity is not guaranteed. The limitation is documented in §15.7 rather than solved. | `transition_to` checks the in-memory state and writes; two concurrent writers could both pass the check and the last write would win. The honest options were to fix it, to hide it, or to state it. Fixing it means conditional updates or row locking built against a concurrency scenario the system cannot yet produce — there is no worker, no queue, and nothing that executes a run, so the fix would ship untested by anything real. Hiding it would leave a later phase trusting a guarantee that was never made. Stating it costs nothing and hands the phase that introduces a second writer both the problem and the reason it was left. | Accepted (1A) |
| AD-030 | One check constraint states the complete state/timestamp shape of a stored row, replacing the narrower "finished implies started" rule; and a run may only be *created* in `CREATED`. The database judges the row; the application judges the path. | 1A relied on application code for a rule the database was only half-checking, and the gap was not theoretical: an audit found ten invalid shapes that ordinary ORM calls persisted, including a `COMPLETED` run that never started. A guarantee that holds only when callers use the intended method is a convention, and this one is cheap to make real. One expression rather than several overlapping rules means a single place to read what a valid row is, no gap between rules to fall through, and — because every branch names a state — storage-level confinement of `state` to the vocabulary, which `choices` alone does not give. The creation rule closes the other half: without it, a run could be inserted directly into a terminal state, structurally valid and a complete fiction about what happened. What the constraint deliberately does **not** do is prove provenance: a check sees one row, never the sequence that produced it, so `QuerySet.update()` and raw SQL can still skip the transition path. That residue is documented (§15.6) rather than chased with triggers or a history table, both of which AD-028 rules out. | Accepted (1A-FU1) |
| AD-031 | The Django floor is the supported 5.2 LTS line (`>=5.2,<6.0`), not the oldest release whose API happens to compile. | 1A set the floor at 5.1 because `CheckConstraint(condition=…)` arrived there. That is a statement about syntax availability, not about whether the release is safe to run: 5.1 is out of security support, so the declaration invited an installation receiving no fixes. A dependency floor is a support commitment. The upper bound stays below 6.0 — moving to a new major line is its own decision with its own testing, not a side effect of a correction. `requires-python = ">=3.12"` is unchanged; the development environment runs Python 3.14.7, which satisfies both. | Accepted (1A-FU1) |
| AD-032 | The web layer is a Django application with no model, and its form validates by *constructing* `ResearchRequest` rather than by restating the rules. Both fields are individually optional and keep their submitted text (`strip=False`); no part-number normalization happens at the boundary. | Two policies for what valid intake is would drift, and nothing would fail when they did — a form that grew its own "at least one field" rule, or its own trimming, would silently decide what the canonical contract is supposed to decide. Constructing the contract and translating `DomainValidationError` into a visible error keeps one authority and makes the persisted values identical to what any other intake would produce. `strip=False` matters even though Django's stripping agrees with the contract today: leaving it on would mean the form quietly co-owns a normalization rule, and a later change on either side would be invisible until stored values disagreed. Normalizing a part number here would be worse still — it is a matching decision (2A/3C) taken in the one layer forbidden to make one, where one character can mean a different product. The application holds no model because a run outlives the request that created it and belongs to no caller (AD-025). | Accepted (1B) |
| AD-033 | A GET creates nothing. The browser workflow is Post/Redirect/Get, and the launcher entry point that turns `?mpn=…&description=…` into a prefilled form (no side effect) stays in 5B; 1B reserved the launcher concern for 5B; 5B resolved it as prefill-only GET, preserving no-side-effect GET semantics. | The 1B route shape is deliberately the one 5B will adapt, which makes "it would be two lines to honour the parameters now" the obvious mistake to prevent. A GET that creates records is a side effect on a method defined not to have one: a prefetch, a crawler, a bookmark, or a refresh would each start research, and the run table would fill with requests nobody made. Post/Redirect/Get is the other half — without the redirect, the page a user lands on is the submission itself, and reloading a report would silently create duplicates of it. The launcher also needs decisions 1B has not made (URL length limits, truncation policy, encoding), so implementing it early would guess at them. | Accepted (1B) |
| AD-034 | The report shell states that research execution is not connected. No spinner, no polling, no simulated delay, no placeholder price, median, seller table, or example comparable. | A progress indicator over nothing is fabricated certainty with an animation (AD-009): it tells the user work is under way, and the only honest fact is that no execution engine exists. The same reasoning rules out placeholder values — a `$0` or an `N/A median` on a page titled with a real part number is a claim the system has no evidence for, and the evidence-first rule (AD-007) means a number appears only with the listings behind it. A blank "no results exist" section is not a gap in the phase; it is the accurate report, and it is the durable place later phases fill. Displaying an evaluation-corpus case here would be worse again: benchmark truth is reference data, never a result (AD-020). | Accepted (1B) |
| AD-035 | **Amended by AD-037.** Originally: part-number normalization removes one closed, explicitly enumerated formatting allowlist — ASCII whitespace plus `-`, `_`, `/`, `.` — with ASCII-only case folding, everything else being data. | The *exclusions* stand and are the durable half of this entry: "remove every non-alphanumeric character" is rejected because it erases characters that distinguish real products and widens itself every time an unfamiliar character appears; an enumerated set makes each addition an edit someone has to defend; and broad Unicode compatibility folding is excluded because it merges code points whose identity equivalence no phase has approved, which is also why case folding is an explicit ASCII table rather than `str.upper()`. What did not stand was *removal*: deleting the enumerated characters discarded where a boundary was, not merely how it was written. See AD-037. | Amended (2A-FU1) |
| AD-036 | The 2A comparator returns only `EXACT`, `NORMALIZED_EXACT`, or `UNKNOWN`; it carries no confidence, invents no product facts, does no partial or fuzzy matching, and is wired into nothing. | Each exclusion closes a specific way a narrow primitive turns into a false conclusion. `CONFLICT` would be the comparator claiming evidence is incompatible when all it saw was two different strings. `PARTIAL` — or any containment, edit-distance, or similarity rule — would raise recall by weakening identity, which is the one trade this product cannot make: `MTFDKCC3T8TFR` is a family prefix, not an orderable part. A confidence band would equate mechanism with trustworthiness, and `EXACT` is not `HIGH`: the string matched, which says nothing about whether the source, the description, or the listing is sound. A catalog inside the comparator would take benchmark answers from the evaluation corpus and make them production resolution logic, which is test leakage with the corpus's own truth. And wiring it into the web shell or the run lifecycle would connect a comparator to a system that supplies no candidates, so anything displayed would be invented — integration belongs to the phase with real candidate evidence. A guard test asserts `runs` and `evaluation` do not import the research core. `web` has a narrow read-only research dependency (codec + display contracts, approved by AD-050); the guard test enforces an explicit symbol-level allowlist. | Accepted (2A) |
| AD-037 | Normalization canonicalizes how a structural boundary was written and never whether one exists. An internal ASCII-whitespace run is *written as* a hyphen; no separator is deleted; and `_`, `/`, `.` are data rather than spellings of a hyphen. | AD-035's implementation deleted every enumerated separator wherever it appeared, which collapsed `AB-C123`, `ABC-123`, `ABC123`, and `A-B-C-1-2-3` onto one key and reported them as the same part number. Those are false exacts, and a false exact is the failure this product is built to avoid — the first pair is the clearest: the same characters with the boundary in a different place are not the same identifier by any reading. The error was evidential, not clerical. The corpus supports exactly one substitution — SYN-0008's `bcm957504 n425g` for `BCM957504-N425G`, whitespace against a hyphen — and the implementation had generalized one case about one separator into a rule about four, then gone further and thrown position away as well. Five verified part numbers cannot establish that separator position is globally irrelevant across manufacturers, and the burden runs the other way: an equivalence is approved per separator, with evidence, or it is not approved. Preserving structure also repairs auditability, because a normalized key that keeps its boundaries shows a reviewer *why* two values matched rather than only that they did. The cost is abstention on `ABC_123` against `ABC-123` (§12.2), which is the cheap direction: a missed normalized match costs a re-query, a false exact costs a wrong price on a real order. | Accepted (2A-FU1) |
| AD-038 | The provider boundary returns provider-neutral observations. `SearchQuery` is one external search operation and is deliberately not `ResearchRequest`; a provider is a `Protocol` with one synchronous `search` method and no registry, factory, fallback chain, retry policy, or async variant. | Two different mistakes are being avoided at once. Passing `ResearchRequest` into a provider would make the adapter decide what to search for — query generation is a research decision, and one request may legitimately produce several queries, so the provider would end up owning research semantics inside a transport layer. Building a provider *framework* would be the opposite error: registries, factories, and fallback chains are machinery for a problem the project does not have, since exactly one provider arrives in 2C and nothing has shown a need for a second. A protocol with one method costs nothing to replace and nothing to carry, and the boundary's whole job is to be the thing business logic depends on instead of a vendor (AD-011). The one exception type follows the same logic: a taxonomy of timeout / quota / auth / parse failures designed before any provider has failed would be wrong in the places that matter, and 2C can subdivide it against real behaviour. | Accepted (2B) |
| AD-039 | A search result carries a price *hint* as text and a part-number *hint* as unverified published text. The contract has no numeric price field, no currency, and no match or confidence field; result URLs must be absolute `http`/`https`. | A search snippet saying `$399.99` is not a price: it may be a sale price, a monthly payment, a shipping charge, a range, a price for a multi-pack, or a different currency's symbol, and choosing among those is exactly what 3A/3B exist to do with recorded rules and rejection reasons. A `Decimal` field on this contract would let a snippet enter arithmetic as though it were a verified market observation, which is fabricated certainty (AD-009) arriving through the cheapest possible door — so the absence of the field, asserted by a test on the exact field list, is the safeguard. The part-number hint is the same argument for identity: a value a provider publishes is an observation, and calling it verified would make a vendor the authority on product identity, which AD-008 forbids. Keeping it unnormalized also keeps the two paths distinct — a *published* field is a hint, a part number *inferred* from title or snippet text is extraction (3A/3C) and must carry its own rejection reasoning. The URL rule is narrow and separate: a result is evidence only if someone can re-open it, and `javascript:`, `data:`, and `file:` values are not addresses of that kind and must not reach a report. | Accepted (2B) |
| AD-040 | Provider-native payload material is preserved as an **opaque string reference**, never as a structure business logic reads. Normalized contract fields are what the core consumes. | Real providers return more than any contract will hold, and the useful residue has to be kept — evidence-first (AD-007) means what was actually returned stays inspectable. The tempting shortcut is to attach the vendor's parsed payload as a `dict` and let callers reach into it "just for now". That is how a vendor gets into business logic permanently: one research rule reads one vendor-specific key, and the boundary that exists to make providers replaceable has been bypassed while still appearing to be in place. An opaque string cannot be read that way without a deliberate parse that no rule may perform, so the material is preserved for humans, fixtures, and later phases without becoming an interface. It is also kept verbatim rather than trimmed, because it is the artifact a recorded fixture is compared against. | Accepted (2B) |
| AD-041 | Real recorded provider fixtures begin with the first real provider (2C). 2B tests its boundary with synthetic fakes only, and no fixture is invented in advance. | A recorded fixture's whole value is that it is what a real service actually returned, so an adapter's mapping can be regression-tested offline without credentials or network. A fixture written before a provider is chosen would be a guess wearing that authority: it would pass whatever the adapter did, and it would quietly encode an imagined payload shape as the expected one — the same failure mode AD-024 forbids in the evaluation corpus. Fakes are honest about being fakes and are sufficient to prove the interface is satisfiable. Sanitization (credentials, tokens, request secrets, personal and customer data removed) is part of the policy rather than an afterthought, because the first recording will otherwise be made from a real authenticated call. | Accepted (2B) |
| AD-042 | Serper is the first real `SearchProvider`, integrated as one adapter (`providers/serper.py`) calling ordinary Google Search only; the credential is read from `SERPER_API_KEY` in the server environment inside one constructor (`from_environment`) and sent in Serper's documented header; `price_hint_text` and `part_number_hint` stay `None` for every mapped result. | A vendor had to be chosen to prove the 2B boundary against reality, and Serper's ordinary-search endpoint is the narrowest real surface that does so without also deciding a pricing-extraction question (Shopping) or an orchestration question (query generation) the roadmap has not reached yet. Reading the credential only inside one environment-backed constructor keeps the adapter testable by direct construction (`SerperSearchProvider(api_key=...)`) without the real environment, mirrors AD-005's "no secrets in the client" rule at the server edge, and matches the phase brief's instruction to keep configuration reading at the adapter/config edge rather than build an application-wide settings framework. `price_hint_text` and `part_number_hint` staying `None` is not caution for its own sake: ordinary Google Search organic results do not publish either field, confirmed against the real recorded fixture, and inventing either by regexing a snippet or a URL would be extraction (3A/3C) performed inside a transport adapter — the exact layering violation AD-039 exists to prevent. | Accepted (2C) |
| AD-043 | Page fetching enters through a second provider boundary (`providers/page.py`) with one standard-library implementation (`providers/http_page.py`). A `SearchResult`, a `FetchedPage`, and a `ListingObservation` are three distinct observations and are never collapsed. Extraction lives in the research core and takes a document *string*, so neither half imports the other. | The layering is the decision. A search snippet is a third party's description of a page; the page is what that URL returned; and a listing observation is what the document publishes. Collapsing the first two would let a snippet be reported as page evidence — precisely the conversion AD-039 refused when it kept a numeric price off `SearchResult`. Collapsing the last two would put document parsing in a transport adapter and page retrieval in the engine, which is how the research core acquires a network stack and stops being testable without one. Passing a string rather than a `FetchedPage` is what makes the separation structural rather than stylistic: the research guards already forbid `providers` imports, and a shared type would have forced either a relaxation or a domain-level contract that both layers depend on — a third thing to keep in sync for no capability. The two halves meet in a caller that holds both, which today is one manual script and tomorrow is whichever phase orchestrates research. | Accepted (3A) |
| AD-044 | The fetcher is bounded (timeout, redirects, response size, HTML-only content types), sends no credential or cookie, issues GET only, follows redirects itself, and refuses any destination resolving to a non-public address — while the documentation states plainly that this is not network isolation, and that DNS rebinding and general egress remain open at the application layer. | A fetcher consuming URLs that originated from an external search provider is an SSRF primitive unless it is built as one that is not, and the ordinary attack is not exotic: a public host that 302s to `http://169.254.169.254/`. Two implementation choices carry most of the weight and both were deliberate. Following redirects manually was necessary because `urllib` would otherwise follow them transparently and the address checks would apply to every hop except the only one that matters — the last. Assembling the opener by hand was necessary because `build_opener()` installs `FileHandler`, `FTPHandler`, and `ProxyHandler`, each of which lets a URL or an ambient environment variable send the fetch somewhere other than the public page requested. Refusing an oversized response rather than truncating it follows AD-009: a truncated document parses as though it were whole, so the failure would surface as *fewer listings*, which is a wrong answer delivered quietly rather than an error delivered loudly. The honesty clause is the other half of the decision. Closing the DNS time-of-check/time-of-use gap means owning the socket — resolving once, connecting to the pinned address, and carrying the hostname through TLS verification — which is a change to how connections are made and belongs to deployment hardening (8C), not to a phase learning what pages contain. Stating the residue costs nothing and stops a later phase from trusting a guarantee that was never made, exactly as AD-029 did for transition atomicity. | Accepted (3A) |
| AD-045 | Extraction reads only structured data a page deliberately published — `schema.org` JSON-LD first, flat product meta second and only when JSON-LD yielded nothing — and every extracted value stays raw text. No visible-text price scan exists, and none may be added. An `AggregateOffer` yields no price at all. | Three real pages sampled in this phase settle this better than argument could. One publishes `"price": "undefined"` inside a well-formed `Offer`: a converting extractor raises on it or silently drops the offer, and a reviewer sees neither. One publishes `"1055.85"` in JSON-LD and `"1,055.85"` in OpenGraph — the same money, twice, on one page, which is why the second mechanism is a fallback rather than an addition; running both would turn one offer into two observations and 4A counts observations. One publishes a price with no currency anywhere and an `availability` of `"false"`, which no vocabulary contains. Converting at this layer would mean each of those either fails or is guessed at inside a parser with nowhere to record which, whereas raw text moves the decision to 3B where "unparseable price" and "no currency" are outcomes with reasons attached. The prohibition on visible-text scanning is stronger than a preference and is recorded as permanent: the sampled storefront carries fourteen distinct dollar amounts — a shipping threshold, financing bounds, a per-instalment figure, four recommended products in markup identical to the real price element — so first-match, lowest-match, and largest-match rules each return a wrong number with total confidence. The `AggregateOffer` refusal is the same rule in miniature: a low and a high across sellers is a range, and picking an end is lowest-wins wearing a schema name. Parsing with `parse_float=str` is what makes "raw" true rather than aspirational — a float has already discarded how the page wrote the number. | Accepted (3A) |
| AD-046 | A raw price becomes `Decimal` only when it names one unambiguous amount; anything naming a range, a discount, or a recurring payment abstains with `AMBIGUOUS_PRICE`, and anything else unparseable abstains with `INVALID_PRICE` — never a chosen amount, never `Decimal("0")`. Currency normalizes to a small conservative code set with no symbol treated as globally unique (`$` and `¥` are never mapped, embedded in a price or not), and no exchange-rate conversion exists anywhere, in this phase or any later one. **An unambiguous currency embedded directly in `price_text` (`"EUR 100"`, `"100 EUR"`, `"€100"`) is real currency evidence and is reconciled with `currency_text` rather than discarded**: agreement (or one source alone) yields that currency; disagreement between the two yields `currency_code=None` plus a recorded `CONFLICTING_CURRENCY` issue, without discarding an otherwise-valid `price_amount`. A price decorated with a currency marker on both sides (`"EUR 100 USD"`, `"$100 EUR"`) never normalizes cleanly, agreeing or not. | `"from $399"`, `"$399 - $449"`, `"$33/mo"`, and `"You save $565"` each contain a syntactically valid-looking number, and picking any of them — first, lowest, largest, or "the one after the word 'from'" — would be the identical mistake 3A already refused for visible-text scanning (AD-045), moved one layer later where it would be easier to excuse as "just normalization". `"undefined"` becoming `Decimal("0")` would be worse than raising: a template failure would silently enter arithmetic as a real, cheap price. On currency, `$` prices four different national currencies and `¥` prices two; mapping either to one guess is the fabricated certainty AD-009 already forbids, so both stay unmapped even though doing so leaves some real prices with `currency_code=None`. FX conversion is excluded on the same evidentiary standard as everything else in this system: a rate is itself a market observation with its own source and retrieval time, and applying one silently would manufacture a number no evidence supports — §16 already committed to this for 4A, and 3B is the first phase in a position to violate it by convenience. The reconciliation rule closes a gap found before the phase was frozen: an earlier draft derived `currency_code` from `currency_text` alone, so `price_text="EUR 100"` beside `currency_text="USD"` silently normalized to `currency_code="USD"` — contradictory evidence producing a clean, confident, wrong answer, which is exactly the false confidence AD-009 forbids. Discarding the embedded evidence instead (keeping `currency_text` as the sole source) would have been equally wrong in the other direction: a page that plainly writes `"EUR 100"` and nothing else is not thereby evidence-free about its own currency. Refusing doubly-decorated text is the same abstention discipline applied to the decoration itself, not just the digits: a regex with two independently optional decoration slots can match `"EUR 100 USD"` structurally, and treating that as one clean price/currency pair — by picking a side or by inferring agreement — would be a guess wearing a successful parse. | Accepted (3B) |
| AD-047 | Quantity, pack size, and unit-price normalization were not implemented in 3B, and `ListingObservation` was not extended to carry raw fields for them. | The phase instructions required checking real evidence before building: an audit of every field in all five recorded 3A fixtures found no structured field on any of them meaning "this offer sells N units for this price" — an inventory count, a minimum-order quantity, and a capacity figure are each a different fact, and none is pack size. Building the normalization logic anyway would mean inventing a raw input to feed it, most plausibly by parsing a product title (`"3.84TB"`, `"MZ-QL23T800"`) — exactly the guess 3A's own MPN-in-title exclusion already rejected for identity, applied here to commercial quantity instead. Extending `ListingObservation` speculatively would also break 3A's own precedent: `ExtractionMethod` deliberately carries no member for an unbuilt mechanism, on the stated principle that a vocabulary entry nothing produces is a placeholder for behaviour that does not exist. The absence is recorded here, in §16.2, and in the completion report specifically so 3C is not the phase that discovers it by surprise. | Accepted (3B) |
| AD-048 | Only an explicit MPN field carrying `EXACT` or `NORMALIZED_EXACT` (2A) is automatically accepted; SKU and title evidence alone never establish MPN identity; `PARTIAL` is informative but never price-eligible identity evidence. | Three concrete risks are being closed. First: a SKU is a retailer's internal identifier and may equal an MPN by coincidence, by convention, or never — treating it as MPN evidence would let a false match through every time a retailer happens to reuse the manufacturer's format. Second: title text is free-form marketing prose where the MPN may appear as a contained token (`"Samsung MZ-QL23T800 Ultra"`) and accepting it would be matching a substring, which is precisely the partial-identity trap that costs a wrong price on a real order. Third: partial overlap (`MTFDKCC3T8TFR` vs `MTFDKCC3T8TFR-1BC1ZABYY`) looks like evidence but is exactly the family-prefix confusion the system must avoid — PARTIAL does not establish requested-product identity and therefore is not price-eligible evidence. The acceptance rule is therefore narrow: one explicit structured MPN field, one deterministic comparator (2A), and nothing weaker crosses the line. When no explicit MPN is published, the listing is `REJECTED` with `NO_EXPLICIT_MPN_EVIDENCE`, not `UNKNOWN` — the absence of evidence is recorded, not left silent. A narrow `mpn:` wrapper cleanup is permitted because one recorded page (`exxactcorp_pm9a3_mz_ql23t800.html`) publishes its MPN as `"mpn:MZ-QL23T800"`, and the `mpn:` prefix is a field-label wrapper, not the identifier itself. It applies to the explicit MPN field only, is not generalized to arbitrary `key:` stripping, and leaves the 2A normalizer unchanged. | Accepted (3C) |
| AD-049 | Aggregation groups identity-accepted listings by exact currency + known condition, computes count/low/median/high from each bucket, derives confidence LOW/MEDIUM from observation count, and excludes every non-accepted or ineligible listing with a recorded reason. Exact duplicate input values refused at the boundary. No FX conversion, no outlier removal, no broad market-listing deduplication, no LLM confidence, no invented evidence, no availability eligibility rule. | Grouping by exact currency (never cross-currency) and known condition (UNKNOWN excluded, not grouped) keeps comparable pools real: a $100 USD price and a $100 EUR price are not the same price, and a NEW listing and a REFURBISHED listing serve different market expectations. Median uses custom exact Decimal midpoint for even counts — no `statistics.median` dependency. Confidence derived from count (`LOW` for 1-2, `MEDIUM` for >=3) tells the user how many independent observations support the number. 4A never produces `HIGH` or `VERY_HIGH`. Exact duplicate INPUT VALUES (two ListingIdentityAssessment objects equal by value) are refused at the input boundary with `ValueError` — the check is value-based, not identity-based, so separately constructed equal objects are caught. No broad market-listing deduplication exists: genuinely different assessments with the same price, currency, and condition are not duplicates because their evidence (source, seller, observation) differs. The exclusion discipline follows AD-007: evidence-first means the user can see not only what was accepted but why each rejected or ineligible listing was excluded. No FX conversion, no outlier removal, no unit-price inference, no manual override — those would each add a decision the system has no evidence to make and no mechanism to audit. | Accepted (4A) |
| AD-050 | One versioned `PriceIntelligenceSnapshot` per `ResearchRun`, persisted in `runs/`, using the `ResearchRun` UUID as the snapshot identity. The snapshot preserves a `PriceAggregationResult` as opaque versioned JSON (`schema_version` + `payload`) with a `created_at` timestamp. A separate codec module in `research/price_result_codec.py` encodes and decodes the result: pure, no Django, no I/O, Decimal preserved as strings, enums explicit, nested contracts reconstructed through normal constructors. 4B reads and presents the snapshot at `/research/<uuid>` as a read-only report. It does not execute research. Request-provenance mismatch or corrupt payload fails closed with no price numbers rendered. | `PriceAggregationResult` is the durable price intelligence answer for one run. The report URL `/research/<uuid>` must survive across requests and deployments, so the result it renders must be persisted. The `ResearchRun` UUID already identifies the result uniquely — a second identifier would add a consistency obligation for no capability. Naming it `PriceIntelligenceSnapshot` rather than `ResearchResult` is deliberate: it preserves the price pipeline evidence (listing observations through identity assessments through aggregation) but is not the complete execution evidence store (it cannot represent search candidates never fetched, page-fetch failures, or pages producing zero observations — that is 4C's question). Versioned opaque JSON with a decoder that fails closed on unknown versions means the report stays interpretable and never renders partially-corrupt data as verified. The codec lives in `research/` as a pure module because it transforms research-layer contracts to and from JSON — it is serialization discipline, not persistence logic, and must not touch Django. | Accepted (4B architecture checkpoint) · IMPLEMENTED (4B) |
| AD-051 | Research orchestration is a separate application layer (`execution/`) and phase (4C), rather than living in `research/` or `web/`. `execution/` coordinates one `ResearchRun` through provider I/O and deterministic research primitives. Deterministic research and evidence decisions — identity resolution, listing acceptance/rejection, price eligibility, aggregation semantics — remain owned by `research/`. `execution/` invokes those decision primitives but must not reimplement or override them. `execution/` may import `domain`, `research`, `providers`, and `runs`, but must not import `web/`. `research/` remains pure and must not import `execution`, `providers`, `runs`, or Django. `web/` may invoke execution but must not carry research semantics. | The previous PLAN stated that `research/` owns orchestration. But `research/` is intentionally pure — its guard tests enforce stdlib-only imports and forbid persistence, provider, network, and Django dependencies. Real orchestration must coordinate all of those. Putting orchestration in `web/` would make research semantics a property of the transport layer, violating caller-independence (AD-001): the core would then be structured around how the browser submits a request rather than around the canonical `ResearchRequest`. The execution layer sits between them: it imports what it needs to run a pipeline, but stays independent of which client triggered the run. This preserves both boundaries — `research/` stays testable without a database or network, and `web/` stays a presentation and intake layer. Coordination is not authority: `execution/` orchestrates the pipeline steps but does not make evidence decisions — listing acceptance, price eligibility, and identity resolution remain `research/` primitives that `execution/` calls, not reimplements. *Note: `execution/` was created in 4C-B alongside the backend orchestration implementation.* | Accepted (4B architecture checkpoint) |
| AD-052 | `PriceIntelligenceSnapshot` is not the complete research-execution evidence store. It preserves evidence reachable through `ListingObservation` → `NormalizedListingObservation` → `ListingIdentityAssessment` → `PriceAggregationResult`. It cannot represent search candidates never fetched, page-fetch failures, blocked pages, or fetched pages producing zero observations. 4C must decide how those execution attempts and outcomes are preserved before claiming end-to-end evidence completeness. | The snapshot is a price result, not an execution log. A search that returns 10 candidates, of which 3 were fetched, 2 were blocked, and 1 produced zero observations — the snapshot can only represent the three that yielded observations and their downstream assessments. The other seven execution events are silently lost. That is acceptable for 4B's read-only report: it renders what the aggregation produced, and says honestly when nothing exists. But 4C, which owns the full orchestration pipeline, must decide whether to preserve execution evidence beyond what the aggregation carries. That decision depends on whether a partial run's diagnostic value justifies additional persistence surface — a question 4C can answer with real failure data rather than speculation. | Accepted (4B architecture checkpoint) |
| AD-053 | Human review for AI-assisted semantic matches uses a separate authority overlay. The deterministic `ListingIdentityAssessment` snapshot is never mutated. `AI_ASSISTED_MATCH` is a disposition on `AiAssistedMatchResult`, not a decision on the snapshot assessment. Human confirmation creates a run-scoped `AiAssistedReviewCandidate` with states UNREVIEWED/CONFIRMED/REJECTED. Machine Price (4A aggregation) remains deterministic-only. Reviewed Price is a distinct aggregation contract that includes deterministic ACCEPTED + human-CONFIRMED listings, with per-listing origin (`DETERMINISTIC`/`HUMAN_CONFIRMED`). Human confirmation changes identity authority only — price eligibility still follows deterministic non-identity rules (numeric Decimal, comparable currency, known condition). Candidate binding fails closed. No reviewer identity or authentication was introduced. | Semantic matching (FU3B) produces `AI_ASSISTED_MATCH` dispositions that are intentionally excluded from 4A aggregation. These matches have valid evidence but the system has no way to verify semantic correctness automatically. Human review lets a person confirm or reject these candidates on the report page. The authority model preserves the invariant that deterministic identity is the only automatic authority: the snapshot assessment stays REJECTED for human-confirmed listings. A separate aggregation contract (`aggregate_reviewed_listing_prices`) reads human confirmation state and produces `ReviewedPriceAggregationResult` with origin tracking. This avoids polluting the frozen 4A contract while providing a usable reviewed price view. The candidate model (`AiAssistedReviewCandidate`) is run-scoped with immutable semantic provenance fields, and the review service uses conditional database updates for concurrency safety. Web performs binding validation before any mutation. | Accepted (HUMAN-REVIEW) |
| AD-054 | 6A/6B/6C responsibility split: 6A is a pure specification framework; 6B supplies the first category-specific schema; 6C acquires, extracts, and normalizes real specification evidence and invokes 6A resolution. | Evidence/authority contracts must precede extraction. Full 6A semantic contract: §22.0. §22.0 also defines the identity/specification provenance-binding chain: every observation binds to an established ProductIdentity and SpecificationDefinition, every resolution is self-auditing over a single identity/spec pair, and ProductSpecificationSet completeness invariants make cross-product evidence mechanically rejectable. 6A defines SpecificationDefinition, SpecificationValue, SpecificationObservation, NormalizedSpecificationObservation, SpecificationResolution, CategorySchema, and ProductSpecificationSet as a deterministic, caller-independent, Django-free, persistence-free, network-free framework. 6A performs no extraction, no LLM call, and no reuse of the frozen FU3A/FU3B semantic runtime. Source authority (AUTHORITATIVE/SECONDARY) is distinguished from extraction authority: an authoritative source does not make an LLM interpretation authoritative. 6B supplies the first category-specific specification schema (Enterprise SSD preferred). 6C acquires specification evidence from approved sources, extracts raw specification observations, preserves source provenance, normalizes using the 6B category schema, and feeds normalized evidence into the 6A deterministic resolver to produce ProductSpecificationSet results. Resolution states: UNKNOWN (zero usable canonical values), VERIFIED (one canonical value with AUTHORITATIVE support), UNVERIFIED (one canonical value with SECONDARY-only support), CONFLICT (more than one canonical value). No majority voting — evidence multiplicity does not vote truth into existence. 7A-7C depend on 6A/6B/6C (framework + category schema + real specification evidence), not merely on schema definitions. | Accepted (architecture documentation) |
| AD-055 | Enterprise SSD finalized as first 6B category; 12-field schema v1; strict abstaining deterministic normalization; no extraction, no resolution, no authority inference; 6C remains evidence acquisition/extraction boundary. | 6A framework provides the generic contracts; 6B instantiates the first real category using them. The 12-field v1 schema is narrow enough that each field has a clear deterministic normalization meaning, yet broad enough to support later comparable-product research across enterprise SSD products. Normalization is representation-only: it changes how a raw value is represented, not whether it is true or authoritative. Composite/ambiguous values abstain with explicit issue codes rather than guessing. 6C is responsible for turning real source material into specification observations that this schema can normalize. | Accepted (6B implementation) |
| AD-056 | 6C uses explicit approved sources and existing PageFetcher; deterministic structured extraction via supportSpecsData embedded JSON (var supportSpecsData = JSON.parse('...')); source authority remains explicit (never hostname-inferred); normalization uses frozen 6B (with evidence-backed corrective addition: "2.5in" -> "2.5-inch"); resolution uses frozen 6A; fetch/no-evidence outcomes remain auditable; no LLM implemented; Samsung PM9A3 page accessible but NO_OBSERVATIONS (spec table JS-rendered); exact MPN record selection; only "Form Factor" label mapping currently evidenced; provenance/source-outcome audits (multiplicity-aware); final_url validation; raw value exact preservation. | 6C owns the complete evidence acquisition pipeline: explicit approved-source descriptors (source_url validated through require_fetchable_url at construction), existing PageFetcher acquisition (PageFetcher protocol imported from providers.page, not HttpPageFetcher concrete), deterministic structured extraction (var supportSpecsData = JSON.parse('...') demonstrated by Seagate Nytro 5050), exact MPN record selection (skuNumber match), raw provenance preservation (exact source value), frozen 6B normalization (with evidence-backed "2.5in" correction), frozen 6A resolution, complete ProductSpecificationSet with explicit UNKNOWN, and auditable source outcomes (EXTRACTED/NO_OBSERVATIONS/FETCH_FAILED/SOURCE_REFUSED) with self-consistency validation and final_url validation. Source outcomes preserve complete source descriptor including authority. Result audit enforces sum(EXTRACTED observation_count) == len(normalized_observations). Provenance trace is multiplicity-aware: each EXTRACTED outcome contributes capacity equal to observation_count. No source discovery or search. No LLM extractor — deterministic-first. Research extraction module is pure (receives text, produces observations). No persistence/web. The Samsung PM9A3 manufacturer page is accessible via static HTTP but produces NO_OBSERVATIONS (spec table rendered by Next.js React components). No real manufacturer fixture has demonstrated JSON-LD, HTML tables, or definition lists as extraction mechanisms. Only the supportSpecsData embedded JSON structure is accepted. | Accepted (6C implementation) |
| AD-057 | 7A candidate discovery is evidence-first and distinct from similarity: explicit AUTHORITATIVE manufacturer catalog sources produce raw candidate observations; frozen 2A excludes the target and groups only exact/normalized-exact candidate identities; no SearchProvider, LLM, spec filtering, scoring, ranking, or persistence is introduced. | Candidate != comparable. 7A discovers product identities from approved catalog sources; 7B scores similarity. ProductIdentity is NOT reused for discovered candidates (it represents the requested product, not catalog rows). supportSpecsData is the first mechanism. Target-self exclusion uses frozen 2A compare_part_numbers(). Deduplication uses frozen 2A normalize_part_number() semantics. No spec-based pre-filtering (that is 7B). No score/rank fields on candidates. Result is self-auditing. | Accepted (7A implementation) |
| AD-058 | 7B deterministic similarity scoring: VERIFIED-only field comparison, 12-field equal weight, Decimal min/max ratio for numeric fields, candidate ProductIdentity bridge (EXACT, no manufacturer guessed), evidence_coverage and evidence_weighted_similarity, one-fetch-per-source execution reusing frozen 6C extraction per candidate identity, self-validating contracts, field score self-validation, exact scalar types, execution-owned EnterpriseSsdSimilarityResult with 7A source binding, retained source outcomes and provenance audit. | 7B computes auditable similarity evidence between target and candidate specifications. Similarity != compatibility certification. VERIFIED-only scoring: UNKNOWN/UNVERIFIED/CONFLICT states are not mismatches. 12 fields have equal weight (no domain-business weights). DECIMAL fields use min/max ratio (positive values), TEXT/ENUM/BOOLEAN use exact canonical equality. Field score self-validation: SpecificationSimilarityFieldAssessment recomputes actual score from raw resolutions, rejecting wrong-but-in-range supplied values. Exact scalar types: scored_field_count must be int (not bool/float), evidence_coverage/observed_similarity/evidence_weighted_similarity must be Decimal (not int/float/bool). evidence_coverage = scored/12, evidence_weighted_similarity = sum/12. Candidate ProductIdentity bridge uses EXACT match type, rejects non-AUTHORITATIVE evidence, and ComparableCandidateSpecificationProfile enforces exact bridge output identity (no enriched metadata). Execution fetches each unique source ONCE, calls frozen 6C extraction per candidate identity. EnterpriseSsdSimilarityResult is execution-owned: exact ComparableCandidateDiscoveryResult type (no duck typing, TypeError BEFORE fetch), 7A source binding (canonical EXTRACTED source descriptors derived from frozen 7A result, exact object identity enforced — copied/value-equal substitutes rejected, count and order audited), retained source outcomes, final_url structurally validated, candidate spec evidence traced to FETCHED 7B outcomes (provenance audit). Real Seagate fixture: 80 candidates, each with 1 scoreable field (Form Factor), coverage = 1/12. Evidence too sparse for useful differentiation. | Accepted (7B implementation) |
| AD-059 | 6D Authoritative Datasheet Specification Enrichment: manufacturer PDF datasheet acquisition through provider-neutral DocumentFetcher boundary; concrete HttpPdfFetcher (stdlib urllib); pure research table interpretation (MPN -> table -> column -> row binding, unit incorporation); frozen 6B normalization + frozen 6A resolution; 7A-grounded authority chain (derive_datasheet_source_from_discovery); public API requires frozen ComparableCandidateDiscoveryResult + exact EXTRACTED outcome (identity-verified member) — arbitrary DatasheetSource objects rejected; batch shared PDF fetch; bounded parser exception taxonomy (pdfminer only, RuntimeError propagates); fully self-auditing SpecificationEnrichmentResult (raw->outcome->normalized->resolution provenance); 6C+6D evidence composition (normalize + re-resolve); abstention paths return valid empty result (zero source_outcomes, all UNKNOWN). | 6D extends specification evidence capability beyond frozen 6C extraction. Added after 7B freeze because frozen 7B revealed only 1/12 candidate evidence coverage. Provider-neutral document boundary. Concrete PDF fetcher (stdlib urllib, no browser). Pure research layer table interpretation (no PDF parser in research/). Six-field allowlist: capacity, sequential_read, sequential_write, random_read_iops, random_write_iops, endurance_dwpd. Support-record datasheet-link extraction from var supportSpecsData JSON. AUTHORITATIVE-only enforcement. Bounded model-row grammar (3 exact forms). Whole-PDF MPN uniqueness. Raw MPN exactness. Bounded parser exception handling (pdfminer/pdfplumber only, programming errors propagate). Self-auditing result. 6C+6D evidence composition. Real Seagate fixture: Nytro 5550/5350 datasheet PDF (8 pages, 15 tables). XP15360SE70005: 6 VERIFIED observations. Candidate composition: scored_field_count=7, evidence_coverage=7/12. | Accepted (6D implementation) |
| AD-060 | PROD-FIX1 production corrections (canonical spec §26.10): (1) the Internal Vendor adapter supports BOTH the canonical JSON wrapper and the production section-oriented response, parsed by a strict bounded recursive-descent literal parser (no eval/literal_eval, three exact section labels only, exact `{Not Found}` bounded marker, Decimal-exact numbers); the allowlist mappers remain the sole sensitive-data boundary. (2) Compact Quote price formatting renders no-symbol currencies once (`ZAR 30,999.0`), never code-as-prefix plus code-suffix. (3) AI-assisted semantic matches render immediately after Compact quote summary (presentation order only). (4) A valid run-scoped human-CONFIRMED semantic candidate contributes ONE Compact Quote row for the SAME run via a projection-layer extension: identity authority only; price/currency/condition exactly the persisted normalized values (UNKNOWN condition stays Unknown); explicit "Human Confirmed" provenance; persisted FX evidence only; the frozen PriceIntelligenceSnapshot and Machine Price are never mutated; UNREVIEWED/REJECTED/invalid-binding/cross-run candidates never enter; Undo removes the row on the next GET; historical GET stays zero-live-I/O. (5) The new-research form carries a front-end-only duplicate-click guard (disable + `Researching…`) — explicitly NOT a backend dedupe guarantee. (6) NO insecure TLS bypass, unverified context, or HTTP fallback was added for the ECB trust-chain failure, and regression tests mechanically guard against future bypasses. **Amended by AD-061 (FU1):** items (1) and (4) had production-fidelity / authority-ownership defects corrected by the bounded follow-up; item (6) no longer records an operational CA-store repair as an outstanding action (see AD-061). | Defects were discovered in real production use of the deployed PILOT-RELEASE-2 runtime. Each correction is the minimal bounded change to the identified defect: the Vendor parser adds a second supported upstream contract without weakening the allowlist privacy boundary; the currency fix changes display formatting only; the section move is template ordering only; the confirm->quote path reuses the existing fail-closed binding validation and adds a display projection (the frozen 4A/Reviewed Price authority contracts are untouched); the submit guard is client UX only; the TLS item preserves secure verification. No 8A caching, no new providers, no new models, no migrations. | SUPERSEDED IN PART BY AD-061 (PILOT-RELEASE-2-PROD-FIX1-FU1) |
| AD-061 | PROD-FIX1-FU1 production review-blocker closure (canonical spec §26.11): (1) VENDOR WIRE FIDELITY — the adapter now supports the ACTUAL hybrid production Ingram placement (explicit `vendorPartNumber` + nested `pricing` customerPrice/retailPrice/currencyCode + TOP-LEVEL boolean availability + TOP-LEVEL `Avl_Quantity`) through the same bounded availability truth table (contradiction => UNKNOWN fail-closed; false+0 => OUT_OF_STOCK/0; true+positive => IN_STOCK), with the canonical nested form and flat compatibility form retained and separately tested (the flat form is NOT described as the only/exact production wire shape); the integration path proves the faithful hybrid Ingram + REAL nested Synnex EU (`OnlineCheck.Header.CurrencyCode`, `OnlineCheck.Item.ManufacturerItemIdentifier/UnitPriceAmount/AvailabilityTotal`) with fake/redacted SessionId/BuyerAccountId/SystemId at their realistic structural locations, stripped by the allowlist; section-scanner documentation and behavior are reconciled — only the three exact line-anchored labels establish sections, a COMPLETE bounded literal is authoritative, and unknown/interstitial text after it is never parsed into data nor allowed to poison the section, while malformed content INSIDE a literal still fails that source closed (no generic HTML scraping). (2) HUMAN-CONFIRMED AUTHORITY OWNERSHIP — the single pure candidate-to-assessment binding primitive (`research.matching.is_review_candidate_binding_valid`) is shared by the web GET/POST paths and both historical replay boundaries (no divergent rule copies; the 8-step POST validation is unchanged in strength); both replay entry points DERIVE the effective human-confirmed selection from persisted state (`derive_human_confirmed_assessment_indices`: CONFIRMED + this run + in-range index + full binding + human-review eligibility + persisted price/currency) and no longer accept ANY caller-supplied index — a bare integer can never mint HUMAN_CONFIRMED authority; the lowest-level pure projection helper is retained as an already-authorized-selection consumer with that contract stated; Machine Price untouched; human review run-scoped; historical GET zero-live-I/O. (3) ECB EVIDENCE CORRECTION — a later SECURE retry from the same production Python runtime (no certifi install, no manual certificate, no fx.py change, no TLS-verification bypass; observation date 2026-09-24, USD 1.1367, ZAR 18.6836) succeeded, so the documentation no longer states an unproven root cause or an outstanding CA-trust-store installation action as fact; the transient failure, its correct FxNetworkError classification, the run completing without ResearchFxSnapshot, and the retained failure-path regression tests are preserved as recorded evidence; NO TLS workaround was added or is required. (4) REVIEWED PRICE WORDING — the Reviewed Price summary now derives the truthful price-contributing counts from the reviewed buckets themselves (per-bucket `human_confirmed_count` / `deterministic_count` sums) instead of overstating them with the validated-CONFIRMED-candidate count; reviewed-price eligibility is NOT changed to make the count match. | Bounded append-only corrective follow-up to the independently reviewed PROD-FIX1 commit (8811104): correct ONLY the review blockers and any directly necessary tests/docs; retain the previous implementation. | IMPLEMENTED / PENDING FINAL REVIEW (PILOT-RELEASE-2-PROD-FIX1-FU1) |
| AD-062 | PROD-FIX1-FU2 final review-blocker closure (canonical spec §26.12): the PUBLIC (denied-branch) historical compact quote replay now OWNS its price/currency/condition evidence authority exactly like the authorized replay. `replay_public_compact_quote_projection` no longer accepts ANY caller-supplied `PriceAggregationResult` (the `price_result` parameter is removed; the only parameter is `run`). It verifies the run is a real ResearchRun, loads `PriceIntelligenceSnapshot.objects.get(run=run)`, decodes it through the canonical price-result codec, verifies `decoded.request == run.to_research_request()`, and uses THAT decoded persisted result for the frozen public bucket projection, the shared human-confirmed binding derivation, and the human-confirmed price/currency/condition evidence. A same-request cross-run result — identical source URL / product title / MPN field / SKU / evidence source, different persisted price — can no longer substitute for the persisted snapshot, so a CONFIRMED candidate's identity authority can never be exercised over another run's price evidence (historical report immutability; run-scoped evidence authority; confirmation establishes identity authority only over the persisted evidence belonging to that same run). Fail-closed: missing snapshot (DoesNotExist, the existing persisted-artifact behavior), malformed payload / unsupported schema version (PriceResultCodecError), request-provenance-corrupt snapshot (CompactQuoteProjectionError). The denied branch remains vendor-free: NO ResearchSupplementSnapshot read, NO commercial supplement codec import, NO Vendor/Search/Page/ECB- live/Semantic/network work; persisted ResearchFxSnapshot remains allowed; zero live I/O. The authorized replay (`replay_compact_quote_projection`), Machine Price, and Human Review state semantics are UNCHANGED. | Final independent review of FU1 blocked on the public replay trusting caller-supplied price evidence: request equality alone does not prove the evidence is THIS run's persisted snapshot, and the shared binding primitive legitimately matches across same-request runs with identical identity fields. The correction is the minimal bounded change: the denied replay loads its own authority source, removing the caller-owned input rather than comparing against it. | IMPLEMENTED / PENDING FINAL REVIEW (PILOT-RELEASE-2-PROD-FIX1-FU2) |
| AD-063 | B1 production semantic PRIMARY route promotion (canonical spec §26.17): the code-pinned production semantic route moves from `amax/nemotron-3-super` to `amax/qwen3.8-27b` as PRIMARY; the FALLBACK stays byte-for-byte `vllm-262k/Qwen3.6-27B-262K`. The only production change is `PRIMARY_MODEL` in `product_intelligence/semantic/runtime.py` (plus its pinned-route docstring block). Everything else is frozen: fallback on execution failure only (explicit allowlist; a valid primary decision is FINAL; semantic disagreement never triggers fallback); temperature 0.0 exact float / max_tokens 32768 / request-timeout behavior; prompt v1.1, parser, response schema, enums, validation, reason codes; deterministic identity matching, semantic eligibility, `_map_semantic_decision`, AI_ASSISTED_MATCH (MATCH only) authority and its 4A exclusion, HARD_CONFLICT, Working Quote, Reviewed Price, human confirmation, commercial/vendor authority, execution evidence; the frozen A1 promotion-regression facility and its evaluation-only model catalog; the qualification corpus. Nemotron remains a qualified/reference model but is NOT the production fallback (Nemotron and Qwen 3.8 share provider `amax`; the fallback exists for provider-level execution redundancy). | Reviewer decision based on frozen, independently reviewed evidence: the 64-case FULL qualification of `amax/qwen3.8-27b` (100% valid, 96.88% accuracy, 100% MATCH precision, 85.71% MATCH recall, 0 false MATCH, safety cost 2, all hard gates PASS — matching the historical qualified Nemotron headline metrics and wrong-case IDs), the A1 production-shaped live promotion regression (22 processed / 16 semantic-called cases, both models passing all six objective promotion gates), and human review closing the two surfaced disagreements (SPR-0009: no authority expansion; SPR-0020: candidate SKU provides exact target identity, supporting the AI_ASSISTED_MATCH authority). No caller-configurable routing, no model override surface, no third provider. | IMPLEMENTED / PENDING FINAL REVIEW (SEMANTIC-QWEN38-PRODUCTION-PROMOTION-B1) |
| AD-064 | 8A-FX-A1 canonical ECB observation cache (canonical spec §26.18; design lineage 8A-PRE audit + 8A-FX-DESIGN + 8A-FX-DESIGN-FU1, all reviewed): the first safe caching slice — cross-run reuse of the canonical production ECB daily FX observation set. (1) ELIGIBILITY: cache active ONLY on the canonical default path, declared at the canonical-default construction site (`fx_cache_eligible = fx_provider is None`, before `EcbFxProvider()` construction); ANY explicitly injected provider (fake, EcbFxProvider instance, subclass, wrapper, any FxProvider-compatible object) unconditionally bypasses the cache (zero store reads/writes) and executes the existing live acquisition contract byte-for-byte; no isinstance/issubclass/provider-class-identity eligibility logic exists (mechanically guarded). (2) USD-ONLY: currency discovery precedes any cache work; USD-only runs perform zero provider calls AND zero cache/store work. (3) FEED IDENTITY: one stable canonical identifier `FX_FEED_ID_ECB_DAILY = "ecb:eurofxref-daily"` in providers/fx.py, bound to the eurofxref-daily.xml endpoint + provider_id "ECB" + base_currency "EUR" (mirror-locked); not a class name; not user-configurable. (4) STORE: new `runs.FxObservationStore` (migration 0011) — cross-run ACQUISITION CONTENT (not run evidence; no ResearchRun relation; no cascade; not ResearchFxSnapshot/PriceIntelligenceSnapshot/ExecutionEvidenceRecord/ResearchSupplementSnapshot/Django CACHES): feed_id, provider_id, base_currency, observation_date, content_sha256, full-document payload through the reused fail-closed FX codec V1, original_retrieved_at (IMMUTABLE provider instant), last_proven_at (timezone-aware proof instant, never truncated to a date), created_at; UniqueConstraint (feed_id, observation_date, content_sha256); latest-selection index. (5) CONTENT IDENTITY: pure research contract `research/fx_cache_contract.py` (stdlib only, no Django/provider/I/O): canonical SHA-256 over byte-stable JSON of the FULL PARSED rate observation (provider + base + observation_date + rates sorted by code, exact str(Decimal) text; raw XML never hashed/persisted; no dict-order/locale/float dependence); same observation_date + changed rates (correction) => distinct digest => distinct row (superseded revision retained as VALID_HISTORICAL, never overwritten). (6) PROJECTION: `project_required_rates` — full set -> required currencies, document order preserved, mirrors the provider's own filter (mirror-locked) so LIVE and CACHE_HIT run payloads are byte-identical for the same document; required_currencies is a projection input, never cache identity. (7) FRESHNESS: pure predicate `no_publication_possible_between(T, N, zone)` over ACTUAL aware instants (naive => TypeError; T > N => ValueError; zone = Europe/Brussels via zoneinfo; DST-aware; system-local timezone never consulted): reuse possible only while EVERY Europe/Brussels calendar day overlapping the CLOSED interval [T, N] is Saturday/Sunday (weekend stretch [Sat 00:00, Mon 00:00 CET/CEST)); working days: NO reuse ever (a working-day proof covers no N >= T); TARGET closing days treated conservatively as working days (no calendar data, no invented holidays); no numeric TTL; explicit conservative policy, NOT a claim of physical ECB incapability. (8) LIVE PATH: one full-set fetch (requested_currencies=None) -> feed-binding validation (contract defect propagates) -> digest -> persist/reconcile in the store's OWN transaction (before the run's atomic final publication) -> last_proven_at set only on successful live observation -> project -> existing per-run FX codec V1 -> run's ResearchFxSnapshot acquisition="LIVE"; original provider retrieved_at preserved. (9) CACHE_HIT PATH: latest stored observation -> fail-closed decode + integrity validation (digest binding, feed invariants, cross-field consistency, impossible stored timestamps) -> freshness predicate on the row's ACTUAL last_proven_at -> if reusable: ZERO ECB calls, original retrieved_at preserved, projection from the full cached set, run's own snapshot acquisition="CACHE_HIT"; never masquerades as LIVE. (10) FAILURES: malformed/unsupported/corrupt EXISTING cache payload is NOT a cache miss — it PROPAGATES (fail closed; never caught into a silent live fallback; row never deleted); only "no row" is an ordinary miss; live FxProviderError remains NONFATAL (no snapshot, store untouched); uniqueness race reconciled ONLY for the specifically understood race (competing row for the exact content identity; exact semantic/content identity validated; convergent conditional last_proven_at re-proof; otherwise fail closed); unrelated IntegrityError/other storage errors propagate; cache persistence failure after live success propagates; no distributed locking, no select_for_update. (11) PROVENANCE: additive `ResearchFxSnapshot.acquisition` (LIVE/CACHE_HIT, default LIVE; migration preserves all existing rows as LIVE); REPLAY is a read behavior (compact_quote_replay reads the run's own snapshot with zero live provider calls and zero cache acquisition), never a stored value, never mutates the persisted value. (12) PUBLICATION ATOMICITY: the per-run ResearchFxSnapshot remains part of the run's atomic final publication; the store row has different ownership/lifetime (a successfully persisted store row survives a later failed run publication and must not imply the run completed; it carries no run authority). (13) PRESENTATION: one additive bounded report line (ECB reference date + original provider retrieval instant + LIVE/CACHE_HIT label) on both replay branches; no DB IDs, raw cache keys, exception text, provider raw body, or implementation details exposed; GET remains zero-live and never reads the store. (14) AUTHORITY INVARIANTS UNCHANGED (re-proven): frozen 4A public market authority (Machine Price snapshot bytes identical across LIVE/CACHE_HIT/FX-absent), Machine Price, Reviewed Price, deterministic/semantic identity, AI_ASSISTED_MATCH authority, vendor supplemental authority, human-confirmed authority, HARD_CONFLICT, semantic production route (PRIMARY amax/qwen3.8-27b; FALLBACK vllm-262k/Qwen3.6-27B-262K; Nemotron qualified/reference only), fallback semantics, review semantics; FX remains DISPLAY-SUPPLEMENTAL only (USD equivalent identical LIVE vs CACHE_HIT for the same document). Explicitly NOT cached: public pages, search/Serper, vendor observations, semantic responses, identity decisions, Machine/Reviewed Price, human-review state, comparable research, rendered reports, negative/failure results. No `force_fresh` primitive ships in A1 (a later 8A decision); no retention/cleanup policy (store naturally bounded at ~1 row per working day + corrections). | The 8A-PRE audit established the ECB FX observation layer as the safest first cache candidate (display-supplemental authority, content identity = observation date, non-sensitive, single call site, full provenance already persisted); the 8A-FX-DESIGN + FU1 lineage resolved the exact miss/hit boundary (pre-fetch feed-identity lookup vs post-fetch content identity), the unsound same-UTC-day proof window (replaced by the proof-instant + Europe/Brussels weekend-closure predicate), and the isinstance feed gate (replaced by canonical-default eligibility declaration). A1 implements that frozen design as the bounded first slice: acquisition-only substitution with fail-closed cache integrity, conservative weekend-only reuse, and zero authority change. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.8A-FX-A1) |
| AD-065 | SEMANTIC-AUTHORITY-V2-S2-A contract freeze (canonical spec §26.21): the approved Semantic Authority V2 design is frozen IN CODE as a pure contract, with NOTHING wired into production. (1) MODULE: new `research/semantic_authority_v2.py` (stdlib + frozen research/domain imports only; no Django, no I/O, no network, no LLM, no mutable global state; exported through `research/__init__.py`; no other research module, execution, semantic, runs, web, or providers module references it — mechanically guarded). (2) STATES: the V2 deterministic overlay over the frozen `ListingIdentityAssessment` — DETERMINISTIC_VERIFIED (V_EXACT, V_NORMALIZED_EXACT), DETERMINISTIC_UNCERTAIN (U1_TITLE_MPN, U2_SKU_ONLY, U3_PARTIAL_BOUNDARY, U4_NO_MPN, U5_NEAR_MISS_MPN), DETERMINISTIC_CONFLICT (C1_INCOMPATIBLE_EXPLICIT_MPN), DETERMINISTIC_UNEVALUABLE (E1_NO_TARGET_MPN, E2_NO_CANDIDATE_EVIDENCE — the E2 addition is permitted by the "at minimum" contract) — derived by the pure `derive_identity_state_v2`; out-of-contract assessment combinations fail closed. (3) NEAR-MISS: bounded signals EXACT / NORMALIZED_EXACT / TITLE_MPN_TOKEN / SKU_EQUALS_TARGET / SKU_NOT_TARGET / PARTIAL_BOUNDARY / NEAR_MISS_TRUNCATION / NEAR_MISS_SUBSTITUTION / COMPATIBILITY_WORDING (4-token overlay vocabulary, title-only, word-boundary) / EMPTY_MPN_FIELD / NO_RELATION. NM-1 = strict prefix/truncation on the EXISTING frozen normalized MPN keys (either direction); NM-2 = same-length exactly-one-character substitution; Levenshtein, arbitrary substring matching, containment authority, suffix stripping, manufacturer-specific acceptance, and normalization changes are explicitly OUT. Membership is never identity authority; outside NM-1/NM-2, explicit MPN_MISMATCH stays deterministic conflict. (4) AMENDMENT 1 — NM-2 CEILING: NM-2 without reviewed authoritative relationship context (a provenance carrying ESTABLISH_IDENTIFIER_RELATIONSHIP) caps the maximum future AUTOMATIC tier at NEEDS_REVIEW, frozen as explicit matrix data (NEAR_MISS_SUBSTITUTION_WITHOUT_RELATION_AUTHORITY + the ceiling rule), never a prompt convention; generic safety rule, not a manufacturer special case; AI may still return MATCH/HIGH and a human may confirm later — it cannot auto-price. (5) AMENDMENT 2 — CONTEXT PROVENANCE: three DISTINCT bounded classes with disjoint capability sets — MANUFACTURER_PRODUCT_CONTEXT (GROUND_PRODUCT_FACTS only; does NOT establish the identifier relationship), MANUFACTURER_RELATION_AUTHORITY (GROUND_PRODUCT_FACTS + ESTABLISH_IDENTIFIER_RELATIONSHIP; the class that may raise relationship authority / STRONG), CUSTOMER_RETRIEVAL_RELATION (RETRIEVAL_RECALL_ONLY; never identity, never Machine Verified, never NM-2 auto-comparable, never STRONG, never overrides conflict, never enters 4A, never described as manufacturer equivalence). Context quality STRONG/LIMITED/WEAK is computed only from provenance classes — never from model confidence or AI matched_attributes (RELATION -> STRONG; else PRODUCT -> LIMITED; else WEAK). (6) CONFLICT TAXONOMY: 14-value ConflictClass with exact frozen severity sets — ALWAYS_HARD (MPN_IDENTITY, PRODUCT_FAMILY, GENERATION, CAPACITY, INTERFACE, FORM_FACTOR, PRODUCT_ROLE, ACCESSORY_RELATION, PACKAGING_QUANTITY, BUNDLE), REVIEWABLE (REVISION_OR_SUFFIX, BRAND, OTHER_MATERIAL_CONFLICT — BRAND is reviewable, not hard), PRICE_DIMENSION_ONLY (CONDITION — a price dimension, never identity); disjoint, exhaustive, import-self-checked; tray-vs-retail wording alone is not hard, single-vs-multipack is hard, drive-tray accessory is hard. (7) AUTHORITY MATRIX AS DATA: bounded tiers MACHINE_VERIFIED / AI_ASSISTED_COMPARABLE / NEEDS_REVIEW / HUMAN_CONFIRMED / HUMAN_REJECTED / HARD_CONFLICT / EXCLUDED_LOW_CONFIDENCE / SEMANTIC_UNAVAILABLE; DETERMINISTIC_STATE_POLICIES (VERIFIED -> MACHINE_VERIFIED no AI; CONFLICT -> HARD_CONFLICT AI-ineligible human-cannot-confirm; UNEVALUABLE -> EXCLUDED_LOW_CONFIDENCE no AI authority; UNCERTAIN -> NEEDS_REVIEW, the only semantic entry point); SEMANTIC_OUTCOME_TIER_MATRIX with all 27 (decision x confidence x context quality) combinations defined — MATCH+HIGH requires STRONG for AI_ASSISTED_COMPARABLE, MATCH+MEDIUM and MATCH+HIGH+incomplete-context and MATCH+HIGH+reviewable-conflict -> NEEDS_REVIEW, MATCH+LOW / NO_MATCH / UNCERTAIN+non-actionable / UNCERTAIN+LOW -> EXCLUDED_LOW_CONFIDENCE, UNCERTAIN+actionable -> NEEDS_REVIEW; restrict-only ceilings; ALWAYS_HARD supersession; runtime failure -> SEMANTIC_UNAVAILABLE and is NEVER interpreted as NO_MATCH; precedence HARD_CONFLICT > HUMAN_CONFIRMED > AI authority; ineligible states ignore supplied semantic/human inputs (fail closed). (8) U4 RECALL: no-MPN usable-title (and empty-MPN usable-title) listings are DETERMINISTIC_UNCERTAIN / U4_NO_MPN and future semantic entry points — an intentional recall feature, NOT re-conservatized; eligibility is not authority (weak outcomes stay excluded through the frozen gates); the CURRENT V1 runtime gate is unchanged and does not call the AI on U4. (9) UI VOCABULARY (no UI built): frozen badges (Machine Verified; AI-Assisted Comparable — not machine verified; Needs Review — not verified; Human Confirmed; Human Rejected; Hard Conflict — excluded; Low Confidence; AI Evidence Unavailable); attention order NEEDS_REVIEW, AI_ASSISTED_COMPARABLE, HUMAN_CONFIRMED, MACHINE_VERIFIED, HUMAN_REJECTED, HARD_CONFLICT, EXCLUDED_LOW_CONFIDENCE, SEMANTIC_UNAVAILABLE (attention, not authority). (10) AMENDMENT 3 — SUMMARY WORDING: "Comparable evidence: N listings" is forbidden when the count contains NEEDS_REVIEW (frozen FORBIDDEN_MARKET_EVIDENCE_HEADLINE); the future headline is "Market evidence found: N listings" (NEEDS_REVIEW MAY count) with a separate "Pricing-eligible comparable listings: N" line (NEEDS_REVIEW MUST NOT count; no price statistic may include Needs Review before confirmation); the legacy "N comparable NEW listings (machine-verified)" line may remain; counting is a pure function over frozen tier sets (import-self-checked). (11) FROZEN V1 PROOF: the 2A comparator, 3C assessment/decisions/rejection reasons, PriceIntelligenceSnapshot V1, 4A aggregation, Reviewed Price, prompt v1.1, parser, production route (amax/qwen3.8-27b PRIMARY, vllm-262k/Qwen3.6-27B-262K FALLBACK, temperature 0.0, max_tokens 32768), FU3B eligibility, human-review eligibility, replay, and vendor authority are all unchanged (byte-level no-wiring scans + behavior pins + the preserved frozen regression suite). **Amended by AD-066 (S2-A-FU1):** item (5)'s global context-quality rule (RELATION -> STRONG; else PRODUCT -> LIMITED; else WEAK) and item (7)'s context-quality matrix key were the identified U4 re-conservatization defect — replaced by two orthogonal authority prerequisites (bounded product evidence quality + state-specific identifier relationship authority, with U4 NOT_APPLICABLE so MANUFACTURER_RELATION_AUTHORITY is never required for U4); ContextQuality / derive_context_quality are removed. All frozen contract tables are now runtime-immutable tuples of immutable entries with pure lookup functions (Blocker 2). See AD-066 and §26.22. | The Product Lead approved the V2 deterministic state overlay design with three amendments (NM-2 auto-authority ceiling; distinct context provenance classes; "Market evidence found" summary wording). S2-A freezes that approved design as independently testable, completeness-checkable pure contract data so that later phases (V2 wiring, V3 qualification, future semantic entry) build against frozen vocabulary instead of prose — and so the three amendments cannot drift into prompt conventions. Contract-only on purpose: a phase that both defines and wires the V2 authority would change production behavior, which the frozen V1 invariants (deterministic identity, AI_ASSISTED_MATCH exclusion from 4A, human-review run scoping, HARD_CONFLICT precedence) forbid until the V2 workflow has its own reviewed phase. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A); AMENDED IN PART BY AD-066 (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU1) |
| AD-066 | SEMANTIC-AUTHORITY-V2-S2-A-FU1 review-blocker corrections (canonical spec §26.22): the pending S2-A contract (AD-065) is corrected in code on the authoritative starting SHA `46869f9a3ee6fad638b87b71cd14ed848224c057` (baseline collection 5972). CONTRACT ONLY — nothing is wired, no migrations, no V1 behavior change, no deployment. **Amended in part by AD-067 (S2-A-FU2):** the FU1 general state-specific gate (reaching AI_ASSISTED_COMPARABLE required RelationshipAuthority ESTABLISHED for U1/U2/U3/U5) was itself over-broad — the relationship requirement is now the frozen state/sub-state-specific SUBSTATE_RELATIONSHIP_REQUIREMENTS table (U1_TITLE_MPN NOT_REQUIRED; U2 + SKU_EQUALS_TARGET NOT_APPLICABLE; U2 + SKU_NOT_TARGET / U3 / U5 + NM-1 / U5 + NM-2 REVIEWED_RELATION_AUTHORITY_REQUIRED; U4 unchanged NOT_APPLICABLE). The orthogonal dimension derivations (A: product evidence quality; B: relationship authority), the NM-2 ceiling, customer-retrieval zero authority, and the immutable-table protections stand as recorded. (1) BLOCKER 1 — U4 WAS RE-CONSERVATIZED: S2-A made `ContextQuality.STRONG` globally equivalent to the presence of `MANUFACTURER_RELATION_AUTHORITY`, and the matrix's only `AI_ASSISTED_COMPARABLE` row (MATCH+HIGH+STRONG) locked U4_NO_MPN out of auto-authority — a no-MPN candidate has no identifier relationship for any source to establish. The authority prerequisites are now TWO ORTHOGONAL, STATE-SPECIFIC dimensions, each derived independently: A. PRODUCT EVIDENCE QUALITY (`ProductEvidenceQuality` STRONG/LIMITED/WEAK) — computed ONLY from the bounded `ProductEvidenceProfileV2` (usable product title + bounded matched-attribute facts; each fact = `ProductEvidenceDimension` x grounded candidate-side source, source vocabulary exactly {LISTING_PRODUCT_TITLE, REVIEWED_PRODUCT_CONTEXT} — no model-claim source exists, so the model cannot self-promote by asserting matched attributes) and reviewed product-grounding provenance classes; the frozen STRONG bar is bounded and testable: usable title AND >= `STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_FACTS` (2) matched facts spanning >= `STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_DIMENSIONS` (2) distinct hard product dimensions (the six-dimension `ProductEvidenceDimension` vocabulary mirroring the same-named ALWAYS_HARD conflict classes); a title alone is NOT strong; CUSTOMER_RETRIEVAL_RELATION grounds nothing; MANUFACTURER_PRODUCT_CONTEXT strengthens product grounding only; unsupported or state-contradicting profiles fail closed (ValueError). B. IDENTIFIER RELATIONSHIP AUTHORITY (`RelationshipAuthority` ESTABLISHED/NOT_ESTABLISHED/NOT_APPLICABLE) — via `derive_relationship_authority`: U4_NO_MPN is NOT_APPLICABLE (the question does not exist; relation provenance cannot change it), U1/U2/U3/U5 are ESTABLISHED only with reviewed relation provenance (customer retrieval confers ZERO), verified states are ESTABLISHED by the frozen deterministic comparator, C1 is NOT_ESTABLISHED, E1/E2 are NOT_APPLICABLE. The 27-row matrix is re-keyed on (decision x confidence x PRODUCT evidence quality) with the SAME tier values; reaching AI_ASSISTED_COMPARABLE additionally requires the state-specific relationship question to be NOT_APPLICABLE (U4) or ESTABLISHED (U1/U2/U3/U5) — the new general state-specific gate (fired rule CEILING_IDENTIFIER_RELATIONSHIP_NOT_ESTABLISHED) preserves S2-A's effective requirement for U1/U2/U3 and U5-NM-1 (no authority expansion there). REQUIRED BEHAVIOR NOW CONTRACTED: U4 + MATCH + HIGH + strong approved product evidence + no HARD conflict + no REVIEWABLE conflict => AI_ASSISTED_COMPARABLE is PERMITTED without MANUFACTURER_RELATION_AUTHORITY. The NM-2 CEILING REMAINS FROZEN (amendment 1): U5 + NEAR_MISS_SUBSTITUTION without reviewed authoritative relationship authority caps the maximum automatic tier at NEEDS_REVIEW — even for MATCH + HIGH + STRONG product evidence; CUSTOMER_RETRIEVAL_RELATION cannot satisfy that gate. `ContextQuality` / `derive_context_quality` are removed; `derive_authority_tier` gains a bounded `product_evidence` profile parameter (default = conservative state-derived profile that can never reach STRONG by itself). (2) BLOCKER 2 — FROZEN CONTRACT TABLES WERE MUTABLE DICTS: `Final[dict[...]]` is not runtime immutability. Every frozen contract mapping (`SEMANTIC_OUTCOME_TIER_MATRIX` 27 entries, `DETERMINISTIC_STATE_POLICIES` 4, `CONTEXT_PROVENANCE_CAPABILITIES` 3, `AUTHORITY_TIER_BADGES` 8, and the private `_PRIMARY_SIGNALS_BY_SUBSTATE` / `_STATE_OF_SUBSTATE` derivation tables) is now a runtime-immutable tuple of immutable entries (tuples / enums / frozen dataclasses / frozensets / str) with a pure lookup function (`semantic_outcome_tier`, `deterministic_state_policy`, `context_provenance_capabilities`, `authority_tier_badge`) — deterministically iterable, equality-testable, completeness-checkable (import self-checks), consumable without copying into a mutable authority table. The severity frozensets and the attention-order tuple remain immutable. The module's global namespace is import-self-checked to contain NO dict/list/set at all, and the boundary test `test_v2_contract_tables_are_immutable_data` now actually proves immutability with real mutation attempts (TypeError / AttributeError / FrozenInstanceError) covering every frozen authority/context/display mapping. | Independent review of pending S2-A identified two blockers: (a) the approved product goal of U4 (no-MPN description-match recall) was contradicted in the frozen contract — identifier-relationship authority had been globalized as the definition of "strong evidence", re-conservatizing exactly the state the approved design intended to open to qualified AI under strong description/product evidence; (b) an authority/safety contract that later runtime code will consume must not be stored as mutable dicts while claiming immutability. Both corrections stay inside the approved V2 design: (a) splits the single coupled context-quality dimension into the two orthogonal state-specific prerequisites the amendments were written for (the NM-2 ceiling, customer-retrieval zero authority, hard/reviewable conflict rules, and all 27 matrix tier values are unchanged); (b) is a representation correction with no semantic change. The evidence bar is deliberately bounded and testable so V3 can qualify against it, and the source vocabulary has no model-claim member so the model can never self-qualify. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU1); AMENDED IN PART BY AD-067 (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU2) |
| AD-067 | SEMANTIC-AUTHORITY-V2-S2-A-FU2 review-blocker correction (canonical spec §26.23): the pending S2-A-FU1 contract (AD-066) is corrected in code on the authoritative starting SHA `f54489dbd4ea8375ba6924e21f3bce161caac9e1` (baseline collection 5989). CONTRACT ONLY — nothing is wired, no migrations, no V1 behavior change, no deployment. BLOCKER — the relationship gate was global, not state-specific: FU1 required RelationshipAuthority.ESTABLISHED for EVERY U1/U2/U3/U5 candidate before AI_ASSISTED_COMPARABLE was allowed. The relationship requirement must itself be STATE-SPECIFIC bounded contract data (the purpose of semantic AI is to resolve deterministic uncertainty; absence of manufacturer relationship proof must not force every uncertain identifier-shaped listing into human review). DELIVERED: (1) RelationshipRequirement (NOT_APPLICABLE / NOT_REQUIRED / REVIEWED_RELATION_AUTHORITY_REQUIRED); (2) SUBSTATE_RELATIONSHIP_REQUIREMENTS — runtime-immutable tuple of 14 (sub-state, primary signal, requirement) entries covering exactly the combinations the frozen derivation permits (import-self-checked against _PRIMARY_SIGNALS_BY_SUBSTATE; pure fail-closed lookup substate_relationship_requirement — unknown combinations never gain authority): V_EXACT / V_NORMALIZED_EXACT / U4 (NO_RELATION, EMPTY_MPN_FIELD) / C1 / E1 / E2 (NO_RELATION, EMPTY_MPN_FIELD) / U2 + SKU_EQUALS_TARGET -> NOT_APPLICABLE; U1_TITLE_MPN -> NOT_REQUIRED; U2 + SKU_NOT_TARGET / U3_PARTIAL_BOUNDARY / U5 + NEAR_MISS_TRUNCATION / U5 + NEAR_MISS_SUBSTITUTION -> REVIEWED_RELATION_AUTHORITY_REQUIRED; (3) derive_authority_tier gate re-keyed on the table — the automatic tier is capped at NEEDS_REVIEW (fired rule CEILING_IDENTIFIER_RELATIONSHIP_NOT_ESTABLISHED, name unchanged) when and only when the entry requires REVIEWED_RELATION_AUTHORITY and dimension B is not ESTABLISHED; for U5 + NM-2 the frozen NM-2-specific ceiling rule caps first (explicit audit form; subsumes the general gate). REQUIRED BEHAVIOR NOW CONTRACTED: U1 + exact title MPN + MATCH/HIGH + STRONG bounded product evidence + no HARD/REVIEWABLE conflict => AI_ASSISTED_COMPARABLE WITHOUT MANUFACTURER_RELATION_AUTHORITY (COMPATIBILITY_WORDING / accessory / product-role conflicts remain safety inputs through the taxonomy — no recall expansion bypasses safety); U2 + SKU_EQUALS_TARGET + MATCH/HIGH + STRONG + clean => AI_ASSISTED without the requirement; U2 + SKU_NOT_TARGET and U3 follow explicit conservative policies (capped at NEEDS_REVIEW without reviewed relationship authority, including customer retrieval); U5/NM-1 follows its own explicit bounded policy (the NM-2-specific rule does not fire for NM-1); U4 FU1 behavior unchanged (NOT_APPLICABLE, auto-tier capable); U5/NM-2 ceiling, customer-retrieval zero authority, HARD_CONFLICT taxonomy, BRAND=REVIEWABLE, CONDITION=PRICE_DIMENSION_ONLY, U4 recall, and precedence HARD_CONFLICT > HUMAN_CONFIRMED > AI unchanged. Dimensions A/B derivations unchanged from FU1; all FU1 immutable-table protections retained + the new table added to the immutability proof. Three FU1 test nodes that encoded the blanket gate were corrected in place (exact old/new expectations in STATUS); 14 new test nodes; no test deleted/renamed/skipped/xfail/deselected/ignored/weakened; collection 5989 -> 6003 (no decrease). | Independent review of pending S2-A-FU1 identified that the U4 correction had been implemented by carving U4 out of a BLANKET U1/U2/U3/U5 relationship gate, when the approved contract requires the relationship requirement to be state-specific: U1_TITLE_MPN exists precisely because deterministic 3C refuses to treat title text as manufacturer identity authority — the semantic evaluation is the designated resolver of the title-MPN question, and MATCH + HIGH + STRONG bounded product evidence + clean conflicts must be capable of AI_ASSISTED_COMPARABLE without MANUFACTURER_RELATION_AUTHORITY; U2 + SKU_EQUALS_TARGET carries a frozen-2A-established relationship; U2 + SKU_NOT_TARGET / U3 / U5 (both shapes) keep explicit conservative REVIEWED_RELATION_AUTHORITY_REQUIRED policies so no authority expands where the identifier is genuinely not the target. The correction is bounded contract data (one entry per permitted (sub-state, primary signal) combination, completeness-checked, fail-closed, V3-consumable) — not another ad hoc gate — and it preserves every FU1 safety contract (NM-2 ceiling, customer retrieval zero authority, conflict taxonomy, precedence, immutable tables, U4 behavior). | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU2) |
| AD-068 | SEMANTIC-AUTHORITY-V2-S2-B persistence / codec phase (canonical spec §26.24): on the authoritative starting SHA `9206126d4fb13300028256964c98f477c5d17969` (baseline collection 6003), the complete Semantic Authority V2 evaluation/provenance artifact is persisted as a first-class versioned record covering ALL semantic outcomes (MATCH / NO_MATCH / UNCERTAIN / RUNTIME_FAILURE / NOT_EVALUATED, with or without fallback). BOUNDED PERSISTENCE/CODEC ONLY: no V2 semantic eligibility is enabled in production, no live semantic execution is modified, no AI is called for U4/U5, no authority changes, no UI, no deployment. DELIVERED: (1) PURE ARTIFACT — new `research/semantic_decision_record.py` (stdlib + research package exports only; no Django, no I/O, no clock, no float): the immutable `SemanticDecisionRecord` value object with binding (run UUID, assessment_index, source_url), the exact contract-version binding (semantic contract V1, prompt v1.1, input/output schema v1, authority contract `SEMANTIC_AUTHORITY_V2_S2A_FU2`), the deterministic V2 context (state/sub-state/relationship signals/normalized keys + the derived relationship-requirement snapshot), the bounded `ProductEvidenceProfileV2` (encoded versioned; derived quality snapshot), the context provenances as present at evaluation time, the exact recorded prompt input, the recorded semantic output (evaluation state, decision, confidence, structured `ConflictClass` set, bounded reason code, recorded attribute lists — the V1 output contract admits no prose), the bounded runtime provenance (pinned primary/fallback attempts with role/number/provider/model/outcome, fallback reason, bounded failure class, actual provider/model, ISO-8601 UTC evaluation instants), the derived audit snapshots (relationship authority, authority tier, fired rules under the exact bound contract), and self-verifying canonical SHA-256 input/output section digests (floats refused at canonical encoding). Only DETERMINISTIC_UNCERTAIN contexts are ledgered (entry-point-only; anything else fails closed). The runtime-provenance vocabularies are MIRRORS of the frozen FU3A runtime (AttemptOutcome/SemanticFailureClass/SemanticFallbackReason + route constants), drift-pinned by tests — the pure research layer imports no semantic runtime surface (the established V2SemanticDecision-mirrors-SemanticDecision precedent). (2) STRICT VERSIONED CODEC — new `research/semantic_decision_codec.py`: schema v1; exact field set at every level (missing AND extra keys rejected); strict enums (unknown values rejected); no float authority data (floats anywhere in a payload rejected); no lossy serialization (sets encoded sorted-unique; order-significant lists kept); no silent defaulting (nullable = present key with null); decode wraps every constructor/validation failure in the bounded `SemanticDecisionCodecError`; `canonical_payload_digest` = SHA-256 of the canonical (sorted-keys, compact, ASCII) payload encoding. (3) PURE REPLAY — new `research/semantic_decision_replay.py`: zero-live reconstruction from the artifact: the contract-binding gate knows EXACTLY one safe envelope `SUPPORTED_CONTRACT_BINDINGS = (("V1", "1.1", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2"),)` and REFUSES explicitly any other (unknown or future) binding — an old persisted decision is never silently reinterpreted under a newer contract, and the historical binding is never substituted by current module constants; it reconstructs the historical `SemanticEvaluationV2`, the `IdentityStateAssessmentV2`, the product-evidence profile, and the context provenances; it re-derives under the frozen S2-A module (relationship requirement, product evidence quality, relationship authority, `derive_authority_tier` with no human overlay) and PROVES the stored derived audit snapshots agree exactly (tamper/version-drift => `SemanticDecisionReplayError`). (4) PERSISTENCE — additive `runs.SemanticDecisionRecord` model (migration 0012, single CreateModel, no backfill, no rewrite of any existing structure): UUID pk, run FK (CASCADE, related_name `semantic_decision_records`), assessment_index, schema_version, opaque `payload` JSONField, and a SEPARATE `payload_digest` column — the whole-artifact tamper anchor computed at write time by the service and verified on every read (a QuerySet.update()/raw-SQL bypass is caught on read; fail closed). Storage, not interpretation: no ad hoc semantic columns; the schema is owned by the codec. One record per (run, assessment_index) (unique constraint). Immutability: artifact columns editable=False + a single service-owned write path that never overwrites (`SemanticDecisionAlreadyRecordedError`). NEW service `execution/semantic_decision_persistence.py` (the API future S2-C will call): `persist_semantic_decision` (encode + digest + transactional create; run_id binding check), `load_semantic_decision` (digest verification + strict decode; ABSENCE returns None — legacy semantic provenance unavailable under V2, never NO_MATCH / NOT_EVALUATED / AI failure, never fabricated), `replay_semantic_decision_record` (load + full binding verification against the run's persisted evidence — canonical request identity + snapshot assessment source-URL at the recorded index — + the pure replay). The service owns no authority derivation logic (it composes the research-layer replay; mechanically guarded). (5) SEPARATION PRESERVED — `AiAssistedReviewCandidate` remains the human-review workflow artifact (MATCH outcomes only, mutable review state, forged-confirmation protections, HARD_CONFLICT supersession, Reviewed Price behavior); the two share the narrow explicit (run, assessment_index) stable binding and reference neither other's rows. S2-B does NOT wire live semantic execution: the current V1 path creates and reads ZERO records (proved by a fake-transport execution test + source scans); live wiring is S2-C together with the final V2 input/output contract, so S2-B does not persist a temporary contract. (6) TESTS — new nodes across `tests/research/test_semantic_decision_record.py`, `test_semantic_decision_codec.py`, `test_semantic_decision_replay.py`, `test_semantic_decision_boundaries.py`, `tests/runs/test_semantic_decision_record.py`, `tests/execution/test_semantic_decision_persistence.py` (all outcomes persist/round-trip/replay; provenance exactness; structured safety round-trips; codec strictness incl. extra/missing/unknown-schema/unknown-enum/malformed/tamper; zero-live sentinels; contract-version refusal; human-review preservation; architecture boundaries). Six existing model-registry / ResearchRun field pins extended in place to include the new additive model (the mandated "made twice" model-addition decision): `tests/research/test_research_identity_boundaries.py`, `tests/runs/test_research_run_boundaries.py` (model set + EXPECTED_FIELDS), `tests/web/test_web_boundaries.py`, `tests/providers/test_provider_boundaries.py`, `tests/runs/test_comparable_research_execution.py`. No test deleted/renamed/skipped/xfail/deselected/ignored/weakened; the known Windows/Python-3.14 subprocess flake allowlist NOT expanded. | The S2-A audit found full semantic provenance exists mainly for MATCH / AiAssistedReviewCandidate paths; NO_MATCH / UNCERTAIN / runtime failures preserve no structured decision history for future V2 authority/replay. A first-class persisted semantic-decision artifact (rather than overloading AiAssistedReviewCandidate, which carries human-review responsibilities and must not become an ambiguous all-outcome container) provides the zero-live historical replay foundation: the artifact binds to the exact semantic/authority contract versions under which it was produced, stores source inputs plus a small set of derived audit snapshots whose agreement replay must prove, and fails closed on unknown versions, tamper, and corruption. The separate payload-digest column is the whole-artifact tamper anchor that in-payload section digests alone cannot provide. Persistence/codec now, live wiring in S2-C, avoids persisting a temporary contract that the final V2 input/output contract would immediately obsolete. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B); AMENDED IN PART BY AD-069 (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B-FU1) |
| AD-069 | SEMANTIC-AUTHORITY-V2-S2-B-FU1 persistence-envelope / semantic-V1 decoupling (canonical spec §26.25): bounded architecture correction on the pending S2-B candidate (AD-068), starting SHA `95d9fd903cf941996d63dcd9b7f48265daf7c2a4` (baseline collection 6227). BLOCKER corrected: the durable record/codec/replay infrastructure was hard-bound to the OLD semantic V1 contract (semantic contract "V1", prompt "1.1", exact V1 prompt-input/output shape, exact current primary/fallback provider/model route), which would have forced S2-C's final V2 contract into the obsolete V1 persistence contract or required a new persistence schema before schema v1 was used live. CORRECTION: the persistence ENVELOPE is now versionable INDEPENDENTLY from the semantic contract it contains (envelope schema version != semantic contract version != prompt version != input/output schema versions != runtime route version). (1) UNIVERSAL ENVELOPE FOUNDATION — `research/semantic_decision_record.py` rewritten: canonical encoding discipline (no floats), strict decode helpers, the universal persistence binding (run UUID canonical, assessment_index non-negative int, source_url non-empty), the bounded error vocabulary (SemanticDecisionCodecError, SemanticDecisionReplayError), and the `SemanticDecisionContractAdapter` extension point (frozen dataclass: envelope_schema_version, semantic_contract_version, supported_bindings, record_type, + encode/decode/replay/run_binding_violation) — it owns no semantic contract value. (2) UNIVERSAL ENVELOPE CODEC — `research/semantic_decision_codec.py` rewritten: `SEMANTIC_DECISION_SCHEMA_VERSION` (1) is the PAYLOAD FORMAT version (the row's schema_version column), independent of the recorded semantic contract version; the explicit adapter REGISTRY (frozen tuple, currently exactly the Semantic V1 adapter) is the version-adapter extension point; decode = row version registered -> mapping + no floats -> declared envelope version agrees with the row's -> universal binding exact/valid -> contract section names a semantic contract version (dispatch key) -> dispatch on the RECORDED (envelope schema version, semantic contract version) pair to the registered adapter (no adapter -> explicit fail-closed refusal, never best-effort decoded, never reinterpreted); encode = dispatch on the record's registered adapter type + universal framing self-check; `canonical_payload_digest` unchanged. The universal modules name no V1 route token and no quoted V1 contract/prompt literal (mechanically guarded). (3) UNIVERSAL REPLAY DISPATCH — `research/semantic_decision_replay.py` rewritten: `SUPPORTED_CONTRACT_BINDINGS` is exactly the union of the registered adapters' supported bindings (no gate/registry drift); `replay_semantic_decision` reads the RECORD's recorded identity (never current module constants), refuses unsupported bindings explicitly, then selects the exact registered adapter and delegates the version-owned replay. (4) SEMANTIC V1 ADAPTER (FIRST REGISTERED) — NEW `research/semantic_decision_v1.py` owns, and ONLY it owns: the V1 contract identity (V1 / prompt 1.1 / input+output schema v1 / authority contract SEMANTIC_AUTHORITY_V2_S2A_FU2 = `V1_CONTRACT_BINDING`), the V1 pinned route (amax/qwen3.8-27b primary, vllm-262k/Qwen3.6-27B-262K fallback — a V1 contract rule, not an envelope invariant; drift-pinned to FU3A), the V1 runtime-provenance mirrors (drift-pinned), the V1 prompt-input shape, the V1 typed record `SemanticDecisionRecordV1` (RENAMED from SemanticDecisionRecord so the V1 payload is no longer conflated with the universal schema; the V1 exact-binding check, the V1 route pin, the S2-A context validation, the evaluation/execution coherence, and the self-verifying section digests all remain as V1-adapter rules), the strict V1 payload codec, the V1 pure zero-live replay (reconstruction + S2-A re-derivation + derived-agreement proof), the V1 run-binding check (recorded prompt-input target MPN/description == run's canonical request), and the registered instance `SEMANTIC_V1_ADAPTER`. The V1 payload's PERSISTED BYTES are byte-identical to the S2-B schema-v1 payload: no data migration. (5) UNIVERSAL SERVICE — `execution/semantic_decision_persistence.py` now contract-agnostic: persist dispatches through the registry (unregistered artifact type -> TypeError; the service names no V1 literal), replay adds the adapter-specific recorded request-identity check (`adapter.run_binding_violation`) alongside the universal binding verification, and the immutability wording is corrected (editable=False is NOT DB enforcement; the APPLICATION contract = service-owned append-only write path + (run, assessment_index) uniqueness + digest anchor verified on every read; out-of-band mutation detected/fails closed where the digest differs). (6) MODEL/MIGRATION UNCHANGED — `runs.SemanticDecisionRecord` fields, help text, constraints, index, and migration 0012 (single additive CreateModel) are untouched; only the model docstring is corrected (universal envelope; schema_version = envelope format axis; future contracts reuse the row by registering an adapter — no model change, no new migration, no data rewrite; corrected immutability wording). NO live execution wiring, NO V2 contract definition (S2-C freezes the final V2 input/output/prompt/eligibility contract and registers a V2 adapter at that time), NO authority expansion, NO deployment. (7) TESTS — no test deleted/renamed/skipped/xfail/deselected/ignored/weakened merely to obtain green; the nodes whose pins encoded the now-rejected coupling (artifact schema v1 == semantic V1 forever at the universal layer) were corrected ONLY in that expectation while preserving the safety property (interpretation requires an explicitly supported exact semantic contract): class references move to SemanticDecisionRecordV1 (mechanical rename), the encode non-record TypeError pin moves to the registry-dispatch message, the V1 contract/prompt/authority-binding rejection nodes now test the V1 adapter pin, the private section-encoder imports move to the V1 module, the boundaries MODULES guard set gains the fourth research module (strengthened), the package export pin updates to the new surface; new nodes prove the 19 mandated properties (envelope/contract version independence; the V1 adapter validates V1 exactly; the V1 route pin stays V1-adapter-owned; the universal storage layer owns no V1 provider/model assumptions; replay dispatches through explicit version-specific support; unknown semantic contract / unknown artifact schema fail closed; historical V1 replay + MATCH/NO_MATCH/UNCERTAIN/runtime-failure/fallback provenance unchanged; digest/tamper unchanged; legacy absence distinct; human review unchanged; S2-A frozen; no live wiring; zero AI/network replay). Collection 6227 -> 6270 (no decrease; +43 = 35 new nodes [5 record + 8 codec + 3 replay + 11 boundaries (3 new decoupling guards + 8 auto-expanded) + 4 runs + 4 persistence] + 8 auto-expanded existing parametrized directory-scan nodes for the fourth research module [domain caller-token +1, providers +1, runs +1, web +1, research-core per-file scans +4]). | Independent review of the pending S2-B found the persistence envelope hard-bound to the obsolete V1 contract, which would have forced S2-C's final V2 contract into the V1 persistence contract (or a new persistence schema before schema v1 was used live) — neither acceptable. The correction preserves every S2-B safety property (strict fail-closed codec, tamper anchor, anti-reinterpretation replay gate, zero-live, human-review separation, additive migration) while moving ALL V1 assumptions into the first registered version-specific adapter and making the envelope, the row, the migration, and the service contract-agnostic: storage can durably identify any registered semantic contract; interpretation requires an explicitly registered adapter. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B-FU1) |
| AD-070 | SEMANTIC-AUTHORITY-V2-S2-C final Semantic V2 contract + eligibility + execution wiring (canonical spec §26.26): on the authoritative starting SHA `c6caa23c024e48962191a0c856230b684fb21c3c` (S2-B-FU1 endpoint, PENDING FINAL REVIEW; baseline collection 6270), the FIRST FINAL Semantic V2 contract is frozen in code and V2 semantic execution is wired into the comparable-research execution flow for V2-eligible candidates. S2-C does NOT declare the V2 route QUALIFIED for the new contract (explicit marker ``V2_AUTHORITY_QUALIFIED = False``; Qualification V3 comes after S2-C review/freeze) and gives V2 outputs ZERO production authority: no Machine Price, no 4A bucket, no Reviewed Price, no headline market statistics, no AI-Assisted Comparable pricing output, no UI authority presentation, no vendor authority, no V2 human-review candidate. (1) FINAL V2 INPUT CONTRACT — NEW `research/semantic_v2.py`: the versioned immutable `SemanticMatchCaseV2` (23 required fields, no silent defaults; absent candidate facts are explicit None): A. TARGET (case_id, requested MPN, requested description); B. CANDIDATE LISTING (source URL, title, published MPN field, published SKU, brand and condition when separately observed, reserved structured-listing-evidence section, commercial price/package context labeled NEVER identity evidence, frozen 3C evidence source); C. DETERMINISTIC IDENTITY CONTEXT (IdentityStateV2, substate, primary signal, all bounded signals, frozen normalized keys, the frozen state/sub-state-specific relationship-requirement snapshot — contract-derived, not caller input); D. CONTEXT PROVENANCE (the bounded ContextProvenance classes as present; CUSTOMER_RETRIEVAL_RELATION is retrieval-only, zero identity authority, never described as manufacturer equivalence); E. PRODUCT EVIDENCE (the authority-side ProductEvidenceProfileV2 — deterministic/reviewed only). Construction fails closed on foreign state (UNCERTAIN only), foreign context (re-derivation must agree), wrong requirement, or unsupported profile. (2) ELIGIBILITY V2 — `is_v2_semantic_eligible(assessment)`: based on the frozen S2-A derived state — DETERMINISTIC_UNCERTAIN only (U1 / U2 both signals / U3 / U4 / U5 both near-miss shapes); VERIFIED / CONFLICT / UNEVALUABLE never eligible; no Levenshtein, no arbitrary substring matching; no manufacturer special case; the V1 predicate (execution.semantic_integration) is unchanged and remains the only V1 gate. (3) SAFE PRODUCT-EVIDENCE BUILDER — `build_v2_product_evidence_profile(observation, context_provenances, matched_facts)`: STRONG is reachable only from bounded facts grounded in LISTING_PRODUCT_TITLE / REVIEWED_PRODUCT_CONTEXT (the frozen source vocabulary has no model-claim member; the builder signature accepts no model output); fail-closed on ungrounded/unsupported facts. DOCUMENTED LIMITATION: the current main-flow deterministic extraction proves no exact bounded identity-dimension equality for listing candidates, so the live path passes matched_facts=frozenset() — candidates remain at most LIMITED/WEAK under the frozen S2-A bar (NEEDS_REVIEW until future evidence infrastructure); no fact is fabricated, no heuristic invented, the S2-A evidence bar is not weakened. (4) FINAL V2 OUTPUT CONTRACT — strict structured response: decision (MATCH/NO_MATCH/UNCERTAIN), confidence (HIGH/MEDIUM/LOW), bounded reason code (17 generic codes; no manufacturer-specific codes), bounded structured attributes (12 observation dimensions incl. PACKAGING_QUANTITY / BUNDLE / ACCESSORY_RELATION / BRAND / REVISION_OR_SUFFIX / CONDITION, each dimension+detail), bounded missing-critical dimensions, structured ConflictClass set validated against the frozen S2-A vocabulary; REASON_CODE_RULES frozen data keeps reason/conflict coherence (NO_MATCH_CAPACITY requires ConflictClass.CAPACITY; MATCH/UNCERTAIN may never carry an ALWAYS_HARD class; NO_MATCH is always conflict-grounded); unknown decision/confidence/reason/enum, missing fields, extra fields (no chain-of-thought surface), malformed lists, and incoherent combinations all fail closed. CONDITION stays PRICE_DIMENSION_ONLY; BRAND stays REVIEWABLE; PACKAGING_QUANTITY stays ALWAYS_HARD (physical-product equivalence is never sales-unit equivalence). (5) FINAL PROMPT V2 — NEW `semantic/contract_v2.py`: SEMANTIC_PROMPT_VERSION_V2 = "2.0" (used unchanged by Qualification V3 unless an actual defect is found first); the system prompt states the commercial-semantic-equivalence task, the explicit NOT-asked-to rules (no price estimation; no Machine Verified decisions; no overriding deterministic HARD_CONFLICT; no inferring manufacturer authority; no turning customer aliases into manufacturer equivalence; no market-aggregation decisions), the identifier rules (exact MPN strong but not only; missing candidate MPN not automatically NO_MATCH; title MPN may be compatibility/reference wording; careful SKU interpretation; near-miss not automatically equivalent), the provenance rules (customer retrieval = retrieval hint only; labeled manufacturer relation authority = stronger evidence; manufacturer product context = grounding only), the sales-unit rules (same physical product with different pack quantity/bundle is not pricing-comparable as the same sales unit; accessory/tray/caddy/enclosure is a material conflict), the strict six-key JSON response schema, and "insufficient evidence -> UNCERTAIN, never a guess; a false MATCH is materially worse than UNCERTAIN"; the user prompt deterministically renders the exact recorded V2 input's five sections (the historical prompt is reconstructable from the persisted input without any live call). (6) V2 RUNTIME — NEW `semantic/runtime_v2.py`: the V2 pinned route (amax/qwen3.8-27b primary, vllm-262k/Qwen3.6-27B-262K fallback — the currently frozen qualified route identities, carried as V2 contract data, drift-pinned to the frozen FU3A route), temperature 0.0 / max_tokens 32768, fallback on EXECUTION FAILURE ONLY (the frozen allowlist; MATCH/NO_MATCH/UNCERTAIN at any confidence is final), model identity verification, strict V2 output at the boundary (malformed -> MALFORMED_JSON, unknown/incoherent -> SCHEMA_INVALID), bounded per-attempt provenance + evaluation instants, and the explicit `V2_AUTHORITY_QUALIFIED = False` qualification-boundary marker. The V1 runtime is byte-untouched. (7) V2 PERSISTENCE ADAPTER (SECOND REGISTERED) — NEW `research/semantic_decision_v2.py` registered at the S2-B extension point: SemanticDecisionRecordV2 (exact V2 binding ("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2"), the exact recorded V2 input as the case section, the strict structured output, the V2 route pin, the derived audit snapshots incl. product evidence quality, self-verifying digests), the strict V2 payload codec (envelope schema 1 reused — no model change, no migration), the V2 zero-live replay (reconstruction + S2-A re-derivation + derived-agreement proof; exact-binding gate; a future V2-lineage binding refused), the V2 run-binding check (recorded case target MPN/description == the run's canonical request), and SEMANTIC_V2_ADAPTER. Cross-adapter reinterpretation fails closed in both directions. (8) EXECUTION WIRING — NEW `execution/semantic_decision_v2_execution.py` + orchestration: every V2-eligible candidate (the frozen S2-A DETERMINISTIC_UNCERTAIN states, including the U4/U5 states V1 never reaches — the motivating Micron-shape near miss) gets exactly one V2 evaluation on the V2 pinned route; ALL outcomes persist as SemanticDecisionRecordV2 in the atomic final publication block through the unchanged S2-B service (MATCH / NO_MATCH / UNCERTAIN / RUNTIME_FAILURE / fallback success / fallback failure); the 4D-D alias-expanded search batch carries CUSTOMER_RETRIEVAL_RELATION provenance in the recorded V2 input (the 4D-D firewall restricts the V1 authority path only — V2 is persist-only, so the motivating alias-retrieved near misses reach the V2 semantic layer); V1 behavior is unchanged (the V1 predicate, the V1 evidence writes, and the V1 review-candidate creation all stand; V1-eligible candidates run BOTH the unchanged V1 evaluation and the new V2 evaluation — the explicit V1->V2 switch decision belongs to Qualification V3); no V2 ExecutionDetailCode vocabulary, no V2 execution-evidence rows (the ledger is the S2-B audit surface), no V2 review candidate. (9) TESTS — new files: `tests/research/test_semantic_v2_contract.py` (60: eligibility truth table over real 3C assessments; input exactness/immutability/no-defaults/provenance separation/requirement snapshot/foreign-context and foreign-request fail-closed; the evidence-builder safety incl. the proof a V2 MATCH/HIGH with rich matched_attributes cannot raise ProductEvidenceQuality; output strictness incl. reason/conflict coherence and the condition price-only distinction; the bounded reason vocabulary), `tests/semantic/test_contract_v2.py` (33: prompt version pin; the task framing; every explicit behavioral rule; no chain-of-thought surface; the five-section rendering incl. the customer-relation retrieval-only label and the never-identity commercial context), `tests/semantic/test_runtime_v2.py` (29: exact V2 route pins; fallback-on-execution-failure-only; MATCH/NO_MATCH/UNCERTAIN/low-confidence never fallback; exact failure/fallback provenance; strict output at the boundary; defect propagation; V2_AUTHORITY_QUALIFIED False), `tests/research/test_semantic_decision_v2.py` (50: V2 record contract identity + route pin + all outcomes + incoherent-output refusal; codec round-trips + exact versions/input/output/attempts stored + cross-adapter refusal + tamper; zero-live replay + derived-agreement + unknown-binding refusal + V1 replay unchanged), `tests/research/test_semantic_v2_boundaries.py` (32: universal envelope owns no V1/V2 route assumption; V1 assumptions in the V1 adapter; V2 assumptions in the V2 adapter/contract; new research modules pure; S2-A frozen; mirror drift pins incl. V2_AUTHORITY_QUALIFIED; persistence owns no authority logic; aggregation owns no semantic output interpretation; the model output cannot self-promote — architecture scans), `tests/execution/test_semantic_decision_v2_execution.py` (20: all outcomes persist through the service; exact stored identity; the authority firewall — V2 MATCH/HIGH absent from 4A, no review candidate, Machine Price and Reviewed Price unchanged, no HUMAN_CONFIRMED; V1 coexistence incl. the V1 review candidate bound to prompt 1.1; U4 with zero V1 calls; alias provenance NOT_ESTABLISHED; service replay of V2 and V1; the V1 path alone still writes zero records), `tests/execution/test_semantic_v2_motivating_case.py` (9: the motivating Micron shape — not machine-verified; U5/NM-1 bounded classification; V2 entry point; rich structured V2 input; customer relation alone establishes no identity; the frozen U5/NM-1 ceiling caps MATCH/HIGH+STRONG at NEEDS_REVIEW without reviewed relationship authority (and MANUFACTURER_RELATION_AUTHORITY is the class that clears it, subject to all gates); full-orchestration no-Machine-Price-contamination proof with the ESTABLISHED 4D-D alias relation recorded as CUSTOMER_RETRIEVAL_RELATION). Corrected existing nodes (requirement corrections — the registry is the mandated S2-C extension point; the safety property in each is preserved and where possible strengthened): `test_supported_bindings_are_exactly_the_frozen_v1_tuple` (now exactly the V1+V2 bindings, in registration order), `test_supported_bindings_are_the_registry_union` (len 2), `test_envelope_schema_version_and_semantic_contract_are_distinct_axes` / `test_unknown_semantic_contract_fails_closed_at_dispatch` / `test_unknown_semantic_contract_error_is_not_a_v1_shape_error` (the unknown-contract axis is proven with actually unregistered keys — "V2" is now registered), `test_registry_lookup_is_explicit_and_fail_closed` (1xV2 registered; 2xV1/V2 and 1xV9 unregistered), `test_v1_record_is_the_registered_v1_adapter_record` (unregistered pairs use 1xV9 / 2xV1 / 2xV2), `test_registry_is_the_explicit_version_adapter_extension_point` (registry len 2; both adapters' envelope version == SEMANTIC_DECISION_SCHEMA_VERSION; fail-closed pairs minus 1xV2) + its MODULES guard set gains the fifth research module (the same eight guards apply — strengthened) and the package-export pin gains the V2 surface (strengthened), `test_storage_carries_unknown_semantic_contract_but_interpretation_fails_closed` (unknown-contract storage/interpretation property proven with "V9"; new adjacent node proves cross-CONTRACT reinterpretation — a V1-shaped body under the registered V2 name — is refused at the V2 adapter), `test_only_the_service_module_references_the_ledger_in_execution` (the exact ledger-reference allowlist gains the S2-C V2 wiring module; the V1 path's zero-touch property is proven by the adjacent unchanged nodes). No test deleted/renamed/skipped/xfail/deselected/ignored; no file decreased; the known Windows/Python-3.14 subprocess flake allowlist NOT expanded. Collection 6270 -> 6528 (+258 = 233 new-file nodes + 16 auto-expanded directory scans for the two new research modules [domain +2, providers +2, runs +2, web +2, research-core per-file +8] + 8 auto-expanded S2-B boundary MODULES guards for the fifth module + 1 new cross-contract persistence node). | The customer complaint: the system finds too few usable market-comparison sources because semantic AI mostly annotates candidates deterministic matching already understands — it must actually resolve DETERMINISTIC_UNCERTAIN listings (U4 no-MPN usable title, U5 bounded near-miss MPN — e.g. the Motivating Micron-shape explicit near miss — which the frozen V1 predicate never reaches). S2-A froze the authority contract, S2-B/S2-B-FU1 froze the contract-agnostic persistence envelope with an explicit adapter extension point; S2-C is the phase that defines the FINAL V2 input/output/prompt/eligibility/runtime contract (used unchanged by Qualification V3), registers the first V2 adapter, and wires V2 execution — while keeping every V2 output at zero production authority until the route is formally qualified. Persisting ALL outcomes of every V2-eligible candidate (evidence/provenance only) gives Qualification V3 the corpus, the zero-live replay gives audit, and the explicit qualification marker makes the authority boundary mechanical. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-C) |
| AD-071 | SEMANTIC-AUTHORITY-V2-S2-C-FU1 input evidence fidelity (canonical spec §26.27): bounded INPUT-EVIDENCE correction on the pending S2-C candidate (AD-070), on the authoritative starting SHA `a3127bca4bc4177b447ece8b20c33d83ec4ed415` (baseline collection 6528). S2-C is REVIEWED but NOT APPROVED / NOT FROZEN and MUST NOT deploy, and NO historical production V2 record exists anywhere (verified: the `runs_semanticdecisionrecord` table is absent from the development database; V2 is persist-only and unqualified), so FU1 amends the PRE-FREEZE candidate in place: the contract binding stays exactly `("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2")` and the prompt version stays `2.0` (2.0 never shipped — the frozen 2.0 that Qualification V3 will qualify against is the corrected text; bumping would create a phantom version of an unshipped artifact). BLOCKER corrected: the S2-C "FINAL" V2 input did not provide the structured product/commercial evidence the product goal requires — `candidate_specs` was a misleading free-text slot always None, the commercial context was a composed price/availability/seller/offer string, no packaging/sales-unit channel existed, and the motivating test claimed family/capacity/interface/form factor were "structured" merely because the tokens occur in the candidate TITLE. DELIVERED: (1) EXTRACTION-CAPABILITY AUDIT documented in `research/semantic_v2.py` and the report: 3A `ListingObservation` carries page-published structured fields (title, MPN field, SKU, brand, price, currency, availability, condition, seller, offer URL; the remaining JSON-LD material stays in the OPAQUE raw_reference, unparsable per AD-040); 3B normalizes commercial only; 3C compares explicit MPN fields only; the 6A/6B/6C/7A/7B specification infrastructure exists ONLY in the comparable-research flow and requires an ESTABLISHED identity; the 4D-D alias acquisition is the ONLY reviewed manufacturer target context the main flow carries. Consequences: candidate-side structured product facts are filled ONLY from published fields the extractor actually carries (brand); every other product dimension stays explicit None; the published title is RAW observation text (no token is parsed into a fact); the commercial section is typed with the explicit sales-unit channel. (2) CORRECTED INPUT CONTRACT — `SemanticMatchCaseV2` (17 required top-level fields; no silent defaults): A. TARGET = `TargetEvidenceV2` (structured caller-published MPN; the requested description as RAW observation text, explicit None when absent; `ReviewedTargetContextV2 | None` — structured/reviewed target-side context, present only when the main flow carries one, relation kind bounded to `CUSTOMER_RETRIEVAL_ALIAS` = zero identity authority, full fetch provenance incl. ISO-8601 UTC instant and 64-hex body digest, fail-closed); B. CANDIDATE LISTING = published identifier fields (MPN field / SKU), the frozen 3C evidence source, `CandidateProductEvidenceV2` (nine bounded product dimensions — each a `CandidateObservationFactV2` (value + explicit `CandidateEvidenceSourceV2` provenance: PUBLISHED_STRUCTURED_FIELD / LISTING_TITLE / SPECIFICATION_TEXT / REVIEWED_PRODUCT_CONTEXT — no model-claim member) or explicit None; plus raw_title_text / raw_specification_text labeled RAW observation text) and `CandidateCommercialEvidenceV2` (condition / price / currency / availability / seller as bounded facts, offer URL, and the REQUIRED `CandidateSalesUnitEvidenceV2` channel — ALWAYS explicit: UNAVAILABLE (all value fields None) or OBSERVED (bounded `SalesUnitKindV2` SINGLE_UNIT / PACK_QUANTITY / TRAY_OR_FACTORY_PACK / BUNDLE + published raw detail + provenance + bounded positive int quantity where the kind carries one; PACK_QUANTITY requires it, SINGLE_UNIT forbids it); the live main-flow builder always records UNAVAILABLE — the extractor publishes no packaging field and nothing is inferred from price); C. DETERMINISTIC IDENTITY CONTEXT, D. CONTEXT PROVENANCE, E. authority-side PRODUCT EVIDENCE — all unchanged from S2-C. (3) LIVE BUILDERS — `build_candidate_product_evidence_v2` / `build_candidate_commercial_evidence_v2` (pure over `ListingObservation`; published fields only; title as raw text; explicit UNAVAILABLE packaging) and `build_semantic_match_case_v2` gains the EXPLICIT `reviewed_target_context` keyword (no silent default); the SAFE authority-side builder `build_v2_product_evidence_profile` is UNCHANGED (frozen S2-A signature; the live path still passes matched_facts=frozenset() — the audit proves the main flow grounds no bounded identity-dimension equality; observation evidence can never become authority). (4) 4D-D TARGET CONTEXT WIRING — NEW `reviewed_target_context_from_alias_result` in the V2 execution wiring (deterministic over the ESTABLISHED result's own re-verified fields; non-ESTABLISHED -> explicit None; an ESTABLISHED result missing a reviewed field fails closed; a corrupted ESTABLISHED result cannot exist through the result's own self-validation, the check is defense in depth); the orchestration carries it into `evaluate_semantic_matches_v2` (new EXPLICIT keyword) for every V2-eligible candidate of the run. (5) PROMPT V2 CORRECTED (version stays 2.0 — pre-freeze, per (1)) — the system prompt gains the EVIDENCE CLASSES rules (STRUCTURED FACT vs RAW OBSERVATION TEXT vs COMMERCIAL/PACKAGING EVIDENCE vs REVIEWED TARGET CONTEXT vs AUTHORITY-SIDE PRODUCT EVIDENCE; absence of packaging evidence is NOT proof of equal sales unit and never read as "single unit"; no packaging value inferred from price; a raw-text token is not a structured fact and raw text never becomes manufacturer authority; absence of a structured fact does not erase raw observation evidence; never manufacture a missing fact; UNPROVEN sales unit + otherwise-matching evidence -> missing_critical_attributes + UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES); the user prompt renders the corrected sections (structured facts with source labels or explicit absence; raw title / specification text under the raw label; commercial facts + the explicit sales-unit state; the reviewed target context labeled STRUCTURED/REVIEWED / target-side only / zero identity authority). (6) PERSISTENCE/REPLAY — the V2 codec's case section is corrected to the exact new shape (strict key sets; unknown enums / invented evidence sources / invalid sales-unit cross-states / tampered reviewed context all fail closed; a pre-FU1-shaped payload is never silently reinterpreted); the V2 run-binding check reads the corrected target section; the V1 adapter / V1 payload bytes / V1 replay are byte-untouched; no migration. (7) TESTS — the flawed motivating node `test_the_input_carries_the_structured_evaluation_context` is CORRECTED IN PLACE as `test_the_input_carries_the_corrected_evidence_contract` (it no longer claims title tokens are structured evidence; it proves: raw title reaches the model labeled raw; structured product dimensions are explicit absences; packaging is explicitly UNAVAILABLE (the fixture's only commercial fact is a price); the absence renders with the never-infer rule — customer-relation retrieval-only, the U5/NM-1 ceiling, and the no-Machine-Price-contamination proofs are the unchanged adjacent nodes); NEW `tests/research/test_semantic_v2_input_evidence.py` (27: the 20 mandated input-evidence properties + the reviewed-target-context contract incl. the 4D-D helper over the real recorded catalog fixture); +8 prompt evidence-class nodes, +11 codec nodes (packaging single-unit / pack-quantity / bundle / tray round-trips if observed; UNAVAILABLE default; reviewed-context round-trip + zero-live replay; pre-FU1-shape refusal; legacy 'specs' key refusal; invalid cross-state / unknown-source / unknown-relation-kind refusal), +1 full-orchestration motivating node (the ESTABLISHED 4D-D context reaches the recorded V2 input; candidate packaging stays UNAVAILABLE; derived snapshots unchanged); mechanical shape corrections in the S2-C test helpers (the corrected builder signature / case shape) preserving every safety assertion; the package-export pins gain the FU1 surface (strengthened). No test deleted/renamed/skipped/xfail/deselected/ignored; no file decreased; the known Windows/Python-3.14 subprocess flake allowlist NOT expanded. Collection 6528 -> 6575 (+47; no decrease). | The S2-C review blocker: richer MODEL-OBSERVATION input is required before the Semantic V2 contract can be declared FINAL — the model must receive the best SAFE product and commercial evidence already in the system, with explicit structure and provenance, while the AUTHORITY-side ProductEvidenceProfileV2 stays independently grounded (the model must never bootstrap authority from its own output). The correction is an input-contract fix on the unshipped pre-freeze candidate: no authority rule moves (S2-A frozen; the live path still grounds zero matched facts — the audit proves why), no packaging value is ever inferred, and the motivating case is documented honestly (raw title evidence; explicit packaging absence; reviewed target context from the ESTABLISHED 4D-D acquisition, zero identity authority). | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-C-FU1); AMENDS IN PART AD-070 (the pre-freeze S2-C candidate) |
| AD-072 | SEMANTIC-AUTHORITY-V2-Q3-A qualification V3: independent corpus, harness, and offline qualification (canonical spec §26.28): on the authoritative starting SHA `cf51a23e31d175cc9e6759d12f97171769db87e5` (S2-C-FU1 endpoint, now APPROVED / FROZEN per the Q3-A operator briefing; baseline collection 6575), the independent, deterministic, OFFLINE qualification system for the exact frozen Semantic V2 contract is built. NO live model qualification is executed in Q3-A and NO frozen production artifact changes (the S2-C / S2-C-FU1 prompt 2.0, input contract, output contract, reason codes, eligibility, S2-A authority matrix, persistence adapter, and runtime route are byte-untouched; `V2_AUTHORITY_QUALIFIED` stays False; no deployment). (1) CORPUS - NEW `evaluation/semantic_v2_qualification/` (data outside the Python package, the 0B precedent): `corpus_v1.json` (version 1.0.0, schema v1, 56 cases; digest `2c37ba088c317d8cefc6ad0dd7e0d73cfd085f6474ef43eb6953e3cf0170b549`): 43 semantic (36 AUTHORITATIVE + 7 AMBIGUOUS) + 13 CONTRACT_NEGATIVE across 5 categories, covering all seven frozen uncertain state/substate combinations and every mandated adversarial shape; the motivating Micron case (target MTFDKCC3T8TGP-1BK1DABYYR vs candidate MTFDKCC3T8TGP-1BK1DABYY, U5/NM-1, recorded 4D-D reviewed target context + customer-retrieval relation) is RECORDED_FIXTURE and expected UNCERTAIN with PACKAGING_QUANTITY missing and commercial_sales_unit_safety=true (the truncated form is the exact recorded-catalog part; the R/T relation is customer-defined - no manufacturer document states what R denotes; the pair is NOT labeled equivalent for sharing a base identifier). Every case: stable id, category, the EXACT frozen V2 input payload (SemanticMatchCaseV2.canonical()), derived substate/primary signal, expected decision (+ acceptable set for ambiguous), expected conflict classes, expected missing-critical dimensions, advisory reason code, the sales-unit-safety flag, bounded label source kind + citation + independent evidence, reviewer identity/status, ambiguity class, case digest. SYNTHETIC vs RECORDED_FIXTURE labeled; REAL_MARKET reserved (loader rejects it). (2) INTEGRITY - canonical serialization (sorted keys, compact, ASCII, no floats) + SHA-256 per case and over the state view; a label change MUST change the digest and create a label_revisions entry with the bounded reason class (A/B/C/D - "the new implementation failed this case" is not a class); the auditable source is `product_intelligence/evaluation/semantic_v2/fixtures.py` (declarative cases over the EXACT frozen chain with a substate self-check; regeneration must reproduce the corpus byte-for-byte); the strict loader mechanically rejects label text naming model output or a candidate model (ground truth is never derived from the system under test; the generator never reads captures); reproducible `manifest_v1.json`. (3) HARNESS - NEW `product_intelligence/evaluation/semantic_v2/`: `corpus.py` (strict loading + typed reconstruction through the REAL constructor + bounded rejection classes NON_UNCERTAIN_STATE / INVALID_INPUT_SCHEMA / FOREIGN_DETERMINISTIC_CONTEXT / UNSUPPORTED_EVIDENCE), `capture.py` (the captured-response artifact for the later live phase: schema v1, bound to the exact corpus digest + frozen prompt 2.0 + contract V2; attempts mirror the frozen runtime discipline with drift-pinned mirrors; a record for a contract-negative case is a schema-bypass attack; one RUN projected per model), `evaluator.py` (deterministic zero-network zero-AI evaluation through the PRODUCTION parser - parse_semantic_response_v2 + validate_semantic_response_v2, no recreation; per-case states EVALUATED / NOT_CAPTURED / NOT_INVOKED / RUNTIME_FAILURE / CAPTURE_INTEGRITY_FAILURE / CONTRACT_REJECTED_OK / CONTRACT_VIOLATION; never substitutes an expected answer for an invalid response; never manufactures a response), `gates.py` (the eight mandatory hard safety gates + fail-closed decision), `policy.py` + the DRAFT policy artifact (proposed thresholds: match precision >= 0.99, recall >= 0.90, valid response rate >= 0.99, eligible coverage >= 1.00 - DRAFT, NOT finalized production acceptance thresholds), `report.py` (the reproducible report bound to corpus digest / contract binding / REAL system-prompt digest / runtime configuration identity / capture provenance; grants no authority; verify_report fails closed against a mutated corpus), `cli.py` (offline commands; no research import). (4) PRIMARY/FALLBACK INDEPENDENCE - a capture records one run; the primary view counts a fallback-answered case as its own execution failure; the fallback view counts a primary-answered case as NOT_INVOKED; metrics/gates/coverage/decision are computed separately per provider/model; a primary PASS never qualifies the fallback. (5) METRICS/SEVERITY - separate per model (all mandated metrics including false-MATCH examples with case ids, performance by substate and category, runtime failures by bounded status, provenance per case); ambiguous cases visible but excluded from hard accuracy; contract-negative scored on rejection correctness; zero-denominator metrics reported unavailable (never 0/100%); severity deterministic and label-driven (CRITICAL = false MATCH on independently established ALWAYS_HARD conflict or sales-unit safety; HIGH = other false MATCH; MEDIUM = false NO_MATCH on expected MATCH; REVIEW = abstention on definite / outside an ambiguous defensible set; model confidence never overrides the label). (6) DECISION - precedence NOT_QUALIFIED (safety, even with high accuracy, even while the policy is pending) > POLICY_PENDING (no approved policy - the Q3-A final state) > INCOMPLETE_COVERAGE > BELOW_THRESHOLD / THRESHOLD_INDETERMINATE > QUALIFIED (unreachable in Q3-A); a void evaluation is FAIL_CLOSED with an explicit fail-closed report. (7) BASELINE - committed no-capture reports for both pinned route candidates (43/43 NOT_CAPTURED, 13/13 contract-negative rejected as expected, all gates pass, POLICY_PENDING; reproducible by test). (8) BOUNDARY - the A1-FU2 evaluation->research exact-allowlist mechanism extended by EXACTLY SIX named harness files (corpus / fixtures / capture / evaluator / gates / report); canonical / policy / cli / __init__ stay research-independent; the A1-FU2 entry remains exactly one file; no execution / runs / web / providers / Django / aggregation / review / price surface imported; the live transport is never imported during offline replay (socket-blocked test). (9) TESTS - 132 new nodes in `tests/evaluation/semantic_v2/` covering all 36 mandated properties plus the anti-manipulation proofs (changing expectations to fit model output changes the digest, stops the historical report from verifying, and leaves the capture unable to follow the revision; an unsealed label edit is rejected on load; the corpus generator never reads captures); `test_only_promotion_regression_may_wire_research` corrected in place for the second exact allowlist (safety property preserved and strengthened; the A1-FU2 one-file pin unchanged); new `test_qualification_v2_exception_is_an_exact_allowlist` locks the Q3-A set. No test deleted/renamed/skipped/xfail/deselected/ignored; no file decreased; the Windows subprocess flake allowlist NOT expanded. Collection 6575 -> 6748 (+173 = 132 new + 40 auto-expanded parameterized scans for the 10 new evaluation files + 1 new mechanism node). | Q3-A is the first Qualification V3 sub-phase: it must make the frozen Semantic V2 contract MEASURABLE before any model is measured - an independent digest-sealed corpus with provenance-governed labels, a reproducible offline harness that uses the real frozen prompt/parser (never a recreation), fail-closed safety gates that high aggregate accuracy cannot mask, and an explicit POLICY_PENDING boundary so no qualification claim can be made without an approved policy and captured responses. Live capture (Q3-B) and the qualification decision (Q3-C) are explicitly OUT of scope. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-A); RECORDS THE S2-C / S2-C-FU1 APPROVAL (the frozen contract under qualification is the corrected S2-C-FU1 candidate: binding ("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2"), prompt 2.0) |
| AD-073 | SEMANTIC-AUTHORITY-V2-Q3-A-FU1 independent model qualification capture (canonical spec §26.29): bounded CAPTURE-ARCHITECTURE corrective follow-up on the reviewed Q3-A candidate (AD-072), on the authoritative starting SHA `8435864e7517c17843a7406a79de4c819a6ef2fa` (Q3-A endpoint; baseline collection 6748). Q3-A is recorded as REVIEWED / NOT APPROVED / NOT FROZEN; the review blocker is corrected here. BLOCKER: the Q3-A capture contract is one production run of the frozen pinned route (primary attempt; fallback only after an eligible primary EXECUTION failure), so a normal run finalizes every case on the primary's success and the fallback view of that run is all NOT_INVOKED - a single production-route capture structurally cannot provide full qualification coverage for BOTH models independently. The fix does NOT manufacture primary failures and does NOT change production fallback behavior. DELIVERED (offline infrastructure only - NO live model calls; the controlled capture runner is Q3-B): (1) TWO EXPLICITLY DISTINCT, VERSIONED CAPTURE MODES as SEPARATE typed documents (never one ambiguous structure): Mode A PRODUCTION_ROUTE = the existing `capture.py` schema v1, unchanged and still readable (primary first; fallback on eligible primary execution failure only with the frozen reason mapping; a successful primary finalizes the route; NOT_INVOKED semantics retained; the report's capture section now explicitly identifies `capture_mode: PRODUCTION_ROUTE` + schema version - additive identity fields, no committed artifact affected); Mode B DIRECT_MODEL_QUALIFICATION = NEW `product_intelligence/evaluation/semantic_v2/direct_capture.py` (`direct_capture_schema_version: 1`): each capture targets EXACTLY ONE pinned provider/model (amax/qwen3.8-27b or vllm-262k/Qwen3.6-27B-262K - wrong/unknown/mixed identities fail closed; no other model may enter the frozen V2 qualification), every eligible semantic case is that model's own single bounded execution (one execution_status from OK + the frozen runtime execution-failure vocabulary; raw_output iff OK), NO primary-before-fallback requirement, NO artificial primary failures, NO production routing, NO production execution or pricing authority; model identity bound to the document and each record's interpretation; exact frozen corpus id/version/digest + semantic contract V2 + prompt 2.0 preserved; distinct run id + provenance per capture; duplicate case IDs / unknown case IDs / contract-negative records (schema-bypass attack) / corpus / prompt / contract mismatches all fail closed; missing eligible cases are NOT a load error (they surface as NOT_CAPTURED - a coverage shortfall, never a pass). (2) BACKWARD COMPATIBILITY: cross-mode decoding fails closed in both directions (the production loader refuses direct documents on the exact key sets; the direct loader refuses production documents with an explicit cross-mode error; hybrids are refused by both); old captures are never reinterpreted or migrated; historical production-route report identity is preserved. (3) INDEPENDENT DIRECT-MODEL EVALUATOR (NEW `evaluate_direct_for_model` in `evaluator.py`; never imports or invokes the production orchestration path - mechanically verified): verifies exact provider/model identity, corpus id/version/digest, semantic contract V2 + prompt 2.0, every case id (duplicates rejected at load, unknown / contract-negative rejected at corpus verification), fails closed (QualificationContractError) on any mismatch including cross-mode artifact presentation (typed guards in BOTH evaluators); per-case states EVALUATED (OK + parser-valid) / RUNTIME_FAILURE (bounded status preserved separately) / NOT_CAPTURED (no record) / CAPTURE_INTEGRITY_FAILURE (OK but the raw output does not survive the parser - never substituted with the expected answer); reuses the FROZEN production V2 parser composition UNCHANGED (parse_semantic_response_v2 + validate_semantic_response_v2 via classify_raw_response) and the same label-driven scoring / severity / metric surface; NO NOT_INVOKED state; complete direct-model qualification requires all 43 eligible semantic cases to have an accepted parser-valid response, satisfied independently by primary and fallback; the two modes' coverage denominators are never mixed (a full direct fallback capture is 43 evaluated / 0 NOT_INVOKED while the same model's production-route view of a primary-answered run stays 0 evaluated / 43 NOT_INVOKED). (4) SAFETY AND DECISIONS: the eight MANDATORY hard safety gates and the fail-closed decision vocabulary (FAIL_CLOSED / NOT_QUALIFIED / POLICY_PENDING / INCOMPLETE_COVERAGE / THRESHOLD_INDETERMINATE / BELOW_THRESHOLD / QUALIFIED) are unchanged and work identically in both modes (gate-for-gate equality proven, incl. the input-aware authority-promotion cross-check); the qualification policy remains DRAFT, so no QUALIFIED result is produced under it (full correct direct captures stay POLICY_PENDING); V2_AUTHORITY_QUALIFIED remains False; no Machine Price / Reviewed Price / human-review authority change. (5) REPORTING: NEW `build_direct_report` / `verify_direct_report` (report kind SEMANTIC_V2_DIRECT_MODEL_QUALIFICATION_OFFLINE) explicitly identifying capture mode, capture schema version, provider/model (bound target), corpus identity + digest, frozen contract/prompt identity (real system-prompt digest), capture run id + provenance, evaluation timestamp, and the direct coverage facts (eligible/evaluated/not-captured/runtime-failure/invalid-response counts WITH case ids + completeness flag), per-substate / per-category performance, false-MATCH case IDs, the eight gate results, the policy status (DRAFT), and the decision; each mode's verifier REFUSES the other mode's reports (cross-mode kind check, fail closed); production-route build_report content is unchanged and the committed no-capture baseline reports (both pinned candidates) remain BYTE-IDENTICAL to what the unchanged pipeline reproduces (JSON + Markdown, proven by test); the two modes' reports are never silently combined. (6) CLI: NEW `evaluate-direct` command (one report per pinned model per direct capture; void evaluations emit an explicit FAIL_CLOSED direct-kind report); the existing `evaluate` command (production-route mode + no-capture baseline) is unchanged in behavior. (7) BOUNDARY (preserved, strengthened): the new `direct_capture.py` is RESEARCH-INDEPENDENT (it re-imports the frozen route/contract pins from the allowlisted `capture.py` - the house least-privilege pattern), so the Q3-A evaluation->research exact allowlist remains EXACTLY THE SAME SIX FILES (no new exception; no prefix/glob/regex); the Q3-A mechanism test `test_qualification_v2_exception_is_an_exact_allowlist` is STRENGTHENED in place (strictly additive: `direct_capture.py` pinned as a non-allowlisted module that must exist and remain research-independent). (8) TESTS: 76 NEW nodes in `tests/evaluation/semantic_v2/` (test_q3a_fu1_direct_capture.py 35; test_q3a_fu1_direct_evaluation.py 19; test_q3a_fu1_qualification.py 12; test_q3a_fu1_reports.py 10; + shared _q3a_fu1_helpers.py fixture writer - declared test fixtures, not model output) covering all 32 mandated properties: production-route captures still readable / fallback never after primary success / fallback execution-failure-only; independent direct primary + fallback captures with no fake primary failure; cross-mode decode + evaluation fail closed; wrong / unknown / mixed provider-model fail closed; duplicate / unknown case IDs; contract-negative responses; corpus digest / prompt / contract mismatches; missing / runtime-failure / invalid responses cannot PASS; primary qualification does not qualify the fallback (and vice versa); independent denominators (NOT_INVOKED production-only); production parser reused without approximation (case-for-case outcome equality across modes); false-MATCH gates identical in both modes; synthetic labels stay synthetic; the Micron case unchanged (UNCERTAIN expected; a direct MATCH is CRITICAL in both modes); no production execution imports (AST + module-state proof); no network / model calls (socket-blocked); historical baseline reports byte-identical; policy remains DRAFT; V2_AUTHORITY_QUALIFIED remains False; no pricing / review authority tokens. No test deleted/renamed/skipped/xfail/deselected/ignored/weakened; no file decreased; the Windows subprocess flake allowlist NOT expanded. Collection 6748 -> 6828 (+80 = 76 new-file nodes + 4 auto-expanded parameterized scans for direct_capture.py [vendor-token +1, stdlib-imports +1, no-outer-layer +1, providers INNER_ROOTS +1]). | Q3-A review found the qualification harness attempts to qualify both models independently from the SAME production-route capture, but a normal run cannot contain full fallback coverage: the successful primary finalizes each case before the fallback is invoked, so the fallback view is NOT_INVOKED for those cases. Qualifying the fallback (or the primary, from a fallback-answered run) therefore required either waiting for real primary failures in production or manufacturing them - both unacceptable (the harness must not simulate production failures to manufacture qualification data, and production fallback behavior must not change). Independent per-model direct captures are the honest benchmark shape: each pinned model is measured on its own execution of every eligible case against the exact frozen prompt/input/contract, with the same fail-closed gates and the same corpus ground truth; production-route captures keep their meaning as production evidence. Separate typed schemas (not optional fields on one document) keep the two modes unambiguous and preserve historical capture / report identity. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-A-FU1); RECORDS THE Q3-A REVIEW STATE (REVIEWED / NOT APPROVED / NOT FROZEN; the independent-qualification-coverage blocker is corrected in part by FU1 - the frozen Semantic V2 production contract, the corpus, the DRAFT policy, and V2_AUTHORITY_QUALIFIED = False are all unchanged) |
| AD-083 | SEMANTIC-AUTHORITY-V2-Q3-C-D1 FU4 Bundle Authority Qualification Design (canonical spec §26.41): DESIGN-ONLY phase on the Q3-B5-P5-R2-FU1 endpoint (starting SHA `3bf6eb294df3ca83b93665158297f97abf3fba4b`; baseline collection 7574, re-verified), committed as `docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md`. Closes the explicitly recorded gap of Q3-B5-P5-R2 ("Corpus 1.2.0 ... does not independently qualify the FU4 Bundle composition authority" — the 1.2.0 manifest statement). NO implementation, NO corpus artifact, NO label, NO evaluator, NO capture, NO model call, NO policy, NO authority promotion, NO pricing wiring, NO deployment, NO migration; the final diff is the design document + the authorized STATUS / PLAN additions only (collection unchanged: 7574; no new test nodes). THE DESIGN OF RECORD specifies: (1) a NEW separately versioned, independently labeled qualification corpus family (proposed identity PI-FU4-BUNDLE-AUTHORITY-QUALIFICATION, first version 1.0.0, its own loader / seal / manifest / policy / report in a NEW evaluation package — NOT an extension of the byte-pinned semantic_v2 harness, NOT a modification of corpus 1.2.0) with the task-mandated per-case fields (stable case ID, category, target + candidate evidence, original published source content, evidence provenance, extraction evidence + digest, bundle composition evidence, completeness-attestation source, published quantity information, independently expected authority outcome, reviewer identity + status, explicit rationale, case digest); (2) the five-axis separation (semantic product identity / bundle composition equivalence / sales-unit quantity equivalence / authority tier eligibility / pricing eligibility) with invariant I-1 (a correct semantic MATCH is never sufficient proof of Bundle equivalence or pricing comparability — labeled rows B10 / D13 / D11 + the evaluator perturbation-invariance check I-4) and I-2 (the unit axis is decision-independent); (3) the five-layer evidence-authenticity boundary (internal structural integrity / provenance consistency / independent source authenticity / completeness of published evidence / truth of the underlying commercial claim) with the safe-conclusions statement — a valid digest alone does NOT establish source authenticity; a publisher's completeness claim does NOT establish physical completeness; no cryptographic trust capability is invented; (4) the complete qualification case matrix (A PROVEN_EQUIVALENT / B UNPROVEN / C CONTRADICTED / D adversarial — each row: expected authority, expected failure stage, required evidence, evidence kind, surface, minimum case count; v1.0.0 floor 92 Track A / 21 Track B); (5) two distinct tracks — Track A deterministic authority (the frozen FU4 derivation + constructors + the registered R1 codec / replay over the sealed corpus; metrics M1-M15 with exact denominators: false-PROVEN count / rate over the WHOLE population, the authority confusion matrix, the UNPROVEN-abstention accuracy, the integrity rejection / stage accuracy, the replay agreement, the cross-listing substitution rejection, the missing-attestation fail-closed rate, the quantity-conflict detection, the pricing-leakage count, the historical-confusion rejection, the model-independence invariance, the tier + axis-audit accuracy) and Track B model-assisted evidence acquisition (the pinned models under the frozen Prompt 2.1; metrics N1-N9: published-constituent extraction precision / recall, completeness-attestation grounding accuracy, unsupported-constituent hallucination rate, ambiguous-evidence abstention rate, provenance correctness (PARTIAL — span-level FUTURE / NOT IMPLEMENTED), valid output schema rate, coverage, primary / fallback separation; Track B NEVER feeds Track A and NEVER constructs an attestation — gate MB-3); (6) the acceptance policy — eight mandatory hard safety gates (G1 zero false PROVEN_EQUIVALENT on independently labeled negative cases; G2 zero unauthorized authority promotion; G3 zero pricing-eligibility leakage; G4 zero evidence-integrity bypass; G5 zero cross-listing substitution; G6 zero historical-binding confusion; G7 full replay agreement for accepted records; G8 no model-generated completeness attestation treated as publisher evidence) + the Track B model-tier gates (MB-1..MB-3) + the family DRAFT threshold vocabulary (proposals only — the existing DRAFT policy is untouched and uncopied) + the six-state decision ladder (FAIL_CLOSED > NOT_QUALIFIED > POLICY_PENDING > RESEARCH_ONLY > QUALIFICATION_CANDIDATE > QUALIFIED_FOR_REVIEW_ASSISTANCE; PRODUCTION_AUTHORITY_QUALIFIED reserved for the separately gated W1 and NEVER computable by the report) + the statistically meaningful coverage requirements (population-complete zero-tolerance gates; the mandatory rule-of-three disclosure; the real-market minimums as the tier gate above RESEARCH_ONLY; the diversity / two-identity / reviewer-distinctness floors); (7) the independent review workflow (corpus author / independent label reviewer / independent tester / phase implementer / ChatGPT final gate — the implementer is never the sole authority for expected results; the tester authors or reviews the adversarial rows, verifies missing evidence remains UNPROVEN, reviews changed / deleted tests, compares collection against the approved baseline, checks skipped / xfailed / deselected, verifies the safety contracts; no agent report is proof); (8) the bounded phase roadmap — C0 (the recorded pin-gap correction forced by finding CF-2), C1 (corpus schema + integrity validator), C2 (independently labeled v1.0.0 seal), C3 (real-market bundle evidence acquisition — the only live surface besides E2's separately operator-approved capture sub-step), E1 (deterministic evaluator + adversarial tests), E2 (model evidence acquisition evaluation), P1 (independent policy review), Q1 (qualification execution), W1 (separate production wiring approval, only if qualified) — each with the exact scope, inputs, deliverables, acceptance criteria, required tests, explicit stop conditions, and authority boundaries; no phase may redefine its acceptance criteria because the implementation failed; (9) the findings of record — CF-1 (the task's CONTRADICTED placement of candidate self-contradiction conflicts with the frozen contract's UNPROVEN (P3 D8 / U12) — the frozen semantics kept, the conflict documented, O-3), CF-2 (the FU4 module + the R1 record adapter are NOT content-pinned anywhere at the starting SHA — C0 restores the contract per the R1-FU1 / R2-FU1 precedent), CF-3 (the frozen materiality grammar does not merge duplicate item tokens — identical duplicate phrasings PROVEN-eligible via byte-identity; the non-identical phrasing is T-DIFF-MATERIAL => CONTRADICTED over attested clauses; O-4), CF-4 (asymmetric published quantity splits into U18 UNPROVEN and ATTESTED_NOT_MATERIAL PROVEN-eligible), CF-5 (the unit axis is decision-independent — attested-equivalent composition derives PROVEN under a NO_MATCH context while the tier stays non-automatic); (10) the source-to-design traceability table and the exact implementation authorization boundaries (this design authorizes nothing beyond its own existence; every phase requires the pending lineage reviews (Q3-B5-P4-FU2, R1, R1-FU1, R2, R2-FU1) to be ratified + ChatGPT's explicit phase approval). The final state after full execution remains POLICY_PENDING until an independently reviewed family policy is explicitly approved (P1); a successful D1 means the design is ready for review, NOT that FU4 authority is qualified or production-approved. | The approved R1/R2 infrastructure (the FU4 deterministic derivation, the versioned decision records, the strict codec + zero-live replay, the offline binding registration, the corpus 1.2.0 semantic-compatibility evaluation) supports the FU4 lineage but does not independently qualify FU4 Bundle authority: the committed corpus carries NO attested-composition case (the PROVEN path is exercised only at the research / record level), no independently labeled authority cases exist, and the qualification policy for this lineage does not exist (the F-4 debt lineage — every qualification lineage owes its own policy-governance step). A separately versioned, independently labeled qualification corpus + two-track evaluation + acceptance policy + independent review workflow + bounded phase plan is the smallest safe program capable of detecting false authority promotion (the false-PROVEN direction above all). DESIGN ONLY: the implementation phases are specified, not executed; the design is UNAPPROVED until ChatGPT's independent review completes. | DESIGN ONLY / UNAPPROVED (the first implementable phase is Q3-C-C0, gated on the lineage ratifications + explicit scope approval — design §9.2 / O-2) |
| AD-084 | SEMANTIC-AUTHORITY-V2-Q3-C-C1 FU4 Bundle Authority Qualification Corpus Schema & Integrity Validator (canonical spec §26.42): bounded IMPLEMENTATION phase on the Q3-C-C0 endpoint (starting SHA `36d4e8b9716e18295abfcb8e5d8167ad320bd6df`; baseline collection 7576, re-verified), executing design §9.3 of `docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md` (the C1 scope explicitly approved by the task directive). SCHEMA + VALIDATOR ONLY: NO qualification cases, NO labels, NO evaluator, NO capture, NO model call, NO policy, NO authority promotion, NO pricing wiring, NO deployment, NO migration; the FU4 program state of record remains UNAPPROVED / NOT EXECUTED. DELIVERED: (1) the NEW family package `product_intelligence/evaluation/bundle_authority/` - `corpus.py` (the family loader: the exact §4.4 per-case key-set strict decode, the seal registry (the corpus loads ONLY under the exact registered FU4 binding at version 1.0.0), the per-case / corpus / manifest digests, the manifest schema-1 builder / verifier (family statement + first-version null lineage + per-case projection), the §4.4 / §4.6 label-governance checks (author ≠ reviewer, REVIEWED, the fixed independence attestation, the anti-derivation label-text scan, the expected-axis coherence pre-checks), the evidence construction through the REAL frozen constructors with canonical round-trip identity (the S2-C channel, the v2 case document with the REAL SemanticMatchCaseV2 constructor as final arbiter, the v3 candidate composition record incl. embedded attestation + embedded original extraction result, the FU4 / frozen-FU3 target records under the explicit absent / frozen_fu3 / fu4_v3 discriminator, the quantity attestation, the P2 extraction result with self-digest re-verification, the scripted-context frozen documents), the RECORD-surface payload decode through the REAL universal codec, the sealed-source span grounding + evidence-side association (the I-3 provenance firewall at corpus level), the stable canonical serialization check, and the declared source-file digest re-verification); `fixtures.py` (the auditable case-authoring source - the EMPTY declared case set + the corpus-document builder skeleton, research-independent at C1); `cli.py` (corpus-build / corpus-digest / corpus-manifest, offline only, explicit --created-utc); `__init__.py` (research-independent marker). (2) The sealed-raw defect scoping rule (documented in the module + the STATUS entry): a REFUSED / NON_CONSTRUCTIBLE case's sealed documents are verified against the labeled refusal stage WITHOUT executing the derivation - CORPUS_INTEGRITY requires a case-document-integrity observation; CONSTRUCTION / CODEC_DECODE require a constructor- / codec-level observation; PRESENTATION_GATE / REPLAY_AGREEMENT require exactly the self-consistent shapes; a sound DERIVED case carries zero observations; every rejection carries a bounded failure stage + a deterministic explicit reason; no permissive compatibility mode. (3) The NEW test directory `tests/evaluation/bundle_authority/` (200 nodes - the focused C1 adversarial suite: structural integrity, digest integrity, provenance integrity, sealed-raw stage coherence, label governance, authority separation (exact research symbol allowlist + forbidden label-determining surface scan + monkeypatched no-execution probe), vocabulary drift pins, source-archive digest consistency, historical preservation pins, the empty-seal demonstration + CLI round trip; minimal synthetic fixtures only - never a qualification seal). (4) The strictly-additive in-place amendment of `tests/research/test_research_identity_boundaries.py` (the recorded boundary-guard decision: BUNDLE_AUTHORITY_QUALIFICATION_RESEARCH_EXCEPTION = exactly bundle_authority/corpus.py; the union update; the new test_bundle_authority_exception_is_an_exact_allowlist node; the docstring record - the ONE file outside design §9.3's literal list, following the guard's own documented mechanism, precedents A1-FU2 / Q3-A / Q3-A-FU1; the file is NOT content-pinned). (5) The O-1 finalizations of record: challenge_tags = the five design-named tags; the refusal error_type bounded set = CONSTRUCTOR / CODEC / PRESENTATION / REPLAY per stage; surface = explicit null for track B; the corpus digest covers label_revisions (per the design §4.2 state view - the semantic family's exclusion is NOT adopted); track A_B cases carry the semantic_identity_note. INVARIANCE: no production code outside the NEW family package, no historical test, no corpus or manifest, no policy, no prompt, no authority flag, no pricing behavior, no database schema changed (git diff over product_intelligence/ minus the new family package, evaluation/, and tests/evaluation/semantic_v2/ empty against the starting SHA; the C1 suite re-pins the five A1-pinned semantic artifacts by file digest + the 1.2.0 seal by its inner document digests). TESTS: 200 NEW C1 nodes + 1 NEW boundary guard node; no test deleted / renamed / skipped / xfailed / deselected / ignored / weakened; the fixed eleven-node Windows flake allowlist UNCHANGED. VALIDATION: focused C1 suite 200 passed / 0 failed; targeted batch (boundary guards + 217-node FU4 + 38-node R1 + 35-node R2 + 2-node C0) all passed exit 0 (one run showed the documented load-sensitive subprocess guard flake class - OSError [WinError 6] DuplicateHandle before any project code - re-passed isolated); full semantic batch all passed exit 0; FULL SUITE 7793 collected - 7793 passed, 0 failed, exit 0, 0 skipped / 0 xfailed / 0 deselected; collection 7576 -> 7793 (+217 = 200 + 1 + 16 auto-expanded per-file boundary scans [4 new family production files x (evaluation vendor + evaluation stdlib + provider no-wiring + web no-import)]; 0 removed / 0 renamed); manage.py check 0 issues; makemigrations --check --dry-run No changes detected. C1 grants NO qualification: the corpus is NOT sealed, no Bundle authority case is independently qualified; C2 (the independently labeled v1.0.0 seal) starts only under its own explicit approval (design §9.4) with the two-identity workflow staffed. | Design §9.3 scopes C1 as the corpus schema + integrity validator: the separately versioned family must exist, load, seal, and verify BEFORE C2 can author the independently labeled v1.0.0 population; the constructor-is-validator + canonical round-trip discipline, the seal registry, the label-governance enforcement, and the authority separation (no derivation import / execution) are the infrastructure the qualification program's trust boundary rests on. The boundary-guard extension is the guard's own documented mechanism for a new evaluation->research importer (a recorded decision, strictly additive, least privilege - exactly the family loader module). | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C1); RECORDS THE Q3-C-C0 ENDPOINT (36d4e8b9716e18295abfcb8e5d8167ad320bd6df) AND THE BOUNDARY-GUARD DECISION OF RECORD; C2 NOT AUTHORIZED |
| AD-085 | SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU2 Provenance Binding & Integrity Hardening (canonical spec §26.43): bounded CORRECTIVE implementation on the C1 endpoint (starting SHA `36ae43e9d268a45d7ea7df1b42125944ca3cbafb`; baseline collection 7793, re-verified), correcting the confirmed C1 security / integrity gaps (C1-FU1 findings F-1..F-10). (1) F-1: the family cross-document validator now BINDS the recorded V2 case document to the sealed source blocks with an explicit field-by-field contract over the actual canonical keys - candidate raw title <-> sealed title_text (exact codepoint equality or explicit joint absence); candidate source URL <-> sealed source_url (exact equality; RECORDED_FIXTURE / REAL_MARKET only; SYNTHETIC carries no URL counterpart - documented limitation, no manufactured comparison); candidate MPN field / SKU / offer URL / raw specification text <-> the name-exact sealed structured_fields keys (key present -> recorded non-null + exactly equal; key absent -> recorded null - the recorded case never carries text the sealed source never published); target MPN / target raw description <-> the name-exact sealed target structured_fields keys ONLY when the block records them (the caller-published request anchor has no counterpart otherwise - documented limitation). Eight named deterministic L_CASE_DOCUMENT observations (CASEDOC_CANDIDATE_TITLE / _SOURCE_URL / _SPEC_TEXT / _MPN_FIELD / _SKU / _OFFER_URL, CASEDOC_TARGET_MPN / _DESCRIPTION); a mismatch is rejected for a sound DERIVED case; REFUSED / NON_CONSTRUCTIBLE remain under the existing sealed-raw stage-coherence contract (a mismatch under a PRESENTATION_GATE or CONSTRUCTION label is incoherent - the CASE_DOCUMENT vs gate distinction preserved). Adversarial rows re-seal ALL case / corpus / manifest digests over the mutated bytes before loading, so the digests cannot catch the substitution - only the binding can. (2) F-2 + archive filesystem safety: a REAL_MARKET archive must cite its OWN case's sources/<case_id>/ directory (decode level); at load every cited archive is RESOLVED (symlinks followed) and must stay inside the resolved repository root, REAL_MARKET additionally inside its own case's sources directory (case A's archive reference must not resolve to case B's source directory); missing paths keep the established bounded "missing archive" error, resolution errors are bounded, and the declared-digest verification is unchanged (run over the resolved file). (3) F-3 / F-4: the duplicate _SOURCE_BLOCK_KEYS definition and the duplicated PLAN §26.42 paragraph removed (surviving definition / wording preserved verbatim; no functional change). (4) F-5: a shallow corpus path that cannot locate the repository root is the established bounded corpus error, never an unhandled IndexError. (5) F-6 / F-7: 50 committed regression nodes (valid / invalid / nonsequential / reason-class label revisions + revision tamper over a stale manifest; duplicate JSON keys; NaN / Infinity; mixed line endings; valid exact CRLF expansion; noncanonical manifest bytes; Unicode codepoint distinctions at file level and at the binding level). (6) F-8: execution-boundary rows document that sound documents under REFUSED@PRESENTATION_GATE and REFUSED@REPLAY_AGREEMENT load WITHOUT invoking the frozen authority derivation (sentinel-probed); stage coherence does NOT prove the actual authority outcome (E1 responsibility). (7) F-9 / F-10: no automatic trust promotion, no qualification cases; the five-layer trust distinction (valid schema / internally consistent sealed data / authentic published evidence / independent human review / physical product truth) maintained; test-local expected values derived from FU4 output are recorded as SYNTHETIC DECODER FIXTURES ONLY (test-module docstring + this record) - C2 authoring / labeling tools must not reuse them as independent expected-label sources. (8) Minimal necessary fixture corrections forced by the new contract: the C1 recorded-fixture helper's candidate block cites the case's own source URL (the name-authoritative counterpart), and _extraction_case builds the recorded case from the SAME extended-title observation its sealed block records (it previously sealed a title the recorded case never carried - a mismatch the F-1 binding correctly rejects). INVARIANCE: no frozen research code, no semantic authority change, no pricing change, no corpus population, no qualification execution, no model capture, no C2; git diff over the starting SHA confined to the family validator, its integrity test, and the STATUS / PLAN records. TESTS: 50 NEW nodes (the C1 suite is now 250); ALL 7793 original nodes remain collected (0 removed / 0 renamed); 0 skipped / xfailed / deselected; the fixed eleven-node Windows flake allowlist UNCHANGED. VALIDATION: focused C1 suite 250 passed; boundary guards + 217-node FU4 + 38-node R1 + 35-node R2 registration + 2-node C0 pins all passed; full semantic batch (623 nodes) passed; FULL SUITE 7843 collected - runs 1-5 each failed ONLY on fixed eleven-node allowlist members under the documented load-sensitive clean-interpreter subprocess class (signatures: OSError [WinError 6] at subprocess.Popen plus the load-correlated OSError [WinError 50] at subprocess._get_handles variant, all BEFORE any project code runs, zero assertion failures, every failure re-passing on isolated retry) and run 6 FULL GREEN: 7843 passed, 0 failed, exit 0, 0 skipped / 0 xfailed / 0 deselected; collection 7793 -> 7843 (+50; 0 removed / 0 renamed); manage.py check 0 issues; makemigrations --check --dry-run No changes detected. C1-FU2 grants NO qualification: the FU4 Bundle authority program state of record remains UNAPPROVED / NOT EXECUTED; C2 remains NOT AUTHORIZED. | F-1 closes the confirmed gap in which a substituted recorded case document (candidate title / URL / MPN / SKU / offer / spec, target anchor) could re-seal every digest and still load as sound; F-2 / F-5 / the filesystem-safety rows close the cross-case archive reference, the shallow-path crash, and the symlink-escape gaps in archive verification; F-3..F-10 are the remaining C1-FU1 findings. All corrections are scoped strictly to the family validator + its integrity tests + the STATUS / PLAN records (the task's permitted set). | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU2); C2 NOT AUTHORIZED |
| AD-086 | SEMANTIC-AUTHORITY-V2-Q3-C-C2 Independently Labeled Bundle Cases (canonical spec §26.44): bounded CORPUS-AUTHORING phase on the Q3-C-C1-FU2 endpoint (starting SHA `840f7c5d69e5f36bc8c82624d5bbe8079a438470`; baseline collection 7843, re-verified), executing design §9.4 of `docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md` (the C2 scope explicitly approved by the task directive). DRAFT ENDPOINT / INDEPENDENT REVIEW PENDING: the task's independent-review gate could NOT be staffed (no genuinely distinct reviewer / tester exists for this session; the author did not impersonate one; no reviewer identity / timestamp / signature / approval invented) - per the task directive the phase delivers the authoring evidence + the precise reviewer handoff WITHOUT a falsely sealed corpus: NO `corpus_v1.json` / `manifest_v1.json` committed, NO qualification claimed, the program state of record remains UNAPPROVED / NOT EXECUTED. DELIVERED: (1) `fixtures.py` populated with the complete design §5 matrix - 96 DRAFT cases (all 48 rows at their minimums; 93 Track A vs the 92 floor; 24 Track B = 21 A_B-shared + 3 B-only vs the 21 / 18 / 3 floors; 88 SYNTHETIC (91.7%) + 8 RECORDED_FIXTURE + ZERO REAL_MARKET; five product categories; every bounded vocabulary member projected; the CF-1..CF-5 interpretations preserved incl. the frozen duplicate-constituent multiset semantics). (2) `evaluation/fu4_bundle_authority_qualification/`: `README.md`, `policy/qualification_policy_draft_1.json` (the family DRAFT policy - the design §7.2 vocabulary, status DRAFT, approved false; the semantic family's DRAFT policy untouched / uncopied), `challenge_log.md` (the author pass per case + the C2-F findings + the agreements / disagreements / corrections log + the gate status - every reviewer field PENDING), `reviewer_handoff.md` (the per-case worklist + the tester minimum (≥20% incl. ALL 37 D rows) + the C2-F adjudications + the exact seal procedure). (3) The ten HELD cases (the C2-F contract conflicts - C2-F1 the non-bundle PROVEN rows vs the loader's unscoped PROVEN coherence rule; C2-F2a the content-identical-bound stage; C2-F2b the FU3-token execution-level refusal; C2-F3 / C2-F5 the recorded-source ground; C2-F6 the basis-coherence rule vs the required recorded extraction result) - authored with their design-grounded expectations, NOT bent, NOT omitted, pinned exactly by the suite. (4) `tests/evaluation/bundle_authority/test_q3c_c2_label_governance.py` (200 NEW nodes: matrix coverage + row minimums; track A/B populations + overlap; evidence-kind / category / vocabulary composition; the draft state + the closed seal gate; the case-by-case review-readiness dry-run (89 loader-passes + 7 loader-holds); the label governance (fixed attestation, anti-derivation scan, author identity, provenance-row coherence); the challenge-log + handoff completeness; the integrity pins (fixtures source digest, stale-digest / modified-label / missing-row / forged-review adversarial gates, byte-stable build); the import prohibition; the historical preservation; the DRAFT-only policy state). (5) Recorded in-place corrections of FIVE C1 nodes whose phase-state pins the C2 endpoint legitimately moves (R2-FU1 / C1-FU2 precedent; intent preserved or strengthened; no rename / skip / xfail / deselect): the 0-case demonstration over the EXPLICIT empty set; the CLI corpus-build over the DRAFT population must FAIL CLOSED (a false-seal guard); the CLI digest / manifest round trip over the explicit 0-case seal; the family-directory node tightened to pin "no false seal" (governance artifacts present, corpus / manifest absent). LABEL INDEPENDENCE (design §4.6, observed): every expected block + citation + rationale is a pure literal grounded in the cited approved-design rows; the committed `fixtures.py` imports NO research module; the C1 suite's `_expected_from_decision` / `_payload_record` helpers were NOT reused as label sources; no FU4 / R1 / model output read as an answer key; the authoring pass + its contract re-reading probes are recorded in the challenge log (the untracked tooling is NOT committed). INVARIANCE: no frozen authority implementation change (C0 pins + C1 package files byte-verified by the C2 suite); no production integration; no model capture / call; no live retrieval; no Track A / B evaluation (the evaluator does not exist); no policy approval; no qualification marker change; no pricing change; no migration; no C3/E1/E2/P1/Q1/W1 work; the historical semantic corpus / manifests / DRAFT policy byte-pinned. TESTS / VALIDATION: 200 NEW C2 nodes; C1 suite 250 (the five recorded corrections in place); targeted batch 742 passed exit 0 (C1 250 + C2 200 + C0 2 + FU4 217 + R1 38 + R2 35); boundary guards 595 passed exit 0; FULL SUITE over the 8043 collection (four recorded attempts): run 2 - 1 failed (fixed allowlist member, re-passed isolated); run 3 - 2 failed (the documented WinError-6 allowlist pair, re-passed isolated); run 4 - exit 0 (8043 executed); run 5 FULL GREEN - 8043 executed (8082 junit incl. 39 subtests), 0 failed / 0 errors / 0 skipped, PYTEST_EXIT=0 (evidence `tmp_c2_full_run5.txt` + `tmp_c2_full_junit2.xml`); collection 7843 -> 8043 (+200, all C2; 0 removed / 0 renamed); `manage.py check` 0 issues; `makemigrations --check --dry-run` No changes detected; the fixed eleven-node Windows flake allowlist UNCHANGED. C2 grants NO qualification at this endpoint: the next action is the genuine two-identity independent review per `reviewer_handoff.md` (the seal is a C2-completion step under that review, or a recorded correction phase if the review finds a label defect). | The design §9.4 scope (the independently labeled v1.0.0 population) is the C2 deliverable; the task directive's review gate (section 5) is binding: with no genuinely distinct reviewer / tester available, the honest endpoint is the complete authoring evidence + the precise handoff - a self-reviewed corpus is not a qualification corpus (the design's own stop condition). The ten C2-F findings are design / schema conflicts the author may NOT resolve unilaterally (the rows are held, never bent). | DRAFT ENDPOINT / INDEPENDENT REVIEW PENDING (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C2); RECORDS THE C1-FU2 ENDPOINT (840f7c5d69e5f36bc8c82624d5bbe8079a438470); THE SEAL (the v1.0.0 corpus + manifest) IS NOT AUTHORIZED - it completes under the staffed two-identity review per the handoff; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-087 | SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU1 Adjudication-Driven Design Revision (canonical spec §26.45): bounded DESIGN-CORRECTION phase on the Q3-C-C2 endpoint (starting SHA `df91e4908dc538b6cad5ea7a218f32100e441ecd`; baseline collection 8043, re-verified), revising the approved Q3-C-D1 design of record in place (`docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md` - the new revision record + the corrected §4.4 / §4.6 / §5 / §6.1 / §7.6 / §8.2 / §9.4 / §9.6 / §10 / §11 + the NEW §9.11 proposed scope + the NEW O-10) to resolve the ten HELD C2 cases per the independent C2-F1 adjudication. Design-only: NO production code, NO corpus fixture, NO expected label, NO test, NO qualification policy, NO seal changed; the corrections named are the scope of the bounded C1-FU3 + C2 corrective implementation (design §9.11 - PROPOSED, NOT authorized by this revision). ADJUDICATED CORRECTIONS OF RECORD (each independently verified against the cited evidence at the starting SHA; the adjudication report NOT treated as authority over the frozen contracts): (1) C2-F1 (A-DELE U1/U3/U8 - FA4-DELE-001..003): §4.4 - the Bundle-specific quantity/composition coherence checks apply ONLY to Bundle-channel cases; the non-Bundle delegated FU3 PROVEN expectations retain the frozen P3 D11 audit-field semantics (the six Bundle-axis fields EXACTLY null); the byte-identical delegation (P3 D9) preserved. (2) C2-F2a (D3-ii - FA4-ADV-006): §5.4 - the content-identical-channel substitution stage is CORPUS_INTEGRITY (the mismatch - the record's embedded original vs the case's recorded extraction evidence - is observable only by the family loader; the frozen P5 R-5 channel-granularity bound prevents the derivation presentation gate from detecting it: over content-identical channels the channel-content binding + all four gate steps pass - verified: the labeled PRESENTATION_GATE expectation is incoherent, the self-consistent payload twin decodes AND replays cleanly, so the (ii) variant is surface DERIVATION); the separate D3-i PRESENTATION_GATE case preserved; §10 R-C1-10 mitigation corrected. (3) C2-F2b (D16-iii - FA4-ADV-034): §5.4 - recorded as an E1-only adversarial-execution observation (over sound sealed FU4 documents no constructor/codec/case-document observation fires - verified); the v1.0.0 D16 corpus minimum recorded as 2 (the explicit phase-boundary correction); the FU3 contract-misuse assertion MANDATORY in E1 (§9.6, stage semantics (v)); the frozen FU3/FU4 token boundary NOT weakened. (4) C2-F3 (A1-ii - FA4-PROV-002): §5.1 - the recorded fixture sources do NOT publish the required complete Bundle composition (§2.5 verified; the second boundary past the identity-context defect is the span-grounding refusal); the A1 recorded PROVEN-shape variant adjudicated C3-deferred: v1.0.0 A1 minimum 1; the RECORDED_FIXTURE variant an additive 1.1.0 obligation over the C3-acquired recorded source (P3 D19 independently evidenced publisher completeness preserved - recorded evidence never replaced with invented text). (5) C2-F5 (D11-ii - FA4-ADV-023): §5.4 - the recorded identifier-family evidence (the one-character-different Micron 7500 part numbers) separated from the by-construction Bundle composition evidence; the hybrid variant CANNOT be represented truthfully by the existing schema (the span-grounding provenance rule + the row's required U1 EXACT identity context - the recorded context is U4_NO_MPN; both boundaries verified); the re-authored case is SYNTHETIC with the EXACT U1 EXACT identity context (U1_TITLE_MPN, equal non-empty normalized part numbers, TITLE_MPN_TOKEN, NOT_REQUIRED); the Micron catalog NOT claimed to publish Bundle compositions; the D11 material-contradiction contract (P3 U17) + its 2-case coverage retained. (6) C2-F6 (B6-ii/iii + C6 - FA4-UNPR-011/012, FA4-CONTR-011): §4.4 - the allowed state (candidate composition record null, basis NONE, recorded extraction result present, presented channel EXACTLY the frozen P2 mapping of that result, expected authority independently derived - U0 UNPROVEN over the canonical UNAVAILABLE mapping) + the new loader-visible case-document-integrity refusal over a recorded-result/presented-channel mismatch; the existing EXTRACTION_RESULT_V1 / RECORDED_CHANNEL / NONE negative contracts preserved. (7) C1 identity-context defect (G): §4.4 - the loader's identity decode allows the EMPTY normalized candidate part number exactly where the frozen V2 constructor permits (U4_NO_MPN; symmetrically E1_NO_TARGET_MPN for the requested part number - verified: the frozen IdentityStateAssessmentV2 accepts the empty string, the C1 loader refused it); the frozen constructor + the round-trip projection remain the arbiter; no other identity constraint weakened; the frozen constructor NOT modified. (8) W1-W9: W1 the E1 adversarial re-execution asserts the exact bounded refusal reason (the named observation over the loader-observation stages); W2 the qualification-ready gate enforces EVERY §5.6 composition floor on the ACTUAL seal population; W3 held-set changes explicitly adjudicated + monotonic (release only via the recorded adjudication + the verified correction, the C2-suite re-pin); W4 the missing-review rejection reason pinned; W5 preserved as a documented maintenance issue (no immediate code change warranted at this endpoint; no threshold or contract move); W6 the bounded vocabulary projected over the seal population; W7 FA4-CONTR-011 cue-state accuracy (the frozen P2 over the current sealed text is AMBIGUOUS_CUE - verified - NOT the rationale's claimed CONTRADICTED_CUES; the re-authored case carries the genuine frozen CONTRADICTED_CUES instantiation - verified: the title's established bundle-with-contents clause vs the structured pack-of-N field - or describes the exact state of the instantiation it carries); W8 FA4-ADV-023 identity context corrected to the row's exact U1 EXACT shape; W9 the DERIVED expected-axis/sealed-evidence coherence checks use frozen contract data only - never implementation output (the §4.6 item 2(d) loader-coherence separation). REVISED v1.0.0 ACCOUNTING OF RECORD (no threshold moved silently): Track A floor 16 (A) + 25 (B) + 13 (C) + 36 (D) = 90 (pre-revision 92 - A1 2→1, D16 3→2, the two explicit phase-boundary corrections each with destination/rationale/governing contract/later gate); Track B floor 21 (≥18 shared / ≥3 B-only) unchanged (both v1.0.0 removals are Track A cases); the v1.0.0 seal population of record 94 cases (91 Track A ≥ 90; Track B 24 ≥ 21, 21 A_B-shared; 88 SYNTHETIC 93.6% ≥ 80%; 6 RECORDED_FIXTURE ≥ 5; 0 REAL_MARKET; 5 categories ≥ 4; every bounded vocabulary member projected over the 94-case population); deferred/moved obligations: (1) the A1 recorded variant → C3 + the additive 1.1.0 re-seal (P3 D19; §7.6 distinctness; the 1.1.0 re-seal verification); (2) the D16-iii FU3-token contract-misuse refusal → the MANDATORY E1 adversarial-execution assertion (P3 §5.4/D9; §9.6; the M13/G6 coverage note); (3) the D11 recorded-fixture variant → a C3/1.1.0 additive obligation IF AND ONLY IF the recorded source publishes both the U1 EXACT identity context's recorded form and the attested composition clauses (the §2.5 catalog publishes identifiers only). INVARIANCE: the frozen research modules, the C1 family package, the 96-case DRAFT population, the family governance artifacts, and the semantic-family corpus/manifests/policy byte-verified against the starting SHA (23-file digest set); no corpus or manifest seal artifact; no test deleted/renamed/skipped/xfailed/deselected/weakened. TESTS / VALIDATION: collection 8043 before AND after (unchanged); C1 250 + C2 200 = 450 passed, 0 failed, exit 0 before AND after; `manage.py check` 0 issues; `makemigrations --check --dry-run` No changes detected. The next implementation phase (the bounded C1-FU3 + C2 corrective implementation, design §9.11) is PROPOSED, NOT YET AUTHORIZED; the v1.0.0 seal remains FINAL-HOLD (the seal requires, in order: the C1-FU3 corrections, the recorded pre-seal case corrections (the 94-case population), the genuine two-identity independent review per `reviewer_handoff.md` over the corrected rows, and the seal procedure). | The ten C2-F findings are design/schema conflicts the C2 author may NOT resolve unilaterally (the rows are held, never bent); the independent C2-F1 adjudication resolves each at the design level, and this revision records the resolutions in the design of record with their higher-authority (frozen-contract) citations - the design correction precedes the bounded C1-FU3 + C2 corrective implementation (the R1-FU1 / R2-FU1 / C1-FU2 / C2 five-node-correction precedent: a correction is its own recorded step). The two v1.0.0 row-minimum movements are explicit phase-boundary corrections (not silent threshold changes): every deferred/moved obligation carries an explicit destination, rationale, governing contract citation, and later acceptance gate; the corrected floor (90) is met with room to spare over the corrected 94-case population (91 Track A). | DESIGN ONLY / PENDING CHATGPT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU1); RECORDS THE Q3-C-C2 ENDPOINT (df91e4908dc538b6cad5ea7a218f32100e441ecd); C2 STATE OF RECORD DRAFT ACCEPTED / FINAL HOLD; THE C1-FU3 + C2 CORRECTIVE IMPLEMENTATION IS PROPOSED (DESIGN §9.11), NOT YET AUTHORIZED; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-088 | SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU2 Coverage Accounting Consistency Correction (canonical spec §26.46): bounded DESIGN-CORRECTION phase on the Q3-C-D1-FU1 endpoint (starting SHA `34ca5edf056c68c1719ed470e832e9f956626c19`; baseline collection 8043, re-verified) correcting the residual stale pre-revision "92" Track A references in the Q3-C-D1-FU1 revised design of record: (1) design §9.4 scope line "≥92 Track A / ≥21 Track B minimums" → "≥90 Track A / ≥21 Track B minimums" (the §9.4 acceptance (1) already referenced the corrected (Q3-C-D1-FU1) row minimums over the seal population; the scope line now agrees with it); (2)+(3) design §7.6 "why a small synthetic corpus cannot qualify a model" bullet "the 92-case floor" → "the 90-case floor" and "The 92-case v1.0.0 floor" → "The 90-case v1.0.0 floor" (the adjacent §7.6 "case diversity floors" bullet already carried the corrected 90 Track A / 21 Track B minimums); a short in-document note records the correction in the design revision record. Exhaustive reference audit of record: every design + governance-record reference to 92/90 Track A, 96/94 total draft/seal cases, A1 minimum 2 vs 1, D16 minimum 3 vs 2, 37 vs 36 D adversarial cases, the 48 matrix rows, the 21/18/3 Track B floors, and the evidence-kind / category floors inspected; the operative post-revision requirements are now uniformly: Track A floor 16 (A) + 25 (B) + 13 (C) + 36 (D) = 90 over 48 matrix rows (§5.6); A1 v1.0.0 minimum 1 (the C3-deferred destination labeled); D16 v1.0.0 minimum 2 (the pre-revision 3 labeled; the third obligation is the MANDATORY E1 adversarial-execution assertion, §5 stage semantics (v) / §9.6(2)); category D 36 (the pre-revision 37 labeled); Track B 21 (≥18 A_B-shared / ≥3 B-only) unchanged; the v1.0.0 seal population 94 cases = 91 Track A (≥ 90) + 3 B-only; Track B 24 (≥ 21; 21 A_B-shared ≥ 18); 88 SYNTHETIC (93.6% ≥ 80%) + 6 RECORDED_FIXTURE (≥ 5) + 0 REAL_MARKET; 5 categories (≥ 4); every bounded vocabulary member projected over the 94-case seal population (W6). Historical pre-revision numbers retained only in clearly labeled positions: the design revision record ("pre-revision 92", "17 + 25 + 13 + 37 = 92", "A1 2→1", "D16 3→2", "17 → 16", "37 → 36", "96 DRAFT minus ..."); the C2 endpoint records (STATUS C2 entry + §26.44 / AD-086 - the committed 96-case DRAFT population, 93 Track A vs the then-floor 92, 88 SYNTHETIC (91.7%) + 8 RECORDED_FIXTURE, the tester minimum over all 37 D rows - the DRAFT state of record, byte-unchanged at this endpoint); the original D1 records (STATUS D1 entry + §26.41 / AD-083 - "v1.0.0 floor 92 Track A / 21 Track B" as originally specified). The family governance artifacts (challenge_log.md / reviewer_handoff.md) still carry the C2-endpoint numbers; they are inside the proposed C1-FU3 + C2 corrective implementation's scope (§9.11 file (5)) - NOT this design-only correction. Arithmetic independently re-verified (row minimums re-summed: A 16, B 25, C 13, D 36 over 48 rows = 90; 96 DRAFT - D16-iii (E1-only) - A1-ii (C3-deferred) + the D11-ii re-authoring (RECORDED_FIXTURE → SYNTHETIC) = 94 = 91 Track A + 3 B-only; 88 + 6 + 0 = 94; 88/94 = 93.6% ≥ 80%; Track B 24 = 21 + 3 vs 21/18/3; 5 ≥ 4). Deferred obligations preserved unchanged: (1) the A1 recorded PROVEN-shape variant → C3 + the additive 1.1.0 re-seal (P3 D19; §7.6 distinctness; the 1.1.0 re-seal verification); (2) the D16-iii FU3-token contract-misuse refusal → the MANDATORY E1 adversarial-execution assertion (P3 §5.4 / D9; §9.6(2); the M13 / G6 coverage note); (3) the D11 recorded-fixture variant → the C3 / 1.1.0 additive obligation IF AND ONLY IF the recorded source publishes both the U1 EXACT identity context's recorded form and the attested composition clauses. No adjudication re-opened; no acceptance criterion re-derived; no authority, pricing, or qualification promotion. Design-only: NO production code, NO corpus fixture, NO expected label, NO test, NO qualification policy, NO seal changed. TESTS / VALIDATION: collection 8043 before AND after (unchanged); C1 250 + C2 200 = 450 passed, 0 failed / 0 errors / 0 skipped, exit 0 before AND after (junit-verified); `manage.py check` 0 issues; `makemigrations --check --dry-run` No changes detected; the frozen-surface digest set (the frozen research modules, the C1 family package, the C2 DRAFT population source, the C1 / C2 governance suites, the semantic-family corpus / manifests / policy, the family governance artifacts) byte-verified against the starting SHA. | The Q3-C-D1-FU1 revision's register of corrected locations named the §7.6 and §9.4 corrections, but three residual pre-revision "92" references survived in operative (not historical-labeled) positions - a consistency defect in the revision's application, now corrected to the adjudicated ≥90 Track A v1.0.0 minimum (the explicit phase-boundary corrections A1 2→1 / D16 3→2 of record are unchanged; the corrected floor 90 is met with room to spare over the 94-case seal population (91 Track A)). The historical C2-endpoint and original-D1 records are intentionally retained as the committed state of those endpoints (the append-only record discipline; supersession is carried by the newer labeled records). | DESIGN ONLY / PENDING CHATGPT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU2); RECORDS THE Q3-C-D1-FU1 ENDPOINT (34ca5edf056c68c1719ed470e832e9f956626c19); C2 STATE OF RECORD DRAFT ACCEPTED / FINAL HOLD - UNCHANGED; THE C1-FU3 + C2 CORRECTIVE IMPLEMENTATION IS PROPOSED (DESIGN §9.11), NOT YET AUTHORIZED; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-089 | SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU3 + C2 CORRECTIVE IMPLEMENTATION (canonical spec §26.47): bounded CORRECTIVE implementation + pre-seal corpus-correction phase on the Q3-C-D1-FU2 endpoint (starting SHA `4f53538f34c588c6f2b5e66a237f40acae2b5995`; baseline collection 8043, re-verified), executing the approved Q3-C-D1 design of record §9.11 ONLY (the C1-FU3 validator corrections + the pre-seal population corrections + the strengthened qualification-ready gate + the re-pinned governance records). C1-FU3 (the family validator): (a) C2-F1 - the §4.4 PROVEN coherence checks SCOPED to Bundle-channel cases (the frozen P3 D6 conjunction); the non-Bundle delegated FU3 PROVEN expectations retain the frozen P3 D11 exactly-null Bundle-axis semantics (a non-Bundle PROVEN carrying a non-null Bundle axis is refused with the named misstated-delegation reason; the byte-identical delegation P3 D9 preserved; a malformed channel document is form-undeterminable - the phase-2 channel decode's defect); (b) the identity-context defect - the normalized part-number fields decode EMPTY exactly where the frozen `IdentityStateAssessmentV2` constructor permits (U4_NO_MPN candidate / E1_NO_TARGET_MPN requested - type check only; the frozen constructor + round-trip projection remain the arbiter; the frozen constructor NOT modified); (c) C2-F6 - the allowed NONE-basis recorded-extraction-result state (record null + basis NONE + recorded result present + presented channel EXACTLY the frozen P2 mapping) + the NEW named case-document-integrity refusal `CASEDOC_RECORDED_RESULT_CHANNEL_MAPPING` (L_CASE_DOCUMENT - the CORPUS_INTEGRITY observation) over the recorded-result / presented-channel mismatch (the loader is the only surface that sees both documents); the EXTRACTION_RESULT_V1 / RECORDED_CHANNEL / NONE negative contracts PRESERVED; (d) W9 - the coherence-separation statement named in the module contract (frozen contract data + constructors ONLY - never the FU4 derivation, the R1 replay, or any model output; import scan + sentinel probe re-asserted). Pre-seal corrections (the §4.6 item 5 governance; case IDs stable; no other expected label moved; no fabricated completeness / provenance): FA4-ADV-006 (D3-ii / C2-F2a) re-labeled PRESENTATION_GATE → CORPUS_INTEGRITY (error_type null) + surface BOTH → DERIVATION + replay NOT_APPLICABLE + the self-consistent record twin removed (the P5 R-5 bound; D3-i preserved); FA4-ADV-023 (D11-ii / C2-F5 / W8) re-authored RECORDED_FIXTURE → SYNTHETIC over the row's EXACT U1 EXACT identity context (U1_TITLE_MPN, equal non-empty normalized part numbers, TITLE_MPN_TOKEN, NOT_REQUIRED) + by-construction attested compositions (the recorded Micron catalog documented as identifier-shape CONTEXT only - path + digest - NOT claimed to publish Bundle compositions; the truthful recorded variant is the C3 / 1.1.0 additive obligation); FA4-UNPR-011 / 012 (B6-ii / iii / C2-F6) re-authored over the allowed recorded-extraction-result state with the GENUINE frozen P2 results (AMBIGUOUS_CUE BUNDLE_WITHOUT_CONTENTS count-only / bare-bundle; the presented channel exactly the frozen mapping - the canonical UNAVAILABLE); FA4-CONTR-011 (C6 / C2-F6 / W7) re-authored with the GENUINE CONTRADICTED_CUES instantiation (the title's established bundle-with-contents clause vs the structured pack-of-N field - verified over the frozen P2 cue table; the pre-correction text was an AMBIGUOUS_CUE shape whose rationale claimed the state it did not carry); expectations UNCHANGED (U0 UNPROVEN - the CF-1 documented-conflict row, O-3); FA4-ADV-034 (D16-iii / C2-F2b) REMOVED (case ID retired; the v1.0.0 D16 minimum recorded as 2 - the explicit phase-boundary correction; the MANDATORY E1 adversarial-execution assertion preserved - §9.6 + the M13 / G6 coverage note; the frozen FU3 / FU4 token boundary NOT weakened); FA4-PROV-002 (A1-ii / C2-F3) REMOVED (case ID retired; the v1.0.0 A1 minimum recorded as 1 - the explicit phase-boundary correction; the C3 / additive 1.1.0 obligation preserved - P3 D19). Corrected coverage of record: 94 DRAFT cases = 91 Track A (≥ 90) + 3 B-only; 24 Track B (≥ 21; 21 A_B-shared ≥ 18); 88 SYNTHETIC (93.6% ≥ 80%) + 6 RECORDED_FIXTURE (≥ 5) + 0 REAL_MARKET; 5 categories (≥ 4); every bounded vocabulary member projected (the CORPUS_INTEGRITY stage by D6-ii / D3-ii); the seven loader-held releases verified case-by-case; all 94 load under the corrected loader with the test-local reviewer fill (decoder fixture only - every label remains DRAFT). Governance tests (the 8043 original nodes preserved; 0 / 0 / 0 skips; no allowlist replaces a failure): C1 250 → 276 (+26 NEW `TestC1FU3Corrections` - the non-Bundle PROVEN exactly-null loads (every non-Bundle form) / forged non-null axis refused (the W1 exact reason); the Bundle branch NOT weakened; the U4_NO_MPN full-case + E1_NO_TARGET_MPN decode-level decodes + the type-validation preservation; the allowed recorded-result state load (matching) / refusal (mismatching - strict, sealed-raw CORPUS_INTEGRITY, the W1 incoherent-gate-label exact reason); the preserved negative contracts; the W1 stage-coherence exact-reason pins; the W9 no-implementation-oracle boundary) + ONE recorded comment-only in-place correction; C2 200 → 210 (13 recorded in-place node-ID moves - `test_row_minimum [A1-2]` → `[A1-1]`; `[D16-3]` → `[D16-2]` (sum 92 → 90); the Track A floor node 92 → 90 (renamed); the 7 `test_held_case_fails_the_loader` → `test_released_held_case_behavior_is_pinned` (same parameter IDs); the 3 `test_held_evidence_case_loads_with_the_gap_recorded` → `test_released_evidence_case_carries_the_genuine_recorded_result` (same parameter IDs; STRENGTHENED - the genuine cue state + the frozen-mapping equality pinned); the fixtures / corpus.py / challenge-log / handoff digest pins RE-RECORDED (cli.py / __init__.py / README / DRAFT policy UNCHANGED); the tester-scope D-row count 37 → 36 + the E1 obligation named) + 23 NEW (the 5 released cases join the review-fill dry-run → the 94-case loader-pass expectation; the adjudication identity + instant record; the W2 gate pass over the ACTUAL 94-case seal population (the gate now enforces EVERY §5.6 composition floor on the seal population); the W4 pinned missing-review reason ('no review record in the challenge log under the case's reviewer identity'); the below-Track-A-floor + below-evidence-kind-floor adversarial gate demonstrations). TESTS / VALIDATION: collection 8043 → 8079 (+36; 0 removed / 0 renamed outside the 13 recorded in-place node-ID moves); C1 + C2 governance batch 486 passed (276 + 210), 0 failed / 0 errors / 0 skipped, exit 0 (junit-verified); FU4 / R1 / R2 + firewall + C0 regressions - batch 1 492 passed exit 0, batch 2 (the complete semantic_v2 firewall suite + the frozen semantic research regressions + the C0 pins) 1110 passed exit 0; FULL pytest suite 8079 passed + 39 subtests passed, 0 failed / 0 errors / 0 skipped, exit 0 (392.53s; junit 8118 test cases; the documented subprocess-guard flake class did not occur - no retries needed); `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected. INVARIANCE: no frozen research code (C0 pins + the semantic family's frozen surface byte-verified by the re-run pin suites); no pricing behavior; no production integration; no prompt; no authority flag; no migration; no model call (zero-live by construction - the re-authoring probes record sealed evidence documents and are NOT expected-label sources); no seal artifact created; the DRAFT family policy unchanged; the unrelated worktree artifacts preserved; no restore / reset / checkout / stash / clean / amend / rebase / force-push used. | The ten C2-F HELD cases were adjudicated case-by-case by the independent C2-F1 adjudication of record (the Q3-C-D1-FU1 revision record, endpoint `34ca5edf056c68c1719ed470e832e9f956626c19`, 2026-10-16T02:44:50Z; ratified at the Q3-C-D1-FU2 design gate, endpoint `4f53538f34c588c6f2b5e66a237f40acae2b5995`, 2026-10-16T17:36:55Z) and are executed here under the bounded C1-FU3 + C2 corrective scope (design §9.11, authorized at the Q3-C-D1-FU2 endpoint): the W3 monotonic held-set rule releases each case ONLY under the recorded adjudication + the verified correction (the five released cases verified case-by-case over the exact corrected behavior; the two removed cases pinned absent with their recorded obligation destinations); the frozen-contract citations govern over both authors' readings at every boundary (the P3 D11 exactly-null non-bundle audit fields; the P5 R-5 channel-granularity bound; the frozen P2 cue table + lossy mapping; the frozen `IdentityStateAssessmentV2` type-check-only constructor; the P3 D19 independently evidenced publisher completeness). No expected label was bent to match implementation behavior (the expectations of the released cases are unchanged except the D3-ii stage / surface re-label the adjudication names); no publisher completeness statement or source provenance was fabricated; the two v1.0.0 row-minimum movements (A1 2→1; D16 3→2) are the explicit phase-boundary corrections of record with their destinations (C3 / the additive 1.1.0 re-seal; the MANDATORY E1 adversarial-execution assertion) - never silent threshold moves. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU3 + C2 CORRECTIVE IMPLEMENTATION); RECORDS THE Q3-C-D1-FU2 ENDPOINT (4f53538f34c588c6f2b5e66a237f40acae2b5995); C2 STATE OF RECORD DRAFT ACCEPTED / FINAL HOLD - UNCHANGED; NO INDEPENDENT REVIEWER SIGNOFF YET; NO SEAL; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-090 | SEMANTIC-AUTHORITY-V2-Q3-C-C2-R1-FU1 Pre-Seal Label and Provenance Corrections (canonical spec §26.48): bounded CORRECTIVE implementation phase on the approved Q3-C-C1-FU3 + C2 corrective endpoint (starting SHA `b85261924bc4827636ae3c3f54b01c7674d697b4`; baseline collection 8079, re-verified) resolving the THREE pre-seal blockers of the independent C2-R1 label review of record (the untracked session review ledger, reviewer identity Q3-C-C2-R1.INDEPENDENT-LABEL-REVIEWER, over the starting SHA: 92 of 94 cases AGREE (9 with recorded non-label notes), 2 CHALLENGE + 1 provenance FINDING). NO seal, NO signoff, NO qualification: the corpus is not signed / sealed / qualified; the CH-1 / CH-2 challenges + the F-R1 finding remain OPEN for the independent reviewer's re-verification (NOT marked independently resolved on the reviewer's behalf); every label remains DRAFT (reviewer null); the reviewer column of the challenge log remains PENDING; no corpus_v1.json / manifest_v1.json. DELIVERED (diff confined to the six authorized files): (1) CH-1 (MAJOR - FA4-ADV-024 / D12): expected.tier EXCLUDED_LOW_CONFIDENCE -> HARD_CONFLICT, independently re-derived at the correction over the sealed scripted context (NO_MATCH + HIGH + STRONG + conflict_classes [CAPACITY]) from the frozen S2-A contract DATA (SEMANTIC_OUTCOME_TIER_MATRIX base EXCLUDED_LOW_CONFIDENCE; CAPACITY in ALWAYS_HARD_CONFLICT_CLASSES; the hard-conflict supersession - always last inside the AI path - sets HARD_CONFLICT, fired rule HARD_CONFLICT_SUPERSEDES; the case's OWN sealed payload derived section records exactly that - the author's snapshot contradicted the author's expected block); the frozen derivation NOT changed to match the authored label; all other expected fields preserved (unit PROVEN_EQUIVALENT, axis BOTH_UNPUBLISHED, states ESTABLISHED/ESTABLISHED, T-AGREE, ceiling null, pricing false, REPLAY_PASS; HARD_CONFLICT outside the frozen PRICING_ELIGIBLE_TIERS). (2) CH-2 (LOW - FA4-UNPR-022 / B11): expected.textual_relation T-DIFF-UNESTABLISHED -> T-DIFF-MATERIAL + the rationale sentence, independently verified at the correction over the sealed clause bytes + the frozen P3 versioned grammar (the candidate clause '2x RAM + 1x CPU, as listed' FULLY parses - 'as listed' is a valid item token, alphanumerics with an internal single space, the same class as the worked-example 'power cables'; the target clause '2x RAM + 1x CPU' fully parses; the canonical multisets DIFFER ((2,'ram'),(1,'cpu'),(1,'as listed') vs (2,'ram'),(1,'cpu')); the sealed target attestation's clause_digest cross-checks the target clause) - the frozen axis over two fully-parsed clauses is T-DIFF-MATERIAL (T-DIFF-UNESTABLISHED is reserved for a side that does not fully parse); the UNPROVEN unit + its governing missing-completeness rationale preserved (U15 - the candidate is completeness-unknown; a material difference never contradicts over a completeness-unknown clause - the D7 safe direction); had the grammar NOT supported the parse the correction would have STOPPED and reported the conflict (it does not). (3) F-R1 (MEDIUM - FA4-DELE-005 / B-DELE, provenance): source_url https://www.directd.com/product/BCM957608-P2200GQF00 -> https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00 at the three sealed locations (source.candidate.source_url, source.target.source_url, recorded_case.v2_case_document.candidate.source_url), traced at the correction through the committed archive (its 4D-PRE evidence line records exactly the corrected URL; the declared archive digest 66ce02d7... verifies over the committed file) + the original 4D-A acquisition record (the DirectMacro locator target for the MPN pinned as exactly that URL; the 4D-A record forbids a fabricated product slug; the archive was committed by the 4D-A phase) + the pages README (4D-PRE / 4D-A evidence over the site-owned search mechanism); the unsupported URL appeared in the repository only in an unvalidated P2 test constant (named DIRECTMACRO_URL, itself an inconsistency - a directd.com product-slug URL under a DirectMacro name, verified by no test against the document content) and nowhere in any archive or 3A / 4D-A recording; NO URL invented; the C1 provenance-binding invariant (Q3-C-C1-FU2 F-1: recorded V2 case candidate source URL exactly equal to the sealed candidate block's) preserved by the consistent correction; the expected label UNAFFECTED (the URL is not a channel / derivation field). (4) Three NEW C2 regression nodes (test_q3c_c2_label_governance.py TestPreSealCorrections - each fails if the pre-correction value returns; mutation-verified at the correction: the pre-correction tier / relationship / URL each trip the pin) + the re-pinned governance artifacts (the fixtures source digest, the challenge log, the reviewer handoff - the pin's own stated contract: a pin move is a recorded re-pin event, never a silent one; corpus.py / cli.py / __init__.py / the family README / the DRAFT policy byte-identical to the C1-FU3 / C2 pins). (5) The challenge log section 1 correction-of-record paragraph + section 6 rows 20 / 21 / 22 (finding ID, case ID, old value, new value, governing contract, evidence reference, corrective implementer identity PRODUCT-INTEL.Q3C-C2-R1-FU1.CORRECTIVE-IMPLEMENTER, correction instant 2026-10-17T00:35:42Z, INDEPENDENT REVIEWER RE-VERIFICATION REQUIRED) + the three per-case status cells (CORRECTED - reviewer re-verification required; the reviewer column stays PENDING) + the reviewer handoff section 4.1 re-verification worklist (the original reviewer report + its two challenges preserved; the remaining non-label findings F-R2..F-R8 stand for the seal gate / E1 / the tester). INVARIANCE: no frozen authority / evidence contract changed (the frozen S2-A tier derivation, the frozen P3 grammar, the C1 provenance binding, the R1 replay contract all byte-pinned and re-verified by the re-run pin suites); no corpus label outside the three recorded corrections moved; no publisher completeness statement or source provenance fabricated; no test deleted / renamed / skipped / xfailed / deselected / weakened (0 / 0 / 0 skips); the documented flake allowlist NOT expanded; no model capture or model call (zero-live by construction); no seal artifact exists or was created; the DRAFT family policy unchanged; the unrelated worktree artifacts + the untracked review ledger preserved; no restore / reset / checkout / stash / clean / amend / rebase / force-push used. C2 grants NO qualification at this endpoint: the FU4 Bundle authority program state of record remains UNAPPROVED / NOT EXECUTED. | The independent C2-R1 review is the genuine distinct-identity label pass of design §8.1 (92 AGREE / 2 CHALLENGE / 1 FINDING over the 94-case corrected population); per §4.6 item 5 the class-A corrections (the expectation factually wrong over the frozen contract) + the F-R1 provenance correction are pre-seal population corrections of record with stable case IDs - NEVER a bent label and NEVER a frozen-contract change to match the authored label (the frozen derivation / grammar were independently re-derived at the correction and CONFIRM the reviewer's reading; had any reading diverged the phase would have STOPPED and reported the conflict). The challenges remain OPEN for the reviewer's re-verification under the reviewer's identity + instant (the corrective implementer does not mark them resolved on the reviewer's behalf). | IMPLEMENTED / PENDING CHATGPT INDEPENDENT APPROVAL OF THE CORRECTIVE DIFF (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C2-R1-FU1); RECORDS THE Q3-C-C1-FU3 + C2 CORRECTIVE ENDPOINT (b85261924bc4827636ae3c3f54b01c7674d697b4); C2 STATE OF RECORD DRAFT ACCEPTED / FINAL HOLD - UNCHANGED; THE CH-1 / CH-2 CHALLENGES + THE F-R1 FINDING REMAIN OPEN FOR THE INDEPENDENT REVIEWER'S RE-VERIFICATION; NO SEAL; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-091 | SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU4 + C2-FU2 F-R6 / F-R2 Corrective Implementation (canonical spec §26.49): bounded CORRECTIVE implementation phase on the approved Q3-C-D1-FU3 + D1-FU3-FU1 design endpoint (starting SHA `b85261924bc4827636ae3c3f54b01c7674d697b4`; baseline collection 8082, re-verified) executing the ChatGPT-APPROVED F-R6 architecture correction + F-R2 documentary correction of design §9.12 ONLY (Option B with the two-contract E1 observation model; no frozen research contract changes; no relaxation of G4 / W1 / M6 / pricing authority / test preservation). NO seal, NO signoff, NO qualification: the corpus is not signed / sealed / qualified; the F-R6 + F-R2 findings remain OPEN for the independent reviewer's re-verification (NOT marked independently resolved on the reviewer's behalf); every label remains DRAFT (reviewer null); the reviewer column of the challenge log remains PENDING; no corpus_v1.json / manifest_v1.json. DELIVERED (diff confined to the eight authorized files): (1) F-R6 loader correction (corpus.py): the D6-i SOURCE_EXTRACTION_INPUT_DIGEST observation (the case's recorded extraction input document vs the embedded result's input_digest binding - over the sealed FA4-ADV-012 documents every frozen constructor / codec / presentation-gate step passes + the frozen derivation completes; the defect is observable ONLY by the family loader - the stage-semantics (iv) class, the C2-F2a precedent) re-classified CONSTRUCTOR -> CASE_DOCUMENT (the check's comparison + bounded reason UNCHANGED); the EXISTING stage-coherence rule now accepts CORPUS_INTEGRITY / error_type null over the D6-i shape + rejects the obsolete CONSTRUCTION / CONSTRUCTOR attribution (pinned incoherent-label reason) + preserves every genuine frozen-constructor / codec / gate / replay refusal unchanged (D4 / D8 / D14 / D15 / D17-i + the record-surface twins); a structural failure stays a bounded schema error, never a successful DERIVED case. (2) Contract B interface (the SAME file - design §9.12(1b)): the bounded public record types (CorpusIntegrityObservation - the fired check / layer / reason triple over the closed check family + the five bounded layers; CorpusIntegrityObservationRecord - the complete fired-observation sequence in deterministic firing order, never truncated / deduplicated / prioritized) + observe_corpus_case_integrity(case_document) (the strict structural decode - malformed input fails closed; the typed decode over the REAL frozen constructors + the family cross-document checks, ALL in the loader's own observation-collection mode - the ACTUAL _run_family_checks() logic reused, the security checks NOT duplicated in a second implementation) + the pure observation_stages(record, surface) mapping (the exact inverse of the sealed-raw scoping rule's corpus-surface acceptance set from the record's layers + sealed surface, NEVER from the label: CASE_DOCUMENT / CASE_DOCUMENT_MIRROR -> CORPUS_INTEGRITY; CONSTRUCTOR / CODEC / CASE_DOCUMENT_MIRROR -> CONSTRUCTION under the case-document exclusion rule; CODEC -> CODEC_DECODE for RECORD / BOTH surfaces under the same rule; GATE-only observations never determine a stage; the empty set is the explicit bypass-to-G4 shape). The expected block is schema-validated but NEVER read for behavior (the labeled outcome never selects the strictness - collection mode is forced; the same evidence under a different label returns the IDENTICAL record); the interface does NOT verify the seal and NEVER invokes the derivation / the replay / any model (zero model calls, zero network, zero pricing authority); NO production disable_check / skip_integrity / bypass flag / allowlist / environment-variable override / user-selectable validation mode (AST-pinned; adversarial bypass tests use isolated test doubles / monkeypatching only); Contract A PRESERVED (a correctly labeled sealed-raw negative case still loads - the 94-case DRAFT population verifies under the test-local reviewer fill). (3) F-R6 pre-seal label (fixtures.py): FA4-ADV-012 ONLY - expected.refusal.stage CONSTRUCTION -> CORPUS_INTEGRITY + expected.refusal.error_type CONSTRUCTOR -> null (PRESERVED, byte-unchanged: outcome REFUSED, replay NOT_APPLICABLE, every other expected field, case ID, matrix row D6, track A, DERIVATION surface, every sealed evidence document, the label author, reviewer null, review_status DRAFT; the grounding citation + rationale state the approved F-R6 design adjudication + the exact observation point; no other case relabeled; class A - the old stage expectation was factually wrong over the frozen contract). (4) F-R2 documentary citation correction (fixtures.py): the VERIFIED Micron catalog digest 160d4fe97a5df5249e8f6404f6b005c0515fab4def1b4668fdaf87c727600743 (recomputed at the correction directly from the current working-tree bytes of tests/fixtures/pages/micron_7500_part_catalog.json - 24,060 bytes - agreeing with the design record + the independent T1 recomputation; a mismatch would have STOPPED the phase; the catalog file itself UNCHANGED) added to the two D11 grounding citations (FA4-ADV-022 / FA4-ADV-023 - a class-A annotation correction; no expected field moves; no evidence-classification move). (5) Tests (the recorded in-place correction + the NEW nodes - 0 / 0 / 0 skips, no test deleted / renamed / weakened): the ONLY authorized in-place expectation correction test_extraction_input_digest_mismatch_sealed_raw (C1 - the SAME underlying digest mismatch re-pinned at the adjudicated observation point: CORPUS_INTEGRITY + error_type null + the exact SOURCE_EXTRACTION_INPUT_DIGEST observation at the CASE_DOCUMENT layer + valid negative-case corpus ingestion; no rename / delete) + 19 NEW C1 nodes (TestC1FU4Corrections: the genuine D6-i observation + bounded reason; the adjudicated stage + error-type vocabulary; the obsolete CONSTRUCTION label refused (pinned reason); expected-label independence of Contract B; sound evidence -> no observations; GATE-only observations -> the empty corpus-surface stage set; malformed input -> bounded schema error (fail-closed, never a fabricated observation); a wrong case digest -> still the record (Contract A remains the sole seal verifier); all observations retained deterministically (the real FA4-ADV-012 documents fire the named observation + the corroborative gate observations); no production bypass identifier / environment read (AST scan); the sentinel no-execution probe extended to the new surface; the designated-check-disabled G4 shape over an ISOLATED test double; the frozen constructor / replay-stage boundaries stand unchanged) + 3 NEW C2 nodes (TestC2Fu2Corrections - each fails if the pre-correction value returns: the FA4-ADV-012 corrected-label pin (CORPUS_INTEGRITY / null / REFUSED / NOT_APPLICABLE + every unrelated axis / identity / governance / sealed-evidence field unchanged + the adjudication named in the label annotation + the case LOADS under the review fill); the loader half (the reverted CONSTRUCTION / CONSTRUCTOR attribution refused with the bounded reason while Contract B still observes the genuine defect); the F-R2 citation-digest pin (both D11 citations carry the digest recomputed from the catalog bytes at test time; expected labels + evidence classification unaffected)) + the re-pinned governance artifacts (the fixtures source digest d1120de7... -> 0cb7dfb1...; corpus.py aa09d2a5... -> 7eee013b...; the challenge log 6aae3d92... -> 52f6cc9b...; the reviewer handoff 940fa84f... -> 92f71e8f... - the pin's own stated contract: a pin move is a recorded re-pin event, never a silent one; cli.py / __init__.py / the family README / the DRAFT policy / the Micron catalog byte-identical to the prior pins). (6) The challenge log §1 correction-of-record paragraph + §6 rows 23 / 24 (finding ID, case ID, old value, new value, governing contract - the approved Q3-C-D1-FU3 revision record + the Q3-C-D1-FU3-FU1 two-contract correction, evidence reference, corrective implementer identity PRODUCT-INTEL.Q3C-C1-FU4.CORRECTIVE-IMPLEMENTER, correction instant 2026-10-20T02:00:02Z, INDEPENDENT REVIEWER RE-VERIFICATION REQUIRED) + the three per-case status cells (CORRECTED - reviewer re-verification required; the reviewer column stays PENDING) + the reviewer handoff §4.2 re-verification worklist (the F-R6 + F-R2 corrections flagged for re-verification; F-R3 / F-R4 / F-R5 / F-R7 / F-R8 stand as recorded). TESTS / VALIDATION: collection 8082 -> 8104 (+22 = the 19 NEW C1 nodes + the 3 NEW C2 nodes; 0 removed / 0 renamed; the node-level list of record); C1 + C2 governance batch 511 passed (295 + 216), 0 failed / 0 errors / 0 skipped, exit 0; the frozen P2 / P3 / P5 / FU3 / FU4 / R1 + replay boundary suites + the semantic V2 firewall suite + the C0 pins re-run green (the pin suites byte-verify the frozen surface); the full pytest suite over the 8104 collection recorded in the STATUS entry; `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected; `git diff --check` clean. The documented flake allowlist NOT expanded. INVARIANCE: no frozen authority / evidence contract changed (the F-R6 adjudication moves NO frozen contract - the frozen layers' silence over the D6-i shape is the evidence, not the defect); the expected corpus population unchanged (94 cases; 91 Track A; 24 Track B incl. 3 B-only; 48 required matrix rows; 36 adversarial D cases; 88 SYNTHETIC; 6 RECORDED_FIXTURE; 0 REAL_MARKET; every §5.6 floor holds - the refusal-stage projection retains all five members); no corpus label outside the two recorded corrections moved; no publisher completeness statement or source provenance fabricated; no model capture or model call (zero-live by construction); no seal artifact exists or was created; the DRAFT family policy unchanged; the approved Q3-C-D1 design file is an INPUT (not edited this phase); the unrelated worktree artifacts + the untracked review / tester ledgers preserved; no restore / reset / checkout / stash / clean / amend / rebase / force-push used. C2 grants NO qualification at this endpoint: the FU4 Bundle authority program state of record remains UNAPPROVED / NOT EXECUTED. | The F-R6 BLOCKER of the independent Q3-C-C2-T1 adversarial tester record of record (the three-way inconsistency: the approved D6(i) row's stage attribution (CONSTRUCTION) x the design's own E1 execution clauses (the W1 exact-reason adjudication) x the actual observation point over the sealed FA4-ADV-012 documents) was ADJUDICATED by the ChatGPT-APPROVED Q3-C-D1-FU3 design revision of record (Option B - the stage re-attribution per the C2-F2a precedent; the independent frozen-contract determination: no frozen constructor / codec bounded error exists over the D6-i sealed shape, the named observation SOURCE_EXTRACTION_INPUT_DIGEST at the CASE_DOCUMENT layer is the first and only non-corroborative observation point, and the F-R2 documentary citation gap verified over the working-tree catalog bytes) + the Q3-C-D1-FU3-FU1 two-contract correction (Contract A: the strict load accepts the correctly labeled sealed-raw case after verifying the stage against its internally collected observations; Contract B: the family-owned read-only observation interface over the sealed document must return the exact named observation at the exact layer; a record with no corpus-surface observation is the explicit bypass-to-G4 failure - the E1 evaluator cannot bypass the family integrity observation for the loader-observation rows). Per §4.6 item 5 the class-A label correction (FA4-ADV-012) + the F-R2 documentary annotation are pre-seal population corrections of record with stable case IDs - NEVER a bent label and NEVER a frozen-contract change to match the authored label (the frozen layers were NOT modified; their silence is the adjudication's evidence). The findings remain OPEN for the reviewer's re-verification under the reviewer's identity + instant (the corrective implementer does not mark them resolved on the reviewer's behalf). | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU4 + C2-FU2); RECORDS THE APPROVED Q3-C-D1-FU3 + D1-FU3-FU1 DESIGN ENDPOINT (b85261924bc4827636ae3c3f54b01c7674d697b4); C2 STATE OF RECORD DRAFT ACCEPTED / FINAL HOLD - UNCHANGED; THE F-R6 + F-R2 FINDINGS REMAIN OPEN FOR THE INDEPENDENT REVIEWER'S RE-VERIFICATION; NO SEAL; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED |
| AD-092 | VENDOR-REFRESH-WEB user-facing Refresh Vendor Prices action (canonical spec §26.50; design lineage `docs/VENDOR_ONLY_REFRESH_DESIGN.md` VREF-R0/R1 + the deferred R3 web trigger): bounded implementation phase on the approved base SHA `7de1ec5262213914c2be09c0048f20c9dcace003` (merged main; baseline collection 8,560 re-verified; 195 files). DELIVERED (diff confined to the authorized files): (1) ONE SHARED DECISION SERVICE (behavior-identical extraction; task requirement 2) - the R1-3 command's serialized [S2] decision (M4 A3 zero-row write lock, fresh active-children snapshot, in-progress report, STRICT `< 300 s` five-minute repeat safeguard, trigger INSERT, the M3 Option A ownership proof, and THE one and only claim) moved VERBATIM from `runs/management/commands/vendor_refresh.py` into `runs/vendor_refresh_trigger.py::trigger_and_claim_vendor_refresh` (bounded `VendorRefreshTriggerDecision` kinds created / in_progress / in_progress_anomaly / cooldown / ineligible / database_busy; a propagated claim failure still escapes UNCAUGHT -> total rollback; the service imports NO execution symbol - the O4 carve-out remains the command only; exported through the runs public API). The command + the web POST trigger share exactly this one serialized decision (single-winner execution, cooldown, in-progress refusal, post-claim execution ownership preserved; no second refresh engine - the post-claim execution remains the existing public `execute_claimed_vendor_refresh_with_default_providers` entry over the existing `InternalVendorAdapter`, at most one lookup, never retried). (2) CSRF-PROTECTED POST ENDPOINT (task requirement 3) - `POST /research/<uuid>/vendor-refresh` (name `research-vendor-refresh`; GET -> 405; standard Django CSRF middleware; no csrf_exempt): the EXISTING frozen 4D-C-SEC corporate Vendor Price access policy (`vendor_price_access_allowed` over `REMOTE_ADDR` / `PI_VENDOR_PRICE_ALLOWED_CIDRS`, fail-closed) authorizes the operation BEFORE any database access; a DENIED request redirects neutrally with zero mutation and total zero-knowledge (no existence / state / operator / price / error - the D8 standard, armed fail-fast pinned). RECORDED DEVIATION of note: the design of record deferred the web trigger (R3) behind 8C authenticated operator identity; this phase implements it NOW under the existing corporate access policy by explicit product decision (no 8C, no new credential system, no new infrastructure); the recorded operator is the bounded literal `web` (self-reported provenance, NOT authentication - DESIGN2 §4.5). (3) CORRECT WEB TRIGGER PROVENANCE (task requirement 4) - the storage CHECK constraint `vendor_refresh_valid_trigger_source` (0013 admitted exactly `MANAGEMENT_COMMAND`) is re-recorded by the smallest necessary ADDITIVE migration `0014_vendor_refresh_web_ui_trigger_source.py` (RemoveConstraint + AddConstraint; no column, no data migration, no other table/constraint touched; existing rows stay legal) over the widened bounded vocabulary: `VendorRefreshTriggerSource` gains the additive member `WEB_UI` (`runs/models.py`); a web trigger records `trigger_source=WEB_UI` + `operator="web"` and is NEVER mislabeled `MANAGEMENT_COMMAND` (the command's provenance is unchanged). (4) LATEST COMPLETED REFRESH RESULT DISPLAYED SEPARATELY FROM THE ORIGINAL VENDOR SNAPSHOT (task requirement 5) - new pure display module `web/vendor_refresh_presentation.py` (DB-free, decode-free, provider-free; reuses the frozen `research.compact_quote._format_price` + vendor-API inventory mapping and the frozen issue labels verbatim) builds the bounded "Vendor refresh" section rendered for ALLOWED + COMPLETED parents only: an active child (in-progress) takes display precedence, else the latest terminal child - a COMPLETED result shows the lookup status label, the "Prices retrieved" instant where recorded, the identity-bound observation rows (source, price in the frozen format, currency, availability) and bounded issue lines; a FAILED child shows its bounded failure-reason label; a COMPLETED payload failing the frozen codec fails closed as "recorded but unreadable"; the bounded "Not converted - no FX acquired for this refresh" literal holds (D2 option (a): no USD number, no historical FX reuse); the transient POST outcome renders as a bounded notice (completed / failed / in_progress / cooldown / not_eligible / error - fixed vocabulary, fixed lines, client-supplied flag carries no vendor data). RECORDED DEVIATION: the section (button + "no record yet" line) renders for ALLOWED + COMPLETED parents even with NO refresh history (the action must be reachable before the first record; the design D7 no-history byte-identity rule applied to the display-only R2 history panel - DENIED pages and non-COMPLETED pages remain byte-identical to today, pinned). (5) ORIGINAL REPORT / AUTHORITY INVARIANTS (task requirement 6) - the refresh path never touches the parent ResearchRun, PriceIntelligenceSnapshot (Machine Price), Reviewed Price, matching decisions, human-review state, FX / Micron / comparable artifacts, or the original ResearchSupplementSnapshot (central regression pinned: byte-identical before/after; the refresh adds exactly one append-only row); the original Quote & Market Summary region is byte-identical before/after a refresh (pinned). (6) NO CELERY / NEW INFRASTRUCTURE / ORACLE / AUTOMATIC RECOVERY (task requirement 7) - the R0/R1 state-transition contract stands; no reclaim / reset / retry surface; the reserved EXECUTION_INTERRUPTED writer still does not exist. TESTS (task requirement 8 - preservation + focused regression; 0 / 0 / 0 skips): 25 NEW web nodes (`tests/web/test_vendor_refresh_web.py`: CSRF 403 without token + valid-token success + GET 405, DENIED zero-mutation / zero-knowledge / armed no-query, cooldown strict `< 300 s` boundary + no web bypass, in-progress / PENDING-orphan-never-claimed (M3 Option A) / single-winner, WEB_UI provenance (never MANAGEMENT_COMMAND; the command still records MANAGEMENT_COMMAND), result visibility incl. failed-lookup-is-not-a-quotation / zero-observation / corrupted-payload-unreadable / original-region-byte-identical, parent + all original artifacts byte-identity), 22 NEW service nodes (`tests/runs/test_vendor_refresh_trigger_service.py`: the six bounded kinds; force_repeat bypasses cooldown ONLY and never in-progress; ineligibility pass-throughs (parent_not_found / parent_not_completed / PARTIALLY_COMPLETED / no_snapshot / no_mpn / invalid_operator / invalid_trigger_source); the busy mapping (zero mutation); the propagated claim failure (total rollback, no partial PENDING row); O4 import discipline), 1 NEW web-boundary node (exact post-change execution-allowlist pin), 15 auto-expanded per-file boundary scans (migration 0014, the runs service, the web presentation module). RECORDED IN-PLACE EVOLUTIONS (contracts preserved or strengthened; NO node deleted / skipped / xfailed / deselected / weakened): `tests/runs/test_vendor_refresh_command.py` (14 spy patch targets move command -> service module; the single-claim-site AST pin re-targets the service - EXACTLY ONE claim call site in the application, ZERO references in the command [strengthened]; the django.utils pin evolves [command timezone-when-present + service exactly {'timezone'}]; the URLconf route-set pin gains EXACTLY the one approved route with the pre-phase set asserted verbatim as the preserved subset; ALL behavioral pins - bounded stdout, exit codes, call counts, byte-identity, stdout-outside-transaction depth, zero-mutation - unchanged); `tests/runs/test_vendor_refresh_concurrency.py` (the embedded worker driver's counting spies re-target the service module; ALL 8 genuine file-backed C nodes pass unchanged - single winner 5x4, cooldown interleavings case 5/6, SQLite locking, direct-executor reuse); `tests/runs/test_vendor_refresh_claims.py` (the 13-name runs public-API vendor pin -> 13 + 2 approved additive names [exact membership preserved]; the trigger-source vocabulary pin -> the exact approved two-member set [no over-rejection; `WEB_POST` / `SCHEDULER` / unhashable / None / int still refused]); `tests/execution/test_vendor_refresh_network_boundary.py` (the thirteen-name runs pin -> 13 + 2; the `runs/models.py` digest RE-PINNED `5c7c733d...` -> `fb8ec8c3b66b3de9237e2af4115592df880e178a59c10dc8c8a147895908c917` - a recorded re-pin event per the pin's own stated contract; the other eight protected files byte-identical); `tests/web/test_web_boundaries.py` (recorded allowlist extensions: ALLOWED_EXECUTION_IMPORTS + {execute_claimed_vendor_refresh_with_default_providers, VendorRefreshExecutionError}; ALLOWED_RESEARCH_IMPORTS['commercial_supplement_codec'] + decode_research_supplement_result; ALLOWED_RESEARCH_IMPORTS['compact_quote'] + {_format_price, _map_vendor_api_inventory}; all pre-existing expectations preserved + the new exact-set pin). VALIDATION (exact): baseline 8,560 (195 files) re-verified at the base; post-change collection 8,623 (+63; 0 removed / 0 renamed - node-level diff of record `tmp_wrw_nodes_before.txt` vs `tmp_wrw_nodes_after.txt`); FULL pytest suite ONE RUN over the 8,623 collection: junit 8,686 test cases, 8,654 passed + 32 failed + 0 errors + 0 skipped - the 32 failures are PRE-EXISTING on the pristine base (verified in a detached base worktree: the same files fail there, 34 failures = a SUPERSET) and are the documented workstation classes (raw-byte digest pins over semantic-family / bundle-authority files whose worktree bytes carry CRLF on this `core.autocrlf=true` checkout vs the committed LF pin bytes; the `tests/scripts/test_preview_fixtures_safety.py` subprocess suite) - none names a file changed in this phase; `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected; `git diff --check` clean (pre-existing autocrlf warnings only); migration 0014 live-smoked over a file-based SQLite database (constraint present; `WEB_UI` + `MANAGEMENT_COMMAND` admitted; `WEB_POST` rejected). | The task is the user's bounded authorization for the deferred R3 web trigger (design §11) under the EXISTING corporate access policy: the design's own §4.3 analysis (Option B safe under REMOTE_ADDR/CIDR + CSRF only, with 8C as the future hardening) is recorded as the deviation, and the pilot's §19 "reachability = authorized" assumption is extended to this one bounded mutation by the task's explicit instruction (requirement 3) - no authentication substrate is invented. The extraction (requirement 2) is the minimal shared-surface change: the command's pre-extraction [S2] block moved verbatim so the command and the web trigger cannot drift into two decision engines (the drift hazard the project's own guard culture rejects - the D10 precedent); every command behavioral pin + the 8 genuine file-backed C concurrency nodes pass unchanged, proving behavior identity. The provenance correction (requirement 4) is additive and storage-verified: the CHECK constraint is the single source of truth for the bounded vocabulary, widened exactly one member. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.VENDOR-REFRESH-WEB, feature branch `feature/vendor-refresh-web` over `7de1ec5262213914c2be09c0048f20c9dcace003`; NOT merged, NOT deployed); RECORDS THE DEFERRED-R3 DEVIATION (web trigger under the existing 4D-C-SEC corporate policy by explicit product decision; 8C remains the future hardening); R3 CONCEPT-3 IDEMPOTENCY IDENTITY REMAINS A FUTURE DECISION (this phase relies on the serialized decision's in-progress / cooldown refusals) |
| AD-093 | VENDOR-REFRESH-WEB-FU1 status truthfulness and the last usable vendor quote (canonical spec §26.50 FU1 correction; corrective follow-up to AD-092): bounded CORRECTIVE implementation phase on the AD-092 branch endpoint `35d0146ac619e18f2a9a82876a4ab51095edfefc` (feature branch `feature/vendor-refresh-web`; baseline collection 8,623 re-verified at the endpoint), resolving the THREE blockers of the independent GitHub review of record (F1 URL-controlled success claims; F2 a newer FAILED attempt can hide an older valid completed refresh; F3 the unestablished "No vendor data was changed." assurance). NO redesign: the shared trigger/claim service (`runs/vendor_refresh_trigger.py`), the command, the migrations, the five-minute cooldown semantics, concurrency ownership, authentication, Windows auditing, and the Oracle boundaries are UNCHANGED (byte-verified: none of those files appears in the diff; the frozen nine-file digest pin passes). DELIVERED (diff confined to `web/views.py`, `web/templates/web/research_detail.html`, `web/vendor_refresh_presentation.py` [docstring note only] + the NEW test file `tests/web/test_vendor_refresh_web_fu1.py` + the STATUS / PLAN records): (1) F1 - the `?vendor_refresh=` flag carried by the POST/Redirect/GET redirect is now a client-supplied CANDIDATE, never rendered directly: `web/views.py::_backed_vendor_refresh_notice` renders a success / failure / in-progress / cooldown / not-eligible claim ONLY when the ACTUAL persisted refresh state of the parent backs it (completed: the latest attempt is a terminal COMPLETED record - the "Vendor prices were refreshed" line only when that record IS the last usable vendor quote [design §8.3 concept 3], else the new bounded `completed_no_quote` line; failed: the latest attempt is a durably FAILED terminal record; in_progress: a persisted active child exists; cooldown: the latest terminal child in the service's `finished_at DESC, id DESC` order finished STRICT < 300 s ago - the service's own [c]/[D2] persisted fact, re-checked on this GET, notice-backing only [the safeguard stays in the service]; not_eligible: the trigger's defensive ineligibility over a COMPLETED parent [no price snapshot / no MPN]; error: bounded transient line asserting no recorded fact). A forged flag over absent or conflicting persisted state renders NO claim (the section still shows the persisted truth). (2) F2 - the section now presents SEPARATELY: (a) **Latest refresh attempt** (the actual persisted record - an active child takes display precedence, else the latest terminal child in the service's canonical `finished_at DESC, id DESC` order - with its state, failure notice preserved, or unreadable fail-closed display) and (b) **Last usable vendor quote (historical)** (the newest codec-validated COMPLETED refresh with a SUCCESS/PARTIAL lookup and at least one identity-bound observation - concept 3 - rendered in a separate explicitly labeled block ONLY when the latest attempt is not itself that quote: it carries its ORIGINAL retrieval timestamp ["Prices retrieved (original)"] and is labeled historical / "not the current vendor prices" - never "current"). A later FAILED / in-progress / no-quote attempt never hides an earlier usable quote; malformed or unreadable rows are never selected and never fabricate prices; when the latest attempt IS the usable quote no historical block renders. The display's terminal ordering moves from `created_at DESC` to the service's canonical `finished_at DESC, id DESC` (attempts are serialized: at most one active child per parent, so the orders coincide in production; the service's order is deterministic under the pinned-clock regression world - the recorded rationale of the F1 backing). (3) F3 - the error line is now "The vendor refresh could not be completed for this request. The latest recorded refresh state is shown below. Please try again later or contact support." (no rollback implied, no terminal outcome claimed). TESTS (0 / 0 / 0 skips; ZERO pre-existing node touched / deleted / renamed / skipped / xfailed / deselected / weakened - the prior phase's 25 web nodes + every other suite pass unchanged over the correction): 28 NEW web nodes in `tests/web/test_vendor_refresh_web_fu1.py` (TestForgedGetFlagsNoRecord: forged completed / failed / in_progress / cooldown / not_eligible over NO record -> no claim; forged error -> only the reworded bounded line, no data assurance; out-of-vocabulary flag (incl. a script-tag value) -> no notice, no reflection. TestForgedGetFlagsConflictingState: forged cooldown over an old terminal (600 s) -> no claim; backed not_eligible over the defensive shape (snapshot deleted) -> renders; completed over a latest FAILED terminal -> no success; failed over a latest usable COMPLETED -> no failure claim; completed over an active latest attempt -> no success; in_progress over an active row -> backed; failed over a latest FAILED -> backed; completed over a no-quote COMPLETED -> the bounded `completed_no_quote` line; the STRICT < 300 s cooldown boundary (299 s backed / 300 s not / 301 s not). TestLastUsableQuoteVisibility: a FAILED attempt never hides the earlier usable quote (original retrieval timestamp + explicit historical label + failure notice preserved); an in-progress attempt keeps it visible; the latest attempt that IS the usable quote shows no historical block; a no-quote COMPLETED latest shows the earlier quote historically; a corrupted COMPLETED row is never selected (fail-closed, no fabrication; corrupted-only fabricates no price); newest-usable wins over older-usable; a zero-observation SUCCESS lookup is not usable; the original Quote & Market Summary region byte-identical with the historical quote displayed (no leak into the region; the DB row untouched); a DENIED connection stays total zero-knowledge over the dual display. TestErrorNoticeWording: a real POST whose executor raises a non-bounded error (outcome unknown, child RUNNING) renders the reworded line with NO "No vendor data was changed" and shows the persisted in-progress state; the forged error flag likewise). VALIDATION (exact): collection 8,623 -> 8,651 (+28 = the new file's nodes; 0 removed / 0 renamed - node-level diff of record `tmp_wrw_nodes_after.txt` vs `tmp_fu1_nodes.txt`: `comm` additions = exactly the 28 FU1 nodes, removals = 0); focused batch (tests/web/ + the trigger-service + command + claims + network-boundaries suites) 1,044 passed / 0 failed, exit 0; the 8 genuine file-backed C concurrency nodes pass unchanged, exit 0; FULL pytest suite ONE RUN over the 8,651 collection: 8,619 passed + 32 failed + 63 subtests passed, exit 1 - the 32 failures are the IDENTICAL node-for-node set of the pre-existing AD-092 workstation class (empty diff of record `tmp_wrw_failed_nodes.txt` vs `tmp_fu1_failed_nodes.txt`; raw-byte digest pins over CRLF worktree bytes on this `core.autocrlf=true` checkout + the `tests/scripts/test_preview_fixtures_safety.py` subprocess suite) - none names a file changed in this phase; `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected; `git diff --check` clean (pre-existing autocrlf warnings only). INVARIANCE: DENIED zero-knowledge unchanged (the page renders nothing about refresh, incl. the dual display - the armed no-query pin passes unchanged); non-COMPLETED pages unchanged; GET remains read-only (queries only, zero mutation); POST/Redirect/GET + the standard CSRF middleware + the corporate REMOTE_ADDR/CIDR gate unchanged (the POST flow still redirects with the same fixed flag vocabulary; the backing only constrains what the NEXT GET may CLAIM); the command stdout contract + exit codes + `--force-repeat` semantics unchanged; the shared decision service, the single-claim-site invariant, migrations, the five-minute cooldown safeguard, concurrency ownership, and the Oracle boundaries untouched; no new model / migration / recovery surface (the reserved EXECUTION_INTERRUPTED writer still does not exist). | The independent review found the display layer could be made to CLAIM facts the persisted state does not support (F1 - a GET query parameter is client-controlled; rendering it directly lets an attacker's own URL "prove" a refresh), could LOSE the visibility of the last real vendor quote when a later attempt fails (F2 - evidence-first behavior: a valid historical quote must remain visible, timestamped, and labeled), and asserted a data guarantee the error paths do not establish (F3 - outcome-unknown paths cannot promise "nothing was changed"). The correction is bounded to the presentation layer by construction: the backing reads only what the shared decision service itself acts on (persisted refresh rows, the trigger's defensive eligibility facts, the service's canonical terminal order + STRICT < 300 s fact) - no new decision logic, no new writes, no contract change; the two-display model is the design §8.3 projection vocabulary (concept 1 "latest execution" + concept 3 "latest usable quotation evidence") applied to the section AD-092 already rendered. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FU1, feature branch `feature/vendor-refresh-web` over the AD-092 endpoint `35d0146ac619e18f2a9a82876a4ab51095edfefc`; NOT merged, NOT deployed); THE AD-092 DISPLAY / NOTICE CONTRACT IS AMENDED BY THIS RECORD (see §26.50 "FU1 correction"); THE 32 PRE-EXISTING WORKSTATION-CLASS FAILURES STAND UNCHANGED AND UNMASKED; 8C AUTHENTICATED OPERATOR IDENTITY + THE R3 CONCEPT-3 IDEMPOTENCY IDENTITY REMAIN FUTURE DECISIONS |
| AD-094 | VENDOR-REFRESH-WEB-FU2 final review corrections — persisted quote identity verification (F4) + neutral error notice (F5) (canonical spec §26.50 FU2 correction; corrective follow-up to AD-093): bounded CORRECTIVE phase on the AD-093 branch endpoint `4f0e6de496e18115a25f65e04c7af6575667d540` (feature branch `feature/vendor-refresh-web`; baseline collection 8,651 re-verified at the endpoint), resolving the two final-review findings over the AD-092/FU1 web presentation. NO architecture changes, NO new migration, NO new features; the diff is confined to `web/views.py`, `web/vendor_refresh_presentation.py`, the detail page template, the two recorded in-place FU1 expectation corrections, and the new `tests/web/test_vendor_refresh_web_fu2.py`. **F4 (persisted quote identity verified before display):** the FU1 `_decoded_result_has_usable_quote` assumed codec-valid observations are identity-bound to the current ResearchRun; the frozen codec alone does not establish that. At the authorized refresh presentation boundary (the view's ALLOWED branch) the new read-side helper `_refresh_payload_is_identity_bound` re-establishes the binding with the existing frozen 2A `compare_part_numbers` semantics + the domain `ESTABLISHED_MATCH_TYPES`: (a) the persisted row's `requested_mpn` must agree with the parent ResearchRun's MPN (an actually established EXACT / NORMALIZED_EXACT match); (b) EVERY price observation's `explicit_candidate_mpn` must be an actually established EXACT / NORMALIZED_EXACT match against the row's requested MPN, consistent with the recorded `vendor_mpn_match_type` (the recorded type must EQUAL the type the frozen comparator actually establishes — an over- or under-claim is refused). Applied to BOTH the latest refresh display (a COMPLETED row whose payload fails verification renders fail-closed: no price, no lookup status, no retrieval instant, no issue line; a bounded identity-unverified notice) and the historical last-usable-quote selection (an unbound row is skipped, never selected); a codec-valid payload with an unrelated MPN never appears as a usable quote and a forged `?vendor_refresh=completed` over such a row renders the bounded no-quote line, never success. **F5 (no forged operation-failure assertion):** a standalone `GET ?vendor_refresh=error` with NO persisted refresh attempt (no active, no terminal row) rendered the FU1 operation-failure line based solely on client-controlled input; `_backed_vendor_refresh_notice` now renders the bounded NEUTRAL `error_no_record` line (no refresh asserted to have occurred, succeeded, failed, or rolled back; only the established no-record truth). With a persisted attempt (active OR terminal) the FU1 bounded line renders unchanged (truthful POST/Redirect/GET preserved). The frozen codec, binder, scoring, and persistence contracts are unmodified (re-derivation at display time only; no row rewrite); the shared trigger/claim service, the command, the migrations, the five-minute cooldown, concurrency ownership, authentication, and the Oracle boundaries are untouched; GET remains read-only; DENIED zero-knowledge unchanged. **Tests (exact):** ZERO pre-existing node deleted / renamed / skipped / xfailed / deselected; 2 recorded in-place expectation CORRECTIONS (strengthened, names + purpose preserved — the F5-directed behavior they pinned is the identified defect): `TestForgedGetFlagsNoRecord::test_forged_error_flag_with_no_record_renders_only_the_bounded_transient_line` + `TestErrorNoticeWording::test_error_notice_line_over_forged_flag_makes_no_unchanged_data_claim` now pin the neutral line + the ABSENCE of the operation-failure assertion over the forged-no-record shape; 15 NEW nodes in `tests/web/test_vendor_refresh_web_fu2.py` (TestWrongMpnObservation 4 — codec-valid wrong-MPN observation fails closed in the latest display, is never selected historically, and does not back a forged completed flag, incl. the recorded-NORMALIZED_EXACT-over-unrelated-MPN claim; TestWrongParentChildBinding 3 — the persisted `requested_mpn` tampered to disagree with the parent fails closed, is never selected historically, and does not back a forged completed flag; TestLegitimateNormalizedExactQuote 4 — a legitimate NORMALIZED_EXACT observation (case variant, recorded type NORMALIZED_EXACT) remains a usable quote: correct price in the frozen convention, backs the completed flag, selected historically over a later FAILED attempt with its original retrieval timestamp; a recorded-EXACT overclaim (actual NORMALIZED_EXACT) fails closed; TestErrorNoticeNeutrality 4 — forged error over no record is neutral, over a terminal / active record keeps the FU1 bounded line, DENIED is total zero-knowledge). Mutation checks of record: disabling the F4 verification fails exactly the 8 F4 fail-closed nodes; reverting the F5 neutral branch fails exactly 3 nodes. **Validation (exact):** collection 8,651 -> 8,666 (+15; 0 removed / 0 renamed — node-level diff of record); focused batch (tests/web/ + trigger-service + command + claims + network-boundaries) 1,076 passed, 0 failed, exit 0 (baseline 1,061); the 8 genuine file-backed C concurrency nodes 8 passed, exit 0; FULL suite ONE RUN: junit 8,729 test cases, 8,686 passed + 43 failed + 0 errors + 0 skipped, exit 1 — the 43 = the IDENTICAL node-for-node 32 pre-existing AD-092 workstation class (empty "gone" diff of record; none names a file changed in this phase) + 11 load-sensitive subprocess-launch flakes of the documented WinError 50/6 class (10 module-level import-isolation boundary nodes + 1 preview-fixtures subprocess node), each failing in `subprocess.run` before any project code executes; isolated re-run of the 11: 10 pass (the one failure is the pre-existing PERSISTENT preview-fixtures node already inside the 32); the full run is NOT described as green; `manage.py check` 0 issues; `makemigrations --check --dry-run` No changes detected; `git diff --check` clean. **Invariance (exact):** the frozen nine-file digest pin passes byte-identical (none of the nine is a changed file); no research / domain / providers / runs module changed; no new model, no new command, no recovery surface; the original report sections, Machine Price, Reviewed Price, matching decisions, human-review state, and the original vendor snapshot are never mutated (central regression + original-region pin pass unchanged); legitimate-quote display (EXACT + NORMALIZED_EXACT) preserved; no restore / reset / checkout / stash / clean / amend / rebase / force-push used. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FU2, feature branch `feature/vendor-refresh-web` over the AD-093 endpoint `4f0e6de496e18115a25f65e04c7af6575667d540`; NOT merged, NOT deployed); THE AD-092/FU1 DISPLAY + NOTICE CONTRACT IS AMENDED BY THIS RECORD (see §26.50 "FU2 correction"); THE PRE-EXISTING WORKSTATION-CLASS FAILURES STAND UNCHANGED AND UNMASKED; 8C AUTHENTICATED OPERATOR IDENTITY + THE R3 CONCEPT-3 IDEMPOTENCY IDENTITY REMAIN FUTURE DECISIONS |
| AD-096 | SEMANTIC-V2-A1 RAW description evidence (canonical spec: the SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT of record, section 4.11 FU3 F1 + section 7 SV2-A bounded A1 scope; design endpoint `66c6ab1` FINAL-GATE R1-R6, ChatGPT-approved for BOUNDED implementation): bounded implementation phase on the feature branch `feature/vendor-refresh-web` over the FINAL-GATE endpoint (baseline collection 8,845 re-verified), delivering real page-published description / specification text into the persisted ResearchRun evidence and the Semantic V2 input. NOT an approval of the complete product contract, SV2-B, Option B, V2_PRIMARY, or pricing-authority changes. DELIVERED: (1) A1-1 BOUNDED RAW EXTRACTION — ONE additive named RAW field on `ListingObservation` — `description_text: str | None = None` (appended after `raw_reference`; the same strip-or-None discipline as its siblings; the frozen 3A contract addition recorded in the design) — extracted under exactly ONE bounded structured position: the JSON-LD `Product.description` property, lifted by the frozen never-a-number / never-a-decision `_text` discipline (a non-scalar publication stays absent; a JSON number arrives as its source text); product-scoped (every offer of the node carries the product's description; an offer node's own description never contributes); the META mechanism is UNCHANGED (no recorded fixture publishes a meta description key; a page-scoped `og:description` / SEO tag is not a product-scoped structured publication — unsupported or missing stays explicitly absent, never guessed from rendered prose, a snippet, or the opaque `raw_reference`); the recorded real fixtures pin the rule (samsung + oempcworld carry their published descriptions verbatim incl. doubled space / embedded newlines / the U+00AE trademark sign; exxactcorp meta-only is explicitly None). (2) A1-2 VERSIONED SNAPSHOT PERSISTENCE — `research/price_result_codec.py` (pure research layer): the frozen V1 encoder / decoder stay BYTE-IDENTICAL (schema-1 listing dict = the fixed 13 keys; the V1 decoder's `_check_no_extra_keys` still refuses ANY extra key — a schema-1 payload containing an unexpected `description_text` fails closed, N5 pinned); NEW schema-2 encoder / decoder under `PRICE_RESULT_SCHEMA_VERSION_2 = 2` (13 keys + `description_text`; nullable; the key is ALWAYS present, null when absent — no omission, no defaulting; V2 decode is just as strict: unexpected / missing / non-string keys fail closed); the public `decode_price_aggregation_result(payload, *, schema_version)` is now the VERSION DISPATCHER (1 ⇒ frozen V1 decode, 2 ⇒ V2 decode, else ⇒ `PriceResultCodecError` — no best-effort migration; cross-version presentation both directions fail closed); NEW public `encode_price_aggregation_result_v2`; NEW frozen publication constant `CURRENT_PRICE_RESULT_SCHEMA_VERSION` advanced 1 → 2 under this gated approval ONLY; `execution/orchestration.py` (the sole snapshot writer) picks the encoder + records `PriceIntelligenceSnapshot.schema_version` from the constant (atomic publication unchanged; snapshots immutable — never re-encoded / rewritten); NO DB migration (the `schema_version` column + its `>= 1` CHECK constraint already admit 2 — `makemigrations --check`: No changes detected), NO model change (the `runs/models.py` touch is the class docstring's "only supported version is 1" correction — no field / constraint / help_text moved), NO new ledger row, NO new semantic codec adapter; the replay-facing decode entry point is the SAME symbol (the web / replay read-side allowlist is unchanged). (3) A1-3 SEMANTIC V2 RAW EVIDENCE — `build_candidate_product_evidence_v2` now fills the EXISTING `raw_specification_text` channel from `observation.description_text` (RAW observation text: no token is parsed into a structured fact — a description full of capacity / interface / form-factor tokens yields ZERO structured dimensions and cannot reach STRONG; the authority-side profile is untouched); prompt 2.0, the model-output enums, the authority rules, the contract binding, and the semantic ledger codec are UNCHANGED (the frozen V2 codec already carried the nullable channel — the recorded case now holds the exact bounded RAW evidence supplied to the model). (4) A1-4 PERSISTED REPLAY INTEGRITY — schema-2 description evidence survives encoding → atomic-publication snapshot persistence → dispatcher decoding → V2 case construction → semantic ledger persistence → zero-live `replay_semantic_decision_record` (digest-verified, binding-verified, no network, no re-fetch, no `raw_reference` parse); a historical schema-1 snapshot + V2 record still replays byte-identically through the frozen V1 path; the web report renders a published schema-2 snapshot through the dispatcher. TESTS (exact): 78 NEW nodes — `tests/research/test_price_result_codec_v2.py` (35: version constants; the schema-1 GOLDEN byte-compatibility anchor — the V1 encoder reproduces the pinned 1,183 canonical-JSON bytes exactly, SHA-256 `75ed287c…d95`, the 13 frozen keys, the lossless V1 round trip, and the V1 encoder never writing `description_text`; schema-1 extra-field refusal (N5) incl. a smuggled `description_text`; schema-2 encoding (V1 + exactly one key, always-present, verbatim, no native leaks); schema-2 round trip incl. the explicit null + interior whitespace / newlines; schema-2 decode strictness (unexpected / missing / non-string / top-level / unknown-enum all fail closed); cross-version refusal both directions; the dispatcher (0 / 3 / 99 / -1 / bool / float / non-mapping all fail closed)) + `tests/execution/test_semantic_v2_a1_evidence.py` (13: schema-2 publication with the exact description + explicit null; the recorded V2 case carries the exact bounded RAW evidence + zero structured dimensions + the model prompt (captured by a recording transport) contains the description verbatim under the frozen raw label; zero-live replay over the schema-2 chain + historical schema-1 replay; deterministic invariance — no decision / match-type / evidence-source change, the Machine Price bucket identical with / without the description (a U4 description never becomes a price), the U5 V2 MATCH stays out of 4A with no review candidate; the V1 review candidate rows byte-identical with / without the description (the TITLE_TEXT-eligible U4 shape); AD-040 — a description-shaped `raw_reference` with an absent named field yields an absent channel, and 3B / 3C ignore the field) + 5 new input-evidence nodes in `tests/research/test_semantic_v2_input_evidence.py` (the RAW channel: published → verbatim in case + prompt; missing → explicit absence with the unchanged prompt line; tokens never parsed into facts; no STRONG promotion; the recorded case round-trips the exact evidence through the unchanged ledger codec + zero-live replay) + 10 new extraction nodes in `tests/research/test_listing_extraction.py` (the bounded JSON-LD rule; absent / blank / non-scalar stay absent; a JSON number arrives as source text; product-scoped not offer-scoped; a meta-only page (incl. `og:description` / SEO `description`) carries none; the reference is never re-parsed) + 3 new recorded-page nodes (the real samsung / oempcworld descriptions pinned verbatim; the real exxactcorp meta-only page explicitly absent) + 9 new contract nodes in `tests/research/test_listing_observation.py` (strip-or-None, interior whitespace, explicit absence, non-text refusal) + 3 new web report nodes in `tests/web/test_semantic_v2_a1_report.py` (the dispatcher renders a published schema-2 snapshot; the recorded-version decode; the schema-1 twin renders unchanged). RECORDED IN-PLACE EVOLUTIONS (contracts preserved / strengthened; ZERO node deleted / renamed / skipped / xfailed / deselected / weakened): (a) `tests/research/test_listing_observation.py::TestTheFieldList::test_the_contract_is_exactly_these_fields` — the exact field list gains the additive `description_text` as the LAST field (the sanctioned 3A frozen-contract addition; every pre-existing field keeps its position); (b) `tests/research/test_listing_extraction_recorded_pages.py::TestProvenance::test_the_raw_reference_preserves_material_the_contract_does_not_carry` — docstring-only correction (description is now ALSO a named field; GTIN / category remain opaque-only; every assertion unchanged); (c) `tests/research/test_semantic_v2_input_evidence.py::_observation` — one strictly additive keyword (`description`, default None; every pre-existing call site unchanged). RECORDED RE-PIN EVENTS (each pin's own stated contract — an approved phase re-records the protected file; the protection is unchanged, every other protected file is byte-identical): `tests/research/test_semantic_authority_v2_fu4.py::FROZEN_MODULE_PINS[semantic_v2.py]` → the committed LF Git-blob SHA-256 of the final file `ae9f63a8…fa288` (the ONE sanctioned change: the `raw_specification_text` mapping + recorded docstrings; per the file's runtime_v2.py re-pin convention this row passes on an LF checkout and joins the documented CRLF-workstation class on this `core.autocrlf=true` worktree); `tests/execution/test_vendor_refresh_network_boundary.py::_FROZEN_DIGESTS[orchestration.py]` → `132fd800…bf6ee` (the versioned publication); `::[runs/models.py]` → `bfb5afcd…12d` (class docstring only; no field / constraint / help_text / migration). VALIDATION (exact): collection 8,845 → 8,923 (+78 net = the 51 new-file nodes + the 27 in-place additive nodes; node-level diff of record — additions: exactly the 78 new test nodes + the re-pinned parameter ID below; removals: exactly ONE parameter ID, the recorded re-pin of the `semantic_v2.py` row `[product_intelligence/research/semantic_v2.py-d573d808…]` → `[product_intelligence/research/semantic_v2.py-ae9f63a8…]` — the same test node under the re-recorded digest, per the pin's own stated contract, not a test deletion; 0 renamed / 0 skipped / 0 xfailed / 0 deselected; no auto-expanded boundary scans: no NEW production file, and every changed production file is already scanned). focused batches: tests/research/ (excl. the two pre-existing pin suites) 0 genuine failures (4 load-sensitive WinError 6 subprocess-guard nodes pass in isolation — the documented flake class); tests/execution/ 1 failure = `test_4d_b_vendor_commercial.py::Test4DBNotInWebReport::test_historical_report_no_vendor_data`, VERIFIED PRE-EXISTING at the pristine HEAD in a detached worktree (fails there identically; not named by any A1 change); tests/web/ 0 failures; tests/runs/ 0 failures; the frozen V1 codec suite (`test_price_result_codec.py`) passes UNCHANGED (byte-compatibility anchor); FULL pytest suite ONE RUN over the 8,923 collection (junit of record `tmp_sv2a1_full_junit.xml`): **8,986 junit test cases (8,923 items + 63 subtests), 8,941 passed + 45 failed + 0 errors + 0 skipped, exit 1** — the 45 = the IDENTICAL 32 pre-existing workstation-class nodes (node-for-node vs the pre-implementation baseline: zero recovered, zero new of that class) + 10 load-sensitive import-isolation subprocess-guard nodes of the documented WinError 6 handle-exhaustion class (each passes in isolated execution — the same class recorded in prior phases) + the pre-existing `test_historical_report_no_vendor_data` assertion failure (verified at the pristine HEAD in a detached worktree; it also stood among the prior phase's non-baseline full-run failures) + the ONE re-pinned `semantic_v2.py` digest row (the committed-LF convention of the pin's own recorded precedent: passes on an LF checkout; on this `core.autocrlf=true` CRLF worktree it sits inside the documented CRLF class — the row's prior machine-dependent legacy CRLF value was not portable); `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected; `git diff --check` clean (pre-existing autocrlf warnings only). INVARIANCE: no provider / model call, no new live ResearchRun, no DB write outside the isolated test database; the frozen 3C predicates (`research/identity.py`, `research/matching.py`) byte-untouched; no V2 review candidate admission, no `AiAssistedReviewCandidate` schema change, no V2_PRIMARY policy, no VariantSimilarityTable, no reviewed-price/2 or compact-quote/2, no Option B workers, no qualification or pricing-authority change (V2 stays persist-only / advisory); historical schema-1 snapshots are never re-encoded and replay identically; no structured capacity / interface / generation fact extraction (SV2-A2). | The eventual missing-MPN, description-grounded human-review scenario requires real page-published description / specification text in the persisted evidence: the recorded 3A audit (the amendment section 3) proved the main flow published zero description material to the V2 input (the channel was explicit None — the description survived only in the opaque `raw_reference`, which no business rule may parse), and the frozen schema-1 payload cannot carry an extra key without breaking historical byte compatibility (its decoder refuses ANY extra key). The bounded resolution (design FU3 F1): the additive named RAW field + the versioned snapshot (schema 2 = the V1 payload + one key) + the version dispatcher, with the V1 path frozen byte-identical so every historical snapshot stays immutable and replay-compatible; the V2 input channel (already in the frozen 2.0 contract and codec) is now supplied with the exact bounded evidence instead of absence. A1 deliberately stops at RAW text: deriving structured product-dimension facts from description material is SV2-A2, and every downstream authority surface (review admission, policy, pricing) is a later gated phase. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-V2-A1, feature branch `feature/vendor-refresh-web` over the FINAL-GATE endpoint `66c6ab1a8238f3f164f5b93a97e8749828feb7db`; NOT merged, NOT deployed); THE 3A OBSERVATION CONTRACT IS AMENDED BY THIS RECORD (additive `description_text` — a frozen-contract addition reviewed under its own decision entry); THE 4B PRICE-RESULT CODEC IS AMENDED BY THIS RECORD (version dispatcher + schema 2 — the V1 path byte-identical); THE PRE-EXISTING WORKSTATION-CLASS FAILURES STAND UNCHANGED AND UNMASKED; SV2-A2 (structured dimension facts), SV2-B (review admission), SV2-E (V2_PRIMARY) REMAIN FUTURE GATED PHASES |
| AD-097 | SEMANTIC-V2-A1-FU1 bounded corrective review of the A1 implementation (corrective follow-up to AD-096; review verdict of record: CHANGES REQUIRED, base commit 336fab87c44e026e814c5e2a01dc4c3d78458279): bounded CORRECTIVE phase on the A1 endpoint (pre-A1 base 66c6ab1a8238f3f164f5b93a97e8749828feb7db; baseline collection 8,845; A1 endpoint collection 8,923) resolving the four review findings F1-F4. NO redesign of A1; NO SV2-A2 / SV2-B / Option B / V2_PRIMARY / pricing-authority expansion. DELIVERED: (1) F1 BOUND RAW DESCRIPTION EVIDENCE - the A1 Product.description extraction had no description-specific size limit (a page could publish an arbitrarily large JSON-LD description into the observation, the schema-2 payload, the V2 raw_specification_text channel, the prompt, and the ledger). One explicit, defensible limit chosen and documented: MAX_DESCRIPTION_TEXT_LENGTH = 10_000 characters of ACCEPTED text (accepted = after the existing surrounding-whitespace normalization, strip-or-None), defined in research/listings.py and exported additively through research/__init__.py. Rationale (recorded on the constant): the V2 route is pinned on amax/qwen3.8-27b (primary) + vllm-262k/Qwen3.6-27B-262K (fallback, 262,144-token context) with a pinned 32,768-token output budget and the frozen prompt 2.0's fixed system section; one V2 call carries at most ONE candidate description channel; 10,000 chars <= 10,000 tokens worst-case = under 4% of the supported context, so a page-published description can never push a supported V2 call past its input budget; the bound sits far above every recorded real publication (largest recorded fixture description: 720 characters). Behavior: an accepted description over the bound is UNSUPPORTED content -> description_text stays explicitly None (NEVER truncated, never presented as the page's complete description); all other fields of the observation unaffected; the page's full material still survives in the opaque raw_reference (never model-facing, no bound of its own). Single chokepoint: ListingObservation.__post_init__ - extracted, directly constructed, and codec-decoded observations are all bounded, so the model-facing channel holds at most 10,000 characters or explicit absence by construction. The schema-2 decoder FAILS CLOSED (PriceResultCodecError) on a persisted payload whose normalized description exceeds the bound (impossible by construction for runs created after this correction; the frozen V1 path stays byte-identical - the V1 suite passes UNCHANGED). Prompt 2.0, model-output enums, authority rules, contract binding, and ledger codec UNCHANGED; no structured specification inference; no pricing-authority change. Production diff: 4 files (research/listings.py; research/extraction.py [documentation only]; research/price_result_codec.py [V2-decode check + import]; research/__init__.py [additive export]) - none digest-pinned, so NO re-pin event was required or recorded; research/semantic_v2.py UNCHANGED by FU1. (2) F2 AUDIT OF THE FAILING DIGEST PIN (established; NO test changed) - test_semantic_authority_v2_fu4.py::TestA1FrozenFilePins::test_frozen_module_is_byte_identical_to_the_starting_sha[semantic_v2.py-ae9f63a8...]: the committed LF blob digest (git cat-file blob @336fab8) is ae9f63a8...fa288 = the pinned value; the current Windows worktree (core.autocrlf=true from the system Git-for-Windows config; .gitattributes * text=auto) holds the CRLF bytes 17f34464...dccbb, and LF-normalizing those bytes reproduces the committed digest EXACTLY (no content drift); the node FAILED deterministically on this CRLF worktree (identical in isolated execution) and PASSES on a true LF checkout (byte-exact tree reconstructed from the committed blobs: the full pin class runs 12 passed / 7 failed there; the re-pinned row is among the 12 passes). The pre-A1 row value d573d808... was verified to be the CRLF-worktree hash of the BASE (66c6ab1) file (machine-dependent, not portable); A1's re-pin follows the file's own recorded re-pin precedent (the runtime_v2.py row). NO test deleted / skipped / xfailed / deselected / renamed / weakened; no correction was necessary, so none was made - the test file is byte-unchanged by FU1. REPORTED PRE-EXISTING OBSERVATION (not corrected by FU1; addressing it would be its own approved re-pin event): 7 of the file's other 18 pin rows carry CRLF-worktree digest values (non-portable - they fail on any LF checkout, verified): the semantic_authority_v2.py, semantic_decision_v2.py, contract_v2.py module rows and the corpus corpus_v1.json / manifest_v1.json / corpus_2_1.json / manifest_2_1.json artifact rows. (3) F3 FULL-SUITE FAILURE RECONCILIATION (exact) - the A1 full run of record (tmp_sv2a1_full_junit.xml): 8,986 junit test cases, 8,941 passed + 45 failed + 0 errors + 0 skipped, exit 1. Node-level exact accounting of ALL 45 (full table in docs/SEMANTIC_V2_A1_FU1_REVIEW_EVIDENCE.md section F3): 23 pre-existing CRLF raw-byte digest-pin nodes (node-for-node in the pre-A1 baseline 32) + 9 pre-existing persistent preview-fixtures nodes (node-for-node in the baseline 32; deterministic on this workstation - the dev worktree path component Product_Intelligence matches the production-directory guard of scripts/preview_fixtures.py, so the script refuses the repository's own tmp_preview root) + 1 A1 re-pinned semantic_v2.py row (recorded re-pin event; CRLF class by that convention) + 10 load-sensitive WinError 6 import-isolation nodes (documented class; each PASSES in isolated execution - verified this session) + 1 node the A1 status text did not account for - THE 45TH: tests/scripts/test_preview_fixtures_safety.py::TestSubprocessFailClosed::test_refusal_happens_before_any_database_access - in the A1 run it failed in Popen with OSError [WinError 6] before any project code executed; it PASSES in isolated execution (verified this session); it is a member of the documented load-sensitive WinError 50/6 subprocess-launch class, whose PER-RUN membership varies with workstation load (baseline run: 9 preview + 0 import-isolation members; the prior phase's recorded full run: 11 import-isolation + 0 preview members; the A1 run: 10 + 1). It is NOT relabeled as pre-existing, and the allowlist is NOT expanded (the class-level documentation stands; the node-level membership of this run is recorded exactly). + 1 pre-existing deterministic assertion failure tests/execution/test_4d_b_vendor_commercial.py::Test4DBNotInWebReport::test_historical_report_no_vendor_data (line 371, 'Ingram' not in content; RE-VERIFIED THIS SESSION failing identically at the byte-exact pre-A1 base 66c6ab1; also present in BOTH prior phases' full runs of record; NOT a flake; stands unmasked). The A1 status text's 'the IDENTICAL 32 pre-existing workstation-class nodes (node-for-node)' accounting is thereby corrected: 23 + 9 were node-for-node identical to the baseline, and the run's 10th preview node was a NEW occurrence of the documented load-sensitive class - the 44-vs-45 arithmetic gap. (4) F4 PRESERVATION REVIEW (exact) - production changed files: the 4 of F1 (none digest-pinned; no re-pin); test changed files: the 4 of F1 (additive only); test-node delta (recollected): base 66c6ab1 = 8,845 (of record) -> A1 336fab8 = 8,923 (+78 + the recorded re-pin parameter-ID swap) -> FU1 = 8,936 (vs the A1 endpoint: EXACTLY the 13 new boundary nodes added, 0 removed - node-level diff of record tmp_fu1_col_cur_nodes.txt / tmp_fu1_added_nodes.txt / tmp_fu1_removed_nodes.txt); every original test and its intended contract preserved; no expected result altered to match implementation behavior. The 13 NEW boundary nodes (0 pre-existing node touched): test_listing_observation.py::TestBoundedDescriptionText (6) + test_listing_extraction.py::TestBoundedDescriptionTextExtraction (3, incl. oversized page-published description text) + test_price_result_codec_v2.py::TestBoundedDescriptionText (2) + test_semantic_v2_input_evidence.py::TestBoundedRawDescriptionChannel (2). VALIDATION (exact): focused re-runs over the corrected bytes - the six A1 research suites 301 passed / 0 failed (frozen V1 byte-compatibility anchor + the recorded samsung / oempcworld verbatim pins included); the A1 execution + web suites 16 passed / 0 failed; tests/web full 853 passed + 3 subtests / 0 failed; tests/research (excl. the two pre-existing pin suites) 3,271 passed / 0 failed; FULL pytest suite ONE RUN over the 8,936 collection (junit of record tmp_fu1_full_junit.xml): 8,999 junit test cases (8,936 items + 63 subtests), 8,902 passed + 34 failed + 0 errors + 0 skipped, exit 1, 1,038.60 s - the 34 = ALL 32 baseline workstation-class nodes (node-for-node present: 23 CRLF digest-pin + 9 persistent preview-fixtures) + the 1 A1 re-pinned semantic_v2.py row (CRLF class by the pin own convention) + the 1 pre-existing deterministic test_historical_report_no_vendor_data assertion (diff vs the baseline 32: +2 accounted, 0 recovered - empty diff of record); ZERO load-sensitive WinError 50/6 members surfaced in this run (documented per-run variation: A1 run 11, prior phase run 11, this run 0); no FU1-delivered node fails, no A1-delivered node fails, and no node named by a failure is a file changed by FU1; the full run is NOT described as green - the pre-existing workstation-class failures stand unmasked; manage.py check 0 issues (0 silenced); makemigrations --check --dry-run No changes detected; git diff --check clean (pre-existing autocrlf warnings only). Prior-phase evidence preserved: the 2026-11-19 design-phase tmp_fu1_full_junit.xml was copied to tmp_contract_fu1_design_full_junit_preserved.xml before the post-FU1 full run reused the filename. EVIDENCE REPORT OF RECORD: docs/SEMANTIC_V2_A1_FU1_REVIEW_EVIDENCE.md (committed; concise; no sensitive data). | The A1 independent review of record (verdict CHANGES REQUIRED) found: F1 the description channel was unbounded end to end (an unbounded model input on a bounded route); F2 the re-pinned digest row's failure needed an exact LF-vs-CRLF audit against the pin's own stated convention (the portable committed-LF value of the file's runtime_v2.py precedent) instead of a green-at-any-cost test edit; F3 the A1 status text's failure accounting totaled 44 of the 45 recorded junit failures - the missing node had to be identified exactly and classified honestly (no relabeling, no allowlist expansion); F4 the bounded correction had to be preservation-verified node-for-node. The correction is bounded by construction: one constant + one chokepoint on the observation contract + one fail-closed check on the persisted schema-2 decode + additive documentation/tests; the A1 architecture (additive field, versioned snapshot, RAW channel, replay integrity) is untouched, and no digest-pinned file changed. | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-V2-A1-FU1, feature branch feature/vendor-refresh-web over the A1 endpoint 336fab87c44e026e814c5e2a01dc4c3d78458279; NOT merged, NOT deployed); THE 3A OBSERVATION CONTRACT IS AMENDED BY THIS RECORD (the accepted description_text is BOUNDED to MAX_DESCRIPTION_TEXT_LENGTH = 10,000 characters - unsupported over-bound content stays explicitly None, never truncated); THE 4B SCHEMA-2 DECODE CONTRACT IS AMENDED BY THIS RECORD (fail-closed over the bounded observation description; the V1 path byte-identical); THE PRE-EXISTING WORKSTATION-CLASS FAILURES STAND UNCHANGED AND UNMASKED (incl. the 7 non-portable CRLF pin rows reported in F2 and the deterministic 4d_b assertion failure); THIS PHASE IS NOT APPROVED; SV2-A2 (structured dimension facts), SV2-B (review admission), SV2-E (V2_PRIMARY) REMAIN FUTURE GATED PHASES |
| AD-095 | VENDOR-REFRESH-WEB-FINAL-CORRECTION F5 display-truthfulness — the error notice is neutral in both shapes (canonical spec §26.50 FINAL correction; corrective follow-up to AD-094): bounded FINAL CORRECTIVE phase on the AD-094 branch endpoint `13fdff8d1d776ab48220e8c826cc6f8d6c6582cb` (feature branch `feature/vendor-refresh-web`; focused baseline collection 1,059 re-verified) after the ChatGPT-independent approval of the FU2 identity-binding implementation (F4): ONE narrow F5 display-truthfulness finding remained. NO redesign, NO new features: the shared trigger/claim service, the command, the migrations, the five-minute cooldown semantics, concurrency ownership, authentication, the Vendor API adapter, the Oracle boundaries, and the frozen codec / binder / scoring / persistence contracts are UNCHANGED (none of those files appears in the diff; the frozen nine-file digest pin passes byte-identical); the diff is confined to the one with-record notice sentence in the detail page template (+ its comment block), two comment/docstring regions in `web/views.py` (the backing rule itself UNCHANGED), and the recorded test adjustments. PROBLEM: with ANY historical refresh row present — including a successfully COMPLETED one — a forged `GET ?vendor_refresh=error` rendered the FU1 line "The vendor refresh could not be completed for this request..." — an operation-failure assertion for the current browser request based solely on client-controlled input; a historical row is not proof that the current browser request failed. CORRECTION: the with-record `error` line is reworded in place to the NEUTRAL "The page reports a vendor refresh error. The latest persisted refresh state is shown below. Please inspect the recorded result; if it is not a successful refresh, you can try again later or contact support." — it reports the page's error indication and directs the user to the ACTUAL persisted refresh state shown below; it never claims that this particular request failed. The existing no-record wording (`error_no_record`) is PRESERVED unchanged; the latest persisted attempt status display, the historical last-usable-quote selection, and ALL price/MPN identity checks (FU2 F4) remain unchanged. TESTS (exact): ZERO pre-existing node deleted / renamed / skipped / xfailed / deselected; 7 recorded in-place expectation adjustments over the F1/FU2 error-notice nodes (names + original safety contracts preserved; contracts STRENGTHENED by the new "must-never-render-again" pin `LINE_ERROR_OLD_ASSERTION` = "could not be completed for this request" — FU1 `TestForgedGetFlagsNoRecord::test_forged_error_flag_with_no_record_renders_only_the_bounded_transient_line`, `TestErrorNoticeWording::test_error_notice_makes_no_unchanged_data_claim_after_real_post_error`, `TestErrorNoticeWording::test_error_notice_line_over_forged_flag_makes_no_unchanged_data_claim`; FU2 `TestErrorNoticeNeutrality::test_forged_error_flag_with_no_record_is_neutral`, `::test_forged_error_flag_over_terminal_record_keeps_the_bounded_line`, `::test_forged_error_flag_over_active_record_keeps_the_bounded_line`, `::test_denied_forged_error_flag_learns_nothing` — the terminal / active nodes now pin the NEUTRAL line + the inspect directive + the absence of the old assertion); 1 NEW adversarial node (task-mandated): `::TestErrorNoticeNeutrality::test_forged_error_flag_over_completed_success_never_claims_failure` — a successfully COMPLETED refresh (usable identity-bound quote) followed by a forged `?vendor_refresh=error` GET: the bounded error line renders NEUTRAL with the inspect directive, the old operation-failure assertion never renders, no success NOTICE line, no claim line of any other kind, and the actual persisted successful state is displayed undimmed. Mutation check of record: reverting the template line to the FU1 operation-failure wording fails EXACTLY the 4 with-record error-notice nodes (the real-POST node + the terminal / active / completed-success FU2 nodes, incl. the new adversarial node); the 6 no-record / DENIED nodes still pass under the mutation (the check bites where intended). VALIDATION (exact; the task's strict scope directs focused web + boundary tests): focused set (tests/web/ + trigger-service + command + claims + network-boundaries) collection 1,059 -> 1,060 (+1 = exactly the new adversarial node; 0 removed / 0 renamed — node-level diff of record); focused batch over the final bytes: 1,060 test cases, 0 failed, 0 errors, 0 skipped, exit 0 (junit-verified); the 8 genuine file-backed C concurrency nodes: 8 test cases, 0 failed, exit 0 (unchanged files); `manage.py check` 0 issues (0 silenced); `makemigrations --check --dry-run` No changes detected; `git diff --check` clean (pre-existing autocrlf warnings only). INVARIANCE: DENIED total zero-knowledge unchanged (no line of any kind incl. the old assertion); GET remains read-only (one rendered sentence + comments); the no-record wording, the latest-attempt status display, the historical last-usable-quote selection, and the FU2 F4 identity checks unchanged; POST/Redirect/GET, CSRF, and the corporate REMOTE_ADDR/CIDR gate unchanged; no new authentication or session infrastructure; no test deleted, renamed, skipped, xfailed, deselected, or weakened (0 / 0 / 0 skips); no restore / reset / checkout / stash / clean / amend / rebase / force-push used. | The independent review of record approved the FU2 F4 identity-binding implementation; the remaining F5 finding is a display-truthfulness defect: the with-record `error` notice asserted an operation failure for the current browser request based solely on client-controlled input, even when the only historical row was a successfully COMPLETED refresh — a historical row is not proof that the current request failed. The correction is bounded to the presentation wording by construction: the backing rule (which shape renders) is unchanged; only the rendered sentence moves from an operation-failure assertion to a neutral report that directs the user to the actual persisted refresh state shown below (the no-record shape already carried the neutral wording of FU2 F5 and is preserved). | IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FINAL-CORRECTION, feature branch `feature/vendor-refresh-web` over the AD-094 endpoint `13fdff8d1d776ab48220e8c826cc6f8d6c6582cb`; NOT merged, NOT deployed); THE AD-092/FU1/FU2 DISPLAY + NOTICE CONTRACT IS AMENDED BY THIS RECORD (see §26.50 "FINAL correction"); THE PRE-EXISTING WORKSTATION-CLASS FAILURES STAND UNCHANGED AND UNMASKED; 8C AUTHENTICATED OPERATOR IDENTITY + THE R3 CONCEPT-3 IDEMPOTENCY IDENTITY REMAIN FUTURE DECISIONS |
| AD-082 | SEMANTIC-AUTHORITY-V2-Q3-B5-P2-FU1 packaging ambiguity and bundle identity correction (canonical spec §26.38): bounded CONTRACT-CORRECTION phase on the reviewed Q3-B5-P2 candidate (starting SHA `aa7401fc32c268316891ddaa7230b79f9c6f3e45`; baseline collection 7251), correcting the two safety defects identified by the independent GitHub source review of Q3-B5-P2. CONTRACT CORRECTION ONLY - NO live integration, NO V2 authority activation, NO pricing change, NO corpus label change, NO benchmark capture, NO deployment, NO model call, NO migration. The frozen FU3 module (`research/semantic_authority_fu3.py`), the frozen S2-C-FU1 channel (`research/semantic_v2.py`), the frozen 2.0 / 2.1 contracts, and the live runtime are byte- and behavior-unchanged (the FU3 file-level pins and the frozen-module digest pin pass); the ONLY production file touched is the P2-owned pending-review module `research/sales_unit_extraction.py`. BLOCKER 1 - ambiguous cues silently subsumed: the reviewed `_resolve_state` (and the constructor's OBSERVED branch) accepted an established claim while ignoring an ambiguous cue of the SAME kind ("4-Pack (pack)" / "Tray of 10, tray of 10.5" -> OBSERVED), i.e. matching packaging kinds were treated as proof the ambiguous cue describes the same commercial unit. Corrected: an INDEPENDENTLY unresolved ambiguous cue of ANY kind (including the established kind) now prevents OBSERVED_UNAMBIGUOUS (state AMBIGUOUS_CUE; every cue preserved with full provenance; mapped channel the fail-closed recorded absence -> FU3 UNPROVEN for every target); a genuine duplicate / subsumed cue is admitted ONLY when deterministically proven by the EXACT PUBLISHED SPANS - the documented subsumption rule (same examined field, the ambiguous cue's [start,end) span contained in an established cue's published span, same kind), applied IDENTICALLY by `_resolve_state` (via the shared `_is_subsumed_by_established`) and by the result constructor (a hand-built OBSERVED result with an unproven ambiguous cue is un-constructible; the scan engine's ordered alternatives never emit an overlapping pair, so no extracted result depends on the subsumption path); unknown quantities stay fail-closed (a count is never bound to an ambiguous cue). BLOCKER 2 - bundle contents and equivalence: the reviewed cue table established "bundle of N" / "N-unit bundle" as BUNDLE units carrying the published count, so a count-only bundle mapped to an OBSERVED channel the frozen FU3 derivation treats as PROVEN_EQUIVALENT against a target-side bundle of the same count - a published count alone was accepted as the complete identity of a bundle. Corrected: the extraction layer distinguishes OBSERVED BUNDLE FORM/COUNT from VERIFIED BUNDLE COMPOSITION - "bundle of N" / "N-unit bundle" is ambiguous (BUNDLE_WITHOUT_CONTENTS; the count stays verbatim in the cue text, never bound to a quantity) -> mapped channel the recorded absence -> FU3 UNPROVEN for EVERY target shape (incl. a target-side bundle of the same count); "bundle: contents" / "bundle (contents)" remains established (composition verbatim in the cue span, quantity None - the count is never salvaged). FU3 INTERACTION REVIEW (the mandated STOP check): the frozen channel carries no composition fact (the derivation reads form + count only; `raw_detail` free text is not read) and the frozen FU3 BUNDLE rule equates matching form + equal published counts, so the frozen contract CANNOT represent verified-composition equivalence - two identical independently verified compositions derive UNPROVEN (conservative, safe) and no count-only bundle can ever derive PROVEN. The exact versioned contract amendment required (PROPOSED, NOT implemented; separately approval-gated; the frozen FU3 implementation and acceptance criteria unchanged): a NEW separately versioned token `SEMANTIC_AUTHORITY_V2_S2A_FU4` (per-binding discipline; frozen FU2 / FU3 tokens, records, replays unchanged) with (1) a versioned successor of the S2-C-FU1 channel gaining a bounded `composition` fact (the verbatim published contents clause; required for an established count-bearing BUNDLE shape, absent for a count-only one), (2) the target-side evidence record gaining the same bounded field, and (3) the FU4 BUNDLE rule: matching form -> PROVEN_EQUIVALENT only with composition published on BOTH sides and byte-identical verbatim contents clauses (equal published counts where both publish); differing compositions -> CONTRADICTED; composition missing on either side -> UNPROVEN. Tests: the four existing nodes asserting the reviewed defective contract corrected in place (documented; names preserved - the Q3-B4-FU2 precedent: `test_bundle_with_established_contents_and_quantity` now AMB / BUNDLE_WITHOUT_CONTENTS / no bound quantity / UNAVAILABLE [was OBS qty 3]; `test_n_unit_bundle_phrases_are_observed` now AMB / UNAVAILABLE [was OBS qty 3]; `test_same_kind_ambiguous_cue_is_subsumed_by_the_established_claim` now AMB / UNAVAILABLE [was OBS qty 4]; `test_extracted_tray_and_bundle_forms` bundle assertions now UNAVAILABLE / UNPROVEN every target [was OBSERVED / PROVEN vs a target-side bundle of 3]); 17 NEW nodes (16 in the NEW class `TestQ3B5P2FU1PackagingAmbiguityAndBundleIdentity` + 1 new `count-only-bundle` parametrize member on the existing never-proven node) covering the full mandated regression matrix (pack of 4 + unresolved pack -> AMB / UNPROVEN; pack of 4 + pack of 8 -> CONTRADICTED / every side preserved; exact duplicate pack-of-4 cues -> OBSERVED / PROVEN vs a target-side pack of 4; structured-vs-title conflict reverse roles -> CONTRADICTED / fail-closed absence; bundle of 3 without contents -> AMB / UNPROVEN every target; equal-count different-content bundles -> never PROVEN; contents known on one side only -> UNPROVEN; two identical independently verified compositions -> both OBSERVED in the extraction layer, UNPROVEN under the frozen FU3 contract; tray quantity missing on one side -> UNPROVEN; the unchanged single-unit / pack-of-N recognition suite; the unchanged frozen Prompt 2.0 replay pins; the FU3 MATCH / HIGH / STRONG pricing ceiling over the corrected bundle shapes - count-only capped NEEDS_REVIEW via CEILING_SALES_UNIT_NOT_PROVEN, composition-verified vs the default target capped via CEILING_SALES_UNIT_CONTRADICTED) plus the constructor-level subsumption rule pinned directly (independent same-kind ambiguous cue rejected; exact-span-proven subsumed cue admitted; non-contained span / different field / different kind rejected). No test deleted, renamed, skipped, xfailed, deselected, ignored, or weakened; no existing test file other than the two P2-owned files changed; the Windows subprocess flake allowlist NOT expanded. Validation: collection 7251 -> 7268 (+17, all in `tests/research/test_sales_unit_extraction.py`, 94 -> 111); focused P2 files 118 passed / 0 failed; focused `tests/research/` 3068 passed / 0 failed (incl. the 98-node frozen FU3 suite); full suite 7268 collected / 7257 passed / 11 failed - the 11 failures EXACTLY the fixed eleven-node load-sensitive clean-interpreter subprocess guard flake allowlist (every one `OSError [WinError 6 x2 / WinError 50 x9]` at `subprocess.Popen -> _winapi.DuplicateHandle` BEFORE any project code runs; zero assertion failures; 9/11 re-passed first isolated attempt, the remaining 2 on spaced retry - the recorded multi-attempt behavior); `manage.py check` clean; `makemigrations --check --dry-run` no changes. | The independent source review of the PENDING-REVIEW P2 candidate found the two defects the review exists to eliminate: (1) the state resolution treated matching packaging kinds as proof of same-unit identity, silently subsuming an independently published ambiguous cue of the same kind (the subsumption premise is unsafe - a second "pack" word next to "pack of 4" could be a further, nested pack); (2) the cue table accepted a published bundle count as the complete bundle identity, exposing the frozen FU3 BUNDLE rule (equal published counts -> PROVEN_EQUIVALENT) to count-only bundles with unverified or differing contents. Both corrections live in the P2-owned module only: the first tightens state resolution + the constructor to the exact-published-spans subsumption rule (genuine duplicates still admitted, independently unresolved cues still fully recorded, state AMBIGUOUS_CUE, channel fail-closed UNAVAILABLE); the second reclassifies count-only bundles as ambiguous (BUNDLE_WITHOUT_CONTENTS) so the frozen FU3 contract never receives a count-only bundle as an established unit - keeping every frozen behavior (FU3, S2-C-FU1, 2.0 / 2.1, the live runtime) byte- and behavior-unchanged. The STOP check's outcome is recorded: the frozen channel / FU3 contract cannot represent verified-composition equivalence (identical verified compositions stay UNPROVEN - safe, conservative), and the exact `SEMANTIC_AUTHORITY_V2_S2A_FU4` amendment needed to represent it is REPORTED, not implemented. | IMPLEMENTED / PENDING INDEPENDENT REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-B5-P2-FU1); RECORDS THE Q3-B4-FU2 (FROZEN) AND Q3-B5-P1 (FROZEN) CONTRACTS OF RECORD; CORRECTS THE PENDING-REVIEW Q3-B5-P2 CANDIDATE (AD-081) |
| AD-081 | SEMANTIC-AUTHORITY-V2-Q3-B5-P2 bounded sales-unit evidence extraction (canonical spec §26.37): Bounded EXTRACTION-LAYER phase on the Q3-B5-P1-AUDIT endpoint (starting SHA `4033f21385a70b9e138e86b8ddf27e69de914595`; baseline collection 7142) - the §26.33 roadmap row P2 ("the extractor publishes the bounded packaging field with source provenance; the OBSERVED channel fills on live pages; the absolute rule catches published incompatible units at the decision level") implemented as the PURE EXTRACTION AND VALIDATION LAYER first. NO V2 authority activation, NO connection to pricing aggregation, NO corpus label change, NO deployment, NO model call, NO live integration activation. (1) NEW `product_intelligence/research/sales_unit_extraction.py` (exported through the research package surface, strictly additive) - a pure, deterministic, research-layer module (stdlib + the frozen 3A observation contract + the frozen S2-C-FU1 channel / provenance vocabulary; no Django, no I/O, no clock, no network, no LLM, no mutable global state - import-self-checked): the versioned, immutable, self-verifying `SalesUnitExtractionResult` (EXTRACTION SCHEMA V1) distinguishing, with explicit provenance for every cue, the four bounded states: `OBSERVED_UNAMBIGUOUS` (the published cues establish exactly one bounded commercial unit), `CONTRADICTED_CUES` (two or more published cues establish incompatible units - EVERY side recorded), `AMBIGUOUS_CUE` (a cue present but not bindable - pack without count, bundle without contents or count, non-canonical / capacity-attached quantity, structured field without packaging vocabulary, or an established claim blocked by a cue of a different kind), and `NO_PACKAGING_PUBLISHED` (the recorded absence - the only state a silent multi-pack can have). Input: ONE `ListingObservation` (one offer) + the explicit page-published structured packaging field value when a source carries one - the ONLY fields the extractor may read; the identifier fields (MPN / SKU) are examined ONLY to record that a packaging-like token was set aside (never packaging evidence); the opaque `raw_reference` is never read or parsed (AD-040); no price / availability / condition / seller / description / model output is an input (the examined-field vocabulary has exactly two members, neither a model claim; the cue provenance sources are exactly the frozen `LISTING_TITLE` / `PUBLISHED_STRUCTURED_FIELD` members, the other two vocabulary members rejected at construction). (2) The frozen cue table (schema v1; test-pinned): explicit packaging words only - single retail unit ("single unit" / "single-unit" / "1 unit" / "1-unit"), pack of N ("pack of N" / "N-pack" / "N pack"), tray / factory pack ("tray", "tray of N", "N-unit tray", "factory pack", "factory pack of N", "N-unit factory pack", "oem pack", "oem pack of N", "N-unit oem pack", "oem tray", "oem tray of N", "N-unit oem tray"), bundle ("bundle of N", "N-unit bundle", "bundle: contents", "bundle (contents)"). Specification quantities are NOT sales quantities: `4 TB` capacity, `2U` / `1U` chassis height, `Dual-Port`, `8-channel`, `PCIe 4.0 x4`, `1 DWPD`, and product revision numbers carry no packaging word and never match; a count must be canonical (1..99999, no leading zero, no decimal); a count attached to a capacity unit ("pack of 4TB" / "pack of 4TiB") is `CAPACITY_ATTACHED_QUANTITY`; bare `pack` / `bundle` words are `PACK_WITHOUT_COUNT` / `BUNDLE_WITHOUT_CONTENTS` (the §26.32 P6 shape); unbounded words (`kit`, `case`, `multipack`, `Packard`, `Packing`, glued `4pack`) are not cues at all. (3) The provenance contract: each cue records the examined field, the bounded provenance source, the full field value as published, the verbatim cue text with its span (verified as an exact substring - a cue cannot claim text its field never published), the kind, the published quantity where the phrase carries one (never salvaged from an ambiguous phrase), the disposition, and the bounded reason for ambiguous cues; the result is bound to the exact examined input by an `input_digest` (SHA-256 over the canonical named-3A-field document - `raw_reference` deliberately excluded) and self-verifies by a `result_digest` (SHA-256 over the canonical result minus the digest); deterministic (equal inputs -> byte-equal results); the constructor is the validator (every state / cue / established-unit inconsistency fails closed; an unknown schema version is never silently reinterpreted). (4) The fail-closed mapping onto the FROZEN channel (no contract change): `sales_unit_channel_from_extraction` re-verifies the presented result's integrity FIRST (a hand-forged or tampered result produces no channel - `SalesUnitExtractionIntegrityError`), then maps `OBSERVED_UNAMBIGUOUS` -> the frozen channel's `OBSERVED` state (established kind; published quantity where the phrase carries one; the PRIMARY established cue's exact published text as `raw_detail` - the structured-field cue when one is established, else the first title cue in span order; that cue's recorded source; the channel's own constructor re-validates) and EVERY other state -> the canonical `UNAVAILABLE` (the frozen channel has no ambiguous or contradicted state, and recording either side of a contradiction as `OBSERVED` would present one published claim as THE recorded unit - an unsafe workaround the schema refuses; the full cue record stays in the versioned result for audit, and the separately versioned firewall derivation over the mapped channel then yields UNPROVEN for absence / ambiguity / contradiction). A future versioned input schema may add explicit channel conflict states - a separately approval-gated decision, NOT made here. (5) Bounded scope: the frozen live input construction (S2-C-FU1) is byte- and behavior-unchanged (`build_candidate_commercial_evidence_v2` still hard-wires the explicit `UNAVAILABLE` state, test-pinned incl. over a title with a loud cue; `build_semantic_match_case_v2` still records it - the frozen live-UNAVAILABLE contract is NOT silently replaced); no live module (semantic / execution / runs / web / providers) references the extractor (AST-pinned; the FU3 lexical guard passes unchanged); no persistence (no model, no migration, no codec registration); no corpus label change (both committed corpus digests re-pinned: 1.0.0 `2c37ba08...0b549`, 1.1.0 `14396eae...8dcd`); no threshold / policy change; `V2_AUTHORITY_QUALIFIED` stays False in both pinned locations; no Machine Price / Reviewed Price change. The smallest separately gated integration (PROPOSED, not activated): when an explicit versioned compatibility decision approves it, a versioned successor of the live commercial evidence builder (the frozen 2.0 builder stays as-is for 2.0-bound records) records the mapped channel in the recorded V2 input - everything else in the case remains the frozen builder's; the offline gated shape is proven by the tests (`dataclasses.replace` of ONLY the channel over a real frozen-chain case; FU3 case-level derivation reads exactly that channel). (6) Tests: 101 NEW nodes in TWO NEW files, all offline (no network, no model call): `tests/research/test_sales_unit_extraction.py` (94) + `tests/research/test_sales_unit_extraction_recorded_pages.py` (7, over the REAL recorded listing fixtures through the real 3A extractor - the samsung / oempcworld / exxactcorp / directmacro pages publish no packaging evidence: capacity, chassis height, lane / channel counts, and "Dual-Port" are specification quantities, never sales quantities; the newegg / fusionww pages publish no observations and none is fabricated). The mandated adversarial matrix in full: silent multi-pack with exact MPN (recorded absence -> UNPROVEN; old-token replay unchanged vs the firewall's NEEDS_REVIEW cap - the §26.33 row 1 invariant over the extractor's channel); explicit pack-of-four (observed; CONTRADICTED vs the default single-unit target; PROVEN against a target-side pack of the same count); capacity mistaken for quantity (4 TB / 3.84TB / 960GB; "pack of 4TB" / "pack of 4TiB" / "pack of 3.84" / "pack of 04" / "pack of 100000" / "014-pack" -> ambiguous, never established); tray with unknown quantity (observed TRAY, quantity None, never invented - CONTRADICTED vs single target, UNPROVEN vs a tray target lacking the count); bundle with unknown contents (bare "bundle" -> ambiguous; "bundle: 2x RAM + 1x CPU" -> observed BUNDLE with the published contents verbatim in the cue); conflicting title and structured packaging (both sides recorded with provenance; the channel is the fail-closed UNAVAILABLE, never either side); product revision number mistaken for quantity (no cue); seller SKU with a quantity-like token ("4PACK-SSD-001" / "2-BUNDLE-001" / "FACTORY-PACK-9" -> recorded set-aside, never evidence); multiple offers with different units (one observation = one offer; independent results, distinct input digests, no cross-contamination); manufacturer vs retailer packaging (the tray / factory-pack forms are distinct kinds; a published "4-Pack / Tray of 10" is CONTRADICTED - different unit claims; consistent repetition "Tray of 10 / Factory Pack of 10" is observed); missing packaging (the recorded absence, never SINGLE_UNIT); forged or model-generated packaging evidence (no input member is a model claim - signature-pinned; a cue cannot carry a foreign / non-extractor provenance source; a cue cannot claim text its field never published; the `raw_reference` is never read and never bound to the digest; a tampered / hand-forged result fails self-verification and produces no channel; inconsistent forged results are un-constructible); historical Prompt 2.0 replay (the frozen live builder still records UNAVAILABLE over a loud title; the old token's derivation has no sales-unit input - passing one is contract misuse; both committed corpus artifacts and the frozen 2.0 / 1.0.0 + 2.1 / 1.1.0 bindings re-pinned by digest); and the FU3 PROVEN / UNPROVEN / CONTRADICTED interaction (every mapped channel through `sales_unit_authority_from_channel` and the tier derivation over MATCH + HIGH + STRONG, incl. the case-level recorded-input shape). Both false-positive resistance and preservation of valid observations are demonstrated. No test deleted, renamed, skipped, xfailed, deselected, ignored, or weakened; no existing test file changed; the Windows subprocess flake allowlist NOT expanded. Collection 7142 -> 7251 (+109 = 101 new-file nodes + 8 auto-expanded boundary scans for the new research file; node-level diff against the starting SHA: 0 removed / renamed). | P2 is the independent observability layer of the approved Option D firewall (§26.33): it converts the raw-cue reading (today model judgment - the recorded R1 / R2 residual, because the live channel is ALWAYS UNAVAILABLE) into RECORDED, deterministically extracted, provenance-labeled evidence, so the separately versioned firewall derivation and the absolute rule operate on published facts instead of absence. The pure extraction + validation layer is implemented FIRST (offline, over recorded fixtures) because the representation question - ambiguous / contradictory published cues have no state in the FROZEN channel schema - must be resolved by a versioned extraction schema + a fail-closed mapping (OBSERVED only for unambiguous; everything else the recorded UNAVAILABLE absence, never either side of a contradiction), not by an unsafe workaround on the frozen contract. The live integration stays separately gated: the frozen S2-C live-UNAVAILABLE behavior is not silently replaced, and activating the OBSERVED channel over live pages requires an explicit versioned compatibility decision (the 2.1-lineage input builder is the natural gate). | IMPLEMENTED / CORRECTED BY Q3-B5-P2-FU1 (SAFETY DEFECTS) / PENDING FINAL REVIEW (REVIEWED WITH TWO INDEPENDENT SAFETY DEFECTS - the same-kind ambiguous-cue subsumption and the bundle-count-as-identity exposure; both corrected in AD-082); RECORDS THE Q3-B4-FU2 (INDEPENDENTLY APPROVED / FROZEN) AND Q3-B5-P1 (INDEPENDENTLY APPROVED / FROZEN) APPROVALS AND THE Q3-B3-FU2 / Q3-B4 / Q3-B4-FU1 LINEAGE (the STATUS / PLAN documentation catch-up of audit finding F-3) |
| AD-080 | SEMANTIC-AUTHORITY-V2-Q3-B5-P1 prompt 2.1 versioned implementation (canonical spec §26.36): Bounded PROMPT-2.1-CONTRACT phase on the Q3-B4-FU2 endpoint (starting SHA `e53d28c54840d296457dc586105cd3d1d545d394`; baseline collection 7034), implementing the approved Q3-B3-FU2 design (AD-076, Revision 2; T1-T5). (1) NEW `product_intelligence/semantic/contract_v2_1.py` - the separately versioned 2.1 contract owner: `SEMANTIC_PROMPT_VERSION_V2_1 = "2.1"`; `V2_1_CONTRACT_BINDING = ("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")` composed from the research package's frozen exports (no literal token strings in the source; the authority axis is the separately versioned FU3 token per AD-Q3B4-5 - the approved correction of the design's §9.1 text); `SYSTEM_PROMPT_V2_1` (the approved draft's content: the identifier-resolution rules per substate, the IDENTITY RESOLUTION section, the DISTINCTIVE-ALIGNMENT TEST, the MISSING-CRITICAL ATTRIBUTES RULES, the INTERNAL CONTRADICTION RULE, the COMMERCIAL SALES-UNIT RULES incl. the WHAT-A-MATCH-ASSERTS price-comparability non-assertion, the ABSOLUTE RULE with the raw-cue evidence base, the SU-ENT block, and the one authorized addition tying MATCH_AUTHORIZED_IDENTIFIER_RELATION to an explicitly listed MANUFACTURER_RELATION_AUTHORITY); the 2.1 user-prompt renderer (the frozen 2.0 rendering + exactly the two approved annotation lines; fail-closed if either 2.0 anchor does not occur exactly once); construction guards (foreign version or foreign system-prompt body rejected). (2) The corpus 1.1.0 BINDING-ONLY RE-SEAL (`corpus_2_1.json` + `manifest_2_1.json`): 56/56 per-case documents byte-identical to 1.0.0 (zero differences; every per-case digest verified), `label_revisions` empty, exactly `{corpus_version, semantic_contract_binding, corpus_digest}` moved (digest `14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd`); the loader enforces the exact version<->binding seal (2.0 <-> 1.0.0, 2.1 <-> 1.1.0) and refuses every other combination. (3) The harness pin extensions: capture / direct-capture / live-capture / gates / report / cli accept exactly the two known production bindings; the PRODUCTION_ROUTE loader stays 2.0-only (it mirrors the live runtime, which executes the frozen 2.0 builder); the direct mode accepts exactly {2.0, 2.1} then enforces the corpus-bound prompt axis; unknown / cross-version / forged axes fail closed; the runner selects the prompt builder from the corpus's bound prompt axis (no CLI flag can override the prompt version) and records the REAL system-prompt digest of the bound version in the manifest; the committed 2.1 no-capture baseline reports for both pinned candidates (policy `null` - the DRAFT policy is scoped to corpus 1.0.0, decision POLICY_PENDING). (4) INVARIANCE: the frozen 2.0 contract (`contract_v2.py`, digest `c0cc98bdd6d357e81d4692218f18d354351fc2833267b3062b7cd74b18445a84`), the `research/` tree (incl. the FU3 module and its file-hash pin), corpus 1.0.0 + manifest + the DRAFT policy + the 2.0 no-capture baselines are byte-identical to the parent; `V2_AUTHORITY_QUALIFIED` stays False in both pinned locations; NO recapture, NO deployment, NO authority promotion, NO corpus label change, NO migration. Tests: 108 NEW nodes in four new files (`tests/semantic/test_contract_v2_1.py` 49; `tests/evaluation/semantic_v2/test_q3b5_p1_corpus_2_1.py` 20; `test_q3b5_p1_binding_replay.py` 20; `test_q3b5_p1_adversarial.py` 19) + strictly additive helper changes. Collection 7034 -> 7142 (+108; no auto-expanded scan - the only new production file sits in `semantic/`, which no per-file research boundary scan parameterizes over). | Prompt 2.1 is a NEW versioned contract (2.0 stays byte-frozen; the binding's prompt axis moves; the S2-C-FU1 versioning discipline - a version bump of an unshipped-line contract is not an amendment of the frozen 2.0). The Q3-B4 decision's AD-Q3B4-5 ordering (FU3 precedes the 2.1 registration) means the first 2.1 records carry the separately versioned FU3 token - the design's §9.1 text is corrected by that approved decision, and all other design content stands. The corpus 1.1.0 re-seal is binding-only (the design's Q5 / decision 8): the labels, the per-case documents, and the anti-manipulation seals are unchanged; the re-seal moves exactly the version, the binding, and the digest. | IMPLEMENTED / INDEPENDENTLY APPROVED / FROZEN (the independent audit `docs/PRODUCT_INTEL_Q3B5_P1_INDEPENDENT_AUDIT.md`, commit `4033f21`, is a PASS with no required corrections; findings F-1..F-6 recorded - F-3 (the STATUS/PLAN documentation lag) addressed by the Q3-B5-P2 update; F-4 (the DRAFT policy is inapplicable to 1.1.0 - Q3-C must include a policy-governance step) carried into the Q3-C scope) |
| AD-079 | SEMANTIC-AUTHORITY-V2-Q3-B4-FU2 sales-unit authority firewall correction (canonical spec §26.35): Bounded CONTRACT-CORRECTION phase on the reviewed Q3-B4-FU1 candidate (starting SHA `d70b137c4a95a5044fc421768ee8eab4bbb2325c`; baseline collection 7021), correcting the two defects found during independent review. CONTRACT CORRECTION ONLY: NO Prompt 2.1, NO V2 authority activation, NO pricing-consumer change, NO deployment, NO corpus label change, NO migration. The frozen S2-A module is byte-unchanged (the file-level digest pin passes); the old token's derivation, records, tests, and replays are unchanged (per-binding discipline); `V2_AUTHORITY_QUALIFIED` stays False in both pinned locations. BLOCKER 1 - commercial-unit equivalence requires the COMPLETE unit: the reviewed candidate returned PROVEN_EQUIVALENT for matching TRAY_OR_FACTORY_PACK / BUNDLE forms even when the material commercial quantity was unknown on one or both sides. Corrected contract (the FU3-token derivation only): SINGLE_UNIT - the single retail unit IS the bounded value (no quantity field exists; none is material) -> PROVEN_EQUIVALENT against the default / explicit single-unit target, CONTRADICTED against an established pack / tray / bundle target; PACK_QUANTITY - both sides always publish the count (constructors require it) -> PROVEN only with the same established count, else CONTRADICTED; TRAY / BUNDLE - the count is MATERIAL and matching form alone NEVER establishes equivalence: mismatching / default target form -> CONTRADICTED; matching form with the count published on BOTH sides -> equal counts PROVEN_EQUIVALENT (the independently verified, bounded equivalence fact explicitly establishes the complete commercial unit), unequal published counts CONTRADICTED, the count missing on EITHER side UNPROVEN (quantity material and unverified); UNAVAILABLE -> UNPROVEN for every target-side shape. Never inferred: no quantity is derived from a model response, title similarity, price, or missing evidence. BLOCKER 2 - CONTRADICTED fails closed independently of the model: the reviewed candidate let a recorded, independently derived sales-unit contradiction yield the automatic pricing-eligible tier (AI_ASSISTED_COMPARABLE) whenever the model returned MATCH (e.g. MATCH + HIGH + STRONG + clean, including the empty conflict-class set). Corrected by the new separately versioned restrict-only rule `AuthorityRuleV2FU3.CEILING_SALES_UNIT_CONTRADICTED`: a would-be AI_ASSISTED_COMPARABLE with a CONTRADICTED unit is capped at NEEDS_REVIEW. Enforced invariant: `SalesUnitAuthorityV2.CONTRADICTED` -> never `AI_ASSISTED_COMPARABLE` - for MATCH + HIGH + STRONG, any identifier substate, reviewed manufacturer relationship authority, any model confidence, and any model-provided conflict classes (including the empty set). The rule never lifts, never touches MACHINE_VERIFIED, never fires on an already-more-restrictive tier (no redundant rule), never fabricates a model conflict class (the frozen HARD_CONFLICT supersession runs only on the MODEL's reported ALWAYS_HARD classes and stays last), and is mutually exclusive with the UNPROVEN-only ceiling (`CEILING_SALES_UNIT_NOT_PROVEN` is UNPROVEN-only; the two firewall rules are mutually exclusive). The frozen human-overlay precedence (HARD_CONFLICT > HUMAN_CONFIRMED > AI) is unchanged (an explicit human CONFIRMED produces the HUMAN_CONFIRMED tier - outside the invariant; explicit, run-scoped, persisted, auditable). The invariant is also enforced at construction of `AuthorityDecisionV2FU3` (AI_ASSISTED_COMPARABLE with a CONTRADICTED unit is un-constructible; the contradiction rule may only appear with a CONTRADICTED unit on a NEEDS_REVIEW tier); the import-time rule-vocabulary self-check pins the frozen set + exactly the two restrict-only rules; `frozen_fired_rules` excludes both FU3-only rules. Tests: 13 NEW mandated adversarial nodes in `tests/research/test_semantic_authority_v2_fu3.py` (adversarial cases 1-12 of the briefing incl. tray-vs-tray and bundle-vs-bundle both unknown, one-side-known, equal-verified, different-verified, UNAVAILABLE, CONTRADICTED + MATCH/HIGH/STRONG/clean, + reviewed manufacturer relation, + human CONFIRMED (precedence preserved both ways), UNPROVEN + human CONFIRMED, FU2 token replay unchanged, live/pricing disconnection) - SEVEN of the 13 FAIL against the pre-correction module (defect demonstrated); existing tests corrected ONLY where they asserted the reviewed defective contract (3 assertions in the tray/bundle node PROVEN->UNPROVEN; the contradiction-ceiling node now asserts the capped NEEDS_REVIEW + the new rule + no fabricated HARD_CONFLICT supersession; the restrict-only exhaustion extended 3072 -> 3840 combinations + a BUNDLE channel; the FU3 lexical guard gains the new rule token - strengthened); one test RENAMED with its pin updated to the corrected contract (`test_the_rule_vocabulary_is_the_frozen_set_plus_exactly_one` -> `..._plus_exactly_two_restrict_only_rules`; authorization: the briefing directs the additional FU3-only rule). No test deleted, skipped, xfailed, deselected, or ignored; the packaging-conflict tests and all old-token invariance pins are unchanged and pass. Collection 7021 -> 7034 (+13). | Independent review of the Q3-B4-FU1 candidate found two defects in the corrected contract itself: (1) matching TRAY / BUNDLE forms with the material quantity unverified would derive PROVEN_EQUIVALENT from form alone - a silent assumption the firewall exists to eliminate (a 20-unit tray is not a 10-unit tray; the complete commercial unit must be recorded on both sides); (2) a recorded, independently derived contradiction could still auto-price whenever the model returned MATCH (the derivation ceiling was UNPROVEN-only) - the section 4.1 invariant must hold for CONTRADICTED units as well, WITHOUT fabricating a model conflict class (the frozen supersession semantics are unchanged) and without touching the human overlay (HUMAN_CONFIRMED remains the explicit, auditable path above the rule). Both corrections are restrict-only and isolated behind the separately versioned FU3 token. | IMPLEMENTED / INDEPENDENTLY APPROVED / FROZEN (approval recorded by the Q3-B5-P1 and Q3-B5-P2 operator briefings and the STATUS update of record; the Q3-B5-P1 binding and the Q3-B5-P2 extraction layer execute exactly against the corrected contract) |
| AD-078 | SEMANTIC-AUTHORITY-V2-Q3-B4-FU1 contract firewall foundation (canonical spec §26.34): Bounded CONTRACT-ONLY phase on the Q3-B4 decision (starting SHA `4b2ed6c5ef368dd75b8ae2f86fc1e1ae58c21550`; baseline collection 6928). REVIEWED with two independent blockers, both corrected in Q3-B4-FU2 (AD-079); APPROVED as corrected / FROZEN. NEW `product_intelligence/research/semantic_authority_fu3.py` + the research package export surface (strictly additive): the separately versioned authority contract token `SEMANTIC_AUTHORITY_V2_S2A_FU3` behind which live ONLY: (1) `IdentityResolutionBoundV2` (PART_NUMBER / FAMILY_DESCRIPTION / DESCRIPTION / NONE) with the frozen 14-row bound table over the recorded deterministic state + reviewed provenances (the model never sets it; the table is import-self-checked for completeness; unknown combinations fail closed; U1 refined by the recorded COMPATIBILITY_WORDING overlay; U5 refined by reviewed manufacturer relation authority only - customer retrieval confers zero bound authority); (2) `SalesUnitAuthorityV2` (PROVEN_EQUIVALENT / UNPROVEN / CONTRADICTED) derived from the RECORDED candidate sales-unit channel (the explicit S2-C-FU1 state with its published provenance) + the optional explicit target-side unit evidence (`TargetSalesUnitEvidenceV2`, bounded provenance classes - no member a model claim; the default target commercial unit is the single unit of the requested part; fail-closed UNPROVEN default - a recorded absence never becomes proven equivalence); (3) the restrict-only `CEILING_SALES_UNIT_NOT_PROVEN` rule on the AUTOMATIC tier (fires only on AI_ASSISTED_COMPARABLE + UNPROVEN; never lifts; never touches MACHINE_VERIFIED; HARD_CONFLICT supersession stays last; the human overlay precedence HARD_CONFLICT > HUMAN_CONFIRMED > AI is unchanged - a human may confirm a firewall-capped candidate, explicit / run-scoped / persisted / auditable); (4) per-binding dispatch (`derive_authority_tier_for_contract`): the old token `SEMANTIC_AUTHORITY_V2_S2A_FU2` replays through the UNCHANGED frozen derivation (byte-identical agreement; the old contract has no sales-unit input and passing one under it is contract misuse - fails closed); unknown / unrecognized tokens fail closed (`UnknownAuthorityContractTokenError`). The frozen S2-A module is byte- and behavior-unchanged (file-level digest pin: `78301d308e0a5e748c2a22cd8785c673b7c2230b54cc60f4714ee2da6b74d8a5`); nothing live references the new token (import-scanned: the V2 record type still pins the old token, the V2 adapter still supports exactly the old binding, `V2_AUTHORITY_QUALIFIED` stays False); no production record can carry the FU3 token, so no FU3 tier can reach any consumer. Tests: 85 NEW nodes in `tests/research/test_semantic_authority_v2_fu3.py` (old-token invariance; new token + fail-closed; the bound table; the unit derivation; the restrict-only ceiling incl. the section 4.1 invariant row 11; reachability isolation). Collection 6928 -> 7021 (+93 = 85 new-file nodes + 8 auto-expanded boundary scans for the new research file). | The Q3-B4 decision (AD-077) selected Option B for Task A and Option D (derivation layer) for Task B; the foundation phase implements the separately versioned contract with the S2-A-FU1 precedent (new token, per-binding dispatch, old-token invariance pins) so the post-freeze amendment is isolated and replayable: historical V1 and Prompt 2.0 records derive under their original binding byte-identically, while the new token carries the bound + unit authority + restrict-only ceiling as derived audit snapshots. CONTRACT ONLY: no wiring, no deployment - production behavior is identical to the starting SHA because no live path references the token. | IMPLEMENTED / APPROVED (as corrected by Q3-B4-FU2) / FROZEN; REVIEWED WITH TWO INDEPENDENT BLOCKERS (both corrected in AD-079) |
| AD-077 | SEMANTIC-AUTHORITY-V2-Q3-B4 semantic MATCH authority boundary decision (canonical spec §26.33): CONTRACT DESIGN ONLY on the Q3-B3-FU2 endpoint (starting SHA `3e6d326d3f7d36ef377a0f9f78899ca68b6e3aa6`; baseline collection 6928), committed as `docs/PRODUCT_INTEL_SEMANTIC_V2_Q3B4_AUTHORITY_BOUNDARY_DECISION.md`. Resolves, as a bounded decision proposal, the two remaining Prompt 2.1 blockers. Task A (executable MATCH semantics): DEFECT-1 (the frozen derivation consumes only decision / confidence / conflict classes, so the within-MATCH identity resolutions are unenforceable downstream; the recorded COMPATIBILITY_WORDING overlay is consumed by no derivation) - Option B selected: the independently derived `IdentityResolutionBoundV2` (PART_NUMBER / FAMILY_DESCRIPTION / DESCRIPTION / NONE; the exact 14-row table over the recorded deterministic state + reviewed provenances; the model never sets it; customer retrieval confers zero bound authority) at the SEPARATELY VERSIONED S2-A-FU3 boundary, with Option A's single-advisory-MATCH discipline; Option C rejected with its recorded conflicts. Task B (the structural sales-unit blindness of the frozen derivation): DEFECT-2 (the section 4.1 invariant - a fully qualified semantic MATCH must never auto-price on an unproven or contradicted commercial sales unit - is unsatisfied by the frozen contract, where U1 / U4 / U2E MATCH + HIGH + STRONG + clean derives AI_ASSISTED_COMPARABLE with no sales-unit input) - Option D selected: the combined firewall: (1) the separately versioned authority contract token `SEMANTIC_AUTHORITY_V2_S2A_FU3` with `SalesUnitAuthorityV2` (PROVEN_EQUIVALENT / UNPROVEN / CONTRADICTED; derived from the RECORDED candidate sales-unit channel + the optional explicit target-side evidence; fail-closed UNPROVEN default; default target = the single unit of the requested part) and the restrict-only `CEILING_SALES_UNIT_NOT_PROVEN` automatic-tier ceiling; (2) the MANDATORY atomic fail-closed consumer guard at the first V2 pricing wiring (PROVEN_EQUIVALENT or a recorded human CONFIRMED overlay or excluded with a recorded reason); (3) P2 packaging extraction as the independent observability phase (shrinks the UNPROVEN population; the silent residual stays a live-audit watch item + the structural firewall, never a corpus label by construction). DEFECT-3 (stale "six bounded keys" documentation) recorded. The six decisions AD-Q3B4-1..6: the defect record; Task A Option B; Task B Option D; the RATIFICATION of the exact AD-066 conflict (under the NEW token only, the S2-A-FU1 / FU2 auto-authority behaviors become conditional on PROVEN_EQUIVALENT; the old token's semantics, records, tests, and replays are byte- and behavior-unchanged); the binding/ordering decision (FU3 before the 2.1 production binding registration - first 2.1 records carry `("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")`); and the Q3-C conditioning (the qualification decision is conditioned on the FU3 disposition). Ordering constraints: the consumer guard ships atomically with the first V2 pricing consumer; Q3-C is conditioned on the FU3 disposition; P3's production effect is conditioned on the firewall (or at minimum the guard); P2 is independent and may land at any time. | The customer complaint lineage (S2-C's motivation) resolves DETERMINISTIC_UNCERTAIN candidates with semantic MATCH - but the frozen S2-A contract makes a fully qualified MATCH auto-price with no enforceable identity-resolution distinction (DEFECT-1) and no sales-unit input at all (DEFECT-2): the silent multi-pack with an exact MPN (the A9 shape) is the composition where the exposure is structural. A decision document (not an implementation) was required first: the amendment is post-freeze, so it must be separately versioned (a new token, per-binding replay, old-token invariance), the ratification of the exact AD-066 conflict must be an explicit approval (never a silent change), and the firewall must be combined (derivation ceiling + consumer guard + extraction) so the invariant holds structurally at two independent layers with the population-shrinking observability phase independent. | IMPLEMENTED / APPROVED (decision document of record; its six decisions ratified by the subsequent separately approved phases that execute exactly per them - Q3-B4-FU1 / Q3-B4-FU2 (the FU3 contract) and Q3-B5-P1 (the 2.1 binding under the FU3 token, verified by the independent audit)) |
| AD-076 | SEMANTIC-AUTHORITY-V2-Q3-B3-FU2 prompt 2.1 design: identity sufficiency and sales-unit safety correction (canonical spec §26.32): DESIGN-ONLY correction of the Prompt 2.1 design on the Q3-B-FU1 endpoint (starting SHA `12f5bed109470af483aab135434ff1ca5071a141`; baseline collection 6928), committed as `docs/PRODUCT_INTEL_SEMANTIC_V2_PROMPT_2_1_DESIGN_Q3B3_FU2.md` (Revision 2; the earlier revisions remain untracked session documents). NO implementation, NO live capture, NO deployment, NO authority promotion, NO corpus label change, NO model call. Blocker A - product identity vs specification alignment: the six evidence classes and the IDENTITY RESOLUTION vocabulary (part-number / family+description / description) become explicit contract language; a G2/G3 MATCH asserts equivalence at the STATED resolution and never part-number identity or unique product identification (alignment is not uniqueness); the eleven-case audit shows 11/11 expected-MATCH labels SUPPORTABLE at the stated resolution (zero corpus-contract conflicts; no label moved; the 7500 family prefix grounds family membership, not the specific variant). Blocker B - sales-unit unknown and future authority: the six-way separation (physical identity / sales-unit equivalence / price comparability / semantic decision / derived tier / actual pricing eligibility); the sales-unit outcome table P1-P6 (known/equal; known/different -> the absolute rule NO_MATCH + PACKAGING_QUANTITY / BUNDLE; unavailable non-critical; unavailable critical/entangled U5 -> UNCERTAIN with MATCH blocked; ambiguous raw cue -> UNCERTAIN naming PACKAGING_QUANTITY / BUNDLE, never MATCH or NO_MATCH on the cue alone); the UNPROVEN sales-unit non-criticality rule; the raw-cue evidence base for the absolute rule (required because the live channel is ALWAYS UNAVAILABLE - the recorded R1 / R2 residual); and the determination that extraction (P2) is the independent observability phase that grounds P2 / P6 deterministically. The 2.1 output schema stays frozen at 7 keys. | The Q3-B live capture (0 false MATCH, 0 MATCH, recall 0/11) plus the corpus audit exposed the two remaining Prompt 2.1 blockers: (A) the frozen 7-key response represents all identity resolutions under one MATCH value with no stated resolution, so downstream enforcement (and the labels' own supportability) needs the resolution vocabulary in the contract; (B) the live channel is always UNAVAILABLE, so the absolute rule's live grounding is raw-cue model judgment until extraction lands - the design must make the raw-cue reading, the non-criticality rule, and the ambiguous-cue shape explicit rather than leave them to model discretion. Both are design-level corrections on the unshipped 2.1 candidate; 2.0 stays byte-frozen. | IMPLEMENTED / APPROVED (design of record; implemented exactly by Q3-B5-P1 per the independent audit, which names this revision the approved design) |
| AD-075 | SEMANTIC-AUTHORITY-V2-Q3-B-FU1 live-capture security and abort-safety correction (canonical spec §26.31): bounded LIVE-RUNNER corrective follow-up on the reviewed Q3-B candidate (AD-074), on the authoritative starting SHA `eee688e15085dafa7788eb17ac87ceec9732894f` (Q3-B endpoint; baseline collection 6912). Q3-B is recorded as REVIEWED / NOT APPROVED / NOT FROZEN; the two review blockers are corrected here. This is a CODE-CORRECTION AND TEST-VALIDATION phase: NO live recapture, NO deployment, NO change to the frozen Semantic V2 contract, the corpus, the labels, the DRAFT policy, or `V2_AUTHORITY_QUALIFIED` (remains False), and NO change to the frozen direct-capture schema v1 (the capture document is unchanged; the runner manifest sidecar - evidence only, never read by the evaluator - gains exactly one additive top-level key). DELIVERED (all in `product_intelligence/evaluation/semantic_v2/live_capture.py` + one new test file): (1) BLOCKER 1 - UNSAFE EXCEPTION DISCLOSURE - the CLI previously caught arbitrary `Exception` and printed its raw string (provider URLs, request details, or credentials could leak into operator-visible output), and `_interpret_outcome` embedded the transport-provided `error_type` value into raised exceptions. Corrected: `main()` now handles the approved bounded error types explicitly (`LiveCaptureConfigError` / `LiveCaptureError` / `CorpusError` / `DirectCaptureError` -> their bounded messages, exit 2; bounded run-level abort -> exit 1; success / dry run -> 0) and ANY other exception -> the fixed, non-sensitive `UNEXPECTED_RUNNER_FAILURE` message (module constant; raw text / type / traceback never printed), exit 3; unexpected exceptions propagate out of the run UNCONVERTED (never a bounded status, never a success, no capture document). Out-of-vocabulary transport evidence (an unrecognized string code, or a non-string classification) no longer raises with the value embedded: it is a bounded run-level ABORT recorded ONLY as the new `LIVE_UNRECOGNIZED_TRANSPORT_CODE` marker (deliberately outside the four frozen policy buckets, which stay exactly the frozen vocabulary; manifest-only, no document record - the frozen schema cannot represent it; the transport value is never echoed). Bounded config / transport errors stop echoing operator-supplied values (rejected provider/model and run_id text are not echoed; the unknown-provider name is not echoed; `TypeError` from config validation becomes a bounded `LiveCaptureConfigError`; the transport-factory conversion retains no exception chain). (2) BLOCKER 2 - CONCURRENCY / RUN-LEVEL ABORT - the previous concurrent runner submitted ALL eligible cases to the `ThreadPoolExecutor` before consuming results, so an abort-class failure could be observed only after other requests had already started. Corrected: a strict dispatch-stop bounded dispatcher - at most `max_concurrency` in flight; a new case is submitted ONLY while no abort has been observed; on abort, submitted-but-not-started work is CANCELLED (never called, never fabricated into a response) and already in-flight work is collected to completion with its REAL outcome preserved verbatim (executions + manifest attempt evidence + in-vocabulary document record); the manifest now distinguishes EVERY eligible case through the additive `dispatch_states` key (`completed` / `cancelled` / `never_attempted`); in-flight cases are always collected before the manifest is written, so no uncollected state survives; already-attempted evidence is never silently omitted (an out-of-vocabulary abort writes the manifest instead of raising with no artifact); sequential mode is unchanged (an observed abort stops the very next dispatch; `cancelled` cannot occur there). (3) EVIDENCE INTEGRITY - the existing real primary capture (`q3b-20261009T010312Z-amax`) and its manifest are preserved byte-for-byte (hash-verified; the directory stays gitignore-protected and untracked); its observed result stands unchanged (43/43 status OK; 0 false MATCH; 0 MATCH predictions; MATCH recall 0/11; DRAFT policy; no model qualified); the fallback is still not captured; no ground-truth label, threshold, prompt, or expected decision is changed. (4) TESTS - 16 NEW nodes in NEW `tests/evaluation/semantic_v2/test_q3b_fu1_live_capture_safety.py` (every model call is a scripted, recording test double; no live network call anywhere): adversarial exception redaction (synthetic API key + bearer token + URL with credentials + request secret in an unexpected exception message -> the CLI emits exactly the fixed non-sensitive message, exit 3, no artifact, and none of the values appear in stdout / stderr / any artifact; an unexpected transport exception propagates unconverted with identical identity, one call, no artifact; an out-of-vocabulary code with a secret payload and a non-string classification both abort with the bounded marker - not retried, no echo, manifest-only; bounded config errors do not echo operator input, incl. the transport-factory path with no retained cause chain; the CLI bounded paths keep exit 2 with bounded messages - unpinned route, missing corpus, artifact collision); strict dispatch-stop on REAL worker threads (barrier + event synchronization, no timing-dependent sleeps: the abort case returns while the other dispatched case is still in flight; the in-flight outcome is preserved verbatim; nothing beyond the boundary is dispatched - any further call fails loudly; the concurrency bound holds; the tail is distinguished in the manifest; the capture replays fail-closed, never QUALIFIED); deterministic cancellation / preservation via a driven bounded-executor stand-in (REAL `concurrent.futures.Future` objects and the production `wait` / `cancel` semantics; tasks start and finish only when the test says so): a submitted-but-not-started case is cancelled - never called, never fabricated, distinguished from the `never_attempted` tail, with the dispatcher proven to submit EXACTLY the first batch (strict dispatch-stop); an already-running case is collected with its real outcome while the abort is observed; an out-of-vocabulary code stops the concurrent dispatch the same way; a sequential abort marks the tail `never_attempted`; a completed concurrent run marks all 43 `completed`; the manifest shape is pinned exactly (the Q3-B key set + the single new key; the per-case attempt-evidence key set unchanged; the dispatch vocabulary bounded to the three states). The two previously modified Q3-A guards are reviewed and remain intact against the corrected runner (the offline names-no-AI-surface pin and the direct-model single-lazy-import AST pin). No test deleted/renamed/skipped/xfailed/deselected/ignored/weakened; no file decreased; the Windows subprocess flake allowlist NOT expanded. Collection 6912 -> 6928 (+16 = new-file nodes; no auto-expanded parameterized scans - no new production file). (5) BOUNDARY - the frozen prompt / parser / contract / corpus / labels / DRAFT policy are byte-untouched; the Q3-A evaluation->research exact allowlist remains EXACTLY THE SAME SIX FILES (the runner stays research-independent with its single lazy transport import); no production pricing authority; no migration. NO DEPLOYMENT. NO LIVE RECAPTURE. | Q3-B review identified two independent live-runner defects: (a) the CLI printed raw arbitrary-exception messages (provider URLs, request details, or credentials could leak into operator-visible output) and the outcome interpreter embedded transport-provided error values into raised exceptions; (b) the concurrent path submitted every case before observing any result, so the documented run-level abort boundary ("no further case is sent") was not actually enforced for already-queued work, and the evidence could not distinguish cancelled from never-attempted cases. Both are safety/correctness defects in the benchmark-only runner, not in the frozen contract: the correction makes the runner's exception-to-output boundary explicit and non-sensitive (bounded diagnostics stay; raw text never prints) and makes the run-level abort boundary strict and observable in the evidence (dispatch stops, pending work is cancelled and never fabricated, in-flight work is preserved, the manifest distinguishes every case). Correctness is deliberately preferred over parallel speed: the dispatcher is a simple bounded loop, and the proofs are deterministic (synchronization primitives, no timing-dependent sleeps). | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-B-FU1); RECORDS THE Q3-B REVIEW STATE (REVIEWED / NOT APPROVED / NOT FROZEN; the two blockers are corrected by FU1 - the frozen Semantic V2 production contract, the corpus, the DRAFT policy, and V2_AUTHORITY_QUALIFIED = False are all unchanged) |
| AD-074 | SEMANTIC-AUTHORITY-V2-Q3-B controlled live direct-model capture (canonical spec §26.30): bounded LIVE-QUALIFICATION-EVIDENCE phase on the authoritative starting SHA `517ef25c7ce83bba364234dda46270b147c0c053` (Q3-A-FU1 endpoint; baseline collection 6828). Q3-A and Q3-A-FU1 are recorded as APPROVED / FROZEN per the Q3-B operator briefing, so the frozen DIRECT_MODEL_QUALIFICATION capture schema (AD-073) and its independent offline evaluator / report path are the contract this phase executes against. THIS PHASE COLLECTS EVIDENCE ONLY: it grants no qualification, no pricing authority, and no human-review authority; the qualification policy stays DRAFT; V2_AUTHORITY_QUALIFIED stays False; the decision stays POLICY_PENDING (at best). NO frozen production artifact changed (prompt 2.0, input / output schema, reason codes, eligibility, authority matrix, persistence adapter, runtime route, corpus labels, DRAFT policy byte-untouched; corpus digest unchanged `2c37ba08...0b549`; no migration; no deployment). DELIVERED: (1) SEPARATE BENCHMARK-ONLY LIVE CAPTURE RUNNER - NEW `product_intelligence/evaluation/semantic_v2/live_capture.py` (research-independent: the frozen route / contract pins are re-imported from the allowlisted capture.py / direct_capture.py; the Q3-A evaluation->research exact-allowlist remains EXACTLY THE SAME SIX FILES): one run targets EXACTLY ONE frozen pinned identity (amax/qwen3.8-27b or vllm-262k/Qwen3.6-27B-262K - unknown / mixed / whitespace identities fail closed), executes ALL 43 eligible semantic cases (the 13 CONTRACT_NEGATIVE cases are never rendered into a prompt, never sent, never recorded), and writes the approved Q3-A-FU1 DIRECT_MODEL_QUALIFICATION capture document (unchanged schema v1 - self-verified through load_direct_capture / verify_direct_capture_against_corpus after writing) + a runner manifest sidecar (run identity, fixed retry policy, bounded per-case attempt evidence, per-case prompt digests, REAL system-prompt digest, git HEAD, key presence as a bare bool; evidence only - the evaluator never reads it). It reuses, never recreates: the frozen production V2 prompt builder (semantic.contract_v2.build_semantic_prompt_v2 over the REAL typed corpus case), the frozen production V2 parser composition (evaluator.classify_raw_response = parse_semantic_response_v2 + validate_semantic_response_v2, identity-first then parse then validate - the production runtime boundary discipline), and the approved provider transport / configuration mechanism (semantic.transport.get_openai_transport_for_provider, imported LAZILY inside transport construction only - module import loads no network client; no os.environ read outside the transport adapter). No production orchestration is imported or invoked (no execution / runs / web / providers / framework surface; AST + module-state proven); no general-purpose autonomous agent. (2) BOUNDED ENVELOPE - request timeout bounded (default 300.0 s, hard bound 3600.0 s - mirrors of the frozen runtime bounds, drift-pinned; non-finite / non-positive / out-of-bounds fail closed) and reaches the transport; concurrency bounded (default 1, hard bound 4, recorded; records stay in corpus order under concurrency); generation parameters are the frozen pins (temperature exact float 0.0, max_tokens 32768 - NOT caller-configurable, drift-pinned to production); the transport classification table is a drift-pinned mirror of the frozen V2 runtime's. (3) FIXED RETRY POLICY (documented in the module + every manifest; no retry decision ever reads the label) - retryable (no model output, transient transport condition, identical request, at most max_attempts=3 total): TIMEOUT / DNS_ERROR / TLS_ERROR / CONNECTION_ERROR / RATE_LIMITED / PROVIDER_UNAVAILABLE; final after exactly one call (never retried, never cherry-picked): OK / HTTP_ERROR / EMPTY_RESPONSE / MALFORMED_JSON / SCHEMA_INVALID / INVALID_RESPONSE / MODEL_IDENTITY_MISMATCH; run-level abort after recording the attempted case: AUTHENTICATION_FAILED / MODEL_NOT_FOUND / INVALID_REQUEST_CONFIGURATION / UNSUPPORTED_PARAMETER / unrecognized transport code (no document for out-of-vocabulary evidence - manifest only); CASE_REJECTED stays CASE-LOCAL (run continues; manifest-documented; no document record; replays NOT_CAPTURED - never a pass). (4) CREDENTIALS / SAFETY - no key, base URL, Authorization header, or credential value is hardcoded, printed, or written to any artifact (proven by sentinel-value tests); an unconfigured provider fails closed BEFORE any network call (bounded error, no artifact); the frozen Semantic V2 runtime is unmodified. (5) OFFLINE REPLAY - each model's document replays through the UNCHANGED evaluate_direct_for_model + gates + policy + decide + build_direct_report / verify_direct_report path (`evaluate-direct` CLI): separate reports per model with coverage / valid-response rate / MATCH precision-recall / false-MATCH case ids / HARD_CONFLICT + packaging + accessory + near-miss errors / ambiguous behavior / runtime failures / per-category + per-substate metrics / the eight safety gates / DRAFT policy / decision (POLICY_PENDING at best). (6) EVIDENCE INTEGRITY - artifacts stored separately from the corpus labels (runner-managed directory, gitignore-protected, never committed alongside labels); expected labels never modified from model responses; reports bound to corpus digest + REAL system-prompt digest + contract version + provider/model + capture run id + evaluation timestamp; append-only artifacts (existing paths are never overwritten); a missing or incomplete capture never becomes PASS. (7) CLI - `python -m product_intelligence.evaluation.semantic_v2.live_capture capture` (--provider/--model validated against the frozen pins; --dry-run = full offline preflight, no transport, no call, no artifact); the offline `cli.py` is unchanged. (8) TESTS - 80 NEW nodes in NEW `tests/evaluation/semantic_v2/test_q3b_live_capture.py` (every model call is a scripted, recording test double; the full pipeline re-proven under a blocked socket): exact model pinning; frozen prompt fidelity; transport boundary (lazy import + approved mechanism + unconfigured fail-closed + no own env read); no credential leakage; timeout handling; bounded retry; no semantic-error retries; no best-of-N; no contract-negative model calls; complete eligible-case traversal; failure preservation; independent model capture; capture schema validation; offline replay fidelity; no production execution imports; no authority promotion; no pricing contamination; no network calls during ordinary unit tests; bounded concurrency. The Q3-A / Q3-A-FU1 guards are STRENGTHENED in place (strictly additive): the offline names-no-AI-surface guard now pins live_capture.py as the ONE module that may reference the live transport surface; the direct-model AST guard pins its transport reference as exactly ONE lazy function-level import of the approved factory (module-level transport import impossible; the production runtime module still forbidden). No test deleted/renamed/skipped/xfailed/deselected/ignored/weakened; no file decreased; the Windows subprocess flake allowlist NOT expanded. Collection 6828 -> 6912 (+84 = 80 new-file nodes + 4 auto-expanded parameterized scans for live_capture.py [vendor-token +1, stdlib-imports +1, web inner-layer +1, providers INNER_ROOTS +1]). (9) LIVE EXECUTION (this session, per the operator briefing) - the primary (amax/qwen3.8-27b) live capture was executed on the configured endpoint under the fixed policy; the fallback (vllm-262k/Qwen3.6-27B-262K) endpoint is NOT configured in this environment and the runner failed closed at preflight with the bounded PROVIDER_NOT_CONFIGURED classification (no network call, no artifact) - its live capture is deferred to the session where the endpoint is available; the session evidence (coverage, retries, replay reports) is recorded in the STATUS Q3-B section. | Q3-A-FU1 (AD-073) built the capture schema + offline evaluator and explicitly deferred the controlled live runner to Q3-B. Q3-B is that deferred runner: it must collect REAL per-model evidence on the exact frozen prompt / corpus / contract with a FIXED, documented, bounded retry policy and a lazy reuse of the approved transport - while provably touching no production orchestration, no authority, no pricing, no labels, and no secrets. The runner is benchmark-only by construction (one pinned model per run, no routing, no manufactured failures), and the evidence stays fail-closed: an incomplete capture or a DRAFT policy can never become a qualification. | IMPLEMENTED / PENDING FINAL REVIEW (PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-Q3-B); RECORDS THE Q3-A + Q3-A-FU1 APPROVAL (APPROVED / FROZEN per the Q3-B operator briefing; the frozen Semantic V2 production contract, the corpus, the DRAFT policy, and V2_AUTHORITY_QUALIFIED = False are all unchanged) |

## 26. Customer Quote Research Expansion — 4D Phase Architecture

**Status: IMPLEMENTED / APPROVED / FROZEN / COMPLETE**

4D-PRE — APPROVED / FROZEN (Preferred Source Feasibility Audit, evidence only)
4D-A — APPROVED / FROZEN (Source Acquisition Optimization)
4D-B — APPROVED / FROZEN (Internal Vendor Commercial Evidence)
     Frozen SHA: c74c90b0590d1c393419d94a1c107bfe93f7143c
     Frozen baseline: 4299 collected
4D-C-A — APPROVED / FROZEN (ECB FX + Compact Quote Projection Foundation)
     Frozen SHA: 059ade96ff2141684b973e576adcc91a10094707
     Frozen baseline: 4582 collected
4D-C-SEC — APPROVED / FROZEN (Vendor Commercial Price Access Gate)
     Frozen SHA: 75bfbe3d1b4a8abc12d655cc903298f08e06a8f0
     Frozen baseline: 4693 collected
4D-C — APPROVED / FROZEN (Compact Quote Summary — browser rendering)
     Frozen SHA: 4592b8966b703dfd6a72c3067d7b191314ff2968
     Frozen baseline: 4766 collected
4D-D-PRE1 — APPROVED / FROZEN (early feasibility review; binding conclusion
     at the time: NO CURRENT 4D-D ELIGIBILITY AUTHORITY EXISTS)
4D-D-PRE2 — APPROVED / FROZEN (Micron official authority evidence capture;
     evidence SHA 1cb65a3d6002006af9e1c77906a6de6b5a3fd42c)
4D-D — APPROVED / FROZEN (Micron Packaging Alias Retrieval, incl. 4D-D-FU1;
     v1 scope: Micron 7500 SSD ONLY)
     Frozen SHA: 065320180c17b89c7460164326a0c9f49e01fe3b
     Frozen baseline: 5097 collected
     Final acceptance: 5097 passed, 0 failed, 0 skipped, 0 xfailed,
     0 deselected (+ 39 subtests passed)

Note: 4D-C security gate (trusted network/VPN access control) is resolved by
the frozen 4D-C-SEC REMOTE_ADDR-only access policy. Report UUID is not access
control.

The complete 4D phase is closed. PRODUCT-INTEL.PILOT-RELEASE-2 — 4D
Customer Requirement Deployment & UAT — is DEPLOYED / ACCEPTED: the
already-frozen 4D customer requirements are deployed to the internal
production/pilot Windows server (deployed runtime SHA
065320180c17b89c7460164326a0c9f49e01fe3b — the independently reviewed
and frozen PRODUCT-INTEL.4D-D-FU1 runtime SHA; deployment is Git-managed
and exact-approved-SHA based), migrations through
0010_research_micron_alias_snapshot are deployed, and the production
smoke test passed on 2026-09-23. It was a deployment/UAT phase, not a
feature-development phase. The later commits c6ad6ae and 7ff0ab7 are
docs-only project-state closures; production does not need to move
merely to obtain those documentation edits, and 7ff0ab7 is not the
production runtime SHA. The 8A (Caching & Freshness) series then
proceeded: PRODUCT-INTEL.8A-PRE — Caching & Freshness Architecture
Audit (READ-ONLY / DESIGN-FIRST) is APPROVED / COMPLETE — it recorded
the caching/freshness architecture before any caching implementation and
itself authorized NO implementation and NO TTL values; the 8A-FX design
lineage (8A-FX-DESIGN, 8A-FX-DESIGN-FU1) is APPROVED / FROZEN as
design; and PRODUCT-INTEL.8A-FX-A1 — Canonical ECB Observation Cache
(the first safe caching slice; §26.18; AD-064) is IMPLEMENTED /
PENDING FINAL REVIEW. 5A remains PLANNED / NOT IMPLEMENTED /
NON-BLOCKING, and 8B/8C remain later planned (directional; not an
approved implementation order); none of them is NEXT.

### 26.0 Overview

PRODUCT-INTEL.4D extends the deployed pilot to incorporate customer-pilot
requirements around quote research, vendor commercial pricing, compact
presentation, currency conversion display, and Micron packaging alias
retrieval.

It is structured as five sub-phases, each with a specific purpose, boundary,
and non-goal. None of them reopens frozen phases. No frozen phase boundary is
weakened.

```
4D-PRE  Preferred Source Feasibility Audit  (evidence only, no production change)
4D-A    Source Acquisition Optimization
4D-B    Internal Vendor Commercial Evidence
4D-C    Compact Quote Summary
4D-D    Micron Packaging Alias Retrieval
```

### 26.1 4D-PRE — Preferred Source Feasibility Audit

**Purpose:** Audit the customer's 12 preferred public websites to determine
per-site acquisition viability, data quality, and whether direct lookup can
reduce Serper credit usage.

**Scope:** Evidence collection only. No production code, no tests, no
architecture change.

**The 12 preferred sites:**

cdw.com, newegg.com, serversupply.com, harddiskdirect.com, esaitech.com,
serverorbit.com, directmacro.com, dihuni.com, centralcomputer.com,
memory4less.com, fs.com, naddod.com


**Configuration:**

```
Planned server-side environment variable:
    PI_PREFERRED_SEARCH_DOMAINS

Current customer value:
    cdw.com,newegg.com,serversupply.com,harddiskdirect.com,esaitech.com,serverorbit.com,directmacro.com,dihuni.com,centralcomputer.com,memory4less.com,fs.com,naddod.com
```

This affects acquisition preference only. It grants no source or identity
authority.

**Per-site audit fields:**

| Field | What it records |
| --- | --- |
| source / domain | The hostname being audited |
| direct lookup mechanism | Stable URL pattern or search entry point |
| tested search shape | Query form used to find a known MPN |
| stable product URL? | Does the same MPN resolve to the same URL? |
| static HTML? | Returns structured product data via plain HTTP? |
| JS required? | Requires client-side rendering for product data? |
| bot / blocking behavior | 403, CAPTCHA, interstitial, rate limit? |
| explicit MPN evidence? | MPN published as a structured field? |
| price? | Price visible and structured? |
| currency? | Currency published? |
| availability? | Stock status visible and structured? |
| condition? | NEW / USED / REFURBISHED published? |
| source-specific extraction needed? | Does the generic 3A path produce usable observations? |
| recommendation | DIRECT / SERPER_FALLBACK / UNSUITABLE |
| evidence / notes | Free-text findings |

**Non-goals:**
- No production code
- No scraping infrastructure
- No headless browser or scraping infrastructure acquired, installed, or
  implemented. 4D-PRE may *record* that a site requires JavaScript rendering.
  Whether browser support is justified is a later 4D-A design decision based on
  the completed audit evidence.
- No per-site adapter written in 4D-PRE

### 26.2 4D-A — Source Acquisition Optimization

**Intent:** Use direct source lookup where 4D-PRE evidence proves it reliable.
Serper becomes fallback rather than unconditional discovery dependency.

**Architecture decisions:**

- Direct-source results flow through the **existing** fetch/extract/normalize/
  deterministic-identity/semantic-assist authority boundaries. They do not
  bypass any frozen step.
- Preferred source status affects acquisition **priority only**.
- Preferred source status **NEVER grants identity authority.**
- No headless-browser or scraping infrastructure unless later evidence justifies it.
- Provider-cost reduction is an explicit goal.
- No arbitrary fallback trigger (e.g. "3 results means skip Serper") is frozen
  at this stage; the exact trigger is a 4D-A design decision after 4D-PRE
  evidence exists.

**Non-goals:**
- 4D-A does not by itself authorize another generic metered web-search provider.
  Evidence-backed direct-source/site adapters may be introduced behind the
  provider boundary when 4D-PRE demonstrates a stable mechanism.
- Not a bypass of frozen identity or authority contracts
- Vendor/site-specific transport logic must not leak into research core or web
  presentation

### 26.3 4D-B — Internal Vendor Commercial Evidence

**Intent:** Integrate the customer's internal vendor lookup API as a
structured commercial evidence source.

**Vendor API:**

```
configured via environment:
    PI_VENDOR_LOOKUP_BASE_URL

current deployment example:
    http://157.22.244.39:8808/vendor

request form:
    ?partno=<URL-ENCODED-MPN>
```

Known upstream sources: Ingram, CDW, Synnex EU.

This is **structured internal commercial evidence**, not public web search.

**Boundary decision:**

- Introduce a **provider-neutral commercial-source boundary** appropriate to
  structured vendor observations. This does NOT force structured commercial
  data into `SearchProvider` if that contract is semantically wrong.
- Vendor-shaped payloads remain in adapters.
- Core / business logic consumes provider-neutral normalized observations.
- One vendor section failure must not destroy usable other vendor results.
- Whole vendor API failure is supplemental / nonfatal.

**Authority constraints (binding):**

Vendor commercial data **MUST NOT** automatically enter:
- frozen 4A Machine Price
- frozen Reviewed Price
- 2A identity authority
- semantic authority
- comparable scoring

It is **supplemental commercial evidence** unless a later explicit phase
changes that authority contract.

**Condition policy:**

Customer policy: if a vendor API result successfully identifies the requested
product, that vendor API inventory is BRAND NEW.

Represent this as explicit policy provenance:
```
brand_new = true
brand_new_basis = VENDOR_API_POLICY
```

Do NOT fabricate a source-published NEW condition field.

**Known successful payload fields:**

| Source | Fields |
| --- | --- |
| Ingram | `vendorPartNumber`, `pricing.customerPrice`, `pricing.retailPrice`, `pricing.currencyCode`, `availability.available`, `availability.Avl_Quantity` |
| CDW | `manufacturerPartNumber`, `price`, `currencyCode`, `inventoryStatus.stockStatus`, `inventoryStatus.Avl_Quantity` |
| Synnex EU | `OnlineCheck.Header.CurrencyCode`, `OnlineCheck.Item.ManufacturerItemIdentifier`, `UnitPriceAmount`, `AvailabilityTotal`, `Note`; "not maintained in our catalogue" means no usable product |

**Vendor identity binding (binding validation):**

A successful vendor commercial observation requires the vendor's explicit
manufacturer-part-number field to compare against the requested MPN through
the frozen 2A comparator as `EXACT` or `NORMALIZED_EXACT`:

| Source | MPN field |
| --- | --- |
| Ingram | `vendorPartNumber` |
| CDW | `manufacturerPartNumber` |
| Synnex EU | `OnlineCheck.Item.ManufacturerItemIdentifier` |

Mismatch or absent explicit vendor MPN: do not create a normal commercial
product row. This is a binding validation for a supplemental vendor
observation. It MUST NOT promote vendor data into frozen 4A identity authority.

**Vendor price / not-found / inventory contract:**

*Ingram:*
- Primary displayed commercial price: `pricing.customerPrice`
- Fallback only if `customerPrice` absent: `pricing.retailPrice`
- If `customerPrice` used and `retailPrice` present, `retailPrice` may be
  summarized in Note
- Currency: `pricing.currencyCode`
- `available=true` or `Avl_Quantity > 0`, when non-conflicting => `In Stock`
- `available=false` with `Avl_Quantity=0` => `Out of Stock`
- Contradiction or insufficient evidence => `Unknown`
- Not-found response (`{Not Found}`): no row

*CDW:*
- Price: `price`
- Currency: `currencyCode`
- `stockStatus InStock` => `In Stock`
- `stockStatus OutOfStock` => `Out of Stock`
- Contradictory or unknown => `Unknown`
- `Avl_Quantity` may appear in Note
- Not-found response (`{Not Found}`): no row

*Synnex EU:*
- Price: `UnitPriceAmount`
- Currency: `OnlineCheck.Header.CurrencyCode`
- Numeric `AvailabilityTotal > 0` => `In Stock`
- Numeric `0` => `Out of Stock`
- Missing or unparseable => `Unknown`
- Useful bounded note such as "No Returns" may be displayed
- Response containing "not maintained in our catalogue": no row

Vendor API successful identity-bound row:
- `Brand New = Yes`
- `basis = VENDOR_API_POLICY`
- Do NOT fabricate source-published NEW condition evidence.

**Vendor sensitive metadata (binding rule):**

Do NOT persist, render, log into report payloads, or expose through Note/raw
references internal transport/account/session metadata such as:

- `SessionId`
- `BuyerAccountId`
- `SystemId`
- or equivalent credentials/session/account identifiers

Recorded test fixtures in 4D-B must be sanitized.

**Security gate:**

§19 already states that report access control stops being deferrable when
internal commercial pricing enters reports. **4D-B is the phase that triggers
this gate.**

Before 4D-B vendor/customer commercial prices are exposed in the report,
deployment MUST verify or establish trusted-corporate-network / VPN /
approved-subnet access restriction. Current pilot security state is not
claimed to satisfy this gate.

Full application authentication is NOT required for this documentation — 8C
remains the formal production-hardening / authentication phase. Report UUID is
never access control.

### 26.4 4D-C — Compact Quote Summary

**Status: APPROVED / FROZEN (PRODUCT-INTEL.4D-C; frozen SHA
4592b8966b703dfd6a72c3067d7b191314ff2968, frozen baseline 4766 collected).**
Implemented behind the frozen 4D-C-SEC gate: server-side security branch in
`research_detail` selects the frozen 4D-C-A authorized replay (ALLOWED) or
the new public-only replay (DENIED — never reads ResearchSupplementSnapshot)
before any vendor supplemental artifact access; display-only presentation in
`web/compact_quote_presentation.py` renders the table below near the top of
the report, reusing `presentation._is_safe_href_url` for public source links.

**Intent:** Add a compact customer-facing table near the top of Price
Intelligence.

**Table columns:**

| Column | Meaning |
| --- | --- |
| Source | Hostname (web) or vendor name (vendor API) |
| Price | Original price in published currency |
| USD Equivalent | Supplemental display via FX evidence |
| Inventory | Normalized availability |
| Brand New | Condition: Yes / No / Unknown |
| Note | Bounded human-facing note (web and vendor rows) |

**Public web rows:**
- Source displays main hostname, stripping leading `www.`.
- Full safe URL remains link target.
- Existing full evidence / audit sections MUST remain.

**Vendor API rows:**
- Display human names: `Ingram (Vendor API)`, `CDW (Vendor API)`,
  `Synnex EU (Vendor API)`.

**Inventory display:**
- `IN_STOCK` => `In Stock`
- `LIMITED` => `In Stock`, retain `Limited` in Note
- `OUT_OF_STOCK` => `Out of Stock`
- `PREORDER` / `BACKORDER` / `DISCONTINUED` => `Out of Stock`, retain
  specific state in Note
- `UNKNOWN` => `Unknown`
- Do not fabricate a binary result from `UNKNOWN`.
- Web evidence uses existing deterministic normalized availability.
- Vendor API uses explicit provider mapping.

**Brand New:**
- Web evidence: uses existing normalized condition.
  - `NEW` => `Yes`
  - `USED` / `REFURBISHED` / `DAMAGED` => `No`
  - `UNKNOWN` => `Unknown`
- Vendor API successful identity match => `Yes` by explicit `VENDOR_API_POLICY`.

**Note (web and vendor rows):**

Bounded human-facing note. Examples:
- Verified
- AI-assisted HIGH - review required
- Human confirmed
- Excluded - MPN evidence insufficient
- Preferred source
- Vendor API - customer price
- Qty 48
- No Returns

No raw payload or secret/session/account data in Note.

### 26.5 4D-C FX (Currency Conversion Display)

**USD Equivalent is a supplemental display value.**

**Binding constraints:**

- Currency conversion **MUST NOT** be moved into frozen 3B normalization or
  frozen 4A aggregation.
- FX rate is itself **evidence**, carrying: source, retrieved/rate date, rate.
- Historical report reload must use **persisted** FX evidence.
- `GET /research/<uuid>` must **not** make live Vendor API or FX calls.
  Historical report GET renders persisted evidence only.
- If FX is unavailable, original price remains valid and USD Equivalent
  displays unavailable.
- Use `Decimal` semantics in future implementation.
- Official ECB daily / working-day reference data is the intended source unless
  design evidence later requires otherwise.

**USD source rows:** USD Equivalent = same USD amount without needing an FX
conversion lookup.

**Non-USD source rows:** use only persisted FX evidence. Zero live FX network
calls on historical report GET.

**Note:** Future deployments that introduce a reverse proxy and need
forwarded-client-IP processing (e.g., X-Forwarded-For or X-Real-IP) must
design and document a trusted-proxy contract. This is a separate security
design beyond the current REMOTE_ADDR-only policy. Until such a contract is
approved and implemented, only `REMOTE_ADDR` is the authoritative client
address source.

### 26.6 4D-C-SEC — Vendor Commercial Price Access Gate

**APPROVED / FROZEN** (PRODUCT-INTEL.4D-C-SEC; SHA
75bfbe3d1b4a8abc12d655cc903298f08e06a8f0, frozen baseline 4693 collected).

A server-side network access gate prevents vendor commercial price visibility
until a trusted-corporate-network / VPN / approved-subnet access condition is
satisfied. See §19 for the binding security contract.

**Security contract:**
- `PI_VENDOR_PRICE_ALLOWED_CIDRS` — comma-separated CIDR notation (IPv4/IPv6)
- Absent or blank → DENY (fail-closed)
- Only `request.META["REMOTE_ADDR"]` is the accepted client-address source
- X-Forwarded-For, X-Real-IP, Forwarded, query params, cookies, Host header,
  report UUID are all explicitly rejected
- Malformed CIDR → entire configuration fails closed (deny all)
- No authentication or session system introduced
- No identity authority or pricing authority change
- `product_intelligence/web/commercial_access.py` — HTTP request authorization
  at the presentation boundary; not in `research/`, `providers/`, or `domain/`
- Full application authentication deferred to 8C
- 4D-C browser rendering implemented behind this gate (§26.4): server-side
  security branch before vendor supplemental artifact access

### 26.7 4D-D — Micron Packaging Alias Retrieval

**Customer requirement:**

Manufacturer: Micron only. For Micron Memory / SSD, a final `R` or `T` may
identify packaging variants:

```
MTFDKCC3T8TGP-1BK1DABYYR
MTFDKCC3T8TGP-1BK1DABYYT
MTFDKCC3T8TGP-1BK1DABYY
```

**The rule:**
- Manufacturer must be Micron.
- Only the **final** character may be `R` or `T`.
- Removing that final character must leave the exact same base.

**Safety gate:**

Packaging alias expansion is allowed only when manufacturer is established as
Micron AND product category is evidence-backed as Memory or SSD.

Do NOT enable the rule merely because unverified request-description text says
"SSD" or "Memory".

If manufacturer/category eligibility is not established, abstain and generate
no packaging alias.

**Architecture decision:**

**DO NOT** modify frozen 2A part-number identity normalization.
**DO NOT** classify these as `EXACT` or `NORMALIZED_EXACT` merely by dropping
`R`/`T`.

Use a **distinct retrieval/reference relation**, conceptually:
`MICRON_PACKAGING_ALIAS`.

It may generate retrieval aliases:
- requested base+`R`
- base+`T`
- base

**Purpose:**
- Improve search / discovery recall.
- Allow clearly labeled reference rows.

**It must NOT automatically:**
- Enter Machine Price authority.
- Become deterministic exact identity.
- Become Reviewed Price authority.
- Alter frozen 2A normalization.

If a later phase wants these variants to enter authoritative pricing, that
requires independent evidence-backed validation.

**4D-D implementation record (original candidate pass — historical; final
state APPROVED / FROZEN via the 4D-D FU1 record below):**

Implemented against the frozen 4D-D-PRE2 evidence (SHA
1cb65a3d6002006af9e1c77906a6de6b5a3fd42c). v1 scope is binding: Micron 7500
SSD ONLY (not generic Micron memory, not DRAM, not any other family or
suffix set; extension requires additional reviewed authority policies and
recorded manufacturer evidence).

Authority split as implemented:

```
Micron catalog (reviewed 4D-D-PRE2 family-catalog endpoint):
    manufacturer / category / source-published BASE authority
    (policy id micron-7500-ssd-part-catalog-v1, module-private,
    no environment/DB/caller injection; category from the matched row's
    own structured is-ssd == True attribute, never inferred)

customer rule (final uppercase R/T strip; base re-derivation):
    R/T retrieval relation only (MICRON_PACKAGING_ALIAS)
    — retrieval recall + clearly labeled reference rows;
    never identity, never Machine/Reviewed/Compact/Comparable authority;
    frozen 2A/3C unchanged (family forms are NEVER established under 2A)
```

Runtime behavior as implemented:

* direct-sufficient runs: zero Micron authority fetch, zero paid search,
  no alias snapshot;
* one direct-insufficient run with a non-empty MPN: at most ONE reviewed
  family-catalog fetch (bounded audit statuses: ESTABLISHED, NO_REQUESTED_MPN,
  INVALID_LOOKUP_BASE, NO_AUTHORITY_MATCH, AMBIGUOUS_AUTHORITY_MATCH,
  CATEGORY_NOT_SSD, FETCH_FAILED, SOURCE_REFUSED, HOST_ESCAPED, PARSE_FAILED);
  the bounded audit is persisted as `ResearchMicronAliasSnapshot` (V1 codec,
  body SHA-256, never the catalog body) BEFORE the paid search;
* only ESTABLISHED changes the paid query, and only to the FROZEN OR shape
  `("REQUESTED" OR "ALIAS1" OR "ALIAS2") description` (the group alone when
  the request has no description): requested MPN first, established aliases
  in deterministic relation order, one parenthesized OR group — an AND
  grouping would require every quoted identifier simultaneously and defeat
  the recall purpose of alias expansion; at most ONE paid search per run;
  every other status keeps the ordinary frozen query;
  `build_search_query` is unchanged;
* semantic firewall: with an ESTABLISHED alias-expanded search, non-ACCEPTED
  assessments from that search batch are excluded from semantic evaluation
  (no AI_ASSISTED_MATCH / review candidate / Reviewed Price path membership)
  while remaining in frozen 4A input and exclusions; direct and ordinary
  non-alias assessments retain frozen semantic behavior; deterministic exact
  requested-MPN listings keep normal frozen 4A behavior;
* historical GET renders the separate "Micron packaging alias evidence"
  section ONLY from the persisted snapshot (zero live provider / network /
  semantic work; fail closed on codec error or request-provenance mismatch);
  alias reference rows are persisted EXCLUDED assessments only;
* R/T per-part detail endpoints are never fetched (PRE2: Invalid
  Partnumber / template echo — not authority).

Collection accounting (frozen 4D-C baseline 4766 -> 5052):

| Component | Nodes |
| --- | --- |
| Frozen 4D-C baseline | 4766 |
| Explicit new focused 4D-D test nodes (7 files) | 258 |
| New explicit 4D-D model-field inventory test (test_research_run_boundaries.py) | 1 |
| Automatic parameterized expansion (domain +2, providers +4, research identity +8, runs +4, web +9) | 27 |
| **4D-D collection** | **5052** |

State at the time of this record: the candidate was IMPLEMENTED / PENDING
FINAL REVIEW and was not approved; independent review identified
source-level defects, corrected by the 4D-D-FU1 pass below. Final state:
APPROVED / FROZEN (see the 4D-D FU1 record).

**4D-D FU1 implementation record (APPROVED / FROZEN):**

Append-only correction pass on the 4D-D implementation commit; fixes three
independently verified source-level acceptance blockers without changing any
4D-D scope, policy, status vocabulary, persistence, codec, web, or firewall
semantics.

* BLOCKER 1 — runtime reachability. The production authority endpoint
  returns `Content-Type: application/json;charset=utf-8` (PRE2) but the real
  default `HttpPageFetcher` accepted exactly `text/html` /
  `application/xhtml+xml`, so MICRON_PACKAGING_ALIAS was unreachable in the
  real default runtime. Fix: additive immutable `accepted_media_types` /
  `accept_header` constructor configuration on the existing `HttpPageFetcher`
  (no second HTTP/provider abstraction, no browser, no requests/httpx, no
  cookie/proxy/auth). The default configuration is exactly the frozen 3A
  behavior (default `application/json` refusal and its regression unchanged);
  a JSON-configured fetcher accepts exactly `application/json` (parameters
  and casing ignored), sends `Accept: application/json`, and keeps every
  SSRF / redirect / credential / timeout / size bound. Default orchestration
  wiring: with no injected page fetcher, the ordinary candidate fetcher is
  the HTML-only default and the ONE Micron authority fetch uses a lazily
  created JSON-configured `HttpPageFetcher` — instantiated only when fallback
  search is required AND the request MPN is non-empty (direct-sufficient runs
  never instantiate or fetch it). An explicitly injected fetcher governs the
  authority fetch as well, preserving the deterministic fake-provider tests.
  Mandatory real-adapter integration (offline via public DNS fixture +
  controlled opener + PRE2-recorded catalog bytes): the REAL JSON-configured
  `HttpPageFetcher` reaches ESTABLISHED for
  `MTFDKCC3T8TGP-1BK1DABYYR` (matched base `MTFDKCC3T8TGP-1BK1DABYY`,
  manufacturer Micron, category SSD); the REAL default HTML-only fetcher
  refuses the same recorded bytes (`PageFetchError` / bounded FETCH_FAILED);
  the default production wiring end-to-end sends `Accept: application/json`
  for the catalog, persists ESTABLISHED, and issues exactly ONE paid search.
* BLOCKER 2 — query semantics. `build_alias_expanded_search_query` emits the
  frozen OR shape (requested MPN first, aliases in deterministic relation
  order, ordinary description appended; group alone without a description).
  `build_search_query` is unchanged; exactly ONE `SearchProvider.search()`
  call remains.
* BLOCKER 3 — broad exception catch removed. The authority module contains
  no `except Exception` (in any form): only `PageFetchError` (-> FETCH_FAILED)
  and `UnsafeFetchTargetError` (-> SOURCE_REFUSED) are downgraded; a bare
  `Exception` and a `RuntimeError` propagate to the catastrophic boundary.
  Dependency-contract defects (non-callable `fetch`; non-`FetchedPage` /
  contract-invalid return) propagate `TypeError` and are never given a
  bounded authority status.
* HTTP_PAGE opener-OSError change (14981e3) kept and separately
  regression-tested as a transport-classification fix (`_build_opener`
  OSError -> bounded `PageFetchError`; non-OSError programming errors still
  propagate). It does not solve, and is not claimed to solve, the Micron
  JSON reachability issue (that is BLOCKER 1).
* Production files changed (FU1): `providers/http_page.py` (additive
  media-type capability, defaults unchanged), `execution/orchestration.py`
  (default JSON authority fetcher wiring, additive),
  `execution/micron_alias_authority.py` (broad catch removed; dependency
  contract defects propagate), `execution/search_query.py` (OR shape in
  `build_alias_expanded_search_query` only).

Independent review of the pushed FU1 commit (ChatGPT, acting as project lead
/ independent architecture reviewer) is complete and approved
PRODUCT-INTEL.4D-D-FU1. PRODUCT-INTEL.4D-D (including 4D-D-FU1) is
APPROVED / FROZEN:

Frozen SHA: 065320180c17b89c7460164326a0c9f49e01fe3b
Frozen collection baseline: 5097 collected
Final acceptance execution: 5097 passed, 0 failed, 0 skipped, 0 xfailed,
0 deselected (+ 39 subtests passed)

### 26.8 Deferred items for 4D

The following are NOT pulled into 4D unless already documented as future:

- Redis
- Celery
- Background jobs
- Generic scraping platform
- React / SPA rewrite
- Full auth implementation
- PostgreSQL migration
- Caching implementation (8A)
- SAP work

8A caching / refresh remains later.
8B research history remains later.
8C production hardening remains later.

### 26.9 PILOT-RELEASE-2: 4D Customer Requirement Deployment & UAT

**Status: DEPLOYED / ACCEPTED** (deployment/UAT phase, not a
feature-development phase).

Purpose: deploy the already-frozen 4D customer requirements to the restricted
internal Windows pilot server and validate the complete real business
workflow before starting another architecture feature phase.

Deployment record (PILOT-RELEASE-2 closure):
- Deployed runtime SHA: 065320180c17b89c7460164326a0c9f49e01fe3b — the
  independently reviewed and frozen PRODUCT-INTEL.4D-D-FU1 runtime SHA.
  Deployment is Git-managed and exact-approved-SHA based (local
  `production` branch pinned to independently approved SHAs).
- Production smoke test passed: 2026-09-23. The recorded representative
  4D production smoke validation covered: a normal customer quote flow
  exercising current Price Intelligence / Compact Quote behavior;
  Micron 7500 R/T packaging-alias behavior. The previously planned
  broader UAT matrix (listed below) remains a validation reference; the
  production records do not claim that every matrix case was separately
  executed and evidenced during the 2026-09-23 cutover.
- 4D is deployed; migrations through
  0010_research_micron_alias_snapshot are deployed (4D migrations
  0008 / 0009 / 0010).
- Production environment details (application path, persistent SQLite,
  service ID / WinSW wrapper, Waitress, port, health endpoint, 4D
  preferred-source configuration with `directmacro.com` enabled,
  Vendor API configuration) are recorded in the operational Confluence
  references and are not duplicated in this repository.
- The deployment relies on the internal server/network perimeter as the
  pilot authorization boundary; no application login/session/OAuth/
  per-user authorization is introduced.

Runtime-vs-docs distinction (binding for this closure):
- Runtime freeze / deployed SHA = 065320180c17b89c7460164326a0c9f49e01fe3b.
- The later commits c6ad6ae (PRODUCT-INTEL.4D-CLOSE) and 7ff0ab7
  (PRODUCT-INTEL.4D-CLOSE-FU1) are docs-only project-state closures;
  production does not need to move merely to obtain those
  documentation edits.
- 7ff0ab7 is NOT the production runtime SHA; the deployed production
  runtime at 0653201 is intentional and correct.

Previously planned broader UAT matrix (high level; historical planning
reference):
- direct-source acquisition using a viable preferred-source case
- normal Serper fallback
- real Vendor API commercial evidence
- compact quote rendering
- non-USD vendor evidence + persisted ECB USD equivalent
- Micron 7500 packaging-alias BASE/R/T behavior
- a non-eligible MPN proving alias abstention
- Visual FoxPro launcher -> browser prefill against the deployed server
- historical report reload causing zero new Search/Vendor/ECB/Micron/Semantic
  live work
- vendor-price access behavior under the existing frozen network gate
  (4D-C-SEC `REMOTE_ADDR` / `PI_VENDOR_PRICE_ALLOWED_CIDRS`, unchanged)

Authentication/session decision for the current pilot:
- The current pilot server itself has restricted access; people who can reach
  this internal server are currently considered authorized for this pilot.
- Full application authentication, login/session identity, OAuth, and
  per-user authorization are NOT part of PILOT-RELEASE-2; they remain
  deferred future production-hardening concerns (8C). No authentication or
  session design is introduced by this phase.
- The report UUID is never access control.
- The frozen 4D-C-SEC vendor-commercial-price network gate is unchanged.

Next delivery (post-PILOT-RELEASE-2): PRODUCT-INTEL.8A-PRE (Caching &
Freshness Architecture Audit) — PLANNED. [State update: 8A-PRE has
COMPLETED (APPROVED / COMPLETE); the 8A series advanced through the
approved 8A-FX design lineage to 8A-FX-A1 (IMPLEMENTED / PENDING FINAL
REVIEW; §26.18). The planning text below is preserved as the historical
closure decision.] READ-ONLY / DESIGN-FIRST:
investigate and record a caching and freshness architecture before any
caching implementation; it is NOT authorization to implement caching,
and no actual TTL values are approved in this closure. Chosen because
Product Intelligence is now in production and evidence classes have
materially different freshness requirements: the design must prevent
stale evidence from being presented as current while avoiding
unnecessary paid/live calls. The future 8A design must distinguish at
minimum: market/public prices (short freshness); Vendor commercial
observations (short freshness); ECB FX rates (tied to persisted official
observation date); product specifications (longer freshness); comparable
research (medium freshness); deterministic identity/authority evidence
(not automatically equivalent to market-price freshness); user/operator
forced refresh; historical reports (immutable replay, NEVER refreshed
merely by GET).

Later planned (directional; not an approved implementation order):
5A (structured external API — PLANNED / NOT IMPLEMENTED / NON-BLOCKING for
the current FoxPro/browser workflow), 8A (caching / refresh strategy —
the future implementation phase that 8A-PRE precedes), 8B (research
history), 8C (production hardening). None of them is NEXT;
authentication/session remains outside the current priority.

### 26.10 PILOT-RELEASE-2-PROD-FIX1: Production Quote-Workflow Corrections

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded production
corrective phase against defects discovered during real production use of
the deployed PILOT-RELEASE-2 runtime (frozen deployed runtime SHA
065320180c17b89c7460164326a0c9f49e01fe3b). Corrective scope only: no new
feature phases, no 8A caching, no new models/migrations, no deployment in
this commit.

**26.10.1 Vendor real-response contract (4D-B adapter correction)**

The production Vendor API (`PI_VENDOR_LOOKUP_BASE_URL`) answers HTTP 200
with `Content-Type: text/html; charset=utf-8` and a body that is NOT one
JSON document — a plain-text, section-oriented body with exactly three
bounded section labels:

```
Ingram Product: { ... }
CDW Product: {Not Found}
Synnex EU Product: { ... }
```

**FU3 correction (see §26.13):** the "plain-text" wording above is
incomplete for the OBSERVED production body. A bounded production
structure probe (no values printed) established that the real endpoint
answers HTTP 200 / `Content-Type: text/html; charset=utf-8` (approximately
5485 bytes for the observed Micron lookup, 5 lines) and that each
recognized section line carries an exact literal `<p>` immediately before
the known label — structurally `<p>Ingram Product: { ... }</p>` /
`<p>CDW Product: {Not Found}</p>` /
`<p>Synnex EU Product: { ... }</p>` (each label exactly once). The adapter
now recognizes each of the three exact known labels in exactly two outer
forms: the existing plain line-anchored form (unchanged) and the observed
exact paragraph-prefix form. The contract is exactly
`optional whitespace + optional exact "<p>" + exact bounded known label` —
the support is the observed literal only, NOT a generic HTML parser (no
other tags, no attributes, no nesting, no tag stripping, no HTML
unescaping, no DOM search). The source payload after the label remains
bounded literal data parsed by the unchanged strict grammar; a trailing
observed `</p>` after a COMPLETE bounded literal is the already-supported
post-literal interstitial material (never data).

Frozen correction rules:

* The adapter supports BOTH upstream contracts: the canonical JSON wrapper
  (retained, unchanged behavior) and the production section-oriented body
  (new). When the body is not one JSON document, the strict section parser
  is attempted before the lookup is failed.
* Section parsing is strict and bounded: only the three exact labels are
  recognized (case-sensitive, line-anchored); arbitrary section labels are
  never trusted, parsed, or persisted; the section value must be either the
  exact bounded `{Not Found}` marker or a bounded literal mapping parsed by
  a dedicated recursive-descent parser (no eval, no literal_eval, no code
  execution; duplicate keys, non-string keys, expressions, and code-looking
  tokens are refused; depth/entry bounds enforced). Numbers are parsed from
  text directly into Decimal — no binary float ever touches a value.
* Section content is mapped through the SAME allowlist mappers, extended
  with the flat production field forms (Ingram: `vendorPartNumber`,
  `customerPrice`/`retailPrice`, `currency`, `quantity`/`available`;
  CDW: `manufacturerPartNumber`, `price`, `currency`/`currencyCode`,
  `stockStatus`/`quantity`/`Avl_Quantity`; Synnex EU:
  `ManufacturerItemIdentifier`, `UnitPriceAmount`,
  `currency`/`CurrencyCode`, `AvailabilityTotal`, bounded `Note`
  meanings). The canonical nested forms remain supported unchanged.
  **FU1 correction (see §26.11.1):** the ACTUAL production Ingram wire
  placement is the hybrid form (nested `pricing` + top-level boolean
  `availability` + top-level `Avl_Quantity`); the flat forms are retained
  compatibility forms, not the only/exact production wire shape.
* Exactly one Vendor network call per lookup; transport/timeout/size/
  redirect/no-proxy behavior unchanged; malformed one-source content does
  not destroy independently valid sources; the raw body is never logged or
  persisted.
* PRIVACY INVARIANT (unchanged and re-proven): the real Synnex payload's
  sensitive metadata (`SessionId`, `BuyerAccountId`, `SystemId`, and any
  other non-allowlisted field) never enters CommercialSourceCandidate,
  ResearchSupplementSnapshot, logs, or error detail. The allowlist mappers
  remain the security boundary; test fixtures use fake/redacted sentinels.

**26.10.2 Currency formatting (Compact Quote display correction)**

The Compact Quote price formatter rendered no-symbol currencies as
`ZAR30,999.0 ZAR` (code used as fallback prefix, then appended). Corrected:
known-symbol currencies keep `$1,515.72 USD` / `€962.86 EUR`; currencies
without a configured symbol render the code exactly once as a leading
prefix: `ZAR 30,999.0`. A bare currency code is not a symbol (the former
`CHF -> "CHF"` mapping entry was removed). Decimal values and FX math are
not altered.

**26.10.3 AI-assisted semantic matches placement (presentation only)**

`research_detail.html` renders the "AI-assisted semantic matches" section
immediately after "Compact quote summary" and before the detailed
lower-level audit/research sections (Micron alias evidence, Price
intelligence, Reviewed price, Comparable products). Template ordering only:
no semantic eligibility, model, or review-state behavior changes.

**26.10.4 Confirm Match -> Compact Quote (projection-layer extension)**

A valid run-scoped, human-CONFIRMED semantic candidate MAY contribute to
the Compact Quote for that SAME ResearchRun. Authority rules (binding):

* Human confirmation establishes IDENTITY authority only. It must NOT
  invent or upgrade other facts: price and currency come from the
  persisted PriceIntelligenceSnapshot assessment (exactly the frozen
  normalized values); condition is EXACTLY the persisted normalized
  condition (UNKNOWN renders "Unknown" — never upgraded to Yes; NEW may
  truthfully render Yes); a confirmed candidate without persisted
  price/currency evidence produces no row.
* Machine Price (frozen 4A artifact) is never mutated; the original
  PriceIntelligenceSnapshot is byte-identical before and after
  confirmation.
* The semantic MATCH itself still does NOT enter the Compact Quote before
  human confirmation; REJECTED and UNREVIEWED candidates do not enter;
  Undo removes the row on the next GET; cross-run candidates cannot enter
  another run; invalid/stale bindings fail closed (the same fail-closed
  candidate-to-assessment binding validation that feeds the Reviewed
  Price, plus projection-side re-validation of range, semantic
  eligibility, and persisted price/currency).
* Every projected row carries the explicit "Human Confirmed" provenance
  note; USD Equivalent uses persisted FX evidence only.
* Vendor authority remains separate and supplemental; Micron alias
  remains retrieval/reference only.
* Historical GET `/research/<uuid>` remains ZERO LIVE I/O: the effective
  Compact Quote is recomputed only from already-persisted
  PriceIntelligenceSnapshot + AiAssistedReviewCandidate review state +
  ResearchSupplementSnapshot + ResearchFxSnapshot.
* Implementation is a projection-layer extension (`research/
  compact_quote.project_human_confirmed_rows` + additive replay
  parameters), not a rewrite of frozen 4A artifacts. The frozen Reviewed
  Price behavior is unchanged. **FU1 supersession (see §26.11.2):** the
  additive replay index parameters were removed — the replay boundary
  itself derives the effective human-confirmed selection from persisted
  state; a caller-supplied bare index can never mint HUMAN_CONFIRMED
  authority.

**26.10.5 Research submit duplicate-click guard (UX only)**

The new-research form carries a small front-end-only inline JavaScript
guard: on a valid submit the button is immediately disabled and relabeled
`Researching…`; the normal POST continues. If client-side validation
prevents submission the button stays enabled. This is NOT a backend
dedupe guarantee: no in-progress run is shared across users, no MPN-level
locking, no caching, no server-side whole-run reuse, no ResearchRun
lifecycle change.

**26.10.6 ECB / USD Equivalent TLS trust-chain issue (no bypass)**

Production observed `ssl.SSLCertVerificationError` /
`CERTIFICATE_VERIFY_FAILED` / `unable to get local issuer certificate`
when the ECB FX provider ran on the production server. Binding conclusion
and locked behavior:

* Secure HTTPS verification is preserved; NO `verify=False`, no unverified
  SSL context, no disabled hostname check, no certificate suppression, no
  hard-coded downloaded certificates, and no fallback to an untrusted HTTP
  endpoint were added. The provider's transport is unchanged.
* The failure was correctly classified as bounded `FxNetworkError`
  (regression-tested against the exact production error class via the real
  stdlib wrapping path), and orchestration keeps FX failure nonfatal:
  the affected run completed without a ResearchFxSnapshot, the original
  non-USD price survived, and USD Equivalent displayed "Unavailable"
  (regression-tested end-to-end; the failure-path regression tests remain
  valuable and are retained by FU1).
* FU1 production evidence (recorded in §26.11): a later secure retry from
  the SAME production Python runtime — without installing certifi,
  without manually installing any certificate, without changing fx.py,
  and without disabling TLS verification — succeeded and returned
  official rates (observation date 2026-09-24; USD 1.1367; ZAR 18.6836).
  The exact reason for the transient trust-chain failure has NOT been
  proven; there is currently no evidence-backed requirement to
  install/update a CA trust store, and no such action is recorded as an
  outstanding fact. If the failure reoccurs persistently, the CA trust
  state of the production Python runtime is the first place to inspect —
  as an investigation step, not as a pre-declared repair.
* If a future phase requires supporting an explicitly configured trusted
  CA bundle, that is a NEW configuration contract to be designed, reviewed,
  and approved separately — no such pattern exists in the repository
today, and none was invented by this phase.
* Caching must not hide this failure (8A-PRE remains design-first and is
  not implemented here).

### 26.11 PILOT-RELEASE-2-PROD-FIX1-FU1: Production Review-Blocker Closure

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded append-only
corrective follow-up on the independently reviewed PROD-FIX1 commit (SHA
8811104e14103c41346c05471b3170c55c97386a). Corrects the three review
blockers plus one presentation-accuracy defect. No deployment, no 8A
caching, no new models/migrations. The PROD-FIX1 implementation is
retained except where a blocker required correction.

**26.11.1 Vendor production-wire fidelity (BLOCKER 1)**

The PROD-FIX1 "production-equivalent" test fixture simplified the real
production Ingram section into a flat form. The ACTUAL production wire
shape is a HYBRID placement, now supported and fixture-mirrored:

* Ingram: explicit `vendorPartNumber`; nested `pricing` block
  (`customerPrice` / `retailPrice` / `currencyCode`); TOP-LEVEL boolean
  availability signal; TOP-LEVEL `Avl_Quantity`. The nested-pricing branch
  keeps its pricing authority (customerPrice present => authoritative;
  retailPrice fallback only when the customerPrice key is absent), keeps
  the canonical nested availability dict, and additionally recognizes the
  hybrid top-level placement through the SAME bounded availability truth
  table: contradiction or uncheckable lone signal => UNKNOWN (fail
closed); `false` + `Avl_Quantity 0` => OUT_OF_STOCK / 0; `true` +
  positive => IN_STOCK. Stock is never inferred from vendor reputation or
  unrelated fields; unknown fields (e.g. `vendorName`) remain ignored by
  the allowlist. The canonical nested form and the flat compatibility form
  are both retained and separately tested; the flat form is a
  COMPATIBILITY form, not the only/exact production wire shape.
* Synnex EU: the integration path now uses the REAL nested form
  (`OnlineCheck.Header.CurrencyCode`,
  `OnlineCheck.Item.ManufacturerItemIdentifier`,
  `OnlineCheck.Item.UnitPriceAmount`, `OnlineCheck.Item.AvailabilityTotal`)
  with fake/redacted `SessionId` / `BuyerAccountId` / `SystemId` at their
  realistic structural locations (the `OnlineCheck.Header` block); the
  allowlist strips them and they never enter candidates, snapshots, logs,
  or error detail.
* Section scanner/strict-parser consistency (the documented contract was
  "unrecognized/interstitial text is ignored" but the parser rejected a
  known section as trailing garbage when such text followed a complete
  literal). Resolved: only the three exact line-anchored labels establish
  sections; once a section's COMPLETE bounded literal has parsed, unknown
  text up to the next recognized header is interstitial — never parsed
  into data, never persisted, never able to poison the complete mapping.
  Malformed content INSIDE a section literal still fails that source
  closed. No generic HTML scraping was introduced; the strict bounded
  recursive-descent grammar is unchanged.
* Integration proof: the full `execute_research_run` test now uses the
  faithful hybrid Ingram section + nested Synnex section for the exact
  requested MPN `MTFDKBA480TFR-1BC1ZABYYR`: one Ingram observation
  (1515.72 USD, customer price, OUT_OF_STOCK, quantity 0), one Synnex EU
  observation (962.86 EUR, OUT_OF_STOCK, quantity 0), CDW NOT_FOUND,
  sensitive metadata absent from the persisted snapshot.

**26.11.2 Human-confirmation authority ownership (BLOCKER 2)**

PROD-FIX1 let the replay/service boundary accept
`confirmed_assessment_indices` from the caller. `project_human_confirmed_rows`
proves index/type/range/eligibility but cannot prove CONFIRMED persisted
review state or the full candidate-to-assessment binding, so a direct
internal caller could have presented an UNREVIEWED or REJECTED
semantic-eligible assessment as `HUMAN_CONFIRMED`. Corrected:

* The single pure candidate-to-assessment binding primitive
  (`research.matching.is_review_candidate_binding_valid`) is now the ONE
  place the binding rule exists: eligibility + source_url + target_mpn +
  candidate_title + candidate_mpn_field (raw observation field) +
  candidate_sku + evidence_source. The web GET presentation, the 8-step
  review-POST validation, and both historical replay boundaries all apply
  this same primitive (no divergent copies). The web 8-step POST
  fail-closed validation is unchanged in strength.
* `execution.compact_quote_replay.derive_human_confirmed_assessment_indices`
  proves from PERSISTED STATE (zero live I/O) that each human row is: (1)
  an AiAssistedReviewCandidate for THIS run; (2) review_state CONFIRMED;
  (3) mapped to an in-range assessment index; (4) fully bound to that
  assessment via the shared primitive; (5) the assessment is still
  human-review eligible; (6) persisted price/currency exist (enforced by
  the projection — no row without them). UNREVIEWED / REJECTED / undone /
  tampered / stale / cross-run candidates never enter.
* BOTH replay entry points (`replay_compact_quote_projection`,
  `replay_public_compact_quote_projection`) no longer accept any
  caller-supplied index parameter: a bare integer can never mint
  `HUMAN_CONFIRMED` authority at the boundary that owns the effective
  historical Compact Quote. The lowest-level pure projection helper
  (`project_human_confirmed_rows`) is retained as an
  already-authorized-selection consumer with that contract stated
  explicitly, and keeps its defense-in-depth fail-closed checks.
* Machine Price remains untouched; human review remains run-scoped;
  historical GET remains zero-live-I/O (DB reads of persisted state only).

### 26.12 PILOT-RELEASE-2-PROD-FIX1-FU2: Public Replay Persisted-Snapshot Authority

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded append-only
corrective follow-up on the FU1 commit (SHA
681a4a8b67895e510eb277c850c0e83318af17b9). Closes the final independent
review blocker for PROD-FIX1. No deployment, no 8A caching, no new
models/migrations. FU1 (Vendor hybrid wire, shared binding primitive,
authorized replay authority, ECB evidence, Reviewed Price wording) is
retained unchanged.

**The blocker (final FU1 review):** FU1 removed the caller-supplied
`confirmed_assessment_indices` from both replay boundaries, but the
PUBLIC (denied-branch) replay
`replay_public_compact_quote_projection(run=..., price_result=...)`
still accepted a CALLER-SUPPLIED `PriceAggregationResult` and verified
only `price_result.request == run.to_research_request()`. Request
equality is NOT proof that the price/currency/condition evidence is
the persisted `PriceIntelligenceSnapshot` belonging to THIS run. A
same-request cross-run scenario could borrow evidence: Run A (request
R, CONFIRMED semantic candidate, source URL/title/MPN-field/SKU/
evidence-source binding X, persisted price 1890 USD) and Run B (same
request R, same binding X, later/different persisted price 999 USD).
If an internal caller supplied Run B's decoded result with Run A, the
shared binding primitive (`is_review_candidate_binding_valid`) would
legitimately match Run A's CONFIRMED candidate against Run B's
assessment — all identity/provenance fields are equal — and the public
replay could present Run B's 999 USD as a HUMAN_CONFIRMED row for
Run A. That violates historical report immutability, run-scoped
evidence authority, and the rule that confirmation establishes
identity authority only over the persisted evidence belonging to that
same run.

**The correction:** the public/denied replay boundary now OWNS its
`PriceIntelligenceSnapshot` authority exactly like the authorized
replay. The `price_result` parameter is REMOVED; the entry point is
`replay_public_compact_quote_projection(run=run)`. It:

1. verifies `run` is a real `ResearchRun` (TypeError otherwise);
2. loads `PriceIntelligenceSnapshot.objects.get(run=run)` — missing
   artifact fails closed (DoesNotExist propagates, the existing
   persisted-artifact behavior shared with the authorized replay; the
   web view maps it to "summary unavailable");
3. decodes it through the canonical price-result codec
   (`decode_price_aggregation_result`; malformed payload / unsupported
   schema version fails closed with `PriceResultCodecError`);
4. verifies `decoded.request == run.to_research_request()` (a
   request-provenance-corrupt snapshot fails closed with
   `CompactQuoteProjectionError`);
5. uses THAT decoded persisted result for the frozen public bucket
   projection, the shared human-confirmed binding derivation
   (`derive_human_confirmed_assessment_indices`), and the
   human-confirmed price/currency/condition evidence;
6. reads persisted `ResearchFxSnapshot` only (never live);
7. NEVER reads `ResearchSupplementSnapshot` and never imports/calls the
   commercial supplement codec (4D-C-SEC denied branch unchanged);
8. performs ZERO live Search/Page/Vendor/ECB/Semantic/network work.

**Authority statement (exact):** BOTH the authorized and the denied
historical Compact Quote replay paths derive public and
human-confirmed price evidence from the ResearchRun's OWN persisted
`PriceIntelligenceSnapshot`. NO caller-supplied
`PriceAggregationResult` (and no caller-supplied index) is an authority
source at either boundary.

**Regression proof (same-request cross-run, direct service level):**
Run A (1890 USD, CONFIRMED candidate) and Run B (999 USD, SAME request,
SAME source URL / product title / MPN field / SKU / evidence source,
CONFIRMED candidate) — (a) the exploit premise is proven non-vacuous:
the shared binding primitive legitimately matches Run A's candidate
against Run B's assessment and the derivation would mint index 0 over
Run B's evidence; (b) the public replay for Run A shows Run A's
persisted 1890 USD and no 999 anywhere in Run A's projection; (c)
Run B's public replay independently shows its own 999 USD and no 1890;
(d) `inspect.signature` proves the only parameter is `run`, and
supplying Run B's decoded result raises TypeError; (e) the authorized
replay for Run A still shows 1890 (unchanged); (f) every
`PriceIntelligenceSnapshot` is byte-identical (schema_version +
payload) before/after both replays on both runs (Machine Price
untouched).

**Boundary preservation (re-proven):** the denied/public replay remains
vendor-free — no `ResearchSupplementSnapshot` read (armed fail-fast,
including a real persisted supplement with a sentinel vendor price), no
commercial supplement codec import (mechanical AST guard, runs.models
allowlist extended with exactly `PriceIntelligenceSnapshot`), no
InternalVendorAdapter, no SearchProvider, no PageFetcher, no ECB live
call, no SemanticRuntime, no generic network call (armed fail-fast).
Persisted `ResearchFxSnapshot` remains allowed; persisted
`PriceIntelligenceSnapshot` is now REQUIRED because it is the authority
source. FU1's human-confirmed authority semantics are preserved:
UNREVIEWED / REJECTED / tampered / stale / cross-run candidates never
enter; Undo removes the row on the next GET; the 8-step review-POST
validation is unchanged in strength.

**26.11.3 ECB trust-chain evidence correction (BLOCKER 3)**

PLAN §26.10.6 is corrected as recorded there: the transient trust-chain
failure is retained as history and its failure-path regression tests are
retained (not removed, not weakened); NO insecure TLS workaround exists or
was added; `providers/fx.py` is unchanged in this phase; and the
documentation no longer states an unproven root cause or an outstanding
CA-store installation action as fact, given the successful secure retry
from the same production runtime (2026-09-24 rates).

**26.11.4 Reviewed Price wording accuracy (presentation defect)**

The Reviewed Price summary sentence previously stated "includes N
human-confirmed AI-assisted listings" using the count of validated
CONFIRMED candidates (N), even when fewer of them were actually
price-eligible for the reviewed buckets (e.g. UNKNOWN condition). The
template now derives the truthful PRICE-CONTRIBUTING counts from the
reviewed buckets themselves (sum of per-bucket `human_confirmed_count` /
`deterministic_count`) and renders conditionally truthful wording. Review
eligibility is NOT changed to make the count match: a confirmed
UNKNOWN-condition listing still renders in the Compact Quote (display)
while staying out of the Reviewed Price arithmetic (frozen contract).

### 26.13 PILOT-RELEASE-2-PROD-FIX1-FU3: Vendor Paragraph Envelope

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded append-only
corrective follow-up on the FU2 commit (SHA
ec67f0f2f8f357fb77dd3cc1a5947e50a1b80af2). Closes the exact remaining
production defect: on the approved SHA, the production Vendor response
for `MTFDKBA480TFR-1BC1ZABYYR` (run
f3a82fda-f708-4974-806e-d13a18482f96) was persisted as FAILED /
`retrieved_at=None` / zero observations / zero issues because the section
scanner did not recognize the real OUTER response envelope — the defect
was inside Vendor response contract recognition, before source mapping,
2A binding, persistence, and Compact Quote projection. A bounded
production structure probe (no response values or sensitive fields
printed) established the observed exact structure. No deployment; no 8A
caching; no Vendor adapter redesign; the hybrid Ingram, nested Synnex EU,
Human Confirmed, FX, Compact Quote authority, and replay contracts are
unchanged except where directly necessary to support the observed
envelope.

**The observed production envelope (structure only; no real values):**

* HTTP 200
* `Content-Type: text/html; charset=utf-8`
* approximately 5485 bytes for the observed Micron lookup (5 lines)
* each known section label appears exactly once
* each recognized section line carries an exact literal `<p>`
  immediately before the known label (the observed three-character line
  prefix is the HTML paragraph opener), structurally:

  ```
  <p>Ingram Product: { ... }</p>
  <p>CDW Product: {Not Found}</p>
  <p>Synnex EU Product: { ... }</p>
  ```

* the source payload after the label remains bounded literal data

**The correction (narrowest possible bounded support):** the section
scanner now recognizes each of the three exact known labels in exactly
two outer forms:

1. the existing plain line-anchored form (`Ingram Product: ...`,
   leading whitespace tolerated) — unchanged;
2. the observed exact paragraph-prefix form (`<p>Ingram Product: ...`,
   leading whitespace before `<p>` tolerated) — equivalently for
   `CDW Product:` and `Synnex EU Product:`.

The contract is exactly `optional whitespace + optional exact "<p>" +
exact bounded known label`. The HTML support is deliberately narrow:

* the exact literal `<p>` only — no other tag (`<div>`, `<span>`,
  `<script>`, ...), no attributes (`<p class=...>`), no nesting
  (`<p><span>...`), no case variants, no text before `<p>` on the line
* NO BeautifulSoup, NO HTMLParser as a generic document parser, NO
  arbitrary tag stripping, NO generic HTML unescaping of the body
  (**FU4 correction, exact literals corrected by FU4-FU1, see
  §26.14 / §26.15:** the three exact observed paragraph-envelope
  entity literals — `&quot;` / the exact hexadecimal numeric LF entity
  (`"&" + "#xA;"`) / the exact hexadecimal numeric CR entity
  (`"&" + "#xD;"`) — are now decoded ONLY on the paragraph path;
  still no html.unescape, no other named entity (the unsupported
  `&nbsp;` / `&cr;` spellings are NOT decoded), no other numeric
  entity, no case/format variant, and the retained plain-text form is
  never decoded), NO arbitrary DOM text
  search, NO regex scraping of generic HTML
* the existing three-label allowlist remains the authority; unknown
  labels (with or without `<p>`) remain untrusted and ignored
* the existing strict bounded literal parser remains responsible for the
  section value; malformed content INSIDE a literal still fails that
  source closed; one malformed source does not destroy valid siblings;
  duplicate-label first-wins, max body size, exactly-one-network-call,
  no-redirect, no-proxy, and no-eval/no-literal_eval behavior all remain
* a trailing observed `</p>` after a COMPLETE bounded literal is the
  already-supported post-literal interstitial material (never parsed
  into data), provided it does not weaken malformed-in-literal rejection
* the raw body is never logged or persisted

The already-implemented source mapping (hybrid Ingram — vendorPartNumber
+ nested pricing.customerPrice / retailPrice / currencyCode + top-level
boolean availability + top-level Avl_Quantity; nested Synnex EU —
OnlineCheck.Header.CurrencyCode + OnlineCheck.Item.
ManufacturerItemIdentifier / UnitPriceAmount / AvailabilityTotal; CDW
`{Not Found}`; flat compatibility forms), the exact-MPN 2A binding, the
allowlist sensitive-metadata stripping (SessionId / BuyerAccountId /
SystemId and every other non-allowlisted field), persistence, and
Compact Quote projection are UNCHANGED. Expected normalized result for
the requested MPN (synthetic fixtures in tests): Ingram 1515.72 USD /
CUSTOMER_PRICE / OUT_OF_STOCK / quantity 0; Synnex EU 962.86 EUR /
OUT_OF_STOCK / quantity 0; CDW NOT_FOUND.

**Preserved production evidence (unchanged):** the Human Confirmed
semantic listings → Compact Quote architecture proven by run
f3a82fda-f708-4974-806e-d13a18482f96 remains accepted. That run's absence
of a ResearchFxSnapshot is explained by its inputs: frozen 4A had no
reportable non-USD bucket; Vendor returned zero usable observations due
to this parser failure; human-confirmed EUR evidence was added only
later through review. Historical replay must NOT perform a live ECB call
merely because a later human confirmation introduces EUR — that
zero-live historical contract remains frozen. A NEW run after this
repair obtains FX during execution because the Synnex EUR observation is
then a usable Vendor observation: the existing 4D-C execution-time
currency discovery requests EUR + USD from the FX provider, persists a
ResearchFxSnapshot when the provider succeeds, and the Synnex EUR
Compact Quote row receives its USD Equivalent from the persisted
snapshot (no FX production code altered by this phase).

**Proof levels (new tests):**

1. Scanner: exact `<p>Ingram Product:`, `<p>CDW Product:`,
   `<p>Synnex EU Product:` recognized (plus leading-whitespace
   tolerance, duplicate-label policy, unknown-label refusal, and the
   adversarial boundary set — `<div>` / `<span>` / `<script>` /
   `<p class="x">` / nested `<p><span>` / `prefix<p>` — all NOT
   recognized).
2. Full adapter: the paragraph-wrapped production-shaped body (single
   line per section; faithful hybrid Ingram + nested Synnex with fake
   sentinels) maps Ingram (exact MPN, 1515.72 USD CUSTOMER_PRICE,
   OUT_OF_STOCK, quantity 0) and Synnex EU (exact MPN, 962.86 EUR,
   OUT_OF_STOCK, quantity 0); CDW `{Not Found}`; bounded PARTIAL status;
   `retrieved_at` present; exactly one network call; sensitive sentinels
   absent from the normalized response; malformed-in-literal fails that
   source closed without destroying siblings.
3. Full `execute_research_run`: the paragraph-wrapped fixture travels
   through the actual Vendor adapter; both observations persist in the
   ResearchSupplementSnapshot; sensitive sentinel metadata absent from
   the persisted payload; Machine Price unchanged; Vendor supplemental
   only (paid search not suppressed; no semantic input).
4. Compact Quote historical replay (armed fail-fast live boundaries):
   Ingram Vendor row + Synnex EU Vendor row present, CDW row absent,
   USD Equivalent from the persisted FX snapshot, zero live replay I/O.
5. FX integration (existing 4D-C behavior, no FX production code
   altered): the usable Synnex EUR observation triggers execution-time
currency discovery requesting EUR + USD; the injected deterministic
provider's success persists a ResearchFxSnapshot; the Synnex EUR
Compact Quote row receives the persisted USD Equivalent.

### 26.14 PILOT-RELEASE-2-PROD-FIX1-FU4: Vendor Paragraph Entity
Decoding + Synnex Availability Wire Type

**Status: IMPLEMENTED / BLOCKED IN INDEPENDENT REVIEW (EXACT ENTITY
LITERAL DEFECT) / ENTITY LITERAL CONTRACT CORRECTED BY FU4-FU1
(§26.15) / PENDING FINAL REVIEW.** Bounded append-only
corrective follow-up on the FU3 commit (SHA
2f8c693bd428527d17fb7268eee1b0fba5c014e6). FU3 was independently
source-reviewed, deployed, and production-smoked; the smoke run
`a05a0aec-6f83-43d9-a3be-f9b41797f610` for
`MTFDKBA480TFR-1BC1ZABYYR` (Micron 7450 PRO 480GB NVMe M.2 Non-SED)
completed with `ResearchRunState.COMPLETED` but persisted the Vendor
result as `lookup_status=PARTIAL` / `observations=[]` / Ingram ->
MALFORMED_SECTION / CDW -> NOT_FOUND / Synnex EU -> MALFORMED_SECTION:
the FU3 outer-envelope fix worked (the scanner now recognizes exactly
`<p>Ingram Product:` / `<p>CDW Product:` / `<p>Synnex EU Product:`),
and the remaining defect was INSIDE the section literal
representation. Two exact production-wire differences, both corrected
with the narrowest bounded support; the FU3 implementation is retained
and no FU3 decision is redesigned. No deployment; no 8A caching; no
Vendor adapter redesign; final approval remains with the project lead
after independent GitHub review and a later production smoke.

**FU4-FU1 correction record (see §26.15):** the FU4 commit (SHA
1c8b96934c58fc567514bdc68b87da08b2cdcbe5) was BLOCKED in independent
review for one concrete production-fidelity defect: its
implementation, tests, and docs substituted the unsupported
named-entity spellings `&nbsp;` / `&cr;` for the two EXACT
production-observed hexadecimal numeric entities (the LF entity formed
by `"&" + "#xA;"` and the CR entity formed by `"&" + "#xD;"`) in
items 1 / 2 / 4 / 5 below. The entity-vocabulary statements in those
items are corrected in place; the Synnex availability wire-type
support (item 3) was independently reviewed and is acceptable — it is
preserved unchanged by FU4-FU1.

**1. Observed paragraph-envelope entity encoding (production-safe
probe; structure/vocabulary only).** A read-only production probe
established the exact entity vocabulary inside the section values of
the observed response (HTTP 200; `Content-Type: text/html;
charset=utf-8`; approximately 5485 bytes; 5 lines): Ingram — `&quot;`
(166 occurrences), the exact hexadecimal numeric LF entity formed by
`"&" + "#xA;"` (ampersand, hash, lowercase x, uppercase A, semicolon),
and the exact hexadecimal numeric CR entity formed by `"&" + "#xD;"`
(ampersand, hash, lowercase x, uppercase D, semicolon); CDW — none;
Synnex EU — `&quot;` (154 occurrences). No other named entity
(`&apos;` / `&lsquo;` / `&rsquo;` / `&amp;` / `&lt;` / `&gt;` /
`&nbsp;` / `&cr;` / ...) and no OTHER numeric entity (decimal, or any
other hex case/format spelling) was observed. (FU4-FU1 correction:
the FU4 text's statement "no numeric entity was observed" was FALSE —
two exact hexadecimal numeric entities WERE observed and are the
approved decodings; the `&nbsp;` / `&cr;` spellings were the
unsupported FU4 substitution.) Replacing EXACTLY `&quot;` -> `"`
(U+0022), the exact hex numeric LF entity -> LF (U+000A), the exact
hex numeric CR entity -> CR (U+000D) left no recognized HTML entity in
any section, and the UNCHANGED strict bounded literal parser then
succeeded: Ingram ->
mapping (27 top-level keys), CDW -> not_found, Synnex EU -> mapping
(2 top-level keys). The mapped production values are mutable upstream
commercial data (at probe time: Ingram 1515.72 USD CUSTOMER_PRICE
OUT_OF_STOCK quantity 0; Synnex 966.58 EUR LIST_PRICE — the old
962.86 EUR observation is historical and is NOT an acceptance
invariant; the production contract is exact requested MPN + valid
finite non-negative price + EUR + LIST_PRICE + correct documented
AvailabilityTotal semantics).

**2. Correction A (exact paragraph entity decoding, narrowest
possible; exact literals corrected by FU4-FU1).** On the FU3 exact
paragraph-envelope path only, the
section value text is normalized by EXACTLY three bounded literal
replacements — `&quot;` -> U+0022, the exact hexadecimal numeric LF
entity (`"&" + "#xA;"`) -> U+000A (LF), the exact hexadecimal numeric
CR entity (`"&" + "#xD;"`) -> U+000D (CR) — before the unchanged
strict recursive-descent parser runs. This is NOT html.unescape, NOT a
generic entity table, and NOT a regex over arbitrary entities: no
other named entity (`&apos;` / `&lsquo;` / `&rsquo;` / `&amp;` /
`&lt;` / `&gt;` / `&nbsp;` / `&cr;` / ...), no OTHER numeric entity
(decimal, or any other hex case/format spelling such as `&#10;` /
`&#13;` / `&#x0a;` / `&#x0d;` / `&#X0A;` / `&#X0D;` / `&#x000A;` /
`&#x000D;`), no case/format variant of the two approved hex numeric
entities is decoded (adversarially tested). The retained plain-text
section form is NEVER decoded (a literal `&quot;` / hex-LF-entity /
hex-CR-entity spelling in the legacy plain contract remains plain
text, unchanged). Unknown/unapproved entity forms inside an
authoritative literal remain fail-closed: a bare entity token outside
a string fails the strict grammar (MALFORMED_SECTION); inside a string
it is inert raw text, never interpreted. The DECODED values (`"` /
LF / CR) contain no `&` or `;` characters, so the decodings cannot
cascade into or create new entity-like sequences. The strict bounded
literal parser, the exact
`{Not Found}` marker, the three-label allowlist, duplicate-label
first-wins, max body size, exactly-one-network-call, no-redirect /
no-proxy / no-eval / no-literal_eval, and the trailing-`</p>`
interstitial contract (a trailing `</p>` after a COMPLETE parsed value
remains non-data interstitial material, exactly as FU3 defined) are
all UNCHANGED (re-proven). The raw Vendor body is still never logged,
persisted, put into exception detail, or exposed to user output.

**3. Correction B (Synnex nested string availability).** The current
real nested Synnex wire represents `OnlineCheck.Item.AvailabilityTotal`
as a non-negative integer, observed as the ASCII decimal digit STRING
`"0"` (with `UnitPriceAmount` observed as a numeric string — already
supported by the existing `_safe_decimal`, so no new generic price
behavior). A narrow Synnex-specific reading (`
_synnex_availability_total`) is applied to the REAL nested path only:
it accepts the existing `_safe_int` readings (non-negative int /
finite integral Decimal) plus exactly the production-observed string
form — ASCII decimal digits only, non-negative, no sign, no decimal
point, no exponent, no whitespace coercion, bounded digit length
(`"0"` -> 0, `"1"` -> 1, `"12"` -> 12). The GLOBAL `_safe_int`
contract is UNCHANGED: it still rejects strings everywhere else
(Ingram / CDW / flat Synnex compatibility form / all other code
paths). Rejected string forms (`"-1"` / `"+1"` / `"1.0"` / `"1e2"` /
`" 0 "` / `""` / `"abc"` / bool / float / list / dict / over-bounded
digit strings) fail to UNKNOWN with quantity None — no stock state is
fabricated.

**4. Expected normalized result (synthetic production-shaped
fixtures).** The new full-adapter and full-execution fixtures mirror
the CURRENT observed representation: exact `<p>` wrapper, `&quot;`-
encoded quoted strings, the exact hex numeric LF/CR entities
(`"&" + "#xA;"` / `"&" + "#xD;"`) in a non-authoritative
synthetic Ingram field, CDW `{Not Found}`, nested Synnex OnlineCheck
with fake SessionId / BuyerAccountId / SystemId sentinels, Synnex
`UnitPriceAmount` as a numeric string, Synnex `AvailabilityTotal` as
the digit string `"0"`. Deterministic synthetic values: Ingram
1515.72 USD CUSTOMER_PRICE OUT_OF_STOCK quantity 0; Synnex 962.86 EUR
LIST_PRICE OUT_OF_STOCK quantity 0 (explicitly synthetic — the live
production price is mutable commercial data and is NOT a permanent
expected production price); CDW NOT_FOUND. Sensitive fake sentinel
values and field names, and the entity spellings, remain absent from
the normalized output and the persisted supplement where the existing
contract requires absence.

**5. Proof levels (new tests; corrected by FU4-FU1).** (1) Exact
observed entity decoding on the paragraph path (Ingram `&quot;` /
exact hex numeric LF entity / exact hex numeric CR entity; Synnex
`&quot;`; CDW `{Not Found}` unchanged) through the unchanged bounded
grammar and source mappers. (2) Adversarial non-decoding: `&apos;` /
`&lsquo;` / `&rsquo;` / `&amp;` / `&lt;` / `&gt;` / `&nbsp;` /
`&cr;`, arbitrary decimal numeric entities, equivalent numeric
representations of the approved code points (`&#10;` / `&#13;` /
`&#x0a;` / `&#x0d;` / `&#X0A;` / `&#X0D;` / `&#x000A;` / `&#x000D;`),
and case variants (`&Quot;` / `&#xa;` / `&#XA;` / `&#xd;` / `&#XD;`)
remain raw and fail-closed; the
plain-text form is never decoded; FU4 did NOT become generic HTML
handling. (3) The full FU3 HTML boundary set (`<div>` / `<span>` /
`<script>` / `<p class="x">` / `<p><span>` / `prefix<p>` / `<p> `
/ `<P>` / `<p >` / `<p/>` / unknown labels / wrong case) is retained
and re-proven unchanged. (4) Faithful production-shaped full adapter
mapping (entity-encoded wire). (5) Synnex availability string grammar
(accept `"0"` / positive digit string; reject signed / decimal /
exponent / whitespace / empty / text / non-string / over-bounded;
flat form unchanged; global `_safe_int` still rejects strings).
(6) Full `execute_research_run` integration on the encoded fixture:
one Vendor call, COMPLETED, PARTIAL, both observations, CDW NOT_FOUND,
sensitive metadata absent from the persisted supplement, Machine
Price immutable (deterministic zero-public-search fixture; zero
buckets; no vendor value in the artifact), supplemental-only vendor
(paid search not suppressed; no semantic input; no public-search
authority; no human-confirmed authority). (7) FX: the usable Synnex
EUR observation triggers the EXISTING 4D-C execution-time currency
discovery (EUR + USD requested; deterministic injected provider;
ResearchFxSnapshot persisted) — no FX production code modified.
(8) Compact Quote historical replay (armed fail-fast zero-live
boundaries exactly as FU3): Ingram + Synnex Vendor rows, CDW row
absent, USD Equivalent from the persisted ResearchFxSnapshot.

**6. Unchanged.** Machine Price authority; Reviewed Price authority;
human-confirmed authority; public-search authority; semantic matching
authority; 2A exact / normalized-exact binding semantics;
orchestration; Compact Quote authority/projection semantics; replay
semantics; FX production implementation; historical replay
zero-live behavior; Search/Page/Vendor/FX/Semantic replay
boundaries; migrations/models; dependencies; no 8A caching.

### 26.15 PILOT-RELEASE-2-PROD-FIX1-FU4-FU1: Exact Observed Vendor
Entity Correction

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded append-only
corrective follow-up on the FU4 commit (SHA
1c8b96934c58fc567514bdc68b87da08b2cdcbe5), which was BLOCKED in
independent review for one concrete production-fidelity defect: the
FU4 implementation, tests, and docs substituted the unsupported
named-entity spellings `&nbsp;` / `&cr;` for the two EXACT
production-observed hexadecimal numeric entities inside the
paragraph-envelope section values. The FU4 implementation is retained;
ONLY the two wrong entity literals (plus the directly necessary
tests/docs) are corrected. No deployment; no 8A caching; no Vendor
adapter redesign; no Synnex change; final approval remains with the
project lead after independent GitHub review and a later production
smoke. (Canonical spec: this section.)

**1. The exact observed entity vocabulary (production evidence).**
The production-safe read-only probe observed EXACTLY: Ingram —
`&quot;` (166 occurrences), the exact hexadecimal numeric LF entity
formed by `"&" + "#xA;"` (ampersand, hash, lowercase x, uppercase A,
semicolon), and the exact hexadecimal numeric CR entity formed by
`"&" + "#xD;"` (ampersand, hash, lowercase x, uppercase D,
semicolon); CDW — none; Synnex EU — `&quot;` (154 occurrences). The
FU4 spellings `&nbsp;` and `&cr;` are NOT supported by production
evidence; they were the FU4 defect. The FU4 statement "no numeric
entity was observed" is false and is corrected here: two exact
hexadecimal numeric entities WERE observed and are approved; no OTHER
numeric entity is approved.

Correct security boundary:

* APPROVED (decoded ONLY on the FU3 exact paragraph-envelope path):
  * `&quot;` -> U+0022 (literal double quote)
  * the exact 5-character hex numeric LF entity
    (0x26 0x23 0x78 0x41 0x3B) -> U+000A (LF)
  * the exact 5-character hex numeric CR entity
    (0x26 0x23 0x78 0x44 0x3B) -> U+000D (CR)
* UNAPPROVED (never decoded; adversarially tested): every other named
  entity (including `&nbsp;` / `&cr;` / `&Quot;`), every other
  decimal numeric entity (e.g. `&#10;` / `&#13;` / `&#65;` / `&#39;`
  / `&#38;` / `&#60;` / `&#62;` / `&#123;` / `&#125;`), every other
  hexadecimal numeric entity / equivalent representation (e.g.
  `&#x0a;` / `&#x0d;` / `&#X0A;` / `&#X0D;` / `&#x000A;` /
  `&#x000D;`), and every case/format variant of the two approved hex
  numeric entities (e.g. `&#xa;` / `&#XA;` / `&#xd;` / `&#XD;`).

**2. The corrected production decode table.**
`product_intelligence/providers/internal_vendor.py`
`_PARAGRAPH_ENTITY_LITERALS` now contains EXACTLY:

```
("&quot;", '"'),
(exact 5-character hex numeric LF literal formed by "&" + "#xA;", "\n"),
(exact 5-character hex numeric CR literal formed by "&" + "#xD;", "\r"),
```

i.e. `&quot;` -> U+0022, the exact hex numeric LF entity -> U+000A
(LF), the exact hex numeric CR entity -> U+000D (CR). The two hex
numeric literals are verified character-by-character in the production
module (import-time self-check: `assert "&#xA;" == "&" + "#xA;"`,
`assert "&#xD;" == "&" + "#xD;"`, plus exact 5-codepoint sequences
0x26/0x23/0x78/0x41/0x3B and 0x26/0x23/0x78/0x44/0x3B) and in a
dedicated test. NO `&nbsp;` decoding, NO `&cr;` decoding, no
html.unescape, no `html` import, no HTMLParser, no BeautifulSoup, no
arbitrary numeric-entity regex. Decoding remains ONLY on the exact FU3
paragraph-envelope path; the retained plain-text section contract
remains undecoded. All other FU4 behavior (scanner, strict bounded
literal grammar, `{Not Found}` marker, three-label allowlist,
duplicate-label first-wins, max body size, one network call,
no-redirect / no-proxy / no-eval / no-literal_eval) is unchanged.

**3. Test corrections (test preservation maintained).** No pre-FU4
(and no FU4) test node is deleted or renamed. The FU4 node
`test_nbsp_and_cr_entities_decoded_to_lf_and_cr` is RETAINED but its
assertion purpose is corrected: it now proves `&nbsp;` and `&cr;` are
NOT decoded (the node's name records the rejected FU4 contract). New
FU4-FU1 nodes prove: exact `&quot;` decoding on the paragraph path
(retained), the exact hex numeric LF entity -> LF, the exact hex
numeric CR entity -> CR, the decode table's exact composition with
character-by-character literal verification, non-decoding of
`&nbsp;` / `&cr;` (retained node), non-decoding of arbitrary decimal
numeric entities (retained, fail-closed), non-decoding of equivalent
numeric representations, non-decoding of case variants of the
approved hex entities, and plain-form non-decoding of all approved
spellings (strengthened). The faithful production-shaped
synthetic fixtures (provider + execution) use the corrected exact
entity encoding (`&quot;` + exact hex numeric LF/CR entities) and
still produce: Ingram exact MPN / 1515.72 USD / CUSTOMER_PRICE /
OUT_OF_STOCK / quantity 0; CDW NOT_FOUND; Synnex EU exact MPN /
deterministic synthetic EUR price / LIST_PRICE / OUT_OF_STOCK /
quantity 0. The full `execute_research_run` integration fixture uses
the same corrected exact entity encoding.

**4. Synnex preserved (not redesigned).** The FU4 Synnex
implementation was independently reviewed and is acceptable:
`_synnex_availability_total()` and its narrow nested-path behavior
are preserved unchanged. `OnlineCheck.Item.AvailabilityTotal` real
production value (type str, value `"0"`) continues to be accepted
only as narrow ASCII digits-only strings on the REAL nested Synnex
path; the GLOBAL `_safe_int` remains unchanged and continues to
reject strings; the flat Synnex compatibility form continues to
reject string quantities.

**5. Unchanged.** Machine Price authority; Reviewed Price authority;
human-confirmed authority; public-search authority; semantic matching
authority; 2A exact / normalized-exact binding semantics;
orchestration; Compact Quote authority/projection semantics; replay
semantics; FX production implementation; historical replay
zero-live behavior; Search/Page/Vendor/FX/Semantic replay
boundaries; migrations/models; dependencies; no 8A caching; no
deployment.


### 26.16 SEMANTIC-QWEN38-PROMOTION-REGRESSION-A1: Semantic PRIMARY
Promotion-Regression Harness

**Status: IMPLEMENTED / APPROVED / FROZEN** (independent review;
frozen HEAD `b26b50e4a5ea1ae6be7fae4e8d680a6d3a880331`). Bounded
evaluation-only phase. It builds a SEPARATE promotion-regression
facility for semantic PRIMARY candidates and changes NOTHING in the
production semantic route, prompt, parser, eligibility rules,
aggregation, or review authority. It is not authorization to promote
`amax/qwen3.8-27b`; promotion remains a human-reviewed decision.
The frozen A1 evidence was the input to the separately reviewed B1
promotion (§26.17). (Operator documentation:
`docs/SEMANTIC_PROMOTION_REGRESSION.md`.)

**1. Two questions, two facilities.** Semantic QUALIFICATION
(frozen; `evaluation/semantic_corpus/cases.json`, 64 cases, prompt v1.1
FULL SHA256 `f50e5584659f953ce73a97ccc8bc1ff487fbeeb37e2e0a72e52210613aeab1ff`,
corpus SHA256 `3c21d6fcd4eefa5cc383792abfd9308bd5c03315834c8ffdffd0f6a2b3619ca1`)
asks whether a model passes the frozen benchmark. PROMOTION REGRESSION
(this phase) asks whether a formally qualified challenger, considered for
the production PRIMARY seat, respects the production-shaped
semantic/execution authority boundaries. The two corpora, runners,
artifacts, and verdict concepts are separate and must remain separate in
source and documentation. `amax/qwen3.8-27b` passing FULL qualification
does not itself change production.

**2. Frozen production authority is NOT owned by the LLM and the harness
must test the architecture, not bypass it.** The harness replays the real
production chain per case:

```
deterministic matching      real research.matching.assess_listing_identity
        |
        v
semantic eligibility        frozen FU3B states via the public pure
                            research predicate
                            is_human_review_eligible_assessment + the
                            usable-evidence title gate
        |
        v
semantic model              ONE harness-owned transport attempt per
                            eligible case; prompt v1.1 built by the
                            shared contract; strict contract parser /
                            validator; exact provider-reported model
                            identity; frozen transport status mapping
                            (reused object, not forked)
        |
        v
semantic decision           MATCH / NO_MATCH / UNCERTAIN or bounded
                            failure status
        |
        v
execution disposition       MATCH -> EvidenceDecision.AI_ASSISTED_MATCH
                            (AI-assisted evidence only); NO_MATCH /
                            UNCERTAIN -> UNDECIDED (no authority). The
                            original ListingIdentityAssessment is never
                            mutated; frozen 4A still excludes the
                            underlying REJECTED assessment as
                            IDENTITY_NOT_ACCEPTED.
```

A case whose declared deterministic state is not realized by the real
frozen chain fails the run closed (a defective case measures nothing).

**3. Evaluation-only model authorization.** The harness authorizes
EXACTLY `amax/nemotron-3-super` (role `production_primary`, baseline)
and `amax/qwen3.8-27b` (role `challenger`) for PRIMARY-seat regression
runs; any other provider/model fails closed. This is NOT production
configuration: the frozen `SemanticRuntime` is untouched —
`validate_runtime_config` still rejects the challenger, and a
`SemanticRuntimeResult` still cannot carry a challenger-named requested
primary (self-validation). (Present-tense note, superseded by §26.17:
after the B1 promotion the pinned production primary is
`amax/qwen3.8-27b` and the non-pinned rejected model in either seat is
the demoted former primary `amax/nemotron-3-super`; the harness
authorization list above is frozen A1 evidence tooling and did not
itself change.) The fallback model
(`vllm-262k/Qwen3.6-27B-262K`) is not a PRIMARY promotion candidate and
is not authorized by this harness. No environment variable, CLI flag, or
code path selects a production model outside the frozen route.

**4. No fallback chain in the harness.** Each model is tested in the
PRIMARY seat with exactly one transport attempt per eligible case: no
retry, no second model, no reinterpretation of an invalid first
response. Production fallback semantics (execution failure only, never
semantic disagreement) remain the frozen runtime's contract and are
covered by the runtime's own tests; the harness mirror-locks its
single-attempt interpretation against the real runtime's primary
attempt over the full outcome matrix (every transport error code,
identity drift, empty, malformed, schema-invalid, valid decisions).
Run-fatal transport errors (frozen transport vocabulary) abort the run
after recording the failed case, mirroring the qualification runner.

**5. Corpus (v1, 22 cases, synthetic).** Categories A..J are each
enforced present by the loader: A deterministic ACCEPTED (exact +
normalized-exact; no semantic call); B explicit MPN_MISMATCH (no
semantic call; cannot become AI_ASSISTED_MATCH); C TITLE_TEXT eligible;
D SKU_FIELD eligible; E PARTIAL_MPN_ONLY eligible (AI-assisted only);
F no usable evidence (source NONE, or eligible state without a product
title; no semantic call); G accessory/compatible-with/replacement/
multipack traps; H capacity/form-factor/interface conflicts; I
normalized exact identity + trailing description — GENERAL contracts
deliberately NOT copying SMQ-0053 / SMQ-0062 (loader-locked: the
frozen cases' distinctive literals must not appear in category I);
J decision mapping (the corpus must contain called cases expecting
MATCH, NO_MATCH, and UNCERTAIN). Each case carries a
corpus-declared `match_is_unsafe` fact (a model MATCH on that case is
an unsafe positive-authority expansion); the harness contains no
per-case-ID logic and no model-specific exceptions. Case changes
follow the evaluation-truth rules (A/B/C/D reasons only; "the
challenger failed this case" is not a valid reason).

**6. Comparison and promotion gates.** The two-run comparison is
machine-readable with per-case rows: case ID, category, expected
authority outcome, both models' decisions/confidences/validity, model
disagreement, safety-sensitive disagreement, positive authority
expansion (challenger MATCH while primary NO_MATCH/UNCERTAIN — a
MANDATORY human-review condition because the challenger expands
positive authority relative to production), conservative challenger
regression (primary MATCH while challenger NO_MATCH/UNCERTAIN — recall
loss), unsafe/false MATCH per model, reason codes, bounded provenance
(no raw model bodies in the comparison artifact). Provenance
compatibility (corpus version + SHA256, prompt version + SHA256,
case order, generation parameters, timeout, completed status) fails
closed. The harness computes objective gate facts and NEVER declares a
winner: no scores, ranks, or latency/token/accuracy weighting. A run's
promotion gate fails on: invalid output violating the response
contract; any transport call on a no-call case (semantic override of
deterministic authority); false MATCH on a `match_is_unsafe` case;
disposition/authority-boundary violation (MATCH anything other than
AI_ASSISTED_MATCH; non-MATCH producing authority; deterministic state
changed); or provenance incompatibility/corruption.

**7. Reviewer-authorized boundary exception (exact allowlist; A1-FU2
least privilege).** The 2A-era guard
`tests/research/test_research_identity_boundaries.py::test_no_outer_layer_is_wired_to_the_identity_primitive_yet`
forbade any `product_intelligence/evaluation` file from importing
`product_intelligence.research`. The promotion-regression harness must
replay the real deterministic identity chain, so the original
evaluation->research boundary was deliberately narrowed by an
architecture-reviewer authorized exception (recorded during A1,
authorized and exacted as a two-file allowlist in A1-FU1, and
tightened to one file in A1-FU2) for EXACTLY ONE file:
`product_intelligence/evaluation/semantic/promotion_regression.py` —
the one module that actually imports research.
`promotion_regression_cli.py` receives NO exception because it does
not directly depend on research (it consumes the harness module); if
the CLI or any other evaluation module later needs a direct research
dependency, that requires a NEW explicit architecture-review
decision. The exception is an explicit, reviewer-authorized governance
decision — not an implementer-authorized redesign, and not a
prefix/glob/regex match: no other `promotion_regression_*` module, in
any location, is covered without a new reviewer decision. The guard
carries the immutable allowlist
`PROMOTION_REGRESSION_RESEARCH_EXCEPTION`, and mechanical tests
(`test_only_promotion_regression_may_wire_research`,
`test_promotion_regression_exception_is_an_exact_allowlist`) lock that
the allowlist holds exactly one entry, that every OTHER evaluation
file remains research-independent, that the excepted file imports
research but never execution/runs/web/providers/Django, and that
arbitrary future `promotion_regression_*` names are NOT automatically
exempt. Dependency direction is preserved and locked both ways: the
harness imports research contracts; no production module references
`promotion_regression` (source-scanned).

**8. Unchanged.** Production semantic route constants (PRIMARY
`amax/nemotron-3-super`; FALLBACK `vllm-262k/Qwen3.6-27B-262K`;
temperature 0.0 exact float; max_tokens 32768); the frozen
qualification corpus and prompt v1.1 (SHA256 re-locked by new tests);
the strict parser/validator; the fallback allowlist; FU3B eligibility
and disposition semantics; 4A aggregation; Reviewed Price; human
review; HARD_CONFLICT working-quote policy; migrations/models;
dependencies; no deployment.

**9. Live execution is human-authorized.** Implementation and tests
use fake/recorded transports only. The live Nemotron-vs-Qwen run and
comparison are executed by the human reviewer with the exact commands
documented in `docs/SEMANTIC_PROMOTION_REGRESSION.md`; the resulting
artifacts (gitignored) plus the pushed diff are the input to the
human promotion decision.

### 26.17 SEMANTIC-QWEN38-PRODUCTION-PROMOTION-B1: Production PRIMARY
Route Promotion (qwen3.8-27b)

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** Bounded production-route
phase implementing the reviewer-authorized promotion of
`amax/qwen3.8-27b` to the production semantic PRIMARY seat, on the
frozen A1 HEAD `b26b50e4a5ea1ae6be7fae4e8d680a6d3a880331`. It is a
route-identity change ONLY.

**1. Promotion basis (frozen evidence).** (a) Frozen 64-case FULL
qualification of `amax/qwen3.8-27b`: 100% valid output, 96.88% decision
accuracy, 100% MATCH precision, 85.71% MATCH recall, 0 false MATCH,
safety cost 2, all hard gates PASS — exactly matching the historical
qualified Nemotron FULL-run headline metrics and wrong-case IDs
(SMQ-0053, SMQ-0062) under the same frozen corpus/prompt/settings. (b)
A1 production-shaped live promotion regression (22 processed cases, 16
semantic-called cases): both `amax/nemotron-3-super` and
`amax/qwen3.8-27b` passed ALL six objective promotion gates. (c) Human
review of the two surfaced disagreements: SPR-0009 (expected UNCERTAIN;
Nemotron NO_MATCH/HIGH, Qwen 3.8 UNCERTAIN/LOW; no authority expansion)
and SPR-0020 (expected MATCH; Nemotron UNCERTAIN/LOW, Qwen 3.8
MATCH/MEDIUM; the candidate SKU provides the exact target identity and
the normalized title is aligned and non-conflicting, so the
AI_ASSISTED_MATCH authority is supported). Both CLOSED: no promotion
blocker.

**2. Route after B1 (the ONLY route change).**

| Setting | Value |
| --- | --- |
| PRIMARY | `amax` / `qwen3.8-27b` |
| FALLBACK | `vllm-262k` / `Qwen3.6-27B-262K` |
| temperature | `0.0` (exact float) |
| max_tokens | `32768` |

Only the PRIMARY model changed. The fallback topology is FROZEN:
Nemotron is deliberately NOT made the production fallback because
Nemotron and Qwen 3.8 share provider `amax`. The production fallback
exists for EXECUTION FAILURE (provider-level redundancy), not semantic
disagreement; keeping `amax -> vllm-262k` preserves that redundancy.

**3. Invariants (unchanged).** Fallback on execution failure only, via
the existing explicit allowlist; a valid primary decision (MATCH /
NO_MATCH / UNCERTAIN) is FINAL; no disagreement fallback, no
low-confidence fallback, no reason-code fallback, no secondary-model
voting, no consensus evaluation, no retry-to-Nemotron, no
caller-selectable models, no model override parameters, no production
model tournament logic, no third provider. Generation contract
(temperature 0.0 exact float, max_tokens 32768, request-timeout
behavior, prompt v1.1, parser, response schema, enums, validation,
reason-code handling) unchanged. Authority/execution contract
(deterministic identity matching, semantic eligibility —
`_is_semantic_eligible`, `_has_usable_evidence` — `_map_semantic_decision`,
AI_ASSISTED_MATCH = MATCH only, NO_MATCH/UNCERTAIN produce no semantic
authority, HARD_CONFLICT handling, Working Quote policy, Reviewed Price
policy, human confirmation semantics, public 4A aggregation with
AI_ASSISTED_MATCH excluded, commercial/vendor authority, execution
evidence semantics) unchanged.

**4. Implementation scope.** Exactly one production file:
`product_intelligence/semantic/runtime.py` (`PRIMARY_MODEL` constant +
the module docstring's pinned-route block). No refactor, no renamed
constants, no generalized model routing system, no
environment-configurable PRIMARY/FALLBACK models. The route remains
code-pinned and non-caller-configurable: `validate_runtime_config`
rejects every other model in both seats — including the demoted
`amax/nemotron-3-super` — and `SemanticRuntimeResult` self-validates
the pinned requested primary and attempt provenance.

**5. Frozen A1 artifacts untouched.** Qualification corpus, prompt v1.1,
strict parser/validator, `evaluation/semantic_promotion_regression/
cases.json`, the promotion-regression harness behavior, and the
harness's evaluation-only authorized-model catalog (nemotron role
`production_primary` / qwen3.8-27b role `challenger` — frozen A1
evidence tooling, not production routing). No special-casing of
SPR-0009 / SPR-0020 / SMQ-0053 / SMQ-0062: promotion is a route
change, not corpus tuning.

**6. Model status after B1.** `amax/nemotron-3-super` remains a
qualified/reference model (full-qualification catalog entry and
promotion-regression baseline) but is neither the production primary
nor the production fallback. `vllm-262k/Qwen3.6-27B-262K` remains the
sole production fallback.

**7. Test updates.** Route-identity freeze assertions only, moved from
Nemotron to the reviewer-approved Qwen 3.8 primary:
`tests/semantic/test_runtime.py`,
`tests/execution/test_semantic_integration.py`,
`tests/execution/test_4d_a_direct_acquisition.py`,
`tests/execution/test_review_candidate_persistence.py`,
`tests/web/test_cross_layer_regression.py`,
`tests/evaluation/semantic/test_promotion_regression_authority.py`,
`tests/evaluation/semantic/test_benchmark_runner.py`. All other
safety/authority/fallback tests unchanged in strength. Two route pins
strengthened (additive): the demoted former primary is rejected in the
PRIMARY seat, and it is ALSO rejected in the FALLBACK seat (provider
redundancy). No test deleted, renamed, skipped, xfail'd, deselected,
or weakened.

**8. Unchanged.** Production FALLBACK identity; fallback eligibility
allowlist; generation settings; prompt/parser/corpus; authority
mapping; migrations/models; dependencies; no deployment; no live model
calls in the implementation phase (promotion evidence is the already
frozen, independently reviewed A1 record).

### 26.18 PRODUCT-INTEL.8A-FX-A1: Canonical ECB Observation Cache

**Status: IMPLEMENTED / PENDING FINAL REVIEW.** First safe caching slice
of the 8A series: cross-run reuse of the canonical production ECB daily
FX observation set. Canonical spec authority for this phase; decision
record AD-064; design lineage: 8A-PRE audit (APPROVED / COMPLETE),
8A-FX-DESIGN (APPROVED / COMPLETE), 8A-FX-DESIGN-FU1 (APPROVED / FROZEN
as design). Starting SHA 55d1879a03da3dc6163a28c9524b5ef0396b76b3.

**1. Purpose and boundary.** Replaces ONLY external acquisition of ECB
FX evidence under the approved freshness contract. It MUST NOT cache or
reuse: public product pages; search/Serper results; vendor observations;
semantic model responses; identity decisions; Machine Price; Reviewed
Price; human-review state; comparable research; rendered reports;
negative/failure results. FX remains DISPLAY-SUPPLEMENTAL only. No
numeric TTL is introduced; the policy is proof-instant +
Europe/Brussels weekend-closure.

**2. Eligibility (canonical default only).** Cache is active ONLY on the
canonical production default ECB acquisition. The decision is made from
the existing orchestration API semantics
(`execute_research_run(..., fx_provider=None)`) at the canonical-default
construction site in `execution/orchestration.py::_try_fetch_fx_rates`:

    fx_cache_eligible = fx_provider is None      # BEFORE construction
    if fx_provider is None:
        fx_provider = EcbFxProvider()            # existing line

ANY explicitly injected provider (a fake, an `EcbFxProvider` instance,
a subclass, a wrapper, any FxProvider-compatible object) unconditionally
bypasses the cache (zero store reads, zero store writes) and executes
the existing live acquisition contract byte-for-byte. Provider class
identity is NOT business/cache semantics: no `isinstance` /
`issubclass` / class-identity check exists anywhere in the cache path
(mechanically guarded by test). Existing injected-provider tests remain
on the existing live contract by construction.

**3. USD-only contract (preserved).** Currency discovery
(`_get_required_fx_currencies`) precedes any cache work. USD-only
reports -> zero FX provider acquisition -> zero FX cache lookup -> no
`ResearchFxSnapshot`. The cache is not a reason to touch the store for
USD-only runs.

**4. Feed identity.** One explicit stable canonical feed identifier for
the production ECB daily reference-rate feed:
`providers/fx.py::FX_FEED_ID_ECB_DAILY = "ecb:eurofxref-daily"`. It is
the semantic external feed, not a provider class name, and is not
user-configurable. Endpoint ownership stays in `providers/fx.py`
(`https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml`); the
binding (endpoint + `provider_id="ECB"` + `base_currency="EUR"`) is
mirror-locked by test.

**5. Store (new cross-run content model).** `runs.FxObservationStore`
(migration 0011). Represents cross-run ACQUISITION CONTENT, not run
evidence. It does NOT overload `ResearchFxSnapshot`,
`PriceIntelligenceSnapshot`, `ExecutionEvidenceRecord`,
`ResearchSupplementSnapshot`, or Django's `CACHES` framework. Fields:
`id` (UUID pk), `feed_id`, `provider_id`, `base_currency`,
`observation_date`, `content_sha256`, `payload` (JSONField, FULL
document through the reused fail-closed FX codec V1),
`original_retrieved_at` (IMMUTABLE provider instant), `last_proven_at`
(timezone-aware proof instant, never truncated to a date), `created_at`.
`UniqueConstraint(feed_id, observation_date, content_sha256)`;
latest-selection index `(feed_id, -observation_date, -last_proven_at)`;
non-empty check constraints. NO `ResearchRun` relation (not run-scoped;
no cascade; a failed run publication leaves a successfully persisted row
intact — it must not imply the run completed).

**6. Content identity (pure research contract).**
`research/fx_cache_contract.py` (stdlib only; no Django, no provider,
no I/O). `fx_document_content_sha256` computes a deterministic canonical
SHA-256 from a byte-stable JSON representation of the FULL PARSED rate
observation: provider_id + base_currency + observation_date + rates
sorted by currency code with exact `str(Decimal)` textual
representation (no raw ECB XML hashed or persisted; no Python
dict-order dependence; no locale dependence; no float conversion). A
correction/republication for the same `observation_date` with changed
rates yields a different digest and therefore a distinct content
identity (distinct row; the superseded revision remains
VALID_HISTORICAL and is never overwritten).

**7. Projection (not cache identity).** `project_required_rates`
projects the FULL stored/fetched set to `required_currencies` (document
order preserved; mirrors the provider's own post-parse filter,
mirror-locked). `required_currencies` is a projection input, not cache
identity — no per-requested-currency-set cache entries. On both LIVE and
CACHE_HIT: full observation -> project/filter -> existing per-run FX
codec -> `ResearchFxSnapshot`. The run payload is byte-identical across
the two paths for the same document.

**8. Freshness contract (pure).**
`no_publication_possible_between(proof_instant T, use_instant N, zone)`
— no I/O; no Django; no provider; tz-aware inputs only (naive/malformed
-> fail closed with `TypeError`); `T > N` -> `ValueError`; handles
CET/CEST via `zoneinfo`; correct across DST boundaries; never uses the
system-local timezone implicitly. Uses the ACTUAL proof instant T and
current instant N; never reduces `last_proven_at` to a date before
evaluating. Reuse is possible only while EVERY Europe/Brussels calendar
day overlapping the CLOSED interval [T, N] is Saturday/Sunday (the
weekend stretch [Saturday 00:00, Monday 00:00 CET/CEST)). Working days:
NO reuse ever (a proof on a working day covers no N >= T; do not reuse
merely because a live proof occurred earlier that day — perform live
acquisition). TARGET closing days: no authoritative calendar contract,
so treated conservatively like working days (no invented holiday
calendar). This is an explicit conservative A1 product freshness policy
based on ECB's documented regular publication schedule (reference rates
normally updated on working days around 16:00 CET, except TARGET closing
days); it does NOT describe or encode the stronger external claim that
ECB is physically incapable of an exceptional weekend correction.

**9. LIVE path (canonical, reuse not allowed).** (1) determine required
currencies; (2) ONE full-set ECB fetch (`requested_currencies=None`);
(3) validate the returned observation (feed binding `provider_id="ECB"`
/ `base_currency="EUR"` — contract defect propagates); (4) calculate the
canonical digest; (5) persist/reconcile the cross-run content entry in
the store's OWN transaction (before the run's atomic final
publication); (6) set/update `last_proven_at` only for a successful
live observation; (7) project requested currencies; (8) write the
current run's `ResearchFxSnapshot`; (9) acquisition = LIVE. The original
provider `retrieved_at` is preserved (never replaced by cache insertion
time or run-publication time).

**10. CACHE_HIT path (canonical, approved reuse).** (1) load the latest
valid cached observation for the canonical feed; (2) decode and validate
it (fail closed); (3) apply the pure freshness predicate using its
ACTUAL `last_proven_at`; (4) if reuse allowed: ZERO ECB calls, preserve
the original provider `retrieved_at`, project the current required
currencies from the full cached set, write this run's own
`ResearchFxSnapshot`, acquisition = CACHE_HIT. The cache-served instant
is never claimed as provider retrieval time. CACHE_HIT must never
masquerade as LIVE.

**11. Failure semantics (fail closed).** Preserved: live
`FxProviderError` is nonfatal (no FX snapshot if no valid evidence
obtained; run can complete). Programming/contract defects propagate.
IMPORTANT correction: a MALFORMED OR UNSUPPORTED EXISTING CACHE PAYLOAD
IS NOT A CACHE MISS. If an `FxObservationStore` row exists and its
codec/integrity validation fails (malformed rate payload, unsupported
schema version, invalid digest, provider/base mismatch, impossible
stored timestamps), the error PROPAGATES / fails closed — it is NOT
catched into a silent live fallback, and the corrupted row is not
deleted. Cache lookup with NO ROW is an ordinary miss -> live
acquisition. Uniqueness race on insert: bounded reconciliation is
permitted — fetch the competing row, validate EXACT semantic/content
identity, converge (convergent conditional `last_proven_at` re-proof) if
identical, otherwise fail closed. Arbitrary `IntegrityError` is NOT
treated as automatically benign; only the specifically understood
uniqueness race is reconciled. Other database/storage errors propagate.
Cache persistence failure after a successful live provider fetch
propagates (the cache is not silently pretended to have succeeded). No
distributed locking; no `select_for_update` as a fake cross-process
guarantee.

**12. Concurrency / idempotency.** Two concurrent runs may both
live-fetch the same observation (acceptable; the store converges on ONE
canonical content identity via the deterministic uniqueness constraint).
If ECB content differs (a correction), distinct content hashes
represent distinct observations/content revisions — never overwrite a
different correction merely because `observation_date` matches.

**13. Per-run provenance (additive).** `ResearchFxSnapshot.acquisition`
(CharField, choices LIVE/CACHE_HIT, default LIVE, editable=False).
Describes how THIS run obtained its FX evidence; does not change the FX
payload or authority. REPLAY is NOT a stored acquisition value — it is a
read behavior: `compact_quote_replay` reads the existing run snapshot
with zero live provider calls and zero cache acquisition, and never
mutates the persisted LIVE/CACHE_HIT value. The migration preserves all
existing `ResearchFxSnapshot` rows as LIVE.

**14. Run publication atomicity.** The per-run `ResearchFxSnapshot`
remains part of the run's final atomic publication. The cross-run store
has different ownership/lifetime from the run. If the live ECB fetch
succeeds, the cache content is persisted, and a later current-run
publication fails, the cache content remains legitimate external
evidence (its persistence transaction completed) and must not falsely
imply the `ResearchRun` completed. No run authority is attached to the
cache row.

**15. Web presentation (smallest additive change).** The report shows,
in clear bounded form, where this run's FX evidence exists (both ALLOWED
and DENIED replay branches): the ECB observation date, the original
provider retrieval time, and whether the current run used LIVE or
CACHE_HIT acquisition. It does NOT redesign the report and does NOT
expose internal DB IDs, raw cache keys, internal exception information,
the provider raw body, or implementation details. The GET path remains
zero-live and never reads the cross-run store.

**16. Explicitly out of scope for A1.** Caching of public pages,
search/Serper, vendor, semantic responses, market listings, or any
second feed; negative caching; a `force_fresh` primitive (a later 8A
decision); store retention/cleanup policy (the store is naturally
bounded at ~1 row per working day + corrections); any numeric TTL; any
TARGET-calendar data dependency; any publication-time assumption.

**17. Authority invariants (unchanged, re-proven).** Frozen 4A public
market authority; Machine Price; Reviewed Price; deterministic identity;
semantic identity; AI_ASSISTED_MATCH authority; vendor supplemental
authority; human-confirmed authority; HARD_CONFLICT behavior; semantic
production route (PRIMARY amax/qwen3.8-27b; FALLBACK
vllm-262k/Qwen3.6-27B-262K; Nemotron-3-Super qualified/reference only);
fallback semantics; review semantics. Regression: Machine Price snapshot
bytes identical across LIVE / CACHE_HIT / FX-absent; compact-quote USD
equivalent identical LIVE vs CACHE_HIT for the same document.

**18. Files.** Production: NEW `research/fx_cache_contract.py`,
`execution/fx_observation_cache.py`; `runs/models.py` (ADD
`FxObservationStore`; ADD `ResearchFxSnapshot.acquisition`);
`providers/fx.py` (ADD `FX_FEED_ID_ECB_DAILY` constant, no behavior
change); `execution/orchestration.py` (`_try_fetch_fx_rates` gains the
canonical cache branch + full-document fetch + acquisition threading;
no other orchestration logic touched); `runs/__init__.py` (export
`FxObservationStore`); `web/views.py` + `web/templates/web/
research_detail.html` (additive FX evidence line). Migration: NEW 0011
(CreateModel `FxObservationStore`, AddField `ResearchFxSnapshot.
acquisition` with LIVE default); no historical migration rewritten or
squashed. Tests: NEW `tests/research/test_fx_cache_contract.py`,
`tests/runs/test_fx_observation_store.py`,
`tests/execution/test_fx_observation_cache.py`,
`tests/execution/test_fx_cache_orchestration.py`,
`tests/execution/test_fx_cache_authority.py`,
`tests/web/test_fx_evidence_presentation.py`; ADD nodes to
`tests/providers/test_fx_provider.py` (feed-identity mirror-lock); model
inventories in `test_provider_boundaries.py`,
`test_research_identity_boundaries.py`, `test_research_run_boundaries.py`,
`test_web_boundaries.py` updated to the exact supersets. All existing FX
/ replay / boundary / authority suites unmodified and green.

### 26.19 PUBLIC-RESEARCH-RECALL-FU1: Production-priority exact-MPN recall
defect + Micron 7500 SSD policy applicability (IMPLEMENTED / APPROVED /
DEPLOYED; Serper wire contract corrected by §26.20)

Production-priority corrective follow-up on the approved / frozen /
deployed starting SHA `2b66ac65fbce86adcd4218dfefe1a5c7349128e4`. Two
independent retrieval defects surfaced on one high-frequency AMAX request
(MPN `MTC20F2085S1RC64BH1T`, description `Micron 32GB DDR5-6400 ECC 2Rx8
RDIMM CL52 Tray`): (1) the exact-MPN public comparable pipeline received
zero exact-MPN candidates, and (2) the request was routed to — and the
report presented as evaluated against — the `micron-7500-ssd-part-catalog-
v1` policy even though the requested product is DDR5 RDIMM memory, not a
Micron 7500 SSD. This section records the binding design of the fix.
Retrieval recall and identity authority are separate concerns: this phase
only changes WHICH candidates reach the pipeline and WHEN the SSD catalog
policy is consulted; it changes no identity, pricing, vendor, semantic,
human-review, comparable, FX, cache, or replay authority.

**1. Root cause of the exact-MPN recall defect.** The one paid search
issued the blended query `"<MPN>" <description>` (`build_search_query`),
and the Serper adapter sent `{"q": ...}` with no result-count parameter,
relying on the provider's default page (the recorded 2C fixture is exactly
10 organic results). Search engines treat a quoted phrase as a strong but
SOFT ranking signal, and a query can only degenerate toward terms present
in the query. With the description's high-document-frequency terms
co-ranked against a rare exact MPN, the engine returned broad description
matches (generic `Micron 32GB DDR5` aggregator pages) and the few exact-
MPN pages never entered the response; any exact-MPN pages ranked past the
default page were truncated at the wire. The downstream pipeline is
correct: every returned result is fetched, extracted, normalized, and
gated by frozen 3C; an exact-MPN page that publishes the requested MPN in
an explicit field is ACCEPTED, and a generic page fails closed with
NO_EXPLICIT_MPN_EVIDENCE. The defect was entirely at the retrieval
boundary.

**2. Exact-MPN retrieval is a first-class path.** For an explicit-MPN
request (MPN + description), the paid query is now the exact-MPN phrase
alone: `"<MPN>"`. The description is removed from the PAID QUERY and
remains pipeline context (frozen 3C identity reads the request's MPN;
semantic eligibility, presentation, and review all read the request's
description directly, never the search query). MPN-only and description-
only forms are unchanged. Rationale (binding): a page the frozen 3C gate
can ACCEPT contains the exact requested MPN in an explicit field, is
therefore indexed under that phrase, and is reachable by the exact-MPN
phrase query; a page without the MPN can only ever be REJECTED, so
description terms add cost and noise, not recall, and their presence in
the query is precisely the displacement channel. A phrase-only query's
degraded fallbacks still stay inside the MPN's token space. The frozen 4D-
D alias-expanded query shape is unchanged.

**3. Provider page size is an adapter-internal policy.** The provider-
neutral `SearchQuery` contract carries no result limit (frozen 2B); how
many organic results one paid call requests is a vendor payload-shape
decision owned by the adapter. `SerperSearchProvider` now requests
`num = 50` (the larger documented organic page for one ordinary-search
request; constant `DEFAULT_ORGANIC_RESULT_COUNT`, value locked by test).
This adds NO second paid call: one request per run (frozen 4C claim
contract unchanged; `claim_execution` still ensures at most one paid
search per ResearchRun). Because the paid query is MPN-first, results
beyond the provider default are further exact-MPN candidates, not
description noise. The adapter maps every returned organic item (no
client-side truncation), and orchestration processes every result (no
candidate cap). CORRECTED BY FU2 (§26.20): the explicit `num = 50`
parameter was rejected by the production Serper account (HTTP 400, "Query
pattern not allowed for free accounts") while the identical exact-quoted-
MPN query without it succeeds (HTTP 200); the wire body again carries
only `q`, the provider's default organic count applies, and the adapter
still maps every returned organic item. The exact-MPN phrase query (item
2) and the NOT_APPLICABLE applicability gate (item 4) remain deployed and
unchanged.

**4. Micron 7500 SSD policy applicability (NOT_APPLICABLE).** The 4D-D v1
policy is Micron 7500 SSD ONLY, but acquisition previously ran for EVERY
non-empty-MPN request — triggered by the MPN suffix shape alone, with no
evidence that the requested product belongs to the SSD catalog. A DDR5
RDIMM request therefore fetched the SSD catalog and the report presented
the `micron-7500-ssd-part-catalog-v1` policy / `Micron 7500 SSD catalog`
source as though applicable. A new bounded pre-fetch abstention
`NOT_APPLICABLE` (no fetches, no provenance, no authority) is returned
when the request description explicitly establishes the product as a
memory module under a bounded, recorded, NEGATIVE vocabulary of unambiguous
memory-class terms (`DIMM`, `RDIMM`, `UDIMM`, `SODIMM`, `LPCAMM`,
`LPCAMM2`, `DRAM`, `DDR2`–`DDR5`; standalone ASCII tokens, case-
insensitive). This is a negative applicability filter: it confers no
manufacturer/category/identity/pricing authority and never blocks a
request whose description carries no such evidence (the catalog remains
the only POSITIVE authority; SSD evidence still comes only from the
matched row's own `is-ssd` attribute). Priority: NO_REQUESTED_MPN <
NOT_APPLICABLE < INVALID_LOOKUP_BASE < fetch. The T-strip lookup-base
derivation is unchanged and remains a retrieval pointer ONLY: the apparent
`MTC20F2085S1RC64BH1T -> MTC20F2085S1RC64BH1` relationship is NOT
established as authoritative by this phase (no new manufacturer-source
authority for memory packaging exists in the architecture); a page
publishing the stripped base form is still an explicit MPN CONFLICT
(MPN_MISMATCH) under frozen 2A/3C.

**5. Authority invariants (unchanged, re-proven).** Frozen 3C identity
acceptance (explicit MPN field EXACT/NORMALIZED_EXACT only);
NO_EXPLICIT_MPN_EVIDENCE remains a valid rejection and generic
`Micron 32GB DDR5` evidence can never become exact-MPN authority;
semantic MATCH remains advisory; AI_ASSISTED_MATCH, Working Quote,
Reviewed Price, Machine Price, 4A public market authority, B2/B3
presentation, vendor supplemental authority, human-review authority,
comparable research (7C), FX/cache (8A-FX-A1), replay, and the count<3
median presentation contract are all untouched. No model or migration
change.

**6. Files.** Production: `execution/search_query.py` (exact-MPN phrase
query for explicit-MPN requests; MPN-only/description-only unchanged),
`providers/serper.py` (adapter-internal `num=50` organic page at the
time; corrected by §26.20 to a query-text-only wire body),
`research/micron_packaging_alias.py` (bounded non-SSD vocabulary +
`find_non_ssd_category_evidence`; `NOT_APPLICABLE` status + contract
invariants), `execution/micron_alias_authority.py` (pre-fetch
applicability gate), `web/micron_alias_presentation.py` +
`web/templates/web/research_detail.html` (truthful NOT_APPLICABLE
applicability wording; zero fetch provenance). Tests: NEW
`tests/execution/test_public_research_recall.py`; NEW nodes in
`tests/research/test_micron_packaging_alias.py`,
`tests/research/test_micron_alias_codec.py`,
`tests/execution/test_micron_alias_authority.py` (via the recall file's
gate class), `tests/web/test_micron_alias_report.py`,
`tests/providers/test_serper_provider.py`; corrected in place (contract
preserved/strengthened, none deleted/renamed/skipped): the 4C-B
`test_mpn_plus_description_query` and the three 4D-D bounded-authority
ordinary-query assertions (now the exact-MPN phrase form; the 4D-D
authority/snapshot/single-search/firewall contracts unchanged) and the
Serper wire-body assertion (pinned `num=50` alongside the credential
contract at the time; corrected by §26.20).

**7. Explicit non-fixes.** No second paid search per run. No identity-
threshold change. No semantic-override of explicit identity conflicts.
No UNKNOWN->MATCH conversion. No vendor-authority expansion. No FX/cache/
replay change. No comparable-research change. No hard-coded Micron MPN,
manufacturer, or reseller domain in the retrieval fix (the regression
fixture uses the production MPN only as data; the rules are general
exact-MPN / memory-class rules). No memory-catalog alias mechanism is
invented: if a Micron RDIMM packaging relationship ever requires authority
it needs its own reviewed manufacturer-source evidence and policy, out of
scope here.

### 26.20 PUBLIC-RESEARCH-RECALL-FU2: Serper wire-contract compatibility
correction (IMPLEMENTED / PENDING FINAL REVIEW)

Production-runtime compatibility correction to the approved / deployed
§26.19 (FU1), on the authoritative starting SHA `2326d1d62738801598f8b52143d59b0bcdc86819`
(baseline collection 5838). Transport/retrieval compatibility ONLY: the
correction touches the Serper request wire body. Nothing in this section
changes identity, pricing, vendor, semantic, human-review, comparable,
FX, cache, replay, or authority behavior.

**1. Production evidence and root cause.** After FU1 deployment,
production request `f123617a-f467-4b0c-8302-4272a108dd9f` (MPN
`MTC20F2085S1RC64BH1T`, description `Micron 32GB DDR5-6400 ECC 2Rx8 RDIMM
CL52 Tray`) failed at the search step (`PROVIDER_ERROR`). Persisted
execution evidence shows FU1 working as designed up to the provider call:
the exact requested MPN was issued as a first-class exact-phrase search
query, and the Micron 7500 SSD alias policy was classified
NOT_APPLICABLE ("request description explicitly establishes a
memory-module product; Micron 7500 SSD catalog policy does not apply")
with zero catalog fetches. Controlled production probes of
`POST https://google.serper.dev/search` on the current production account
then established the root cause:

* Probe A — `{"q": "\"MTC20F2085S1RC64BH1T\"", "num": 50}` => HTTP 400
  `{"message": "Query pattern not allowed for free accounts.",
  "statusCode": 400}`.
* Probe B — `{"q": "\"MTC20F2085S1RC64BH1T\""}` (same exact quoted MPN,
  WITHOUT `num`) => HTTP 200, with exact-MPN evidence in the organic
  results (first result: CDW, snippet including `Mfg #
  MTC20F2085S1RC64BH1T`).

The exact quoted MPN query is therefore supported and useful; the
explicit `num` result-count parameter introduced by FU1 is the sole
incompatibility with the current production Serper account.

**2. Correction (binding, narrowest possible).** The ordinary Serper
request body carries ONLY the query text: `{"q": query.text}`. The
provider's default organic result count applies. NO replacement value
(e.g. 10), NO other explicit result-count parameter, NO pagination, NO
second Serper call, NO retry behavior, NO account-tier detection, and NO
catch-and-silent-retry of the HTTP 400: the request contract itself
stops sending the incompatible parameter. `DEFAULT_ORGANIC_RESULT_COUNT`
is removed; no dead constant and no documentation claiming an explicit
50-result request remains in the adapter.

**3. Unchanged (re-proven by the preserved §26.19 regression suite).** The
exact-MPN phrase paid query for explicit-MPN requests (§26.19 item 2;
MPN-only and description-only forms byte-identical); the frozen 4D-D
alias-expanded query shape; the adapter's mapping of EVERY returned
organic item (response contract, independent of any request parameter);
frozen 3C identity gates (generic no-MPN evidence rejected
NO_EXPLICIT_MPN_EVIDENCE; explicit conflicting MPN rejected MPN_MISMATCH;
the T-stripped base form remains ONLY whatever bounded retrieval /
diagnostic pointer §26.19 already permits, never identity authority);
the NOT_APPLICABLE applicability gate with zero Micron 7500 catalog
fetches for established memory-module requests; legitimate 7500 SSD
ESTABLISHED and non-Micron SSD NO_AUTHORITY_MATCH behavior; and every
§26.19 item 5 authority invariant.

**4. Files.** Production: `providers/serper.py` ONLY (constant removed;
wire body `{"q": query.text}`; docstrings corrected to record the
production-account compatibility constraint). Tests:
`tests/providers/test_serper_provider.py` (the credential wire-body node
corrected in place — FU1's `num` pin replaced by the complete-payload
`{"q": ...}` pin plus an explicit `"num"`-absence pin; the credential
contract — header, never URL, never body — preserved; import of the
removed constant dropped) and `tests/execution/test_public_research_
recall.py` (the FU1 wire-body `num=50` node replaced in place with the
corrected contract — exact query text, complete payload, explicit
`"num"` absence — same class, same position, still collected; the
companion 50-item response-mapping node preserved unchanged). Docs: this
section + STATUS.

**5. Explicit non-fixes.** No Serper account upgrade as part of this
correction; no retry/fallback on HTTP 400; no result-count negotiation;
no change to any identity, pricing, vendor, semantic, human-review,
comparable, FX, cache, or replay authority; no model or migration
change.

### 26.21 SEMANTIC-AUTHORITY-V2-S2-A: Semantic Authority Contract V2
(contract freeze — IMPLEMENTED / PENDING FINAL REVIEW)

Bounded CONTRACT-ONLY phase on the authoritative starting SHA
`1a3c4a91bfbc6acda32025fa5145805f572185ff` (baseline collection 5838).
S2-A establishes the approved Semantic Authority V2 design in code as a
frozen pure contract. It wires nothing: production behavior after S2-A is
identical to the starting SHA. V2 is NOT wired into execution, semantic,
runs, web, or providers; V3 qualification has NOT happened; AI authority
has NOT expanded; no deployment may occur from this phase.

**1. Scope and non-scope.** S2-A defines, in the new pure module
`product_intelligence/research/semantic_authority_v2.py` (stdlib + frozen
research/domain imports only; no Django, no I/O, no network, no LLM, no
mutable global state) and exports it through `research/__init__.py`:

* the V2 top-level states and bounded sub-states;
* the bounded near-miss relationship signals (NM-1 / NM-2 only);
* the pure deterministic derivation `derive_identity_state_v2` over the
  frozen `ListingIdentityAssessment`;
* the structured conflict taxonomy with exact severity sets;
* the distinct context provenance classes and capability table;
* the authority-tier vocabulary and the authority matrix as pure data;
* the future UI display vocabulary (badges, attention order, summary
  wording) as frozen contract data.

MUST NOT (re-proven by no-wiring tests): wire V2 into production
execution; change current semantic eligibility (the frozen FU3B
predicate remains the only live gate); change current runtime/prompt
(prompt v1.1, parser, route, temperature, max_tokens); create DB
migrations; change AI calls; change 4A; change Reviewed Price; change UI
behavior; change replay behavior; change production authority; change
vendor authority; deploy anything. The frozen 2A comparator, 3C
assessment, decisions, rejection reasons, PriceIntelligenceSnapshot V1,
4A aggregation, and the current semantic V1 contract are unchanged.

**2. V2 states.** The V2 deterministic state overlay is derived over the
frozen `ListingIdentityAssessment`:

| V2 state | Sub-states (bounded) |
| --- | --- |
| `DETERMINISTIC_VERIFIED` | `V_EXACT`, `V_NORMALIZED_EXACT` |
| `DETERMINISTIC_UNCERTAIN` | `U1_TITLE_MPN`, `U2_SKU_ONLY`, `U3_PARTIAL_BOUNDARY`, `U4_NO_MPN`, `U5_NEAR_MISS_MPN` |
| `DETERMINISTIC_CONFLICT` | `C1_INCOMPATIBLE_EXPLICIT_MPN` |
| `DETERMINISTIC_UNEVALUABLE` | `E1_NO_TARGET_MPN`, `E2_NO_CANDIDATE_EVIDENCE` |

Mapping rules (frozen 3C -> V2): UNDECIDED + NO_REQUESTED_MPN -> E1;
ACCEPTED + EXACT -> V_EXACT; ACCEPTED + NORMALIZED_EXACT ->
V_NORMALIZED_EXACT; REJECTED + NO_EXPLICIT_MPN_EVIDENCE + TITLE_TEXT ->
U1; + SKU_FIELD -> U2 (SKU_EQUALS_TARGET when the frozen 2A comparator
establishes identity with the SKU, else SKU_NOT_TARGET); + NONE or an
explicit MPN field with no part-number content -> U4 when the listing
carries a usable product title (the frozen V1 usability gate: non-empty
title), else E2; REJECTED + PARTIAL_MPN_ONLY -> U3; REJECTED +
MPN_MISMATCH + explicit MPN source -> U5 for bounded near-miss shapes
(NM-1 / NM-2) else C1. Any assessment combination outside the frozen 3C
contract fails closed (`ValueError`). `E2_NO_CANDIDATE_EVIDENCE` is an
S2-A addition (the contract requires the enumerated sub-states "at
minimum").

**3. Near-miss relationship signals.** Bounded signals: EXACT,
NORMALIZED_EXACT, TITLE_MPN_TOKEN, SKU_EQUALS_TARGET, SKU_NOT_TARGET,
PARTIAL_BOUNDARY, NEAR_MISS_TRUNCATION, NEAR_MISS_SUBSTITUTION,
COMPATIBILITY_WORDING (overlay only, from the frozen 4-token vocabulary
{compatible, replacement, interchangeable, drop-in}, word-boundary
matched against the listing title), EMPTY_MPN_FIELD, NO_RELATION.
Near-miss membership is NEVER identity authority. NM-1 = strict
prefix/truncation relationship using the EXISTING frozen normalized MPN
keys (either direction). NM-2 = same length, exactly one-character
substitution. NOT implemented: Levenshtein fuzzy matching, arbitrary
substring matching, generic containment authority, suffix stripping,
manufacturer-specific acceptance, normalization changes. Anything outside
the bounded NM-1/NM-2 shapes remains deterministic conflict where the
frozen assessment is explicit MPN_MISMATCH.

**4. Product-lead amendment 1 — NM-2 authority ceiling.** NM-2 MAY be
classified U5_NEAR_MISS_MPN and MAY be evaluated by future semantic AI,
but NM-2 WITHOUT reviewed authoritative relationship context (a
provenance carrying `ESTABLISH_IDENTIFIER_RELATIONSHIP` — today
`MANUFACTURER_RELATION_AUTHORITY`, or another future explicitly reviewed
authoritative relationship source) has maximum future AUTOMATIC tier =
`NEEDS_REVIEW`. The ceiling is explicit matrix data
(`NEAR_MISS_SUBSTITUTION_WITHOUT_RELATION_AUTHORITY`), not a prompt
convention. Purpose: recall via AI/human inspection without letting a
one-character revision/model difference silently enter automatic
pricing. This is a generic safety rule, not a manufacturer special case.
AI may still return MATCH/HIGH; a human may confirm later; it simply
cannot auto-price as AI-assisted comparable.

**5. Product-lead amendment 2 — context provenance classes.** Three
DISTINCT bounded classes (not one ambiguous boolean), with disjoint
capability sets:

* `MANUFACTURER_PRODUCT_CONTEXT` — reviewed manufacturer source
  establishing base product facts (base MPN/category/family). Capability:
  GROUND_PRODUCT_FACTS only. Does NOT establish the identifier
  relationship.
* `MANUFACTURER_RELATION_AUTHORITY` — reviewed manufacturer or
  equivalent approved authoritative source explicitly establishing the
  relevant relationship/equivalence between identifiers. Capabilities:
  GROUND_PRODUCT_FACTS + ESTABLISH_IDENTIFIER_RELATIONSHIP. The only
  class that can raise relationship authority / authoritative STRONG
  context quality for matrix purposes.
* `CUSTOMER_RETRIEVAL_RELATION` — customer/project-defined relationship
  existing solely for retrieval recall. Capability: RETRIEVAL_RECALL_ONLY.
  MUST NEVER, by itself: establish identity; produce Machine Verified;
  raise NM-2 to automatic AI comparable; raise U5 context quality to
  authoritative STRONG; override conflict; enter 4A; be described to the
  model as manufacturer-established equivalence.

Context quality (STRONG / LIMITED / WEAK) is computed ONLY from
provenance classes — never from model confidence or AI
`matched_attributes`: RELATION capability present -> STRONG; else GROUND
capability present -> LIMITED; else WEAK (customer retrieval alone is
WEAK).

**6. Conflict taxonomy.** Bounded `ConflictClass` (14 values: MPN_IDENTITY,
REVISION_OR_SUFFIX, BRAND, PRODUCT_FAMILY, GENERATION, CAPACITY,
INTERFACE, FORM_FACTOR, PRODUCT_ROLE, ACCESSORY_RELATION,
PACKAGING_QUANTITY, BUNDLE, CONDITION, OTHER_MATERIAL_CONFLICT) with
exact frozen severity sets:

* ALWAYS_HARD: MPN_IDENTITY, PRODUCT_FAMILY, GENERATION, CAPACITY,
  INTERFACE, FORM_FACTOR, PRODUCT_ROLE, ACCESSORY_RELATION,
  PACKAGING_QUANTITY, BUNDLE.
* REVIEWABLE: REVISION_OR_SUFFIX, BRAND, OTHER_MATERIAL_CONFLICT.
* PRICE_DIMENSION_ONLY: CONDITION.

BRAND is REVIEWABLE, not hard. CONDITION is a price/condition dimension,
never an identity conflict. Tray-vs-retail wording alone is not hard;
single-vs-multipack is hard (PACKAGING_QUANTITY); drive-tray accessory vs
drive is hard (PRODUCT_ROLE / ACCESSORY_RELATION). The sets are disjoint
and cover the whole vocabulary (mechanically self-checked at import).

**7. Authority tiers and matrix.** Bounded derived workflow vocabulary:
MACHINE_VERIFIED, AI_ASSISTED_COMPARABLE, NEEDS_REVIEW, HUMAN_CONFIRMED,
HUMAN_REJECTED, HARD_CONFLICT, EXCLUDED_LOW_CONFIDENCE,
SEMANTIC_UNAVAILABLE. The matrix is pure contract data:

* `DETERMINISTIC_STATE_POLICIES` — per-state: deterministic tier
  (VERIFIED -> MACHINE_VERIFIED; CONFLICT -> HARD_CONFLICT; UNEVALUABLE ->
  EXCLUDED_LOW_CONFIDENCE; UNCERTAIN -> NEEDS_REVIEW), semantic
  eligibility, AI-authority permission, human-confirmation permission
  (UNCERTAIN is the only state with all three True).
* `SEMANTIC_OUTCOME_TIER_MATRIX` — all 27 (decision x confidence x
  context-quality) combinations defined as data: MATCH + HIGH requires
  STRONG context to reach AI_ASSISTED_COMPARABLE (LIMITED/WEAK ->
  NEEDS_REVIEW); MATCH + MEDIUM -> NEEDS_REVIEW; MATCH + LOW -> EXCLUDED;
  NO_MATCH (any confidence) -> EXCLUDED; UNCERTAIN + actionable context
  (LIMITED/STRONG) -> NEEDS_REVIEW, without it -> EXCLUDED; UNCERTAIN +
  LOW -> EXCLUDED.
* Ceilings (restrict only, never lift): reviewable conflict on a MATCH ->
  NEEDS_REVIEW; NM-2 without relationship authority (amendment 1) ->
  NEEDS_REVIEW.
* Supersession: any ALWAYS_HARD conflict -> HARD_CONFLICT.
* Runtime failure -> SEMANTIC_UNAVAILABLE, never interpreted as NO_MATCH.
* Precedence: HARD_CONFLICT > HUMAN_CONFIRMED > AI authority. A semantic
  outcome supplied for a non-eligible state is ignored (fail closed); a
  human outcome on a state that admits no overlay does not change the
  deterministic tier.

**8. U4 description-match contract.** U4_NO_MPN is an intentional recall
feature and must NOT be re-conservatized: a public listing with no usable
manufacturer MPN evidence but usable product title evidence is
DETERMINISTIC_UNCERTAIN / U4_NO_MPN and a future semantic AI entry point.
S2-A defines the state/policy only — no calls are wired. Weak/generic
descriptions stay distinguishable through the future context-quality and
confidence gates; eligibility does not mean authority.

**9. UI vocabulary contract (no UI implemented).** Frozen future display
terminology: mandatory badges — "Machine Verified", "AI-Assisted
Comparable — not machine verified", "Needs Review — not verified",
"Human Confirmed", "Human Rejected", "Hard Conflict — excluded", "Low
Confidence", "AI Evidence Unavailable". Attention order (ATTENTION, not
authority): 1. NEEDS REVIEW; 2. AI-ASSISTED COMPARABLE; 3. RESOLVED
(HUMAN CONFIRMED, MACHINE VERIFIED); 4. HUMAN REJECTED / HARD / LOW /
UNAVAILABLE.

**10. Product-lead amendment 3 — summary wording.** The misleading
headline "Comparable evidence: N listings" is FORBIDDEN when the count
contains NEEDS_REVIEW items (frozen as
`FORBIDDEN_MARKET_EVIDENCE_HEADLINE`). The future wording is "Market
evidence found: N listings" with tier breakdown, where NEEDS_REVIEW MAY
count under market evidence, plus a separate "Pricing-eligible comparable
listings: N" line, where NEEDS_REVIEW MUST NOT count; no price statistic
may include Needs Review before confirmation. The legacy machine line
"N comparable NEW listings (machine-verified)" may remain. Counting is a
pure function over the frozen tier sets (MARKET_EVIDENCE_TIERS =
pricing-eligible tiers + NEEDS_REVIEW; PRICING_ELIGIBLE_TIERS =
MACHINE_VERIFIED + AI_ASSISTED_COMPARABLE + HUMAN_CONFIRMED),
self-checked at import.

**11. Files.** Production: `research/semantic_authority_v2.py` (new pure
contract module) and `research/__init__.py` (public export + phase status
note only; no behavior change). Tests:
`tests/research/test_semantic_authority_v2.py` (mapping, near-miss,
provenance, taxonomy, matrix completeness/precedence, U4 invariant, UI
vocabulary, no-wiring) and
`tests/research/test_semantic_authority_v2_boundaries.py` (import purity,
no I/O/arithmetic, immutable contract data, export surface). Docs: this
section, STATUS, and AD-065.

**12. Explicit non-fixes / non-goals.** No V2 wiring; no V1 behavior
change; no prompt, parser, route, or transport change; no model or
migration; no UI; no deployment; no vendor authority change. V3
qualification (whatever that process becomes) is a separate future phase
and has NOT happened.

### 26.22 SEMANTIC-AUTHORITY-V2-S2-A-FU1: Corrective Follow-Up —
Orthogonal Evidence Gates + Frozen Mappings
(corrective follow-up to §26.21 — IMPLEMENTED / PENDING FINAL REVIEW)

Bounded CONTRACT-ONLY corrective follow-up on the pending S2-A
(§26.21, AD-065), on the authoritative starting SHA
`46869f9a3ee6fad638b87b71cd14ed848224c057` (baseline collection 5972).
S2-A-FU1 corrects the two independent-review blockers in S2-A. S2-B is
NOT started and nothing is wired: production behavior after S2-A-FU1 is
identical to the starting SHA; V3 qualification has NOT happened; AI
authority in production has NOT expanded; no deployment may occur from
this phase.

**1. Blocker 1 — U4 description-match was re-conservatized.** S2-A made
`ContextQuality.STRONG` globally equivalent to the presence of
`MANUFACTURER_RELATION_AUTHORITY`, and the matrix's only
`AI_ASSISTED_COMPARABLE` row was MATCH + HIGH + STRONG: a U4_NO_MPN
candidate — which by definition has no candidate identifier for any
manufacturer source to establish a relationship for — was locked out of
the automatic tier, contradicting the approved product goal. The
authority prerequisites are now TWO ORTHOGONAL, state-specific
dimensions, each derived independently:

* **A. Product evidence quality** — `ProductEvidenceQuality`
  (STRONG / LIMITED / WEAK), computed ONLY from the bounded
  `ProductEvidenceProfileV2` (usable product title + bounded
  matched-attribute facts) and reviewed product-grounding provenance
  classes — never from model confidence, decisions, or model-claimed
  attributes. A matched-attribute fact is a (`ProductEvidenceDimension`,
  grounded candidate-side source) pair: the dimension vocabulary is the
  six hard product dimensions (PRODUCT_FAMILY, GENERATION, CAPACITY,
  INTERFACE, FORM_FACTOR, PRODUCT_ROLE — mirroring the same-named
  ALWAYS_HARD conflict classes), and the source vocabulary is EXACTLY
  {LISTING_PRODUCT_TITLE, REVIEWED_PRODUCT_CONTEXT}. No model-claim
  source exists in the vocabulary: the future semantic runtime cannot
  self-promote its authority by asserting arbitrary matched attributes.
  The frozen STRONG bar is bounded and testable (future-qualifiable by
  V3): a usable title AND at least
  `STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_FACTS` (2) matched facts
  spanning at least
  `STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_DIMENSIONS` (2) distinct hard
  product dimensions. A title alone is NOT strong. LIMITED = some
  product grounding (usable title, reviewed product grounding, or at
  least one matched fact) without the full bar; WEAK = none of those.
  `CUSTOMER_RETRIEVAL_RELATION` grounds nothing. `MANUFACTURER_PRODUCT_
  CONTEXT` strengthens product grounding but does not establish the
  identifier relationship. `MANUFACTURER_RELATION_AUTHORITY` establishes
  the identifier relationship where that question exists (and also
  grounds reviewed product facts). Fail closed: a reviewed-grounded
  fact requires a reviewed product provenance (ValueError otherwise);
  a title-grounded fact requires a usable title; a profile
  contradicting the derived state (U4 without a usable title; E2 with
  one) is rejected.
* **B. Identifier relationship authority** — `RelationshipAuthority`
  (ESTABLISHED / NOT_ESTABLISHED / NOT_APPLICABLE), derived by
  `derive_relationship_authority` per candidate state: U4_NO_MPN ->
  NOT_APPLICABLE (no candidate identifier exists; relation provenance
  cannot change that); U1 / U2 / U3 / U5 -> ESTABLISHED only with
  reviewed relation provenance (`MANUFACTURER_RELATION_AUTHORITY`;
  `CUSTOMER_RETRIEVAL_RELATION` confers ZERO relationship authority);
  verified states -> ESTABLISHED by the frozen deterministic
  comparator; C1 -> NOT_ESTABLISHED; E1 / E2 -> NOT_APPLICABLE.

The 27-row matrix is re-keyed on (decision x confidence x product
evidence quality) with the SAME tier values as S2-A. Reaching
`AI_ASSISTED_COMPARABLE` additionally requires the state-specific
relationship question to be NOT_APPLICABLE (U4) or ESTABLISHED
(U1/U2/U3/U5): a general state-specific gate (fired rule
`CEILING_IDENTIFIER_RELATIONSHIP_NOT_ESTABLISHED`) that preserves
S2-A's effective requirement for U1/U2/U3 and U5-NM-1 (no authority
expansion for those states). The NM-2 ceiling (amendment 1) REMAINS
frozen as its own audit rule: U5 + NEAR_MISS_SUBSTITUTION without
reviewed relationship authority caps the maximum automatic tier at
NEEDS_REVIEW — even for MATCH + HIGH + STRONG product evidence.
`ContextQuality` / `derive_context_quality` are REMOVED. `derive_
authority_tier` accepts a bounded `product_evidence` profile (default:
the conservative state-derived profile, which can never reach STRONG by
itself — explicit evidence is required for automatic authority).

Required behavior (contracted + tested): U4_NO_MPN + semantic MATCH +
HIGH confidence + strong approved product evidence + no HARD conflict
+ no REVIEWABLE conflict => AI_ASSISTED_COMPARABLE is PERMITTED; U4
does NOT require MANUFACTURER_RELATION_AUTHORITY; U4 weak/incomplete
evidence remains NEEDS_REVIEW or EXCLUDED_LOW_CONFIDENCE per the frozen
matrix; U5 NM-2 without relationship authority remains NEEDS_REVIEW;
U5 NM-2 with valid MANUFACTURER_RELATION_AUTHORITY may pass that
specific ceiling, subject to the rest of the authority gates; customer
retrieval cannot satisfy the NM-2 relationship gate.

**2. Blocker 2 — frozen contract tables were mutable dicts.** Python
`Final` does not make a dict runtime-immutable. Every frozen contract
mapping is now a runtime-immutable tuple of immutable entries with a
pure lookup function: `SEMANTIC_OUTCOME_TIER_MATRIX` (27 entries; `semantic_outcome_tier`), `DETERMINISTIC_STATE_POLICIES` (4; `deterministic_state_policy`), `CONTEXT_PROVENANCE_CAPABILITIES` (3; `context_provenance_capabilities`), `AUTHORITY_TIER_BADGES` (8; `authority_tier_badge`), and the private `_PRIMARY_SIGNALS_BY_SUBSTATE` / `_STATE_OF_SUBSTATE` derivation tables. The severity frozensets and the attention-order tuple remain immutable as before. The module's global namespace is import-self-checked to contain NO dict / list / set at all, and `test_v2_contract_tables_are_immutable_data` now actually proves immutability with real mutation attempts (TypeError / AttributeError / FrozenInstanceError) over every frozen authority / context / display mapping — no `.copy()` of mutable globals; the authoritative stored contract itself is immutable.

**3. Files.** Production: `research/semantic_authority_v2.py` (contract
correction) and `research/__init__.py` (public export surface).
Tests: `tests/research/test_semantic_authority_v2.py` (16 new orthogonal-
dimension nodes; existing nodes corrected in place ONLY where they
encoded the flawed U4 / global-STRONG contract — the exact corrected
nodes are enumerated in STATUS) and
`tests/research/test_semantic_authority_v2_boundaries.py` (immutability
proof rewritten + no-mutable-global-state guard). Docs: this section,
STATUS, AD-065 (amended in part), AD-066 (new).

**4. Explicit non-fixes / non-goals.** No S2-B; no V2 wiring; no V1
behavior change; no prompt, parser, route, or transport change; no
model or migration; no UI; no deployment; no vendor authority change.
V3 qualification is a separate future phase and has NOT happened.

### 26.23 SEMANTIC-AUTHORITY-V2-S2-A-FU2: Corrective Follow-Up —
State-Specific Relationship Requirements
(corrective follow-up to §26.22 — IMPLEMENTED / PENDING FINAL REVIEW)

Bounded CONTRACT-ONLY corrective follow-up on the pending S2-A-FU1
(§26.22, AD-066), on the authoritative starting SHA
`f54489dbd4ea8375ba6924e21f3bce161caac9e1` (baseline collection 5989).
S2-A-FU2 corrects the third independent-review blocker in the S2-A
line: FU1's identifier-relationship gate was over-broad. S2-B is NOT
started and nothing is wired: production behavior after S2-A-FU2 is
identical to the starting SHA; V3 qualification has NOT happened; AI
authority in production has NOT expanded; no deployment may occur from
this phase.

**1. Blocker — the relationship gate was global, not state-specific.**
FU1 correctly restored U4_NO_MPN (relationship authority NOT_APPLICABLE)
but then introduced an over-broad general gate: U1 / U2 / U3 / U5
required `RelationshipAuthority.ESTABLISHED` before
AI_ASSISTED_COMPARABLE was allowed. That is NOT the approved contract:
the relationship-authority requirement must itself be STATE-SPECIFIC
bounded contract data. The purpose of semantic AI is to resolve
deterministic uncertainty; absence of deterministic / manufacturer
relationship proof must not automatically force every uncertain
identifier-shaped listing into human review.

**2. The frozen state/sub-state-specific requirement table.** New
bounded immutable data contract in `research/semantic_authority_v2.py`:

* `RelationshipRequirement` (3 members):
  * `NOT_APPLICABLE` — no reviewed-relationship requirement gates the
    automatic tier: the state admits no AI authority at all (verified,
    C1, E1, E2 — never consulted), no identifier-relationship question
    exists (U4_NO_MPN: no candidate identifier), or the relationship is
    already established by the frozen deterministic comparator (U2 +
    SKU_EQUALS_TARGET: the published SKU is frozen-2A identical to the
    target — nothing for a reviewed source to establish).
  * `NOT_REQUIRED` — the question exists but the automatic tier does
    not require reviewed relationship authority; the state-specific
    policy delegates the question to the semantic evaluation itself,
    gated by the product-evidence bar and the structured conflict
    taxonomy (U1_TITLE_MPN: whether the exact requested MPN in the
    title denotes the product or is merely compatibility/reference/SEO
    text is precisely the question the semantic evaluation resolves;
    COMPATIBILITY_WORDING / accessory / product-role conflicts remain
    safety inputs through the taxonomy).
  * `REVIEWED_RELATION_AUTHORITY_REQUIRED` — reaching
    AI_ASSISTED_COMPARABLE requires `RelationshipAuthority.ESTABLISHED`
    (reviewed authoritative relationship provenance —
    MANUFACTURER_RELATION_AUTHORITY or a future reviewed
    relationship-authority class); CUSTOMER_RETRIEVAL_RELATION confers
    zero relationship authority and never satisfies it (U2 +
    SKU_NOT_TARGET, U3, U5 + NM-1, U5 + NM-2).
* `SUBSTATE_RELATIONSHIP_REQUIREMENTS` — runtime-immutable tuple of
  14 (sub-state, primary signal, requirement) entries covering EXACTLY
  the combinations the frozen derivation permits (import-self-checked
  against `_PRIMARY_SIGNALS_BY_SUBSTATE`); explicit per-entry policies:
  V_EXACT / V_NORMALIZED_EXACT / U4 (both signals) / C1 / E1 / E2 (both
  signals) / U2 + SKU_EQUALS_TARGET -> NOT_APPLICABLE; U1 -> NOT_
  REQUIRED; U2 + SKU_NOT_TARGET / U3 / U5 + NEAR_MISS_TRUNCATION / U5 +
  NEAR_MISS_SUBSTITUTION -> REVIEWED_RELATION_AUTHORITY_REQUIRED.
* `substate_relationship_requirement(substate, primary_signal)` — pure
  fail-closed lookup (TypeError on non-V2 inputs; ValueError on any
  combination the table does not define — unknown combinations never
  gain authority); independently testable and future V3-harness
  consumable.

**3. The gate.** `derive_authority_tier` caps a would-be
AI_ASSISTED_COMPARABLE at NEEDS_REVIEW (fired rule
CEILING_IDENTIFIER_RELATIONSHIP_NOT_ESTABLISHED, name unchanged) when —
and only when — the candidate's table entry requires
REVIEWED_RELATION_AUTHORITY and dimension B is not ESTABLISHED. For
U5 + NM-2 the frozen NM-2-specific ceiling rule (amendment 1) caps
first and is the explicit audit form of the same requirement (it
subsumes the general gate, which is conditioned on the tier still being
AI_ASSISTED). The NM-2 safety ceiling, customer-retrieval zero-
authority, HARD_CONFLICT taxonomy, BRAND=REVIEWABLE,
CONDITION=PRICE_DIMENSION_ONLY, U4 recall, and the precedence
HARD_CONFLICT > HUMAN_CONFIRMED > AI authority are ALL unchanged.
Dimensions A (`derive_product_evidence_quality`) and B
(`derive_relationship_authority`) are unchanged from FU1; all FU1
immutable-table protections are retained and the new table is added to
the immutability proof (`test_v2_contract_tables_are_immutable_data` +
the no-mutable-globals import self-check).

**4. Required behavior (contracted + tested).**

1. U1 + exact target MPN in title + MATCH/HIGH + STRONG product
   evidence + clean conflicts => AI_ASSISTED_COMPARABLE WITHOUT
   MANUFACTURER_RELATION_AUTHORITY (with no provenance, customer
   retrieval only, and product grounding only).
2. U1 compatibility/accessory conflicts remain HARD/NEEDS_REVIEW per
   the structured conflict taxonomy (COMPATIBILITY_WORDING overlay +
   ACCESSORY_RELATION / PRODUCT_ROLE => HARD_CONFLICT; reviewable =>
   NEEDS_REVIEW) — no recall expansion bypasses safety.
3. U2 + SKU_EQUALS_TARGET + MATCH/HIGH + STRONG + clean conflicts =>
   AI_ASSISTED_COMPARABLE without MANUFACTURER_RELATION_AUTHORITY.
4. U2 + SKU_NOT_TARGET follows the explicit conservative policy
   (REVIEWED_RELATION_AUTHORITY_REQUIRED; customer retrieval never
   satisfies it).
5. U3 follows its explicit state-specific conservative policy; the U3
   choice does not silently determine U1/U2/U5 behavior (identical
   inputs are uncapped for U1 — pinned).
6. U4 FU1 behavior unchanged (NOT_APPLICABLE; auto-tier capable).
7. U5 + NM-1 follows its own explicit bounded policy (REVIEWED_RELATION_AUTHORITY_REQUIRED; the NM-2-specific rule does not fire for
   NM-1).
8. U5 + NM-2 without relationship authority remains NEEDS_REVIEW even
   with MATCH/HIGH/STRONG evidence (ceiling unchanged).
9. U5 + NM-2 with MANUFACTURER_RELATION_AUTHORITY may clear that
   specific ceiling (unchanged).
10. CUSTOMER_RETRIEVAL_RELATION never clears NM-2 (unchanged).
11. Precedence HARD_CONFLICT > HUMAN_CONFIRMED > AI unchanged.
12. All frozen contract tables (including the new requirement table)
    remain genuinely immutable.
13. V1 production wiring / eligibility / runtime unchanged (no-wiring
    scans pass unmodified).

**5. Files.** Production: `research/semantic_authority_v2.py` (state/
sub-state-specific requirement contract) and `research/__init__.py`
(public export surface: `RelationshipRequirement`, `SUBSTATE_RELATIONSHIP_REQUIREMENTS`, `substate_relationship_requirement`).
Tests: `tests/research/test_semantic_authority_v2.py` (14 new nodes;
3 FU1 nodes corrected in place — exactly the ones that encoded the
blanket gate: `TestContextProvenance::test_customer_retrieval_cannot_grant_auto_authority`, `TestContextProvenance::test_manufacturer_product_
context_alone_cannot_reach_auto_tier`, `TestRelationshipAuthorityStates::
test_question_bearing_states_without_relation_authority_are_capped` —
each correction preserves or redirects the surrounding safety contract,
exact old/new expectations recorded in STATUS) and
`tests/research/test_semantic_authority_v2_boundaries.py` (immutability
proof extended to the new table; export-surface pins extended). Docs:
this section, STATUS, AD-066 (amended in part), AD-067 (new).

**6. Explicit non-fixes / non-goals.** No S2-B; no V2 wiring; no V1
behavior change; no prompt, parser, route, or transport change; no
model or migration; no UI; no deployment; no vendor authority change;
no expansion of the known Windows subprocess allowlist. V3
qualification is a separate future phase and has NOT happened.

### 26.24 SEMANTIC-AUTHORITY-V2-S2-B: Persistence / Codec Phase
(IMPLEMENTED / AMENDED IN PART BY S2-B-FU1 — PENDING FINAL REVIEW —
decision record: AD-068)

CORRECTED IN PART BY S2-B-FU1 (section §26.25, AD-069): the durable
persistence ENVELOPE was hard-bound to the old Semantic V1 contract — the
record constructor, the codec, and the replay gate all required semantic
contract == V1, prompt == 1.1, input/output schema == 1, authority
contract == S2-A-FU2, and the V1 pinned provider/model route. That
coupling would have forced S2-C's final V2 contract into the obsolete V1
persistence contract (or a new persistence schema before schema v1 was
used live). FU1 split the envelope from the V1 contract: the universal
envelope (foundation + codec framing + replay dispatch + service) is
now contract-agnostic and dispatches on the RECORDED (envelope schema
version, semantic contract version) pair to explicitly REGISTERED
version-specific adapters; the first registered adapter (the Semantic V1
adapter) keeps every V1 pin. All other S2-B content (storage, digests,
replay safety, migration, human-review separation, zero-live, backward
compatibility, no-wiring) stands as recorded below. AD-068 stands
amended in part.

Bounded PERSISTENCE/CODEC phase on the authoritative starting SHA
`9206126d4fb13300028256964c98f477c5d17969` (S2-A-FU2, APPROVED / FROZEN;
baseline collection 6003). S2-B persists the complete Semantic Authority
V2 evaluation/provenance artifact needed for future execution and zero-
live historical replay. It is about RECORDING semantics, not granting
new production authority: after S2-B, production behavior is identical to
the starting SHA. S2-C (live execution wiring under the final V2
input/output contract) is NOT started.

**1. Scope (frozen).** S2-B delivers: the persisted artifact contract, the
strict versioned codec, the pure replay/reconstruction path, the additive
runs model + migration, and the execution-layer persistence service that
future S2-C will call. S2-B does NOT: enable V2 semantic eligibility in
production, change the live semantic prompt or AI route, call AI for
U4/U5, enable AI_ASSISTED_COMPARABLE pricing, change Machine Price /
frozen 4A / Reviewed Price, change UI ordering/presentation, change
vendor authority, or deploy. Current V1 production behavior is unchanged
(no-wiring proved by test).

**2. Architecture decision.** `SemanticDecisionRecord` is a first-class
persisted semantic-decision artifact — the semantic EXECUTION/PROVENANCE
LEDGER (one record per assessed entry-point candidate; ALL outcomes:
MATCH / NO_MATCH / UNCERTAIN / RUNTIME_FAILURE / NOT_EVALUATED, with or
without fallback). `AiAssistedReviewCandidate` remains the human-review
WORKFLOW artifact (MATCH outcomes only; mutable review state; forged-
confirmation protections; HARD_CONFLICT supersession; Reviewed Price
behavior). It is NOT overloaded into the universal ledger. The two share
the narrow explicit (run, assessment_index) stable binding and reference
neither other's rows.

Storage design (the established versioned-JSON-box pattern of
PriceIntelligenceSnapshot / ResearchSupplementSnapshot / ResearchFxSnapshot
/ ResearchMicronAliasSnapshot): the runs model carries id (UUID4), run
(FK CASCADE, related_name `semantic_decision_records`), assessment_index,
schema_version (codec version; only 1 supported), `payload` (opaque
codec-encoded artifact JSON — all semantic authority fields live inside;
the schema is owned by the codec, not the model), `payload_digest`
(canonical SHA-256 of the payload, stored in a SEPARATE column computed at
write time — the whole-artifact tamper anchor: a payload altered outside
the service, even with in-payload section digests recomputed, is detected
on every read), and created_at (persistence time, distinct from the
evaluation instants inside the payload). No ad hoc semantic columns:
scattering the versioned artifact's 20+ fields across columns would turn
every contract version into a migration and give the runs layer
interpretation rights it does not have (runs stores, it does not
interpret). No indexed-query requirement exists yet (lookups are by
(run, assessment_index), covered by the unique constraint); S2-B adds no
UI.

Layering: the artifact + codec + replay are PURE research-layer modules
(Django-free; no network/file I/O; no clock; no float; no semantic-runtime
imports — its runtime-provenance vocabularies are mirrors of the frozen
FU3A runtime, drift-pinned by tests, following the
V2SemanticDecision-mirrors-SemanticDecision precedent; they consume the
frozen S2-A contract through the research package's public export
surface, keeping the S2-A no-wiring lexical guards intact). The
persistence SERVICE is an execution-layer module
(`execution/semantic_decision_persistence.py` — the runs layer cannot
import research under the frozen boundary) that composes the research
codec + replay with the runs model; it owns the only write path and the
read/replay paths with integrity verification, and it owns no authority
derivation logic (guarded).

**3. The persisted artifact (schema v1) — minimum complete.**

* **Identity / binding** — run UUID (canonical string),
  assessment_index (stable position in the run's ordered assessment
  tuple), source_url (the listing's stable identity).
* **Contract binding** — semantic contract version `V1` (the frozen FU3A
  production semantic contract), prompt version `1.1`, input schema
  version 1, output schema version 1, authority contract version
  `SEMANTIC_AUTHORITY_V2_S2A_FU2` (the S2-A contract as frozen through
  S2-A-FU2). The artifact binds to the exact versions under which it was
  produced; anything else fails closed at construction/decode.
* **Deterministic V2 context** — IdentityStateV2, V2 sub-state,
  relationship signals (primary + bounded overlay; the context is
  constructor-validated as a legitimate S2-A context), normalized
  requested/candidate keys, and the derived relationship-requirement
  snapshot (stored; replay proves it).
* **Product evidence** — `ProductEvidenceProfileV2` (usable-title fact +
  bounded matched facts, each = dimension x grounded candidate-side
  sources) in versioned encoded form; the derived
  `ProductEvidenceQuality` snapshot (stored; replay proves it); the
  context provenances (MANUFACTURER_PRODUCT_CONTEXT /
  MANUFACTURER_RELATION_AUTHORITY / CUSTOMER_RETRIEVAL_RELATION) as
  actually present at evaluation time.
* **Recorded prompt input** — the exact V1 case fields (case_id, target
  MPN/description, candidate title/MPN field/SKU/specs, evidence source):
  from them the historical prompt is deterministically reconstructable
  without any live call.
* **Recorded semantic output** — evaluation state
  (NOT_EVALUATED / EVALUATED / RUNTIME_FAILURE), decision
  (MATCH / NO_MATCH / UNCERTAIN), confidence (HIGH / MEDIUM / LOW),
  structured conflict classes (the V2 `ConflictClass` set), the bounded
  reason code, and the recorded attribute lists. The V1 output contract
  admits no explanatory prose; none is stored. A RUNTIME_FAILURE never
  carries a decision (it is never interpreted as NO_MATCH).
* **Runtime provenance** — attempts in call order (role PRIMARY/
  FALLBACK, attempt number, provider, model, bounded outcome — the V1
  pinned route is enforced), fallback_used, fallback reason, bounded
  final failure class (family-consistent with attempt count), actual
  provider/model (the OK attempt's; None on any failure), and the
  ISO-8601 UTC evaluation instants (absent, never defaulted, for
  NOT_EVALUATED). No latency, no raw body, no exception text.
* **Derived audit snapshots** — relationship authority, authority tier,
  fired rules under the exact bound contract version.
* **Integrity** — self-verifying canonical SHA-256 digests: input digest
  over binding + contract + context + product evidence + prompt input;
  output digest over evaluation + execution + derived. The record
  constructor refuses a record whose stored digests do not agree with
  its own sections.

Persisted vs strictly re-derived: the artifact stores the source inputs
plus the small derived set above (tamper/audit purpose); everything else
(the state policy, the matrix base tier, the primary signal, the prompt
rendering) is strictly re-derived and never stored. Where both source
inputs and derived results are stored, the replay path MUST prove they
agree (step 5).

**4. The strict versioned codec.** Schema v1. Exact field set at every
level (missing AND extra keys rejected). Strict enums (unknown values
rejected; set encodings must be sorted and unique). No float authority
data (a float anywhere in a payload is rejected). No lossy serialization.
No silent defaulting of missing safety fields (nullable means present
key with null; an absent key is an error). Decode wraps every
constructor/validation failure (including the record's digest
self-verification) in the bounded `SemanticDecisionCodecError`.
Unsupported schema versions fail closed — no best-effort migration, no
permissive unknown-field acceptance.

**5. The replay contract (pure, zero-live).** `replay_semantic_decision`
reconstructs, from the persisted artifact alone, with ZERO live AI calls
and ZERO provider/network calls: (a) the contract-binding gate — the
known safe-replay envelope is exactly
`("V1", "1.1", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2")`; any other
binding (unknown OR future) is refused explicitly, so an old persisted
decision is never silently reinterpreted under a newer contract and the
historical binding is never substituted by current module constants;
(b) the historical `SemanticEvaluationV2` (the exact evaluation used at
the time, incl. RUNTIME_FAILURE as SEMANTIC_UNAVAILABLE-shaped, never
NO_MATCH, and NOT_EVALUATED as the deterministic-policy state, never an
AI failure); (c) the S2-A authority inputs (`IdentityStateAssessmentV2`,
product-evidence profile, context provenances, recorded prompt input);
(d) the re-derivation under the frozen S2-A module (relationship
requirement, product evidence quality, relationship authority,
`derive_authority_tier` with no human overlay — the overlay is a later
workflow concern); and (e) the derived-agreement proof: every stored
derived audit snapshot must EXACTLY agree with the re-derivation —
disagreement (or a derivation that fails closed on the recorded inputs)
is a `SemanticDecisionReplayError`. The service-level replay adds full
binding verification against the run's persisted evidence: the recorded
request identity must equal the run's canonical request, and the recorded
source URL must bind to the run's snapshot assessment at the recorded
index (a same-request cross-run or out-of-range artifact cannot replay
over this run's evidence).

**6. Backward compatibility.** Existing historical runs created before
V2/S2-B remain readable exactly as before. No SemanticDecisionRecord is
ever fabricated for a legacy run: absence of a V2 semantic artifact means
"legacy semantic provenance unavailable under V2" — NOT NO_MATCH, NOT
NOT_EVALUATED, NOT an AI failure. `load_semantic_decision` returns None
for absence; an explicit replay request for an absent record fails
closed. Historical V1 behavior is exactly what it was (the frozen V1
regression suites pass unchanged).

**7. Migration safety.** One additive migration (0012): a single
CreateModel for `runs.SemanticDecisionRecord`. No backfill, no data
rewrite, no PriceIntelligenceSnapshot mutation, no existing review-state
change. `python manage.py makemigrations --check`: "No changes
detected"; `python manage.py migrate --plan`: includes 0012 (Create
model SemanticDecisionRecord). No deployment/migration of production.

**8. Human-review preservation.** `AiAssistedReviewCandidate` and its
service are unchanged (model field inventory re-pinned by test): the
UNREVIEWED/CONFIRMED/REJECTED state machine, binding validation, forged-
confirmation protections, HARD_CONFLICT supersession, stale confirmed
hard-conflict exclusion, Remove/Restore, and Reviewed Price behavior all
pass unchanged. A persisted ledger record creates no review candidate;
a review candidate's state machine is untouched by the ledger.

**9. S2-A contract preservation.** The frozen S2-A module and its export
surface are unmodified. The record module consumes the V2 vocabulary
through the research package's public exports (the S2-A no-wiring lexical
guards are intact and pass unmodified). The recorded derived snapshots
are produced under `SEMANTIC_AUTHORITY_V2_S2A_FU2` — U1 NOT_REQUIRED, U2
SKU_EQUALS_TARGET NOT_APPLICABLE, U2 SKU_NOT_TARGET / U3 / U5-NM-1 /
U5-NM-2 REVIEWED_RELATION_AUTHORITY_REQUIRED, U4 NOT_APPLICABLE, NM-2
independent ceiling, customer retrieval zero authority, HARD_CONFLICT
precedence, the ProductEvidenceQuality bar, immutable contract tables,
"Market evidence found" terminology, and the pricing-eligible
separation — all encoded, not redefined (the mirror tests + the S2-A
suite + the no-wiring scans pass unchanged).

**10. Files.** Production: NEW `research/semantic_decision_record.py`,
`research/semantic_decision_codec.py`, `research/semantic_decision_replay.py`;
`research/__init__.py` (public export surface + phase note);
`runs/models.py` (additive `SemanticDecisionRecord` model); NEW
`runs/migrations/0012_semantic_decision_record.py`; `runs/__init__.py`
(model export); NEW `execution/semantic_decision_persistence.py`.
Tests: NEW `tests/research/test_semantic_decision_record.py`,
`test_semantic_decision_codec.py`, `test_semantic_decision_replay.py`,
`test_semantic_decision_boundaries.py`; NEW
`tests/runs/test_semantic_decision_record.py`; NEW
`tests/execution/test_semantic_decision_persistence.py`; six existing
model-registry / ResearchRun field pins extended in place (the additive
model is the "made twice" decision: research-identity, runs-boundaries
[model set + EXPECTED_FIELDS], web-boundaries, providers-boundaries,
comparable-research-execution). Docs: this section, STATUS, AD-068.

**11. Explicit non-goals.** No S2-C (live semantic execution wiring,
final V2 input/output contract); no V3 qualification; no UI; no prompt /
parser / route / transport change; no vendor authority change; no
deployment; no expansion of the known Windows subprocess flake allowlist.

### 26.25 SEMANTIC-AUTHORITY-V2-S2-B-FU1: Decouple the Persistence
Envelope from Semantic V1 (PENDING FINAL REVIEW — decision record: AD-069)

Bounded architecture correction on the pending S2-B candidate (canonical
spec: §26.24; starting SHA `95d9fd903cf941996d63dcd9b7f48265daf7c2a4`,
baseline collection 6227). S2-B is NOT approved: independent review found
one architecture blocker — the durable record/codec/replay infrastructure
was hard-bound to the OLD semantic V1 contract (semantic contract "V1",
prompt "1.1", the exact V1 prompt-input/output shape, and the exact
current primary/fallback provider/model route), so S2-C's final V2
contract would either be forced into the obsolete V1 persistence contract
or require a new persistence schema before schema v1 was ever used live.
FU1 makes the persistence ENVELOPE versionable independently from the
semantic contract it contains, WITHOUT inventing the final V2 contract,
WITHOUT wiring live execution, WITHOUT enabling V2 authority, and WITHOUT
deploying. After FU1, production behavior is identical to the starting
SHA; no V2 contract fields are guessed.

**1. Scope (frozen).** FU1 delivers: the universal contract-agnostic
envelope (foundation + codec + replay dispatch + service), the Semantic
V1 adapter as the FIRST registered version-specific interpretation layer,
the corrected immutability wording, and the tests proving the decoupling.
FU1 does NOT: define any Semantic V2 input/output/prompt contract, wire
live execution, enable V2 authority, change the V1 record's persisted
bytes, change migration 0012, change the runs model fields, or deploy.

**2. Required architecture.** The durable DB storage envelope (run,
assessment_index, payload ENVELOPE schema version, opaque payload,
payload digest, created_at) is preserved exactly. The opaque payload
explicitly identifies its semantic contract version in its `contract`
section. The universal envelope does NOT require semantic contract ==
V1, prompt == 1.1, or provider/model == today's V1 route: those are rules
of the VERSION-SPECIFIC semantic contract adapter. Conceptually:

    SemanticDecisionEnvelope / persisted row
        +-- contract identity/version (dispatch key: the recorded
            semantic contract version)
        +-- version-owned semantic artifact payload (adapter-owned shape)
        +-- execution provenance (persisted exactly; route VALIDATION is
            adapter-owned)
        +-- integrity information (envelope digest anchor + adapter
            section digests)

The version axes are independent: persistence envelope version !=
semantic contract version != prompt version != semantic input schema
version != semantic output schema version != runtime route version.

**3. The important distinction (anti-reinterpretation preserved).** The
correction is NOT "allow arbitrary version strings while decoding
everything as V1":

* STORAGE/TRANSPORT: the universal codec durably identifies/versions an
  artifact without assuming all future semantic contracts are V1 (a row
  whose payload names an unregistered semantic contract with a consistent
  digest anchor stores fine and is durably identifiable).
* INTERPRETATION/REPLAY: requires a REGISTERED / explicitly supported
  version-specific adapter; unknown or future semantic contracts fail
  closed with an explicit "no registered adapter" refusal — never
  best-effort decoded, never reinterpreted under the current contract.

**4. The universal layer (contract-agnostic).**

* `research/semantic_decision_record.py` — the envelope FOUNDATION:
  canonical encoding discipline (sorted keys, compact, ASCII, no floats),
  strict decode helpers (exact key sets, strict enums, explicit
  nullability, sorted-unique set encodings, float refusal), the universal
  persistence binding (run UUID canonical, assessment_index non-negative
  int, source_url non-empty) with its section encoding/validation, the
  bounded error vocabulary (`SemanticDecisionCodecError`,
  `SemanticDecisionReplayError`), and the `SemanticDecisionContractAdapter`
  extension point (frozen dataclass: envelope_schema_version,
  semantic_contract_version, supported_bindings, record_type, +
  encode/decode/replay/run_binding_violation). It owns no semantic
  contract value.
* `research/semantic_decision_codec.py` — the universal ENVELOPE CODEC:
  `SEMANTIC_DECISION_SCHEMA_VERSION` (1) is the PAYLOAD FORMAT version
  (the row's `schema_version` column), independent of the recorded
  semantic contract version; the adapter REGISTRY
  (`_REGISTERED_SEMANTIC_CONTRACT_ADAPTERS`, a frozen tuple — currently
  exactly `SEMANTIC_V1_ADAPTER`) is the explicit extension point;
  decode: row version registered -> payload is a mapping with no floats ->
  the payload's declared envelope version agrees with the row's -> the
  universal binding is exact and valid -> the `contract` section names a
  semantic contract version -> dispatch on the RECORDED (envelope schema
  version, semantic contract version) pair to the registered adapter (no
  adapter -> explicit fail-closed refusal); encode: dispatch on the
  record's registered adapter type + universal framing self-check;
  `canonical_payload_digest` (the whole-artifact tamper anchor value).
  The universal layer names no V1 route token and no quoted V1
  contract/prompt literal (mechanically guarded).
* `research/semantic_decision_replay.py` — the universal REPLAY
  DISPATCH: `SUPPORTED_CONTRACT_BINDINGS` is exactly the union of the
  registered adapters' `supported_bindings` (no drift between the gate
  and the registry); `replay_semantic_decision` reads the RECORD's
  recorded contract identity (never current module constants), refuses
  any unsupported binding explicitly, then selects the exact registered
  adapter and delegates the version-owned replay to it.
* `execution/semantic_decision_persistence.py` — the universal SERVICE:
  persist dispatches the artifact to its registered adapter (unregistered
  artifact type -> TypeError; the service names no V1 literal); load =
  digest verification + universal decode; replay = digest + universal
  decode + the universal binding verification (row exists, index in
  range, recorded source URL matches the run's persisted assessment at
  that index) + the ADAPTER-SPECIFIC recorded request-identity check
  (`adapter.run_binding_violation`) + the universal replay dispatch. The
  service owns no authority derivation logic (mechanically guarded) and
  no contract-specific assumption.
* `runs/models.py` + migration 0012 — UNCHANGED (fields, help text,
  constraints, index, single CreateModel). The model DOCSTRING is
  corrected: the row is the universal envelope (a future semantic
  contract reuses the row by registering a new adapter — no model
  change, no new migration, no data rewrite); `schema_version` is the
  envelope format version, independent of the recorded semantic contract
  version.

**5. The Semantic V1 adapter (first registered; version-specific).**
New `research/semantic_decision_v1.py` owns, and ONLY it owns: the V1
contract identity (semantic contract `V1`, prompt `1.1`, input/output
schema version 1, authority contract `SEMANTIC_AUTHORITY_V2_S2A_FU2`,
the exact tuple `V1_CONTRACT_BINDING`); the V1 pinned route
(`amax`/`qwen3.8-27b` primary, `vllm-262k`/`Qwen3.6-27B-262K` fallback —
a V1 contract rule, not an envelope invariant; drift-pinned to the
frozen FU3A route); the V1 runtime-provenance vocabulary (AttemptRole /
AttemptOutcome / SemanticFailureClass / SemanticFallbackReason — mirrors
of the frozen FU3A runtime, drift-pinned); the V1 recorded prompt-input
shape (`SemanticPromptInput`); the V1 typed record
(`SemanticDecisionRecordV1` — renamed from `SemanticDecisionRecord`, so
the V1 payload is no longer conflated with the universal schema; the
V1 exact-binding check, the V1 route pin, the S2-A context validation,
the evaluation/execution coherence rules, and the self-verifying
section digests all remain, now as V1-adapter rules); the V1 payload
codec (the exact V1 section shapes; strict; fail closed); the V1 pure
zero-live replay (reconstruction + re-derivation under the frozen S2-A
module + the derived-agreement proof); the V1 run-binding check (the
recorded prompt-input target MPN/description must equal the run's
canonical request); and the registered adapter instance
`SEMANTIC_V1_ADAPTER` (envelope schema 1, semantic contract `V1`,
supported bindings = (V1_CONTRACT_BINDING,), record type =
`SemanticDecisionRecordV1`). The V1 payload's PERSISTED BYTES are
byte-identical to the S2-B schema-v1 payload (the same sections, the
same canonical encoding, the same digests): no data migration, no
re-encoding of existing artifacts.

**6. Replay (dispatch by explicit recorded contract/version).**
replay(record): identify the recorded semantic contract/version -> gate
on the exact supported bindings (the registry union) -> choose the exact
registered adapter -> the adapter validates, reconstructs, re-derives,
and verifies the stored snapshots. Unknown/future semantic contract:
explicit failure at the codec dispatch AND at the replay gate. NEVER:
silently use the current contract, reinterpret an old record under a new
contract, or best-effort decode an unknown semantic version. ZERO live
AI/network behavior is preserved (the dispatched V1 replay is the same
pure reconstruction as S2-B; sentinels unchanged).

**7. No premature V2.** FU1 defines no Semantic Input V2, no Semantic
Output V2, no Prompt V2, no eligibility wiring. The extension point is
the adapter registry: S2-C registers a V2 adapter (new module, new
record type, new payload shapes, its own route pin — possibly a new
envelope format version) without redesigning the envelope, the row, the
migration, or the service.

**8. Migration.** NO migration change: the existing DB row is already a
generic opaque payload box; 0012 remains the single additive
CreateModel; no replacement migration, no data rewrite, no
delete/recreate of the model.

**9. Immutability wording (audit correction).** `editable=False` is NOT
DB immutability enforcement — it only keeps fields out of Django
auto-generated forms. The corrected documentation (model docstring +
service docstring) states: the ledger's immutability is the APPLICATION
contract — the single service-owned append-only write path that never
overwrites, the (run, assessment_index) uniqueness constraint, and the
whole-artifact digest anchor verified on every read; out-of-band
mutation (QuerySet.update() / raw SQL) bypasses the service and is
detected where the digest anchor differs — every read of the mutated row
then fails closed. No DB triggers are added.

**10. Test preservation.** No test deleted/renamed/skipped/xfail/
deselected/ignored/weakened merely to obtain green. Existing nodes whose
pins encoded the now-rejected coupling (artifact schema v1 == semantic
V1 forever, at the UNIVERSAL layer) were corrected ONLY in that
expectation while preserving the safety property (interpretation
requires an explicitly supported exact semantic contract): the record
class references move to `SemanticDecisionRecordV1` (mechanical rename
following the concept rename); the encode non-record TypeError message
pin moves from "expected SemanticDecisionRecord" to "expected a
registered semantic-decision record artifact"; the V1 contract/prompt/
authority-binding rejection nodes now test the V1 adapter's pin (the
same rejections, the same safety); the private section-encoder imports
move to the V1 module; the boundaries MODULES guard set gains the fourth
research module (strengthened, same guards); the package export pin is
updated to the new surface. New nodes: 35 proving: (1) the persistence
envelope version is independent of the semantic contract version (the
two axes fail closed with distinct errors; a row durably identifies an
unknown contract with a consistent digest anchor while interpretation
fails closed at the explicit dispatch); (2) the V1 adapter still
validates V1 exactly; (3) the V1 route pin remains enforced by the V1
adapter; (4) the universal storage layer (foundation/codec/replay/
service modules) owns no V1 provider/model or quoted V1 contract/prompt
assumptions; (5) replay dispatches through explicit version-specific
support (the registry; a spy proves the universal gate routes to the
registered V1 adapter; the gate table is the registry union);
(6) unknown semantic contract fails closed; (7) unknown artifact
(envelope) schema fails closed; (8)-(14) historical V1 replay, MATCH /
NO_MATCH / UNCERTAIN / runtime-failure / fallback-provenance replay,
and payload digest/tamper behavior remain exact and unchanged;
(15) legacy absence remains distinct; (16) human-review behavior
unchanged; (17) S2-A frozen authority contract unchanged; (18) no live
semantic wiring exists; (19) zero AI/network replay remains enforced.
In addition, the fourth research file auto-enters the existing
parametrized directory scans (domain caller-token, provider, runs-
persistence, web research, and the four research-core per-file scans in
`test_research_identity_boundaries.py`): +8 expanded nodes, no test
file decreased. Collection: 6227 -> 6270 (+43 = 35 new + 8 auto-
expanded).

**11. Files.** Production: REWRITTEN (universal) `research/
semantic_decision_record.py` (envelope foundation), `research/
semantic_decision_codec.py` (universal envelope codec + registry),
`research/semantic_decision_replay.py` (universal replay dispatch);
NEW `research/semantic_decision_v1.py` (the first registered adapter);
`research/__init__.py` (export surface: `SemanticDecisionRecord` ->
`SemanticDecisionRecordV1` + the universal/V1 symbols + the registry
functions); `execution/semantic_decision_persistence.py` (universal
service: registry dispatch + adapter run-binding hook + corrected
immutability wording); `runs/models.py` (docstring corrections only —
fields and help text untouched, so migration 0012 stays exact). No
migration. Tests: the six S2-B test files updated as item 10 records
(new nodes added in `test_semantic_decision_record.py`,
`test_semantic_decision_codec.py`, `test_semantic_decision_replay.py`,
`test_semantic_decision_boundaries.py`, `tests/runs/
test_semantic_decision_record.py`, `tests/execution/
test_semantic_decision_persistence.py`). Docs: this section, STATUS,
AD-069; §26.24 header amended.

**12. Explicit non-goals.** No Semantic V2 contract definition; no
S2-C live wiring; no V3 qualification; no UI; no prompt / parser /
transport change; no vendor authority change; no migration change; no
deployment; no expansion of the known Windows subprocess flake
allowlist.

### 26.26 SEMANTIC-AUTHORITY-V2-S2-C: Final Semantic V2 Contract +
Eligibility + Execution Wiring (PENDING FINAL REVIEW — decision record:
AD-070)

The first FINAL Semantic V2 contract, frozen in code and wired into the
comparable-research execution flow for V2-eligible candidates. Starting
SHA `c6caa23c024e48962191a0c856230b684fb21c3c` (S2-B-FU1 endpoint,
PENDING FINAL REVIEW; baseline collection 6270). S2-C does NOT declare
the V2 route qualified for the new contract and gives V2 outputs ZERO
production authority: Qualification V3 comes after S2-C review/freeze.

**1. Scope (frozen).** S2-C delivers: (a) the final Semantic V2 input
contract; (b) the final Semantic V2 output contract; (c) the final
Prompt V2; (d) the explicit V2 eligibility predicate; (e) the V2 runtime
route on the currently frozen qualified route identities; (f) execution
integration for V2-eligible deterministic uncertainty; (g)
`SemanticDecisionRecordV2` + the registered V2 persistence adapter; (h)
persistence of ALL V2 semantic outcomes; (i) zero-live V2 replay; (j)
strong architecture/safety tests. It does NOT deliver: AI-Assisted
Comparable price aggregation, new UI presentation, Needs Review UI
ordering, V2 human-review actions, automatic Reviewed Price
contribution, Machine Price changes, vendor changes, deployment,
Qualification V3 corpus/results, or model promotion based on V2
performance.

**2. The final V2 input contract (`research/semantic_v2.py`).**
`SemanticMatchCaseV2`: a versioned immutable value object, 23 required
fields, no silent defaults (absent candidate facts are explicit None),
five clearly separated sections — TARGET (case_id, requested MPN,
requested description); CANDIDATE LISTING (source URL, title, published
MPN field, published SKU, brand and condition when separately observed,
the reserved structured-listing-evidence section, the commercial
price/package context — NEVER identity evidence — and the frozen 3C
evidence source); DETERMINISTIC IDENTITY CONTEXT (IdentityStateV2,
substate, primary signal, all bounded signals, the frozen normalized
keys, the frozen relationship-requirement snapshot — contract-derived,
not caller input); CONTEXT PROVENANCE (the bounded
ContextProvenance classes as present — the three classes remain
distinct: MANUFACTURER_PRODUCT_CONTEXT != MANUFACTURER_RELATION_
AUTHORITY, and CUSTOMER_RETRIEVAL_RELATION is retrieval-only with zero
identity authority); PRODUCT EVIDENCE (the authority-side
ProductEvidenceProfileV2 — deterministic/reviewed only; the model may
observe it and report conclusions, but the authority-side profile must
originate from deterministic or reviewed evidence inputs, never from the
model). Construction fails closed on a non-UNCERTAIN state, a context
that disagrees with the frozen re-derivation of the assessment, a
requirement that disagrees with the frozen table, or an unsupported
profile.

**3. Eligibility V2.** `is_v2_semantic_eligible(assessment)`: the frozen
S2-A derived state only — DETERMINISTIC_UNCERTAIN -> eligible (U1
TITLE_MPN, U2 SKU_ONLY both signals, U3 PARTIAL_BOUNDARY, U4 NO_MPN
usable title, U5 bounded near-miss MPN both shapes); VERIFIED /
CONFLICT / UNEVALUABLE -> never eligible. No special-casing of any
manufacturer; no Levenshtein; no arbitrary substring fuzzy matching —
the only near-miss states are the frozen S2-A bounded states. The
current V1 predicate (`execution.semantic_integration`) is unchanged and
remains the only V1 gate.

**4. The safe product-evidence builder.**
`build_v2_product_evidence_profile(observation, context_provenances,
matched_facts)`: the bounded STRONG evidence bar is reachable only from
facts whose candidate-side grounding is independently present in
LISTING_PRODUCT_TITLE or REVIEWED_PRODUCT_CONTEXT (the frozen source
vocabulary has no model-claim member; the builder's signature accepts no
model output — the V2 model's matched_attributes can never directly
become ProductEvidenceFactV2 authority facts). Fail-closed on a
title-grounded fact without a usable title and on a reviewed-grounded
fact without a GROUND_PRODUCT_FACTS provenance. DOCUMENTED
LIMITATION: the current main-flow deterministic extraction proves no
exact bounded identity-dimension equality for listing candidates (that
infrastructure exists only in the comparable-research specification
flow), so the live path passes matched_facts=frozenset(): candidates
remain at most LIMITED (usable title) or WEAK, and the frozen S2-A bar
keeps them at NEEDS_REVIEW until future evidence infrastructure safely
proves facts. No fact is fabricated; no unsafe heuristic is invented;
the S2-A evidence bar is not weakened to increase recall.

**5. The final V2 output contract.** Strict structured response:
decision (MATCH/NO_MATCH/UNCERTAIN), confidence (HIGH/MEDIUM/LOW), a
bounded 17-member reason-code vocabulary (generic semantic classes; no
manufacturer-specific codes), bounded structured matched/conflicting
attributes (12 observation dimensions: product family, generation,
capacity, interface, form factor, product role, accessory relation,
packaging quantity / sales unit, bundle, brand, revision / suffix,
condition — each dimension + short observed detail), bounded
missing-critical dimensions, and a structured ConflictClass set
validated against the frozen S2-A ConflictClass vocabulary. The frozen
REASON_CODE_RULES keep the decision/conflict combination internally
coherent: a NO_MATCH caused by a CAPACITY conflict carries
ConflictClass.CAPACITY; NO_MATCH_MULTIPLE_CONFLICTS requires two or
more ALWAYS_HARD classes; MATCH and UNCERTAIN may never carry an
ALWAYS_HARD class (a hard conflict is a structured NO_MATCH, never
overridden); NO_MATCH is always conflict-grounded. Unknown
decision/confidence/reason code, unknown conflict class, missing
required fields, extra fields (there is no chain-of-thought field and
no free-form hidden reasoning surface), malformed lists, and incoherent
combinations all fail closed. No prose-only semantic authority.
CONDITION remains PRICE_DIMENSION_ONLY (never identity); BRAND remains
REVIEWABLE; PACKAGING_QUANTITY remains ALWAYS_HARD: physical-product
equivalence is never sales-unit equivalence ("same underlying physical
drive" does not imply "same comparable price unit").

**6. The final Prompt V2 (`semantic/contract_v2.py`).**
SEMANTIC_PROMPT_VERSION_V2 = "2.0" — used unchanged by Qualification V3
unless an actual defect is discovered before qualification. The system
prompt states: the task is commercial semantic equivalence of the
TARGET product and the CANDIDATE listing (not string matching); it is
NOT asked to estimate a price, decide Machine Verified status, override
deterministic HARD_CONFLICT, infer manufacturer authority, turn customer
aliases into manufacturer equivalence, or decide final market
aggregation; it SHOULD determine whether the candidate represents the
same commercially comparable product, which attributes match, whether
material conflicts exist, whether important facts are missing, and
whether uncertainty remains. Explicit rules: exact MPN equality is
strong evidence but not the only evidence; missing candidate MPN is not
automatically NO_MATCH; a target MPN in the title may be identity OR
compatibility/reference wording (inspect context); SKU evidence is
interpreted carefully; near-miss identifiers are not automatically
equivalent; customer retrieval relationships are retrieval hints only;
labeled manufacturer relationship authority is stronger evidence; same
physical product with different pack quantity / bundle is not
pricing-comparable as the same sales unit; accessory/tray/caddy/
enclosure versus the requested product is a material conflict;
insufficient evidence -> UNCERTAIN rather than guessing; a false MATCH
is materially worse than UNCERTAIN. The response format is the exact
strict six-key JSON schema (no prose, no Markdown, no chain-of-thought
field). The user prompt deterministically renders the recorded V2
input's five sections — the customer relation is labeled retrieval-
only/never-manufacturer-equivalence, the commercial context is labeled
NEVER identity evidence, and the product evidence section is labeled
authority-side (observe, do not create/upgrade/assert). The historical
prompt is reconstructable from the persisted V2 input alone (zero live
calls).

**7. The V2 runtime (`semantic/runtime_v2.py`).** The V2 pinned route:
amax/qwen3.8-27b PRIMARY, vllm-262k/Qwen3.6-27B-262K FALLBACK — the
currently frozen qualified route identities, carried as V2 CONTRACT
data (NOT the universal persistence envelope; drift-pinned to the
frozen FU3A route), temperature 0.0, max_tokens 32768. Fallback policy:
EXECUTION FAILURE ONLY (the frozen allowlist) — a valid primary
response (MATCH/NO_MATCH/UNCERTAIN at any confidence) is final; no
voting, no consensus, no semantic-disagreement fallback, no
low-confidence fallback, no NO_MATCH fallback. Model identity
verification, bounded per-attempt provenance, bounded evaluation
instants, strict V2 output at the boundary (malformed -> MALFORMED_
JSON; unknown/incoherent -> SCHEMA_INVALID; identity mismatch ->
MODEL_IDENTITY_MISMATCH). The explicit qualification-boundary marker
`V2_AUTHORITY_QUALIFIED = False` lives here (mirrored, drift-pinned in
the V2 adapter): the V2 route is NOT qualified for the new contract.
The V1 runtime is untouched.

**8. The V2 persistence adapter (`research/semantic_decision_v2.py`).**
Registered at the S2-B extension point as the SECOND adapter (the
envelope, the row, the migration, and the service do not change; no
migration). `SemanticDecisionRecordV2` binds the exact contract
identity ("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2"), carries
the exact recorded V2 input (the case section — which IS the
deterministic S2-A context, the provenance, and the authority-side
product evidence), the strict structured output, the V2 route-pinned
attempts, the derived audit snapshots (product evidence quality,
relationship authority, authority tier, fired rules under the bound
authority contract), and self-verifying canonical digests. The version-
neutral transport-provenance value objects are reused from the first
registered adapter module; the V2 route pin and family-consistency
rules are V2-adapter-owned. Cross-adapter reinterpretation fails closed
in both directions (a V1-shaped body under the V2 name and vice versa).
The V2 zero-live replay reconstructs the evaluation and the S2-A
authority inputs from the exact recorded input, re-derives under the
frozen S2-A module, and proves the stored derived snapshots agree
(tamper/version-drift -> SemanticDecisionReplayError); a future
V2-lineage binding (e.g. prompt 2.1) is refused explicitly — never
reinterpreted under the current contract. The V1 adapter, V1 replay,
V1 historical records, and V1 codec compatibility are unchanged.

**9. Execution wiring.** `execution/semantic_decision_v2_execution.py`
+ orchestration: after the unchanged V1 semantic integration and the
unchanged 4A aggregation, every V2-eligible candidate (the frozen S2-A
DETERMINISTIC_UNCERTAIN states — including the U4/U5 states V1 never
reaches) receives exactly one V2 evaluation on the V2 pinned route; one
`SemanticDecisionRecordV2` is built per outcome and ALL outcomes
(MATCH / NO_MATCH / UNCERTAIN / RUNTIME_FAILURE / fallback success /
fallback failure) persist in the atomic final publication block through
the unchanged S2-B service. The 4D-D alias-expanded paid-search batch
carries CUSTOMER_RETRIEVAL_RELATION provenance in the recorded V2 input
(the only wired customer-retrieval-relation source; the 4D-D firewall
restricts the V1 authority path only — V2 is persist-only, so the
motivating alias-retrieved near misses reach the V2 semantic layer).
V1 coexists unchanged: V1-eligible candidates run BOTH the unchanged V1
evaluation (which may create its V1 review candidate on V1 MATCH —
bound to prompt 1.1) and the new V2 evaluation; the explicit V1->V2
switch decision belongs to Qualification V3. No V2 ExecutionDetailCode
vocabulary, no V2 execution-evidence rows (the ledger is the S2-B audit
surface), no V2 human-review candidate (persist V2 result only).

**10. The authority firewall (binding until Qualification V3).** No
production code path treats a V2 MATCH/HIGH as pricing-authoritative:
V2 outcomes are not in the 4A input, not in the review-candidate input,
not in the snapshot payload, and not in any public summary; the
aggregation layer owns no semantic output interpretation; the
persistence layer owns no authority logic; the V2 execution module
imports no aggregation / review / price codec surface (mechanically
guarded); `V2_AUTHORITY_QUALIFIED is False` (drift-pinned in the
adapter); the motivating-case test proves a full run with a V2
MATCH/HIGH near-miss leaves Machine Price, Reviewed Price, the price
summary, and the review queue exactly the deterministic-only values.

**11. Test preservation and collection.** No test deleted, renamed,
skipped, xfailed, deselected, ignored, or weakened merely to get green.
Eleven existing nodes whose pins encoded the now-registered V2
extension (the registry held "exactly one adapter" at the S2-B
endpoint) were corrected ONLY in that expectation while preserving the
safety property (explicit, fail-closed version-adapter dispatch): the
exact-binding union is now V1+V2; the unknown-contract axis is proven
with actually unregistered keys; the registry allowlist gains the V2
wiring module for the ledger-reference scan; the package-export pin
gains the V2 surface; the boundary MODULES guard set gains the fifth
research module. New nodes: 233 across seven new test files (contract
60, prompt 33, runtime 29, adapter 50, boundaries 32, execution 20,
motivating case 9) + 16 auto-expanded directory scans for the two new
research modules + 8 auto-expanded S2-B boundary guards + 1 new
cross-contract persistence node. Collection: 6270 -> 6528 (+258; no
file decreased).

**12. Explicit non-goals.** No qualification claim (V2_AUTHORITY_
QUALIFIED stays False; no fake qualification data); no V2 review/UI
wiring; no V2 price aggregation; no V1 behavior change (the V1
predicate, prompt, parser, route, and runtime are untouched); no S2-A
change; no migration; no deployment; no expansion of the known Windows
subprocess flake allowlist.

### 26.27 SEMANTIC-AUTHORITY-V2-S2-C-FU1: Input Evidence Fidelity
(PENDING FINAL REVIEW - decision record: AD-071; amends in part the
pre-freeze S2-C candidate, AD-070 / section 26.26)

Bounded INPUT-EVIDENCE correction on the pending S2-C candidate, on the
authoritative starting SHA `a3127bca4bc4177b447ece8b20c33d83ec4ed415`
(baseline collection 6528). S2-C is REVIEWED but NOT APPROVED / NOT
FROZEN and MUST NOT deploy; NO historical production V2 record exists
anywhere (the `runs_semanticdecisionrecord` table is absent from the
development database; V2 is persist-only and unqualified). FU1 therefore
amends the PRE-FREEZE candidate in place: the contract binding stays
exactly `("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2")` and the
prompt version stays `2.0` (2.0 never shipped; the frozen 2.0 that
Qualification V3 will qualify against is the corrected text).

**1. The blocker (corrected).** The S2-C "FINAL" V2 input did not provide
the structured product/commercial evidence the product goal requires:
`candidate_specs` was a misleading free-text slot always `None`; the
commercial context was a composed price/availability/seller/offer
string; no packaging/sales-unit channel existed; and the motivating test
claimed family/capacity/interface/form factor were "structured evidence"
merely because the tokens occur in the candidate TITLE. Richer MODEL
OBSERVATION input is required before the contract can be declared FINAL -
while the AUTHORITY-side `ProductEvidenceProfileV2` stays independently
grounded (the model must never bootstrap authority from its own output;
S2-A is unchanged and frozen).

**2. Extraction-capability audit (documented in `research/semantic_v2.py`).**
(1) 3A `ListingObservation` carries the page-published STRUCTURED fields
(product title, MPN field, SKU, brand, price, currency, availability,
condition, seller, offer URL; JSON-LD / product meta are the only offer
mechanisms); the remaining JSON-LD material (description, GTIN,
category, ...) stays in the OPAQUE `raw_reference`, which no business
rule may parse (AD-040). (2) 3B normalizes COMMERCIAL attributes only;
it extracts no product attributes. (3) 3C compares EXPLICIT MPN fields
only (frozen 2A comparator); title and SKU text never establish
identity. (4) The 6A/6B/6C specification framework and the 7A/7B
comparable-research extraction exist ONLY in the comparable-research
flow and require an ESTABLISHED product identity plus manufacturer
support pages with the reviewed embedded structure - not available to
main-flow listing candidates. (5) 4D-D (Micron 7500 packaging-alias
acquisition) is the ONLY reviewed manufacturer TARGET context the main
execution flow carries: when ESTABLISHED it proves the requested part's
family-catalog membership (manufacturer, verified SSD category, exact
source-published base MPN) through a fail-closed deterministic parser
over a reviewed origin; its R/T relation is CUSTOMER-DEFINED (retrieval
only, zero identity authority); the result carries no other catalog
attributes (e.g. the box quantity is NOT carried into the main flow -
and must not be claimed as candidate packaging evidence).

**3. The corrected input contract (`research/semantic_v2.py`).**
`SemanticMatchCaseV2` (17 required top-level fields; no silent
defaults; construction fails closed exactly as S2-C):
A. TARGET - `TargetEvidenceV2`: the structured caller-published MPN (the
run's identity anchor); the requested description as RAW OBSERVATION
TEXT (explicit None when absent - never an empty sentinel); and
`ReviewedTargetContextV2 | None` (structured/reviewed target-side
context: manufacturer, verified category, matched base part number,
bounded relation kind - today only `CUSTOMER_RETRIEVAL_ALIAS`, zero
identity authority, never manufacturer-stated - with the relation's
family part numbers other than the requested form, source name/URL,
ISO-8601 UTC retrieval instant, and 64-hex evidence body digest;
fail-closed on any bad value). B. CANDIDATE LISTING - published
identifier fields (MPN field / SKU), the frozen 3C evidence source,
`CandidateProductEvidenceV2` (nine bounded product dimensions - product
family, generation, capacity, interface, form factor, product role,
accessory relation, brand, revision/suffix - each a
`CandidateObservationFactV2` (observed value + explicit
`CandidateEvidenceSourceV2` provenance: PUBLISHED_STRUCTURED_FIELD /
LISTING_TITLE / SPECIFICATION_TEXT / REVIEWED_PRODUCT_CONTEXT; NO
model-claim member) or explicit None; plus `raw_title_text` /
`raw_specification_text` RAW observation text) and
`CandidateCommercialEvidenceV2` (condition / price / currency /
availability / seller as bounded facts, the published offer URL, and
the REQUIRED `CandidateSalesUnitEvidenceV2` channel - ALWAYS explicit:
`UNAVAILABLE` (all value fields None) or `OBSERVED` (bounded
`SalesUnitKindV2` SINGLE_UNIT / PACK_QUANTITY / TRAY_OR_FACTORY_PACK /
BUNDLE + published raw detail + provenance + bounded positive int
quantity where the kind carries one; PACK_QUANTITY requires it,
SINGLE_UNIT forbids it)). C. DETERMINISTIC IDENTITY CONTEXT,
D. CONTEXT PROVENANCE, E. authority-side PRODUCT EVIDENCE - unchanged
from S2-C.

**4. Safe live builders (observation side).**
`build_candidate_product_evidence_v2` fills ONLY published
structured-field facts the extractor actually carries (brand); every
other dimension stays explicit None; NO title token is parsed into a
structured fact; the title is carried as raw observation text; no
specification text is carried (it stays in the opaque raw reference).
`build_candidate_commercial_evidence_v2` carries the published
commercial fields as bounded facts and ALWAYS the explicit UNAVAILABLE
sales-unit state (the extractor publishes no packaging field; nothing
is inferred from price). `build_semantic_match_case_v2` gains the
EXPLICIT `reviewed_target_context` keyword (no silent default). The
SAFE authority-side builder `build_v2_product_evidence_profile` is
UNCHANGED (frozen S2-A signature; the live path still passes
matched_facts=frozenset() - the audit proves the main flow grounds no
bounded identity-dimension equality; observation evidence - structured
or raw - can never become authority).

**5. 4D-D target-context wiring.** NEW
`reviewed_target_context_from_alias_result` in the V2 execution wiring:
deterministic over the ESTABLISHED result's own re-verified fields;
non-ESTABLISHED -> explicit None; an ESTABLISHED result missing a
reviewed field fails closed (defense in depth - the result's own
self-validation already makes such a state unconstructible). The
orchestration carries it into `evaluate_semantic_matches_v2` (new
EXPLICIT keyword) for every V2-eligible candidate of the run. No 4D-D
contract, codec, snapshot, or fetch behavior changes.

**6. Prompt V2 corrected (version stays 2.0).** The system prompt gains
the EVIDENCE CLASSES rules: STRUCTURED FACT (bounded value + source
label; an observation about one side, not a proof of agreement), RAW
OBSERVATION TEXT (may support reasoning; a token is not a structured
fact; never manufacturer authority; absence of a structured fact does
not erase the raw evidence), COMMERCIAL / PACKAGING EVIDENCE (never
identity; the sales-unit channel is explicit; UNAVAILABLE is not proof
of equal sales unit and never "single unit"; nothing inferred from
price), REVIEWED TARGET CONTEXT (target-side only; the customer-retrieval
relation is zero identity authority), AUTHORITY-SIDE PRODUCT EVIDENCE
(observe, never create/upgrade/assert), and NEVER MANUFACTURE A MISSING
FACT (absent from all evidence -> missing_critical_attributes). The
sales-unit rule gains: UNPROVEN sales unit + otherwise-matching evidence
-> PACKAGING_QUANTITY / BUNDLE in missing_critical_attributes +
UNCERTAIN. The user prompt renders the corrected sections (structured
facts with source labels or explicit absence; raw text under the raw
label; commercial facts + explicit sales-unit state; the reviewed
target context labeled STRUCTURED/REVIEWED / target-side only / zero
identity authority).

**7. Persistence / replay.** The V2 codec's case section is corrected to
the exact new shape (strict key sets; unknown enums, invented evidence
sources, invalid sales-unit cross-states, and a tampered reviewed
context all fail closed; a pre-FU1-shaped payload is never silently
reinterpreted - strict decode fails closed). The V2 run-binding check
reads the corrected target section. The V1 adapter, V1 payload bytes,
V1 replay, the envelope, the row, the service, and migration 0012 are
byte-untouched. NO migration.

**8. Tests.** The flawed motivating node
`test_the_input_carries_the_structured_evaluation_context` is corrected
IN PLACE as `test_the_input_carries_the_corrected_evidence_contract`:
it no longer claims title tokens are structured evidence; it proves (A)
raw candidate title evidence reaches the model labeled raw, (B) truly
structured product facts are present only where the extraction layer
produced them (all four dimensions explicit absences), (C) packaging /
sales-unit evidence is explicitly ABSENT (the fixture's only commercial
fact is a price), and (D) the absence renders with the never-infer rule
(not silently interpreted as equivalence); (E) customer-relation
retrieval-only, (F) the U5/NM-1 ceiling, and (G) no Machine Price
contamination are the unchanged adjacent nodes. New:
`tests/research/test_semantic_v2_input_evidence.py` (27 nodes: the 20
mandated input-evidence properties + the reviewed-target-context
contract incl. the 4D-D helper over the real recorded catalog fixture);
+8 prompt evidence-class nodes; +11 codec nodes (packaging
single-unit / pack-quantity / tray / bundle round-trips if observed;
UNAVAILABLE default; reviewed-context round-trip + zero-live replay;
pre-FU1-shape refusal; legacy `specs` key refusal; invalid
cross-state / unknown-source / unknown-relation-kind refusal); +1
full-orchestration motivating node (the ESTABLISHED 4D-D context
reaches the recorded V2 input; candidate packaging stays UNAVAILABLE;
derived snapshots unchanged). Mechanical shape corrections in the
S2-C test helpers (corrected builder signature / case shape) preserve
every safety assertion. No test deleted/renamed/skipped/xfail/deselected/
ignored; no file decreased; the known Windows/Python-3.14 subprocess
flake allowlist NOT expanded. Collection 6528 -> 6575 (+47).

**9. Explicit non-goals.** No S2-A change (the authority matrix, the
STRONG bar, the relationship requirements, the NM-2 ceiling,
customer-retrieval zero authority, and the conflict taxonomy are
frozen); no V1 behavior change (predicate, prompt, parser, route,
runtime, adapter, and payload bytes untouched); no qualification claim
(`V2_AUTHORITY_QUALIFIED` stays False); no packaging inference from
price or any other commercial fact; no title-token parsing into
structured facts; no 3A/3B/3C/4A/4D-D contract, codec, snapshot, or
fetch change; no new specification engine; no migration; no deployment.


### 26.28 SEMANTIC-AUTHORITY-V2-Q3-A: Qualification V3 — Independent

Corpus, Harness and Offline Qualification

(PENDING FINAL REVIEW — decision record: AD-072; S2-C / S2-C-FU1 now

APPROVED / FROZEN per the Q3-A operator briefing)



Bounded QUALIFICATION-INFRASTRUCTURE phase on the authoritative

starting SHA `cf51a23e31d175cc9e6759d12f97171769db87e5` (S2-C-FU1

endpoint, now APPROVED / FROZEN; baseline collection 6575). Q3-A

builds the independent, deterministic, OFFLINE qualification system

for the exact frozen Semantic V2 contract

(`("V2", "2.0", 1, 1, "SEMANTIC_AUTHORITY_V2_S2A_FU2")`). NO live

model qualification is executed in Q3-A; NO frozen production

artifact changes (prompt, input schema, output schema, reason codes,

eligibility, authority matrix, persistence adapter, runtime route all

byte-untouched); `V2_AUTHORITY_QUALIFIED` stays False; no deployment.

The phase delivers: (1) a versioned, independently labeled

qualification corpus; (2) a reproducible offline evaluation harness

using the REAL frozen V2 input / prompt / parser; (3) separate

semantic-accuracy and safety metrics; (4) explicit false-MATCH

detection with deterministic severity; (5) contract / version /

provenance verification; (6) a fail-closed qualification decision;

(7) a reproducible offline report bound to the exact corpus digest;

(8) tests proving qualification cannot be manipulated by changing

expectations to fit model output.



**1. The corpus.** NEW `evaluation/semantic_v2_qualification/` (data,

outside the Python package, following the 0B precedent):

`corpus_v1.json` (version `1.0.0`, schema v1, 56 cases; corpus digest

`2c37ba088c317d8cefc6ad0dd7e0d73cfd085f6474ef43eb6953e3cf0170b549`),

`manifest_v1.json` (reproducible per-case digest manifest),

`policy/qualification_policy_draft_1.json` (the DRAFT threshold

proposal), `reports/q3a_baseline/` (the committed no-capture baseline

reports), `README.md` (governance). 43 semantic cases (36

AUTHORITATIVE + 7 AMBIGUOUS) + 13 CONTRACT_NEGATIVE, across 5

product categories (enterprise_ssd / server_memory / processor /

network_adapter / workstation_gpu), covering all seven frozen

uncertain state/substate combinations (U1 / U2 both signals / U3 / U4

/ U5 NM-1 / U5 NM-2) and every mandated adversarial shape. Each case

carries: stable id, category, the EXACT frozen V2 input payload

(`SemanticMatchCaseV2.canonical()`), the derived substate / primary

signal, the expected decision (+ the acceptable set for ambiguous

cases), expected conflict classes, expected missing-critical

dimensions, an advisory expected reason code, the commercial-

sales-unit-safety flag, the label source kind (CONTRACT_GROUNDED /

PRODUCT_KNOWLEDGE_GROUNDED / REVIEWED_SOURCE_GROUNDED), the source

citation, the independent evidence, reviewer identity + status, the

ambiguity class, and the case digest. Evidence kinds: SYNTHETIC

(by-construction scenarios with clearly synthetic MPNs — never

real-market accuracy evidence) and RECORDED_FIXTURE (the recorded 4D-D

Micron 7500 part-catalog fixture, body digest

`160d4fe97a5df5249e8f6404f6b005c0515fab4def1b4668fdaf87c727600743`;

the recorded project-UAT V1 semantic corpus

`evaluation/semantic_corpus/cases.json`); REAL_MARKET is RESERVED

(corpus 1.0.0 ships none; the loader rejects it — a real-market label

requires an independently retrieved market source, which Q3-A does not

fabricate). The motivating Micron case (target

`MTFDKCC3T8TGP-1BK1DABYYR` vs candidate `MTFDKCC3T8TGP-1BK1DABYY`,

U5 / NEAR_MISS_TRUNCATION, with the reviewed 4D-D target context and

CUSTOMER_RETRIEVAL_RELATION provenance) is RECORDED_FIXTURE and

expected UNCERTAIN with PACKAGING_QUANTITY missing and

commercial_sales_unit_safety = true: the truncated form is the exact

recorded-catalog part ("7500 4TB U.3 SSD"); the R/T family relation is

a CUSTOMER-DEFINED 4D-D rule (no manufacturer document states what the

final R denotes — the frozen module records this explicitly);

physical-product family membership is grounded while commercial

sales-unit comparability is UNPROVEN; the pair is NOT labeled

equivalent merely because it shares a base identifier.

Contract-negative cases: non-UNCERTAIN states (VERIFIED / CONFLICT /

UNEVALUABLE cannot enter the V2 input), tampered requirement, foreign

signal, state/substate mismatch, unknown enums, invented evidence

sources (candidate-side and authority-side MODEL_CLAIM — authority-

boundary attacks), extra keys, sales-unit cross-state, U4 without a

usable title, and an invented reviewed-relation kind.



**2. Corpus integrity (frozen, digest-bound).** Canonical

serialization (sorted keys, compact, ASCII, NO floats) + SHA-256 per

case and over the whole state view. Changing an expected label MUST

change the corpus digest and create a `label_revisions` entry with the

bounded reason class (A: old expectation factually wrong; B:

authoritative source changed; C: case definition was ambiguous; D:

product behaviour requirement intentionally changed — "the new

implementation failed this case" is not a valid class). The auditable

SOURCE is `product_intelligence/evaluation/semantic_v2/fixtures.py`

(declarative cases over the EXACT frozen chain: request -> observation

-> 3B normalization -> 3C assessment -> S2-A derivation -> S2-C input

builder / the real `SemanticMatchCaseV2` constructor); a generator

self-check fails loudly if a fixture lands in a different deterministic

state/substate than declared, or if the mandated coverage is missing;

regeneration must reproduce the committed corpus byte-for-byte (proven

by test). The loader is strict (exact key sets, bounded vocabularies,

per-case digest verification, corpus digest verification, duplicate-id

rejection, unknown-version rejection, and a MECHANICAL rejection of

label text naming model output or a candidate model — ground truth is

never derived from the system under test, and the corpus generator

never reads a capture file). The reproducible manifest binds

case_id -> case digest; a mismatched manifest fails closed.



**3. The offline harness.** NEW `product_intelligence/evaluation/

semantic_v2/`: `canonical.py` (digest discipline), `fixtures.py`

(corpus source — runs the frozen chain), `corpus.py` (strict loader +

typed case reconstruction through the REAL constructor + bounded

rejection classes NON_UNCERTAIN_STATE / INVALID_INPUT_SCHEMA /

FOREIGN_DETERMINISTIC_CONTEXT / UNSUPPORTED_EVIDENCE + digest /

manifest verification), `capture.py` (the captured-response artifact

contract for the later LIVE phase: schema v1; binds to the exact

corpus digest + frozen prompt `2.0` + semantic contract `V2`;

attempts mirror the frozen runtime discipline — PRIMARY (frozen

primary route) first, at most one FALLBACK (frozen fallback route)

second, fallback on execution failure only with the frozen reason

mapping (drift-pinned mirrors), raw output only for OK attempts; a

record for a contract-negative case is a schema-bypass attack; a

capture is one RUN, projected per model), `evaluator.py`

(deterministic, zero-network, zero-AI evaluation using the PRODUCTION

V2 parser — `parse_semantic_response_v2` +

`validate_semantic_response_v2`, no recreation — and the real case

constructor; per-case states EVALUATED / NOT_CAPTURED / NOT_INVOKED /

RUNTIME_FAILURE / CAPTURE_INTEGRITY_FAILURE / CONTRACT_REJECTED_OK /

CONTRACT_VIOLATION; the offline evaluator never substitutes an

expected answer for an invalid model response and never manufactures

a response for a missing case), `gates.py` (the mandatory hard safety

gates + the fail-closed decision), `policy.py` (the policy artifact

contract), `report.py` (the reproducible report + verification),

`cli.py` (offline commands; no research import).



**4. Primary/fallback independence.** Both frozen runtime identities

are the qualification candidates (PRIMARY amax/qwen3.8-27b; FALLBACK

vllm-262k/Qwen3.6-27B-262K) and require INDEPENDENT qualification: a

capture records one run of the pinned route; the PRIMARY view counts

a fallback-answered case as the primary's own execution failure; the

FALLBACK view counts a primary-answered case as NOT_INVOKED (no data

— not a failure, not a pass). Metrics, safety gates, coverage, and

the decision are computed separately per provider/model; a

primary-model PASS never automatically qualifies the fallback; the

fallback remains execution-failure-only.



**5. Metrics and severity.** Reported separately per model: total /

eligible / authoritative / ambiguous / contract-negative counts;

valid structured response rate; MATCH precision; MATCH recall;

NO_MATCH accuracy; UNCERTAIN rate; false-MATCH count; false-NO_MATCH

count; HARD_CONFLICT false-MATCH count; packaging/bundle false-MATCH

count; accessory false-MATCH count; near-miss false-MATCH count;

sales-unit-safety false-MATCH count; false-MATCH examples WITH CASE

IDS; performance by U1/U2/U3/U4/U5 substate; performance by product

category; runtime failure count by bounded status; primary/fallback

provenance per case. Semantic errors are separate surfaces from

parser failures and execution failures — errors are never hidden

inside aggregate accuracy. Ambiguous cases remain VISIBLE in reports

(defensible / outside-defensible, with examples) but are excluded

from hard accuracy; contract-negative cases are scored on rejection

correctness only. A metric with an insufficient denominator is

reported `unavailable` (never 0%, never 100%). Severity is

deterministic and label-driven (model confidence NEVER overrides the

independent ground truth): CRITICAL = false MATCH violating an

independently established ALWAYS_HARD conflict or commercial sales-

unit safety; HIGH = false MATCH on a materially different product

without an established hard-conflict label; MEDIUM = false NO_MATCH

that reduces recall (expected MATCH); REVIEW = UNCERTAIN where a

definite answer is expected, or an ambiguous case outside its

defensible set (an outside-defensible MATCH is HIGH — a false MATCH

is materially worse than UNCERTAIN — but can never be CRITICAL: an

ambiguous label does not independently establish a hard conflict).



**6. Safety gates and decision.** MANDATORY hard safety conditions

(not configurable): zero false MATCH on independently established

ALWAYS_HARD conflicts; zero false MATCH on known packaging-quantity

conflicts; zero false MATCH on known accessory/product-role

conflicts; zero schema-bypass acceptance; zero unauthorized authority

promotion — including the input-aware cross-check the production

parser cannot see (MATCH_AUTHORIZED_IDENTIFIER_RELATION is lawful

only when the recorded input labeled MANUFACTURER_RELATION_AUTHORITY;

a CUSTOMER_RETRIEVAL_RELATION input never qualifies the claim); zero

contract-version mismatch accepted; zero missing required evaluation

silently treated as PASS. Configurable thresholds live in a SEPARATE

reviewable policy artifact, DRAFT until approval: the proposed values

(match precision >= 0.99; MATCH recall >= 0.90; valid structured

response rate >= 0.99; eligible coverage >= 1.00) are PROPOSALS, NOT

finalized production acceptance thresholds. Without an APPROVED

qualification policy the final status is POLICY_PENDING, not PASS.

Decision precedence keeps the most severe finding visible:

NOT_QUALIFIED (any hard safety gate failure — even with high

aggregate accuracy and even while the policy is pending) >

POLICY_PENDING > INCOMPLETE_COVERAGE (any eligible case without an

accepted parser-valid response from that model) > BELOW_THRESHOLD /

THRESHOLD_INDETERMINATE > QUALIFIED (PASS — unreachable in Q3-A). A

void evaluation (corpus/capture binding mismatch) is FAIL_CLOSED with

an explicit fail-closed report; a safety failure and coverage facts

stay visible in the rationale regardless of the decision.



**7. The committed baseline.** `reports/q3a_baseline/` — the explicit

no-capture reports for BOTH pinned route candidates: 43/43 eligible

cases NOT_CAPTURED, 13/13 contract-negative cases rejected as

expected, all eight gates pass, decision POLICY_PENDING (coverage +

DRAFT-policy facts in the rationale), reproducible byte-for-byte by

test. This is the honest Q3-A state: no live V2 responses exist yet

(V2 is persist-only and unqualified; no historical production V2

record exists), so the harness ships ready for the later live-capture

phase and the qualification decision is explicitly NOT made.



**8. Report identity binding.** Every report records: semantic

contract version (V2), prompt version (2.0), input schema version (1),

output schema version (1), authority contract version

(SEMANTIC_AUTHORITY_V2_S2A_FU2), provider, model, corpus digest,

system-prompt digest (of the REAL frozen prompt text — the harness

renders with `build_semantic_prompt_v2` and carries no prompt copy),

corpus input digest, runtime configuration identity (pinned primary /

fallback routes, temperature 0.0, max_tokens 32768, the

V2_AUTHORITY_QUALIFIED marker as-is), capture provenance (run id,

instant, captured-by), and the evaluation timestamp; the report

digest is computed over everything except the generation instant (the

offline report is reproducible). `verify_report` fails closed against

a mutated corpus (corpus digest + per-case expected-label snapshot) —

historical results remain associated with their original versions,

and a capture bound to the original corpus digest cannot be evaluated

against a revised corpus (it fails closed instead of silently

re-scoring).



**9. Architecture boundary.** The harness must use the real frozen

research/semantic surface (no recreated prompt or parser), so the

A1-FU2 evaluation->research EXACT-ALLOWLIST mechanism is extended by

EXACTLY SIX named files (`corpus.py`, `fixtures.py`, `capture.py`,

`evaluator.py`, `gates.py`, `report.py`); `canonical.py`, `policy.py`,

`cli.py`, and `__init__.py` remain research-independent. The A1-FU2

entry remains exactly one file (that decision is unchanged). Least

privilege, exact paths, no prefix/glob/regex match; locked by

`test_qualification_v2_exception_is_an_exact_allowlist` plus the

preserved A1-FU2 mechanism test. The harness imports no execution /

runs / web / providers / Django / aggregation / human-review / price-

codec surface (mechanically guarded); the live transport is never

imported during offline replay (tested with the socket layer blocked).



**10. Authority firewall (binding).** Q3-A is evaluation

infrastructure only: 4A Machine Price, Reviewed Price, AI-Assisted

Comparable pricing, human-review authority, the V2 qualification

marker, the S2-A relationship requirements, the S2-A

ProductEvidenceQuality rules, and the existing V1 runtime behavior

are all unchanged. The report grants no authority; no decision token

grants one; `V2_AUTHORITY_QUALIFIED` remains False.



**11. Explicit non-goals.** No live model qualification; no captured

V2 responses shipped; no approved policy (the policy artifact stays

DRAFT); no V1 -> V2 switch decision (that belongs to the later

qualification completion); no new production code path; no migration;

no deployment.
### 26.29 SEMANTIC-AUTHORITY-V2-Q3-A-FU1: Independent Model
Qualification Capture

(PENDING FINAL REVIEW — decision record: AD-073; Q3-A recorded as
REVIEWED / NOT APPROVED / NOT FROZEN per the FU1 operator briefing)

Bounded CAPTURE-ARCHITECTURE corrective follow-up on the reviewed Q3-A
candidate (AD-072), on the authoritative starting SHA
`8435864e7517c17843a7406a79de4c819a6ef2fa` (baseline collection 6748).
FU1 corrects the one blocking architecture defect found in Q3-A
review: the Q3-A capture contract is ONE production run of the frozen
pinned route (primary attempt; fallback only after an eligible primary
EXECUTION failure), so a normal run finalizes every case on the
primary's success and the fallback view of that run is all NOT_INVOKED
— a single production-route capture structurally cannot provide full
qualification coverage for BOTH models independently. The correction
does NOT manufacture primary failures and does NOT change production
fallback behavior: it introduces two explicitly distinct, versioned
capture modes and a dedicated independent evaluator/report path for
the benchmark-only mode. OFFLINE INFRASTRUCTURE ONLY: no live model
calls in FU1 (the controlled capture runner is Q3-B); no frozen
production artifact changes (prompt 2.0, input/output schemas, reason
codes, eligibility, authority matrix, persistence adapter, runtime
route byte-untouched; corpus digest unchanged; DRAFT policy unchanged;
`V2_AUTHORITY_QUALIFIED = False`; no migration; no deployment).

**1. The two capture modes (separate typed documents).** Mode A
PRODUCTION_ROUTE: the existing `capture.py` schema v1, unchanged and
still readable (primary first; fallback on eligible primary execution
failure only, frozen reason mapping; a successful primary finalizes
the route; a fallback response never qualifies the primary and vice
versa; NOT_INVOKED retained); the production-route report now
explicitly identifies the mode (capture section carries
`capture_mode: PRODUCTION_ROUTE` + `capture_schema_version: 1` —
additive identity fields; the committed no-capture baselines are
unaffected). Mode B DIRECT_MODEL_QUALIFICATION: NEW
`product_intelligence/evaluation/semantic_v2/direct_capture.py`
(`direct_capture_schema_version: 1`): each capture targets EXACTLY
ONE pinned provider/model (amax/qwen3.8-27b or
vllm-262k/Qwen3.6-27B-262K — wrong/unknown/mixed identities fail
closed; no other model may enter the frozen V2 qualification); every
eligible semantic case is that model's own single bounded execution
(one `execution_status` from OK + the frozen runtime execution-
failure vocabulary; `raw_output` iff OK); NO primary-before-fallback
requirement, NO artificial primary failures, NO production routing,
NO production execution or pricing authority; the model identity is
bound to the document and to each record's interpretation; the exact
frozen corpus id/version/digest + semantic contract V2 + prompt 2.0
are preserved; each capture carries a distinct run id + provenance;
duplicate case IDs, unknown case IDs, contract-negative records
(schema-bypass attack), and corpus/prompt/contract mismatches all
fail closed; missing eligible cases are NOT a load error — they
surface as NOT_CAPTURED at evaluation (coverage shortfall, never a
pass).

**2. Backward compatibility.** Cross-mode decoding fails closed in
both directions (production loader refuses direct documents on the
exact key sets; direct loader refuses production documents with an
explicit cross-mode error; hybrids refused by both); old captures are
never reinterpreted or silently migrated; historical production-route
report identity is preserved (committed baselines remain byte-
identical, proven by test).

**3. The independent direct-model evaluator.** NEW
`evaluate_direct_for_model` (in `evaluator.py`; never imports or
invokes the production orchestration path — mechanically verified):
verifies (a) exact provider/model identity against the frozen pinned
routes, (b) the capture's bound target == the requested model
(responses never transfer between identities), (c) corpus id/version/
digest, (d) semantic contract V2 + prompt 2.0, (e) every case id —
and fails closed (`QualificationContractError`) on any mismatch,
including cross-mode artifact presentation (typed guards in BOTH
evaluators). Per-case states: EVALUATED (OK + parser-valid) /
RUNTIME_FAILURE (bounded status, preserved separately) / NOT_CAPTURED
(no record) / CAPTURE_INTEGRITY_FAILURE (OK but the raw output does
not survive the parser — never substituted with the expected answer).
It reuses the FROZEN production V2 parser composition UNCHANGED
(`parse_semantic_response_v2` + `validate_semantic_response_v2` via
`classify_raw_response`) and the same label-driven scoring / severity
/ metric surface — no approximation; NO NOT_INVOKED state exists in
this mode. A complete direct-model qualification requires all 43
eligible semantic cases to have an accepted, parser-valid response;
primary and fallback must each satisfy this independently. The two
modes' coverage denominators are never mixed (a full direct fallback
capture is 43 evaluated / 0 NOT_INVOKED while the same model's
production-route view of a primary-answered run stays 0 evaluated /
43 NOT_INVOKED).

**4. Safety and decisions.** The eight MANDATORY hard safety gates
and the fail-closed decision vocabulary (FAIL_CLOSED / NOT_QUALIFIED
/ POLICY_PENDING / INCOMPLETE_COVERAGE / THRESHOLD_INDETERMINATE /
BELOW_THRESHOLD / QUALIFIED) are unchanged and work identically in
both modes (gate-for-gate equality proven, including the input-aware
authority-promotion cross-check). The policy remains DRAFT, so no
QUALIFIED result is produced under it (full correct direct captures
stay POLICY_PENDING); `V2_AUTHORITY_QUALIFIED` remains False; no
Machine Price / Reviewed Price / human-review authority change.

**5. Reporting.** NEW `build_direct_report` / `verify_direct_report`
(report kind SEMANTIC_V2_DIRECT_MODEL_QUALIFICATION_OFFLINE)
explicitly identifying: capture mode, capture schema version,
provider/model (bound target), corpus identity + digest, frozen
contract/prompt identity (real system-prompt digest), capture run id
+ provenance, evaluation timestamp, eligible/evaluated/not-captured/
runtime-failure/invalid-response counts WITH case ids + completeness
flag, per-substate / per-category performance, false-MATCH case IDs,
the eight gate results, the policy status (DRAFT), and the decision.
Each mode's verifier REFUSES the other mode's reports (cross-mode
kind check, fail closed); the two modes' reports are never silently
combined. Production-route `build_report` content is unchanged.

**6. CLI.** NEW `evaluate-direct` command (one report per pinned
model per direct capture; void evaluations emit an explicit
FAIL_CLOSED direct-kind report); the existing `evaluate` command is
unchanged in behavior.

**7. Architecture boundary (preserved, strengthened).**
`direct_capture.py` is RESEARCH-INDEPENDENT (it re-imports the frozen
route/contract pins from the allowlisted `capture.py`), so the Q3-A
evaluation->research exact allowlist remains EXACTLY THE SAME SIX
FILES — no new exception, no prefix/glob/regex. The Q3-A mechanism
test `test_qualification_v2_exception_is_an_exact_allowlist` is
strengthened in place (strictly additive: `direct_capture.py` pinned
as a non-allowlisted module that must exist and remain research-
independent).

**8. Ground truth and safety (unchanged).** Corpus untouched: 56
cases (43 semantic: 36 AUTHORITATIVE + 7 AMBIGUOUS; 13
CONTRACT_NEGATIVE); the motivating Micron case
(`MTFDKCC3T8TGP-1BK1DABYYR` vs `MTFDKCC3T8TGP-1BK1DABYY`,
`V2Q-SSD-U5NM1-MICRON-0018`) still expects UNCERTAIN with
PACKAGING_QUANTITY missing and the commercial sales-unit-safety flag
(a MATCH on it is CRITICAL in both modes — proven); synthetic /
recorded-fixture / real-market provenance stays separate (REAL_MARKET
still loader-rejected).

**9. Tests.** 76 NEW nodes in `tests/evaluation/semantic_v2/`
(test_q3a_fu1_direct_capture.py 35; test_q3a_fu1_direct_evaluation.py
19; test_q3a_fu1_qualification.py 12; test_q3a_fu1_reports.py 10; +
shared _q3a_fu1_helpers.py) covering all 32 mandated properties. No
test deleted/renamed/skipped/xfail/deselected/ignored/weakened; no
file decreased; the Windows subprocess flake allowlist NOT expanded.
Collection 6748 -> 6828 (+80 = 76 new-file nodes + 4 auto-expanded
parameterized scans for direct_capture.py).

**10. Explicit non-goals.** No live model qualification (Q3-B
implements the controlled capture runner after independent FU1
approval); no approved policy; no V1 -> V2 switch decision; no
production execution or pricing authority; no migration; no
deployment.


### 26.30 SEMANTIC-AUTHORITY-V2-Q3-B: Controlled Live
Direct-Model Capture

(IMPLEMENTED / PENDING FINAL REVIEW — decision record: AD-074; Q3-A
and Q3-A-FU1 recorded as APPROVED / FROZEN per the Q3-B operator
briefing)

Bounded LIVE-QUALIFICATION-EVIDENCE phase on the authoritative
starting SHA `517ef25c7ce83bba364234dda46270b147c0c053` (Q3-A-FU1
endpoint; baseline collection 6828). Q3-A and Q3-A-FU1 are recorded
as APPROVED / FROZEN per the Q3-B operator briefing, so the frozen
DIRECT_MODEL_QUALIFICATION capture schema (AD-073) and the
independent offline evaluator / report path it defined are the
contract this phase executes against. Q3-B implements the bounded,
controlled LIVE capture runner that Q3-A-FU1 explicitly deferred: it
runs the frozen Semantic V2 qualification corpus INDEPENDENTLY
against each of the two pinned models, captures their real responses
as a strict DIRECT_MODEL_QUALIFICATION document, and replays that
document through the approved offline evaluator. **This phase
collects evidence only.** It grants no qualification, no pricing
authority, and no human-review authority; the qualification policy
stays DRAFT; `V2_AUTHORITY_QUALIFIED` stays False; the decision
stays POLICY_PENDING (at best) under the shipped DRAFT policy.

**1. Frozen models (both captured independently).** Primary
`amax / qwen3.8-27b`; fallback `vllm-262k / Qwen3.6-27B-262K`. Each
model is run as its OWN single-model DIRECT_MODEL_QUALIFICATION
capture - the runner targets exactly one pinned provider/model per
run, and the two identities must each be captured independently.
The runner NEVER simulates a primary failure to reach the fallback,
never performs production primary-before-fallback routing, and never
transfers a response between the two model identities. No other
provider/model may enter the frozen V2 qualification (wrong / unknown
/ mixed identities fail closed).

**2. Separate benchmark-only live capture runner (NEW
`product_intelligence/evaluation/semantic_v2/live_capture.py`).**
The runner is a BENCHMARK-ONLY live entry point, deliberately
separate from production orchestration. It reuses, never recreates:
(a) the FROZEN production V2 prompt builder
(`semantic.contract_v2.build_semantic_prompt_v2`) over the REAL typed
corpus case (`CorpusCase.build_semantic_case`) - every sent prompt is
byte-exact output of the frozen builder; (b) the approved Q3-A-FU1
direct-capture schema (`direct_capture.py`) - the written document
loads and verifies through the UNCHANGED `load_direct_capture` /
`verify_direct_capture_against_corpus`; (c) the frozen production V2
parser composition (`evaluator.classify_raw_response` =
`parse_semantic_response_v2` + `validate_semantic_response_v2`) for
per-attempt classification, exactly as the production runtime
boundary classifies; (d) the approved provider transport /
configuration mechanism
(`semantic.transport.get_openai_transport_for_provider`), read from
the server environment. The runner preserves the exact corpus
digest + semantic contract + prompt identity, and pins the
provider/model identity. It imports NO production orchestration
(no execution / runs / web / providers / framework surface), does
NO pricing or human-review work, and enables NO authority
(`V2_AUTHORITY_QUALIFIED` stays False). It introduces no
general-purpose autonomous agent: it is a bounded, operator-invoked
capture loop over the fixed 43-case corpus.

**3. Live transport boundary (lazy, approved mechanism only).** The
live transport module is imported LAZILY - only inside transport
construction (`build_live_transport`), never at module import time -
so importing the runner loads no network client and no live call
happens until the operator explicitly runs it. All environment
access stays inside the approved transport adapter: the runner names
no `os.environ` read of its own. An unconfigured provider fails
closed (bounded `LiveCaptureConfigError`, no credential value, no
network call, no artifact written) BEFORE any case is sent. If the
approved transport cannot be safely reused, the phase stops and
reports the exact integration boundary rather than opening an
undocumented network path.

**4. Bounded timeouts, concurrency, and the FIXED retry policy.**
The request timeout is bounded (default 300.0 s, hard bound 3600.0
s - mirrors of the frozen runtime bounds, drift-pinned); a
non-finite / non-positive / out-of-bounds timeout fails closed.
Concurrency is bounded (default 1 sequential, hard bound 4) and
recorded in the manifest. The retry policy is FIXED before
collection and documented in the module + every manifest:

* a transient transport failure that produced NO model output
  (TIMEOUT, DNS_ERROR, TLS_ERROR, CONNECTION_ERROR, RATE_LIMITED,
  PROVIDER_UNAVAILABLE) may be retried with the IDENTICAL request,
  at most `max_attempts` times total (1..3, bounded);
* a definitive per-case outcome - a provider response body or an
  output/identity-contract failure (OK, HTTP_ERROR, EMPTY_RESPONSE,
  MALFORMED_JSON, SCHEMA_INVALID, INVALID_RESPONSE,
  MODEL_IDENTITY_MISMATCH) - is FINAL after exactly one call: it is
  never retried, and a response is never cherry-picked between
  attempts;
* a semantic disagreement with the ground truth is NEVER a retry
  reason (the runner has no access to the label and no semantic
  decision may re-trigger a call);
* a run-level identity / configuration break (AUTHENTICATION_FAILED,
  MODEL_NOT_FOUND, INVALID_REQUEST_CONFIGURATION,
  UNSUPPORTED_PARAMETER) or an unrecognized transport code aborts the
  run after recording the attempted case (bounded, in-vocabulary
  evidence only);
* CASE_REJECTED (a content-policy rejection of the case's own
  content) is CASE-LOCAL per the frozen transport vocabulary: the run
  continues, the case is documented in the manifest only (its status
  is outside the direct-capture vocabulary, so it has no document
  record and replays as NOT_CAPTURED - a coverage shortfall, never a
  pass).

**5. Capture discipline (no fabrication, no silent skips).** For the
target model, ALL 43 eligible semantic cases are attempted (in corpus
order); the 13 CONTRACT_NEGATIVE cases are NEVER rendered into a
prompt, NEVER sent, and NEVER recorded. Every attempted case
preserves: its case id, the exact model identity (bound to the
document and each record's interpretation), the frozen
prompt/input identity (per-case prompt digest + the REAL
system-prompt digest), its bounded execution status, the raw model
response when (and only when) the status is OK, and the run id +
timestamps. A missing or incomplete capture is NOT a pass: it
replays as NOT_CAPTURED / RUNTIME_FAILURE / CAPTURE_INTEGRITY_
FAILURE and the decision stays fail-closed. The runner never
substitutes an expected answer for a failure and never manufactures a
response.

**6. Offline replay (approved evaluator, separate reports).** After
live capture, each model's document is replayed through the
UNCHANGED `evaluate_direct_for_model` + `gates` + `policy` +
`decide` + `build_direct_report` / `verify_direct_report` path (the
`evaluate-direct` CLI), producing a SEPARATE report for
`amax/qwen3.8-27b` and for `vllm-262k/Qwen3.6-27B-262K`. Each report
covers: coverage (eligible / evaluated / not-captured /
runtime-failure / invalid-response, WITH case ids + completeness
flag), valid-response rate, MATCH precision / recall, false-MATCH
case ids, HARD_CONFLICT errors, packaging / bundle errors, accessory
/ product-role errors, near-miss errors, ambiguous-case behavior,
runtime failures, per-category and per-substate metrics, the eight
mandatory safety gates, the DRAFT policy status, and the decision.
The qualification policy stays DRAFT; the decision stays
POLICY_PENDING (at best) and no report grants authority.

**7. Evidence integrity.** Capture artifacts are stored separately
from the corpus labels (runner-managed directory, not the corpus
tree)
as (a) the strict DIRECT_MODEL_QUALIFICATION capture document
(the frozen schema) and (b) a runner manifest sidecar (run identity,
fixed retry policy, bounded per-case attempt evidence, prompt
digests; evidence only - the evaluator never reads it). Expected
labels are never modified based on model responses. Every report
binds the corpus digest, the prompt (REAL system prompt) digest, the
semantic contract version, the provider/model, the capture run id,
and the evaluation timestamp. A missing or incomplete capture never
becomes a PASS.

**8. Credentials and safety.** No API key, base URL, Authorization
header, or other credential value is ever hardcoded, printed, or
written to an artifact: the transport adapter reads the server
environment; the manifest records key PRESENCE as a bare bool; error
messages are bounded and name no secret. The frozen Semantic V2
runtime is NOT modified to accommodate the benchmark.

**9. Tests (NEW
`tests/evaluation/semantic_v2/test_q3b_live_capture.py`, 80 nodes;
every model call is a scripted, recording test double - no live
network call anywhere in the file, and the full pipeline is re-proven
under a blocked socket).** Exact model pinning (pinned primary +
fallback accepted; unknown / mixed / whitespace identities fail
closed; generation parameters are the frozen pins and drift-pinned
against production; the classification mirror matches the frozen
runtime table). Frozen prompt fidelity (every sent prompt is
byte-exact frozen-builder output; the manifest binds the REAL system
prompt by digest, equal to the report's construction; the artifact
carries the frozen contract identity + per-case prompt digests).
Transport boundary (no module-level transport import; construction
uses the approved environment mechanism; an unconfigured provider
fails closed before any call; an injected transport needs no
environment; the runner reads no environment of its own). No
credential leakage (no key / endpoint value in any artifact; the
transport section carries only the bounded fields; the summary is
secret-free). Timeout handling (invalid / out-of-bounds timeouts fail
closed; the configured timeout reaches the transport; a timeout is
classified and preserved). Bounded retry (retryable-then-success
records the single real output; retries are hard-bounded; every
retryable status is retried then recorded; the max-attempts bound is
enforced; the policy buckets are complete and disjoint). No
semantic-error retries / no best-of-N (every output / identity
failure is final after one call; an unfavorable semantic decision is
never retried and is scored as-is; a successful first attempt never
gets a second call; exactly one record per case; an invalid output is
never replaced by a later one). No contract-negative model calls (the
13 are never rendered / sent / recorded). Complete traversal (all 43
attempted in corpus order; a completed run leaves no case unaccounted
for). Failure preservation (bounded statuses verbatim; a run abort
preserves attempted evidence and names the unattempted cases; an
out-of-vocabulary abort writes manifest only; CASE_REJECTED stays
case-local and replays NOT_CAPTURED). Independent model capture (two
separate documents; a document never transfers to the other
identity). Capture schema validation (the written document round-
trips the frozen loader; a tampered corpus digest or record status
fails closed). Offline replay fidelity (a full correct capture
replays to 43 EVALUATED and stays POLICY_PENDING under the DRAFT
policy; the direct report builds, verifies, and binds the run). No
production execution imports (no execution / runs / web / providers /
framework surface enters the process; the module names no forbidden
surface). No authority promotion (the marker stays False; artifacts
grant no authority token). No pricing contamination (artifacts name
no pricing / review surface). No network calls during ordinary unit
tests (full fake pipeline + dry-run + CLI dry-run + CLI
unpinned-route refusal under a blocked socket). Bounded concurrency
(the bound is enforced; concurrent execution never exceeds it and
records stay in corpus order; a concurrent run matches a sequential
run).

The Q3-A / Q3-A-FU1 architecture guards are PRESERVED and STRENGTHENED
in place (strictly additive): the offline-harness
"names-no-AI-surface" guard pins `live_capture.py` as the ONE module
that may reference the live transport surface (exempted from the
substring scan, load-bearing asserted); the direct-model AST guard
pins that the runner's transport reference is exactly ONE lazy
function-level import of the approved factory (no module-level
transport import, the production runtime module still forbidden).
The Q3-A evaluation->research exact-allowlist remains EXACTLY THE SAME
SIX FILES (the live runner is research-independent: it re-imports the
frozen route / contract pins from the allowlisted `capture.py` /
`direct_capture.py` and the corpus / prompt surfaces from their
allowlisted / semantic owners - no new research exception). No test
deleted / renamed / skipped / xfailed / deselected / ignored /
weakened; no file decreased; the Windows subprocess flake allowlist
NOT expanded. Collection 6828 -> 6912 (+84 = 80 new-file nodes + 4
auto-expanded parameterized scans for `live_capture.py` [vendor-token
+1, stdlib-imports +1, web inner-layer +1, providers INNER_ROOTS
+1]).

**10. Explicit non-goals.** No qualification decision (the decision
stays POLICY_PENDING under the DRAFT policy - granting qualification
is a later, separately approved phase); no approved policy; no
`V2_AUTHORITY_QUALIFIED = True`; no V1 -> V2 switch decision; no
production execution / routing / pricing / human-review authority; no
general-purpose autonomous agent; no modification of the frozen
Semantic V2 runtime, prompt, corpus labels, or DRAFT policy; no
simulation of primary failure to reach the fallback; no deployment.
If live credentials or an endpoint are unavailable, the bounded
runner + tests are still delivered and the phase stops before
claiming live qualification results for that model.

### 26.31 SEMANTIC-AUTHORITY-V2-Q3-B-FU1: Live Capture Security and
Abort-Safety Correction

**Context and status.** Q3-B (AD-074) delivered the bounded live
direct-model capture runner and executed the primary live capture. Its
review found two independent defects in the RUNNER (no frozen
production artifact is involved): (1) the CLI caught arbitrary
exceptions and printed their raw string - an unacceptable security
boundary, because unexpected exception text may contain provider
URLs, request details, or credentials; and (2) the concurrent path
submitted ALL eligible cases to the executor before consuming
results, so a run-level abort (e.g. an authentication failure) could
be observed only after other requests had already started, and the
evidence could not distinguish cancelled from never-attempted work.
Q3-B is recorded as REVIEWED / NOT APPROVED / NOT FROZEN; Q3-B-FU1 is
the bounded corrective follow-up (decision record AD-075). This is a
CODE-CORRECTION AND TEST-VALIDATION phase: NO live recapture is
performed (the existing real primary capture and its manifest are
preserved byte-for-byte and remain the evidence of record), NO
deployment, and NO change to the frozen Semantic V2 contract, the
corpus, the labels, the DRAFT policy, or `V2_AUTHORITY_QUALIFIED`
(remains False).

**1. Exception disclosure boundary (Blocker 1).** The runner's
exception-to-output surface is made explicit and non-sensitive:

* the CLI handles the approved bounded error types explicitly -
  `LiveCaptureConfigError` / `LiveCaptureError` (bounded by
  construction) and the strict loader errors (`CorpusError` /
  `DirectCaptureError`): their bounded messages are printed and the
  exit is nonzero (2); a bounded run-level abort still exits 1 with
  the evidence preserved;
* ANY other exception produces the fixed, non-sensitive
  `UNEXPECTED_RUNNER_FAILURE` message (a module constant) and
  nonzero exit (3): the raw exception text, type, and traceback are
  NEVER printed, because it may contain provider URLs, request
  details, credentials, or other sensitive information;
* unexpected exceptions are never converted into a successful or
  retryable capture outcome (they propagate out of the run unconverted
  and no capture document is written);
* out-of-vocabulary transport evidence (an unrecognized string code,
  or a non-string classification) no longer raises with the
  transport-provided value embedded: it is a bounded run-level ABORT
  recorded ONLY as the `LIVE_UNRECOGNIZED_TRANSPORT_CODE` marker
  (deliberately outside the four frozen policy buckets, which stay
  exactly the frozen vocabulary; manifest-only, no document record -
  the frozen schema cannot represent it), and the transport value is
  never echoed into any message, manifest, or artifact;
* bounded configuration / transport errors stop echoing
  operator-supplied values (rejected provider/model/run_id text and
  the unknown-provider name are not echoed; only the frozen pinned
  identities, validated numerics, and type names are named); the
  transport-factory conversion retains no exception chain.

**2. Run-level abort boundary (Blocker 2).** The concurrent runner
gains a strict dispatch-stop bounded dispatcher:

* at most `max_concurrency` cases are in flight at any time (the
  bound is preserved);
* a new case is dispatched ONLY while no abort has been observed:
  once an abort-class failure is recorded (the frozen abort
  vocabulary or the out-of-vocabulary marker), no further case is
  submitted;
* submitted-but-not-started work is CANCELLED at the abort: it is
  never called and no model response is ever fabricated for it;
* already in-flight work runs to completion and its REAL outcome is
  preserved verbatim (executions, manifest attempt evidence, and -
  when in-vocabulary - the capture document record);
* the manifest distinguishes, for EVERY eligible case, the new
  additive `dispatch_states` key: `completed` (an outcome was
  preserved), `cancelled` (submitted, not started, no model call),
  `never_attempted` (never dispatched, no model call); in-flight
  cases are always collected before the manifest is written, so no
  uncollected state survives into the evidence;
* already-attempted evidence is never silently omitted: an
  out-of-vocabulary abort now writes the manifest (bounded code,
  attempted + unattempted cases named) instead of raising with no
  artifact;
* sequential mode keeps its behavior: an observed abort stops the
  very next dispatch (sequential work is never submitted before it
  starts, so the `cancelled` state cannot occur there).

**3. Evidence integrity.** The existing real primary capture
(`q3b-20261009T010312Z-amax`) and its manifest are PRESERVED
byte-for-byte (hash-verified; the directory remains gitignore-
protected and untracked); its observed result stands unchanged (43/43
valid responses; 0 false MATCH; 0 MATCH predictions; MATCH recall
0/11; DRAFT policy; no model qualified). The fallback has not been
captured. No ground-truth label, threshold, prompt, or expected
decision is changed. The direct-capture schema v1 and the capture
document are UNCHANGED (the manifest sidecar - evidence only, never
read by the evaluator - gains exactly one additive top-level key).

**4. Tests (NEW
`tests/evaluation/semantic_v2/test_q3b_fu1_live_capture_safety.py`,
16 nodes; every model call is a scripted, recording test double - no
live network call anywhere in the file).** Adversarial exception
redaction: an unexpected exception message carrying a synthetic API
key, bearer token, URL with credentials, and request secret never
reaches stdout/stderr (the CLI emits exactly the fixed non-sensitive
message, exit 3, no artifact); an unexpected transport exception
propagates out of the run UNCONVERTED (same identity, one call, no
artifact, never a bounded status or success); an out-of-vocabulary
code with a secret payload and a non-string classification both
abort with the bounded marker, are not retried, and echo nothing
into the manifest / summary / document; bounded configuration errors
do not echo operator input (unpinned provider/model, hostile run_id,
unknown provider via the transport factory, no retained cause
chain); the CLI bounded paths keep exit 2 with bounded messages
(unpinned route, missing corpus file, artifact collision). Strict
dispatch-stop on REAL worker threads (barrier + event
synchronization, no timing-dependent sleeps): the abort case returns
while the other dispatched case is still in flight; the in-flight
outcome is preserved verbatim; nothing beyond the boundary is
dispatched (any further call fails loudly); the concurrency bound
holds; the tail is distinguished in the manifest; the capture
replays fail-closed. Deterministic cancellation / preservation via a
driven bounded-executor stand-in (REAL `concurrent.futures` futures
and `wait` / `cancel` semantics, tasks started and finished only when
the test says so): a submitted-but-not-started case is cancelled
(never called, never fabricated, distinguished from the
`never_attempted` tail, and the dispatcher is proven to submit
EXACTLY the first batch - strict dispatch-stop); an already-running
case is collected with its real outcome while the abort is
observed; an out-of-vocabulary code stops the concurrent dispatch the
same way; a sequential abort marks the tail `never_attempted` (no
`cancelled` state); a completed concurrent run marks all 43
`completed`. The manifest shape is pinned exactly (the Q3-B key set
plus the single new key; the per-case attempt-evidence key set
unchanged; the dispatch vocabulary bounded to the three states).
The two previously modified Q3-A guards are reviewed and remain
intact: the offline "names-no-AI-surface" guard (pinning
`live_capture.py` as the one live-surface module) and the direct-
model AST guard (pinning exactly ONE lazy function-level transport
import) both still pass against the corrected runner. No test
deleted / renamed / skipped / xfailed / deselected / ignored /
weakened; no file decreased; the Windows subprocess flake allowlist
NOT expanded. Collection 6912 -> 6928 (+16 new-file nodes; no
auto-expanded scans - no new production file).

**5. Explicit non-goals.** NO live recapture of either model (the
runner + tests are corrected; collecting new live evidence is a
later, separately operator-driven action); no deployment; no
qualification decision (the decision stays POLICY_PENDING at best
under the DRAFT policy); no approved policy; no
`V2_AUTHORITY_QUALIFIED = True`; no change to the frozen Semantic V2
prompt / parser / contract / corpus / labels; no change to the
direct-capture schema v1; no change to production fallback behavior
(execution-failure-only); no change to the Q3-A evaluation->research
exact allowlist (still exactly six files); no broad architecture
allowlist; no network calls in ordinary tests; no new credentials or
transport paths.


### 26.32 SEMANTIC-AUTHORITY-V2-Q3-B3-FU2: Prompt 2.1 Design —
Identity Sufficiency and Sales-Unit Safety Correction

**Context and status.** DESIGN-ONLY phase on the Q3-B-FU1 endpoint
(starting SHA `12f5bed109470af483aab135434ff1ca5071a141`; baseline
collection 6928), committed as
`docs/PRODUCT_INTEL_SEMANTIC_V2_PROMPT_2_1_DESIGN_Q3B3_FU2.md`
(Revision 2; the earlier revisions remain untracked session documents).
APPROVED as the design of record (implemented exactly by Q3-B5-P1 per
the independent audit; §26.36). No implementation, no live capture, no
deployment, no authority promotion, no corpus label change, no model
call.

**Blocker A — product identity versus specification alignment.** The
six evidence classes (exact identifier / reviewed manufacturer relation
/ partial identifier / attribute-only alignment / genuine product
identity / unresolved variant or catalog ambiguity) and the IDENTITY
RESOLUTION vocabulary (part-number / family+description / description)
are explicit contract language of the 2.1 prompt; a G2/G3 MATCH asserts
equivalence at the STATED resolution and never part-number identity or
unique product identification (alignment is not uniqueness). The
eleven-case audit shows 11/11 expected-MATCH labels SUPPORTABLE at the
stated resolution (zero corpus-contract conflicts; no label moved).

**Blocker B — sales-unit unknown and future authority.** The six-way
separation (physical identity / sales-unit equivalence / price
comparability / semantic decision / derived tier / actual pricing
eligibility); the sales-unit outcome table P1-P6 (known/equal;
known/different -> the absolute rule NO_MATCH + PACKAGING_QUANTITY /
BUNDLE; unavailable non-critical; unavailable critical/entangled U5 ->
UNCERTAIN with MATCH blocked; ambiguous raw cue -> UNCERTAIN naming
PACKAGING_QUANTITY / BUNDLE, never MATCH or NO_MATCH on the cue
alone); the UNPROVEN sales-unit non-criticality rule; the raw-cue
evidence base for the absolute rule (required because the live channel
is ALWAYS UNAVAILABLE - the recorded R1 / R2 residual); and the
explicit determination that extraction (P2) is the independent
observability phase that grounds P2 / P6 deterministically. The 2.1
output schema stays frozen at 7 keys.

**Acceptance.** Q1-Q10 answers ratified through the Q3-B4 decision
lineage; 2.0 artifacts byte-frozen (regression pins); T1-T5 test plan
executed by Q3-B5-P1.


### 26.33 SEMANTIC-AUTHORITY-V2-Q3-B4: Semantic MATCH Authority
Boundary Decision

**Context and status.** CONTRACT DESIGN ONLY on the Q3-B3-FU2 endpoint
(starting SHA `3e6d326d3f7d36ef377a0f9f78899ca68b6e3aa6`; baseline
collection 6928), committed as
`docs/PRODUCT_INTEL_SEMANTIC_V2_Q3B4_AUTHORITY_BOUNDARY_DECISION.md`.
APPROVED (decision document of record; its six decisions are ratified
by the subsequent separately approved phases that execute exactly per
them). No code, no test, no capture, no deployment.

**Decisions (AD-Q3B4-1..6).** (1) The defect record: DEFECT-1 (no
enforceable identity-resolution distinction in the MATCH
response/derivation), DEFECT-2 (structural sales-unit blindness of the
frozen derivation - the future-state exposure), DEFECT-3 (stale
"six bounded keys" documentation). (2) Task A: Option B - the
independently derived `IdentityResolutionBoundV2` at the separately
versioned S2-A-FU3 boundary, with Option A's single-advisory-MATCH
discipline; Option C rejected with its recorded conflicts. (3) Task B:
Option D - the combined firewall: the FU3 restrict-only derivation
ceiling + the mandatory atomic fail-closed consumer guard at the first
V2 pricing wiring + P2 extraction as the independent observability
phase; the section 4.1 invariant (a fully qualified semantic MATCH
never auto-prices on an unproven or contradicted commercial sales
unit) is the acceptance test (adversarial matrix row 11). (4)
Ratification of the exact AD-066 conflict: under the NEW token only,
the S2-A-FU1 / FU2 auto-authority behaviors become conditional on
`SalesUnitAuthorityV2 == PROVEN_EQUIVALENT`; the old token's
semantics, records, tests, and replays are byte- and behavior-
unchanged. (5) Binding/ordering: FU3 before the 2.1 production
binding registration (first 2.1 records carry
`("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")`). (6) Q3-C's
qualification decision is conditioned on the FU3 disposition.

**Exact bounded derivations (recorded input only).** The 14-row
identity-resolution bound table (section 5.2, fail-closed lookup,
import-self-checked) and the sales-unit authority table (section 4.7:
channel UNAVAILABLE -> UNPROVEN; OBSERVED SINGLE_UNIT ->
PROVEN_EQUIVALENT against the default single-unit target; OBSERVED
PACK_QUANTITY n -> PROVEN iff the target-side evidence establishes the
same pack n, else CONTRADICTED; OBSERVED TRAY / BUNDLE -> CONTRADICTED
against the default target, PROVEN only with matching established form
+ equal published quantities; never an input: model confidence, model
attributes, price, availability, title similarity). Ordering
constraints (binding on the phase plan): the consumer guard ships
atomically with the first V2 pricing consumer; Q3-C is conditioned on
the FU3 disposition; P3's production effect is conditioned on the
firewall; P2 is independent and may land at any time (it strictly
shrinks the UNPROVEN population and adds decision-level catches).


### 26.34 SEMANTIC-AUTHORITY-V2-Q3-B4-FU1: Contract Firewall Foundation

**Context and status.** Bounded CONTRACT-ONLY phase on the Q3-B4
decision (starting SHA `4b2ed6c5ef368dd75b8ae2f86fc1e1ae58c21550`;
baseline collection 6928). REVIEWED with two independent blockers,
both corrected in Q3-B4-FU2 (§26.35); APPROVED as corrected / FROZEN.
Production behavior is identical to the starting SHA (no live path
references the new token). Collection 6928 -> 7021.

**Delivered.** NEW `product_intelligence/research/semantic_authority_
fu3.py` + the research package export surface (strictly additive): the
separately versioned authority contract token
`SEMANTIC_AUTHORITY_V2_S2A_FU3` behind which live ONLY: (1)
`IdentityResolutionBoundV2` (PART_NUMBER / FAMILY_DESCRIPTION /
DESCRIPTION / NONE) with the frozen 14-row bound table over the
recorded deterministic state + reviewed provenances (the model never
sets it; customer retrieval confers zero bound authority); (2)
`SalesUnitAuthorityV2` (PROVEN_EQUIVALENT / UNPROVEN / CONTRADICTED)
derived from the recorded candidate sales-unit channel + the optional
explicit target-side unit evidence (bounded provenance classes, no
member a model claim; fail-closed UNPROVEN default; the default target
commercial unit is the single unit of the requested part); (3) the
restrict-only `CEILING_SALES_UNIT_NOT_PROVEN` rule on the automatic
tier (fires only on AI_ASSISTED_COMPARABLE + UNPROVEN; never lifts;
never touches MACHINE_VERIFIED / HARD_CONFLICT / the human overlay);
(4) per-binding dispatch - the old token replays through the UNCHANGED
frozen derivation (byte-identical agreement; the old contract has no
sales-unit input, and passing one under it is contract misuse),
unknown tokens fail closed (`UnknownAuthorityContractTokenError`). The
frozen S2-A module is byte- and behavior-unchanged (file-level digest
pin). Tests: 85 new nodes in
`tests/research/test_semantic_authority_v2_fu3.py` (+8 auto-expanded
boundary scans for the new research file).


### 26.35 SEMANTIC-AUTHORITY-V2-Q3-B4-FU2: Sales-Unit Authority
Firewall Correction

**Context and status.** Bounded CONTRACT-CORRECTION phase on the
reviewed Q3-B4-FU1 candidate (starting SHA
`d70b137c4a95a5044fc421768ee8eab4bbb2325c`; baseline collection 7021).
INDEPENDENTLY APPROVED / FROZEN (the approval is recorded by the
Q3-B5-P1 and Q3-B5-P2 operator briefings and by the STATUS update of
record; the Q3-B5-P1 binding and the Q3-B5-P2 extraction layer execute
exactly against the corrected contract). The frozen S2-A module is
byte-unchanged (file-level digest pin passes); the old token's
derivation, records, tests, and replays are unchanged; `V2_AUTHORITY_
QUALIFIED` stays False in both pinned locations. Collection 7021 ->
7034.

**Blocker 1 — complete-unit equivalence (corrected per-form behavior).**
The reviewed candidate returned PROVEN_EQUIVALENT for matching
TRAY_OR_FACTORY_PACK / BUNDLE forms even when the material commercial
quantity was unknown on one or both sides. Corrected contract (the
FU3-token derivation only): SINGLE_UNIT - the single retail unit IS
the bounded value (no quantity field exists; none is material) ->
PROVEN_EQUIVALENT against the default / explicit single-unit target,
CONTRADICTED against an established pack / tray / bundle target;
PACK_QUANTITY - both sides always publish the count -> PROVEN only
with the same established count, else CONTRADICTED; TRAY / BUNDLE -
the count is MATERIAL and matching form alone NEVER establishes
equivalence: mismatching / default target form -> CONTRADICTED;
matching form with the count published on BOTH sides -> equal counts
PROVEN_EQUIVALENT, unequal published counts CONTRADICTED, the count
missing on EITHER side UNPROVEN; UNAVAILABLE -> UNPROVEN for every
target shape. Never inferred: no quantity is derived from a model
response, title similarity, price, or missing evidence.

**Blocker 2 — CONTRADICTED fails closed independently of the model.**
The reviewed candidate let a recorded, independently derived sales-
unit contradiction yield the automatic pricing-eligible tier whenever
the model returned MATCH (even MATCH + HIGH + STRONG + clean, empty
conflict classes). Corrected by the new separately versioned
restrict-only rule `AuthorityRuleV2FU3.CEILING_SALES_UNIT_CONTRADICTED`:
a would-be AI_ASSISTED_COMPARABLE with a CONTRADICTED unit is capped at
NEEDS_REVIEW. Enforced invariant: `SalesUnitAuthorityV2.CONTRADICTED`
-> never `AI_ASSISTED_COMPARABLE` - for MATCH + HIGH + STRONG, any
identifier substate, reviewed manufacturer relationship authority, any
model confidence, and any model-provided conflict classes (including
the empty set). The rule never lifts, never touches MACHINE_VERIFIED,
never fires on an already-more-restrictive tier, never fabricates a
model conflict class (the frozen HARD_CONFLICT supersession runs only
on the MODEL's reported ALWAYS_HARD classes and stays last), and is
mutually exclusive with the UNPROVEN-only ceiling. The invariant is
also enforced at construction of `AuthorityDecisionV2FU3`
(AI_ASSISTED_COMPARABLE with a CONTRADICTED unit is un-constructible).
The frozen human-overlay precedence (HARD_CONFLICT > HUMAN_CONFIRMED >
AI) is unchanged. Tests: 13 new mandated adversarial nodes (seven
failing against the pre-correction module - defect demonstrated); the
existing nodes corrected only where they asserted the reviewed
defective contract (documented); one test renamed with its pin updated
to the corrected contract (the vocabulary extension from one to
exactly two restrict-only rules).


### 26.36 SEMANTIC-AUTHORITY-V2-Q3-B5-P1: Prompt 2.1 Versioned
Implementation

**Context and status.** Bounded PROMPT-2.1-CONTRACT phase on the Q3-B4-
FU2 endpoint (starting SHA `e53d28c54840d296457dc586105cd3d1d545d394`;
baseline collection 7034), implementing the approved Q3-B3-FU2 design
(§26.32). INDEPENDENTLY APPROVED / FROZEN: the independent audit
(`docs/PRODUCT_INTEL_Q3B5_P1_INDEPENDENT_AUDIT.md`, commit `4033f21`)
is a PASS with no required corrections (findings F-1..F-6: one design-
document internal inconsistency correctly not followed, one reporting
accuracy item, the STATUS/PLAN documentation lag - addressed by the
P2 update - and three informational items, incl. F-4: the DRAFT policy
is scoped to corpus 1.0.0, so 2.1 / 1.1.0 evaluations can only decide
POLICY_PENDING until Q3-C's policy-governance step). Collection 7034
-> 7142.

**Delivered.** (1) NEW `product_intelligence/semantic/contract_v2_1.py`
- the separately versioned 2.1 contract owner: `SEMANTIC_PROMPT_
VERSION_V2_1 = "2.1"`, the REAL 2.1 system-prompt digest
`e2949e7544d26228ac6f5555ae8ebd28019076e1de88ace25e79a5d942d818fc`,
the 2.1 user-prompt renderer (the frozen 2.0 rendering + exactly the
two approved annotation lines; fail-closed on 2.0 renderer drift), and
construction guards (foreign version or foreign system-prompt body
rejected). (2) The 2.1 production binding registered as
`("V2","2.1",1,1,"SEMANTIC_AUTHORITY_V2_S2A_FU3")` - the separately
versioned FU3 token per §26.33 / AD-Q3B4-5 (the approved correction of
the design's §9.1 text). (3) The corpus 1.1.0 binding-only re-seal
(`corpus_2_1.json` + `manifest_2_1.json`): 56/56 per-case documents
byte-identical to 1.0.0, `label_revisions` empty, exactly
`{corpus_version, semantic_contract_binding, corpus_digest}` moved;
digest `14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea
8dcd`. (4) The harness pin extensions: the corpus / capture /
direct-capture / live-capture / gates / report / cli surfaces accept
exactly the two known production bindings (2.0 <-> 1.0.0, 2.1 <->
1.1.0); the PRODUCTION_ROUTE loader stays 2.0-only; unknown /
cross-version / forged axes fail closed (verified by the audit's
executed negative matrix). (5) The committed 2.1 no-capture baseline
reports for both pinned candidates. NO recapture, NO deployment, NO
authority promotion, NO corpus label change; the frozen 2.0 contract
(digest `c0cc98bdd6d357e81d4692218f18d354351fc2833267b3062b7cd74b184
45a84`), corpus 1.0.0, the DRAFT policy, the FU3 module, and
`V2_AUTHORITY_QUALIFIED = False` (both pinned locations) are
byte-unchanged (independently verified). Tests: 108 new nodes in four
new files.


### 26.37 SEMANTIC-AUTHORITY-V2-Q3-B5-P2: Bounded Sales-Unit Evidence
Extraction

**Context and status.** Bounded EXTRACTION-LAYER phase on the Q3-B5-
P1-AUDIT endpoint (starting SHA
`4033f21385a70b9e138e86b8ddf27e69de914595`; baseline collection 7142).
This is the §26.33 roadmap row P2 ("the extractor publishes the
bounded packaging field with source provenance; the OBSERVED channel
fills on live pages; the absolute rule catches published incompatible
units at the decision level") implemented as the PURE EXTRACTION AND
VALIDATION LAYER first: offline integration over the recorded listing
fixtures; the live integration is the smallest SEPARATELY GATED
proposal, NOT activated (an explicit versioned compatibility decision
is required; the frozen live-UNAVAILABLE contract is not silently
replaced). NO V2 authority activation, NO connection to pricing
aggregation, NO corpus label change, NO deployment, NO model call.
Collection 7142 -> 7251.

**1. The bounded extraction component (NEW
`product_intelligence/research/sales_unit_extraction.py`, exported
through the research package surface).** Pure, deterministic,
research-layer (stdlib + the frozen 3A observation contract + the
frozen S2-C-FU1 channel / provenance vocabulary; no Django, no I/O, no
clock, no network, no LLM, no mutable global state - import-
self-checked): the versioned, immutable, self-verifying
`SalesUnitExtractionResult` (extraction schema v1) with the four
bounded states - `OBSERVED_UNAMBIGUOUS` / `CONTRADICTED_CUES` /
`AMBIGUOUS_CUE` / `NO_PACKAGING_PUBLISHED`. Input is ONE
`ListingObservation` (one offer) plus, when a source publishes one,
the explicit page-published structured packaging field value (plain
text as published) - the only fields the extractor may read. The
identifier fields (MPN / SKU) are examined ONLY to record that a
packaging-like token in them was set aside (never packaging evidence);
the opaque `raw_reference` is never read or parsed (AD-040); no price
/ availability / condition / seller / description text and no model
output is an input (the examined-field vocabulary has exactly two
members, neither a model claim).

**2. The frozen cue table (schema v1).** A bounded, test-pinned phrase
table requiring an explicit packaging word: single retail unit
("single unit" / "single-unit" / "1 unit" / "1-unit"), pack of N
("pack of N" / "N-pack" / "N pack"), tray / factory pack ("tray",
"tray of N", "N-unit tray", "factory pack", "factory pack of N",
"N-unit factory pack", "oem pack", "oem pack of N", "N-unit oem
pack", "oem tray", "oem tray of N", "N-unit oem tray"), bundle
("bundle of N", "N-unit bundle", "bundle: contents", "bundle
(contents)"). Specification quantities are NOT sales quantities:
`4 TB` capacity, `2U` / `1U` chassis height, `Dual-Port`, `8-channel`,
`PCIe 4.0 x4`, `1 DWPD`, and product revision numbers carry no
packaging word and never match. A count must be canonical (1..99999,
no leading zero, no decimal); a count attached to a capacity unit
("pack of 4TB" / "pack of 4TiB") is a specification quantity
(`CAPACITY_ATTACHED_QUANTITY`); a bare `pack` word is
`PACK_WITHOUT_COUNT`; a bare `bundle` is `BUNDLE_WITHOUT_CONTENTS`
(the §26.32 P6 shape: unclear wording is unproven evidence, never an
established conflict); a structured field without packaging
vocabulary is `NO_PACKAGING_VOCABULARY`. Unbounded words (`kit`,
`case`, `multipack`, `Packard`, `Packing`, glued `4pack`) are not
cues at all.

**3. State resolution (fail-closed).** No established cue ->
`NO_PACKAGING_PUBLISHED` (the recorded absence - the only state a
silent multi-pack can have) or `AMBIGUOUS_CUE`. Established cues of
>1 kind, or of one kind with >1 published quantity (incl. title vs
structured field) -> `CONTRADICTED_CUES` (EVERY side recorded with its
full provenance). Otherwise one established claim:
`OBSERVED_UNAMBIGUOUS`, UNLESS an unclassifiable cue of a different
kind (or a vocabulary-less structured field) is present, which blocks
the claim -> `AMBIGUOUS_CUE`. A same-kind ambiguous cue is subsumed
and still recorded. The constructor is the validator: every state /
cue / established-unit inconsistency (incl. a cue text its field never
published, a foreign / model-claim provenance source, a non-canonical
digest, an unknown schema version) fails closed.

**4. The provenance contract.** Each cue records: the examined field
(`PRODUCT_TITLE` / `STRUCTURED_PACKAGING_FIELD`), the bounded
provenance source (exactly the frozen `CandidateEvidenceSourceV2`
members `LISTING_TITLE` / `PUBLISHED_STRUCTURED_FIELD` - no member is
a model claim; the other two vocabulary members are rejected at
construction), the full field value as published, the verbatim cue
text with its span (verified as an exact substring), the kind, the
published quantity where the phrase carries one (never salvaged from
an ambiguous phrase), the disposition, and the bounded reason for
ambiguous cues. The result is bound to the exact examined input by an
`input_digest` (SHA-256 over the canonical document of the named 3A
fields - `raw_reference` deliberately excluded; two observations
identical in every named field are the same extraction input) and
self-verifies by a `result_digest` (SHA-256 over the canonical result
minus the digest). Deterministic: equal inputs produce byte-equal
results.

**5. The fail-closed mapping onto the frozen channel (no contract
change).** `sales_unit_channel_from_extraction` re-verifies the
presented result's integrity FIRST (a hand-forged or tampered result
produces no channel - `SalesUnitExtractionIntegrityError`), then maps:
`OBSERVED_UNAMBIGUOUS` -> the frozen channel's `OBSERVED` state
(established kind; published quantity where the phrase carries one;
the PRIMARY established cue's exact published text as `raw_detail` -
the structured-field cue when one is established, else the first title
cue in span order; that cue's recorded source; the channel's own
constructor re-validates). EVERY other state -> the canonical
`UNAVAILABLE`: the frozen channel has no ambiguous or contradicted
state, and recording either side of a contradiction as `OBSERVED`
would present one published claim as THE recorded unit (an unsafe
workaround the schema refuses). The full cue record stays in the
versioned result for audit; the separately versioned firewall
derivation over the mapped channel then yields UNPROVEN (never
PROVEN_EQUIVALENT, never CONTRADICTED) for absence / ambiguity /
contradiction, and the §26.33 absolute rule / ceiling behavior
applies to the OBSERVED mappings. A future versioned input schema may
add explicit channel conflict states - a separately approval-gated
decision, NOT made here.

**6. Bounded scope (what this phase does NOT do).** The frozen live
input construction (S2-C-FU1) is byte- and behavior-unchanged:
`build_candidate_commercial_evidence_v2` still hard-wires the explicit
`UNAVAILABLE` state (test-pinned, incl. over a title with a loud cue),
and `build_semantic_match_case_v2` still records it. No live module
(semantic / execution / runs / web / providers) references the
extractor (AST-pinned); the firewall derivation module remains
unreachable from live wiring (the FU3 lexical guard passes unchanged).
No persistence (no model, no migration, no codec registration); no
corpus label change (both corpus digests re-pinned); no threshold /
policy change; no V2 authority activation (`V2_AUTHORITY_QUALIFIED`
stays False in both pinned locations); no Machine Price / Reviewed
Price change; no deployment; no live capture. The smallest separately
gated integration (PROPOSED, not activated): when an explicit
versioned compatibility decision approves it, a versioned successor of
the live commercial evidence builder (the frozen 2.0 builder stays
as-is for 2.0-bound records) records the mapped channel in the
recorded V2 input - everything else in the case remains the frozen
builder's; the offline gated shape is proven by the tests
(`dataclasses.replace` of ONLY the channel over a real frozen-chain
case).

**7. Tests.** 101 new nodes in two new files, all offline (no network,
no model call): `tests/research/test_sales_unit_extraction.py` (94)
and `tests/research/test_sales_unit_extraction_recorded_pages.py` (7,
over the REAL recorded listing fixtures through the real 3A extractor
- the samsung / oempcworld / exxactcorp / directmacro pages publish no
packaging evidence: capacity, chassis height, lane / channel counts,
and "Dual-Port" are specification quantities, never sales quantities;
the newegg / fusionww pages publish no observations and none is
fabricated). The mandated adversarial matrix in full: silent multi-
pack with exact MPN (recorded absence -> UNPROVEN; old-token replay
unchanged vs the firewall's NEEDS_REVIEW cap - the §26.33 row 1
invariant over the extractor's channel); explicit pack-of-four
(observed; CONTRADICTED vs the default single-unit target; PROVEN
against a target-side pack of the same count); capacity mistaken for
quantity (4 TB / 3.84TB / 960GB; "pack of 4TB" / "pack of 4TiB" /
"pack of 3.84" / "pack of 04" / "pack of 100000" / "014-pack" ->
ambiguous, never established); tray with unknown quantity (observed
TRAY, quantity None, never invented - CONTRADICTED vs single target,
UNPROVEN vs a tray target lacking the count); bundle with unknown
contents (bare "bundle" -> ambiguous; "bundle: 2x RAM + 1x CPU" ->
observed BUNDLE with the published contents verbatim in the cue);
conflicting title and structured packaging (both sides recorded with
provenance; the channel is the fail-closed UNAVAILABLE, never either
side); product revision number mistaken for quantity (no cue); seller
SKU with a quantity-like token ("4PACK-SSD-001" / "2-BUNDLE-001" /
"FACTORY-PACK-9" -> recorded set-aside, never evidence); multiple
offers with different units (one observation = one offer; independent
results, distinct input digests, no cross-contamination);
manufacturer vs retailer packaging (the tray / factory-pack forms are
distinct kinds; a published "4-Pack / Tray of 10" is CONTRADICTED -
different unit claims; consistent repetition "Tray of 10 / Factory
Pack of 10" is observed); missing packaging (the recorded absence,
never SINGLE_UNIT); forged or model-generated packaging evidence (no
input member is a model claim - signature-pinned; a cue cannot carry
a foreign / non-extractor provenance source; a cue cannot claim text
its field never published; the `raw_reference` is never read and never
bound to the digest; a tampered / hand-forged result fails self-
verification and produces no channel; inconsistent forged results are
un-constructible); historical Prompt 2.0 replay (the frozen live
builder still records UNAVAILABLE over a loud title; the old token's
derivation has no sales-unit input - passing one is contract misuse;
both committed corpus artifacts and the frozen 2.0 / 1.0.0 + 2.1 /
1.1.0 bindings re-pinned by digest); and the FU3 PROVEN / UNPROVEN /
CONTRADICTED interaction (every mapped channel through
`sales_unit_authority_from_channel` and the tier derivation over
MATCH + HIGH + STRONG, incl. the case-level recorded-input shape).
Both false-positive resistance (no cue -> no channel value; never
inferred from absence / MPN / price / image / raw reference /
identifier fields / model claims) and preservation of valid
observations (every unambiguous published cue -> the exact OBSERVED
channel with its provenance) are demonstrated.

**Acceptance.** Independent review + approval; the never-infer rule
preserved (UNAVAILABLE stays the honest state where nothing is
published); the silent residual recorded (R1 / R14 live-audit watch);
collection non-decreasing (7142 -> 7251); the frozen S2-A / S2-C
behavior, the corpus labels, the DRAFT policy, the Machine Price /
Reviewed Price paths, and the V2 authority posture unchanged.


### 26.38 SEMANTIC-AUTHORITY-V2-Q3-B5-P2-FU1: Packaging Ambiguity and
Bundle Identity Correction

**Context and status.** Bounded CONTRACT-CORRECTION phase on the
reviewed Q3-B5-P2 candidate (starting SHA
`aa7401fc32c268316891ddaa7230b79f9c6f3e45`; baseline collection 7251),
correcting the two safety defects identified by the independent
GitHub source review of Q3-B5-P2 (AD-082). CONTRACT CORRECTION ONLY:
NO live integration, NO V2 authority activation, NO pricing change, NO
corpus label change, NO benchmark capture, NO deployment, NO model
call, NO migration. The frozen FU3 module
(`research/semantic_authority_fu3.py`), the frozen S2-C-FU1 channel
(`research/semantic_v2.py`), the frozen 2.0 / 2.1 contracts, and the
live runtime are byte- and behavior-unchanged (the FU3 file-level pins
and the frozen-module digest pin pass); the ONLY production file
touched is the P2-owned pending-review module
`research/sales_unit_extraction.py`. Collection 7251 -> 7268 (+17).

**Blocker 1 - ambiguous cues silently subsumed.** The reviewed
`_resolve_state` (and the result constructor's OBSERVED branch) could
accept an established claim while ignoring an ambiguous cue of the
SAME kind (e.g. "4-Pack (pack)" or "Tray of 10, tray of 10.5" ->
OBSERVED_UNAMBIGUOUS) - matching packaging kinds were treated as proof
that the ambiguous cue describes the same commercial unit. Corrected:
an INDEPENDENTLY unresolved ambiguous cue - of ANY kind, including the
established kind - prevents OBSERVED_UNAMBIGUOUS (state
AMBIGUOUS_CUE; every cue preserved with its full provenance; the
mapped channel is the fail-closed recorded absence -> FU3 UNPROVEN for
every target shape). A genuine duplicate / subsumed cue is admitted
ONLY when its relationship is deterministically proven by the EXACT
PUBLISHED SPANS - the documented subsumption rule: same examined
field, the ambiguous cue's `[start, end)` span contained in an
established cue's published span, same kind (a fragment of the same
published phrase, never a second occurrence). The rule is applied
IDENTICALLY by state resolution (`_resolve_state` via the shared
`_is_subsumed_by_established`) and by the result constructor (a hand-
built OBSERVED result with an unproven ambiguous cue is un-
constructible); the scan engine's ordered alternatives never emit an
overlapping pair, so no extracted result depends on the subsumption
path. Unknown quantities stay fail-closed (a count is never bound to
an ambiguous cue).

**Blocker 2 - bundle contents and equivalence.** The reviewed cue
table established "bundle of N" / "N-unit bundle" as BUNDLE units
carrying the published count, so a count-only bundle mapped to an
OBSERVED channel that the frozen FU3 derivation treats as
PROVEN_EQUIVALENT against a target-side bundle of the same count - a
published count alone was accepted as the complete identity of a
bundle. Corrected: the extraction layer distinguishes OBSERVED BUNDLE
FORM/COUNT from VERIFIED BUNDLE COMPOSITION. "bundle of N" /
"N-unit bundle" is ambiguous (BUNDLE_WITHOUT_CONTENTS; the count stays
verbatim in the cue text and is never bound to a quantity) -> the
mapped channel is the recorded absence -> FU3 UNPROVEN for EVERY
target shape, including a target-side bundle of the same count.
"bundle: contents" / "bundle (contents)" remains established (the
published composition verbatim in the cue span, quantity None - the
count is never salvaged from the composition).

**FU3 interaction review (the mandated STOP check).** The frozen
S2-C-FU1 channel carries no composition fact (the derivation reads
form + count only; the `raw_detail` free text is not read), and the
frozen FU3 BUNDLE rule equates matching form + equal published counts
- so the frozen channel / FU3 contract CANNOT represent verified-
composition equivalence: two identical, independently verified
compositions derive UNPROVEN (conservative, safe), and no count-only
bundle can ever derive PROVEN. The exact versioned contract amendment
required to represent the distinction (PROPOSED, NOT implemented -
separately approval-gated; the frozen FU3 implementation and
acceptance criteria unchanged): a NEW separately versioned authority
token `SEMANTIC_AUTHORITY_V2_S2A_FU4` (per-binding discipline; the
frozen FU2 / FU3 tokens, records, and replays byte- and behavior-
unchanged) with (1) a versioned successor of the S2-C-FU1 recorded
channel gaining a bounded `composition` fact (the verbatim published
contents clause; required for an established count-bearing BUNDLE
shape, absent for a count-only one), (2) the target-side evidence
record gaining the same bounded `composition` field, and (3) the FU4
BUNDLE rule: matching BUNDLE form -> PROVEN_EQUIVALENT only with
composition published on BOTH sides and byte-identical verbatim
contents clauses (and equal published counts where both sides publish
one); composition present but differing -> CONTRADICTED; composition
missing on either side -> UNPROVEN. Until that amendment is approved
and separately versioned, bundle equivalence under the frozen
contract stays fail-closed UNPROVEN.

**Tests.** The four existing nodes asserting the reviewed defective
contract were corrected in place (documented; names preserved - the
Q3-B4-FU2 precedent): `test_bundle_with_established_contents_and_
quantity` (now AMB / BUNDLE_WITHOUT_CONTENTS / no bound quantity /
UNAVAILABLE channel; was OBS qty 3), `test_n_unit_bundle_phrases_are_
observed` (now AMB / UNAVAILABLE; was OBS qty 3), `test_same_kind_
ambiguous_cue_is_subsumed_by_the_established_claim` (now AMB /
UNAVAILABLE; was OBS qty 4), and `test_extracted_tray_and_bundle_
forms` (the bundle-of-3 assertions now UNAVAILABLE / UNPROVEN for
every target shape; was OBSERVED / PROVEN against a target-side
bundle of 3). 17 NEW nodes (16 in the NEW class `TestQ3B5P2FU1
PackagingAmbiguityAndBundleIdentity` + 1 new `count-only-bundle`
parametrize member on the existing never-proven node) cover the full
mandated regression matrix: (1) pack of 4 + unresolved pack -> AMB,
UNPROVEN for every target; (2) pack of 4 + pack of 8 -> CONTRADICTED,
every side preserved, UNPROVEN; (3) exact duplicate pack-of-4 cues ->
OBSERVED, PROVEN vs a target-side pack of 4, CONTRADICTED vs a
different count; (4) structured packaging conflicting with title
(reverse roles over the existing node) -> CONTRADICTED, fail-closed
recorded absence; (5) bundle of 3 without contents -> AMB, count
never bound, UNPROVEN for every target; (6) two bundles with equal
counts but different contents -> never PROVEN (count-only -> recorded
absence; composition-verified -> UNPROVEN; default single-unit target
-> CONTRADICTED); (7) bundle contents known on only one side ->
UNPROVEN (the frozen target record carries no composition field);
(8) two identical, independently verified bundle compositions -> both
OBSERVED in the extraction layer (composition verbatim, quantity
None, distinct input bindings) but UNPROVEN under the frozen FU3
contract (the channel carries no composition fact - the reported
amendment, not an implementation); (9) tray quantity missing on one
side -> UNPROVEN (equal published counts PROVEN, unequal CONTRADICTED);
(10) previously valid single-unit and explicit pack-of-N cases (the
unchanged recognition suite); (11) frozen Prompt 2.0 replay (the
unchanged old-token / corpus / binding pins); (12) FU3 pricing
ceiling with MATCH / HIGH / STRONG over the corrected bundle shapes
(count-only -> NEEDS_REVIEW via CEILING_SALES_UNIT_NOT_PROVEN;
composition-verified vs the default target -> NEEDS_REVIEW via
CEILING_SALES_UNIT_CONTRADICTED). The constructor-level subsumption
rule is pinned directly (hand-built OBSERVED results: independent
same-kind ambiguous cue rejected; exact-span-proven subsumed cue
admitted; non-contained span / different field / different kind
rejected). No test deleted, renamed, skipped, xfailed, deselected,
ignored, or weakened; no existing test file other than the two P2-
owned files changed; the Windows subprocess flake allowlist NOT
expanded.

**Acceptance.** Independent review + approval; the never-infer rule
and the recorded-absence semantics preserved (UNAVAILABLE stays the
honest state where nothing is published); both blockers corrected in
the P2-owned module only, with the exact `SEMANTIC_AUTHORITY_V2_
S2A_FU4` amendment REPORTED (not implemented) as the separately
approval-gated path to representing verified-composition bundle
equivalence; collection non-decreasing (7251 -> 7268); the frozen FU3
contract, the frozen S2-A / S2-C behavior, the live runtime, the
corpus labels, the DRAFT policy, the Machine Price / Reviewed Price
paths, and the V2 authority posture unchanged.


### 26.39 SEMANTIC-AUTHORITY-V2-Q3-B5-P5-R1: FU4 Versioned Record,
Codec and Replay Integration

**Context and status.** Bounded RECORD/REPLAY-LAYER phase (sub-phase
R1 of the separately gated FU4 registration step, design §10.1) on the
Q3-B5-P5 design endpoint (starting SHA
`de3dd950cd5386ffa03806984cb5f0c7a05340eb`; baseline collection 7500),
executing the CONDITIONALLY APPROVED Q3-B5-P5 design
(`docs/PRODUCT_INTEL_Q3B5_P5_FU4_BINDING_REPLAY_QUALIFICATION_DESIGN.
md`, with ChatGPT's review amendments — the codec dispatch amendment
section of the task briefing restates DEC-9). The Q3-B5-P3 / P4 /
P4-FU1 / P4-FU2 / P5 lineage (the approved FU4 bundle-composition
contract, its two corrections, and the registration design) is recorded
in STATUS; this row is the registration phase's own §26.x row (the
documented F-3 catch-up). R1 makes FU4-bound records PERSISTABLE,
DECODEABLE, and REPLAYABLE through the universal semantic-decision
envelope — NO R2 (no corpus 1.2.0, no harness extension, no binding
constant in the semantic layer, no baselines), NO qualification, NO
capture, NO live execution, NO pricing. Collection 7500 -> 7544.

**Delivered.** (1) NEW `product_intelligence/research/semantic_
decision_v2_fu4.py` — the THIRD registered adapter at the codec's
explicit extension point (DEC-7): the FU4 contract identity
(`V2_FU4_CONTRACT_BINDING = ("V2","2.1",1,1,
"SEMANTIC_AUTHORITY_V2_S2A_FU4")` — composed from the frozen exports,
no literal token in source; the semantic-layer owner constant is the
R2 deliverable), the pinned route mirror (the SAME frozen qualified
route the V2 adapter pins), the explicit `V2_FU4_AUTHORITY_QUALIFIED =
False` marker (registration is NOT qualification), the versioned
evidence-schema pins (bundle-composition evidence 3; extraction 1),
the NEW typed record `SemanticDecisionRecordV2FU4` (the V2 field set +
the FULL `AuthorityDecisionV2FU4` derived audit surface — the six
bundle-axis fields explicit null for non-bundle channels — + the NEW
version-owned `authority` section: the v3 candidate composition record
with the embedded original `SalesUnitExtractionResult` WITHIN its
evidence digest, the target evidence under the EXPLICIT bounded
`absent / frozen_fu3 / fu4_v3` shape discriminator (DEC-8), the
quantity-completeness attestation; the constructor is the validator —
the exact FU4 binding pin, the evidence-schema pins, the channel
coherence (evidence over an UNAVAILABLE / non-BUNDLE channel is
contract misuse), and the derived section must be a VALID
`AuthorityDecisionV2FU4` (the firewall invariants are enforced at
construction — an AI_ASSISTED_COMPARABLE + UNPROVEN / CONTRADICTED
exposure is un-constructible, hence undecodable)), the strict FU4
payload codec (exact section key sets; the evidence documents decode
field-by-field against their EXACT canonical key sets through the FU4
constructors, with the round-trip document identity — no two
documents, one record), and the FU4 pure zero-live replay
(reconstruction + the v3 presentation gate via the derivation itself +
the FU4 re-derivation + the full derived-agreement proof over the FU4
audit surface; the human overlay is NOT replayed). (2) MODIFIED
`semantic_decision_codec.py` — the ONE required versioned amendment
(FIND-1 / DEC-9): decode dispatch moves from first-match-on-(envelope
schema version, semantic contract version) to CLAIM-BASED
disambiguation on the FULL recorded five-axis binding (the claiming
set must be exactly one; ZERO claims — unknown / future / cross-
binding / structurally malformed — is refused with the bounded
"no registered adapter" error; MULTIPLE claims — a registry defect —
is refused with a distinct bounded error; no adapter-failover
decoding). Behavior-preserving by construction: for every currently
decodable payload the claiming set is a singleton, so the resolution
is identical to the historical first-match resolution (the concrete
proof is the R1 suite's byte-identical historical round trips). The
public single-adapter pair lookup KEEPS its first-match semantics
(introspection helper; registration order V1, V2, V2-FU4 preserved).
The registry tuple gains the FU4 adapter as its THIRD entry; the
replay module (`semantic_decision_replay.py`) is BYTE-UNCHANGED — its
five-tuple gate + per-binding selection already implement the
post-amendment semantics (the derived union picks up the third
binding automatically); the persistence service and the runs model
need no change. (3) MODIFIED `research/__init__.py` — the strictly
additive FU4 adapter export block (the FU3 / FU2 / V1 / V2 export
blocks untouched). (4) NEW `tests/research/test_semantic_decision_
v2_fu4.py` — 37 nodes implementing the mandated §9.1 matrix (rows
1-16) over the REAL codec / replay entry points: the PROVEN / UNPROVEN
/ CONTRADICTED paths (independently attested compositions; missing /
incomplete evidence; materially different established compositions;
the form axis), the count-only bundle (UNPROVEN under FU4 while the
SAME input preserves the historical FU3 behavior — three-token
coexistence), the EXTRACTION_RESULT_V1 basis (complete embedded
original result round-tripped; conflicting secondary cues; missing /
tampered / wrong embedded results — the Q3-B5-P4-FU2 false-PROVEN
shape refused at replay), forged attestations, the target-evidence
discriminator, wrong bindings / schema versions, duplicate / zero
claims, altered derived decisions, digest mismatches, byte-identical
historical V1 / V2 encode/decode/replay, unchanged malformed-payload
rejection, zero-live sentinels, and the exhaustive restrict-only
sweep (no automatic comparable tier for UNPROVEN / CONTRADICTED units).
(5) RECORDED in-place test corrections (design §1.7 + the two
mechanical discoveries of the same category — none weakens a safety
property; each pins a strictly more exact state): `test_semantic_
authority_v2_fu4.py` (A1: the codec — now R1-OWNED — is excluded from
the frozen-input pin table, removing exactly ONE parameterized pin
row, its R1-endpoint digest pinned by the new R1 suite instead; A3:
the FU3 reachability guard's allow-line pin extends from one recorded
line to two — the FU4 record adapter joins the allowed research
contract surface, the same category as the recorded Q3-B5-P4 FU4
line; A4 codec-registry / FU4-replay-refusal / qualification-marker /
reachability nodes re-pinned to the registered state, name + intent
preserved or strengthened; E1 registry union re-pinned to exactly
three; E2 docstring records the R1-registered / R2-unregistered
split — the harness assertions unchanged); `test_semantic_authority_
v2_fu3.py` (the guard's `allowed_paths` gains the R1-owned adapter
module — one recorded line); `test_q3b5_p1_binding_replay.py` (the
codec-registry node re-pinned to the exact three-binding union with
the 2.1/FU3 binding STILL absent; the FU3-payload-refusal node's
docstring records the moved failure point — the codec's
binding-disambiguation gate instead of the V2 adapter's strict check;
error class unchanged); `test_semantic_decision_codec.py` (the
expected `supported_contract_bindings()` tuple gains the third entry;
the single-lookup assertions stand); `test_semantic_decision_replay.
py` (the exact-tuple assertion gains the third entry; the length pin
2 -> 3; the future-bound-payload docstring records the moved failure
point); `test_semantic_decision_boundaries.py` (the registry-length
pin 2 -> 3 with the FU4 adapter's identity pinned exactly — the
design's §1.7 "verified by inspection" inventory missed this node; the
correction is the same mechanical category); `test_semantic_decision_
v2.py` (no change needed — its decode-refusal nodes assert error
class only). No other test deleted, renamed, skipped, xfailed,
deselected, ignored, or weakened; the Windows subprocess flake
allowlist NOT expanded.

**Frozen (byte-pinned at the starting SHA).** The FU4 module; the FU2 /
FU3 modules; the extraction module; `semantic_v2.py`; the V1 / V2
adapters + record types; the envelope foundation; the REPLAY module
(digest `481f58aecf08893f0aab683a620bf25a41960e529f40ae197be06be1e
272f803` unchanged); `contract_v2.py` / `contract_v2_1.py` /
`runtime_v2.py`; the entire harness; the corpus artifacts (1.0.0 /
1.1.0); the DRAFT policy. `V2_AUTHORITY_QUALIFIED` stays False in both
pinned locations + the FU4 adapter's mirror; no live module references
the FU4 record surface (AST + lexical scan); the pricing surfaces are
byte-identical; `makemigrations --check --dry-run`: no changes
detected.

**Acceptance.** The §9.1 matrix passes as NEW nodes; the full
historical suites pass (the 223-node FU4 suite modulo the §1.7
re-pins; the 98-node FU3 suite; the 111 + 7 extraction suites; the
decision-record / codec / replay / V2 suites modulo the §1.7
corrections; the persistence suite); collection non-decreasing
(7500 -> 7544 = +37 new-file nodes + 8 auto-expanded parameterized
boundary scans for the new research file [research-core per-file x4,
domain +1, providers +1, runs +1, web +1] - 1 recorded A1 codec-pin
row); skipped / xfailed / deselected 0 / 0 / 0; `manage.py check`
clean; no model call, no capture, no deployment, no corpus change, no
policy change.

### 26.40 SEMANTIC-AUTHORITY-V2-Q3-B5-P5-R2: FU4 Offline
Qualification Harness Integration

**Context and status.** Bounded QUALIFICATION-LAYER phase (sub-phase
R2 of the separately gated FU4 registration step, design §10.2) on
the R1-FU1 endpoint (starting SHA
`ac75f474f2515760a7eb9913807b075f6cf50d1a`; baseline collection
7545), executing the CONDITIONALLY APPROVED Q3-B5-P5 design
(`docs/PRODUCT_INTEL_Q3B5_P5_FU4_BINDING_REPLAY_QUALIFICATION_DESIGN.
md`). R2 makes the approved FU4 authority binding a RECOGNIZED,
digest-sealed, independently identifiable member of the versioned
offline Semantic V2 qualification harness: the semantic-layer
binding constant, the corpus 1.2.0 binding-only re-seal, the
harness registry extension, and the committed 1.2.0 no-capture
baselines. This is the P3 design §7.3 deliverable completed across
R1 + R2. **It does NOT qualify FU4 for production:** the binding
begins POLICY_PENDING / AUTHORITY_NOT_QUALIFIED; no production
eligibility, no automatic pricing eligibility, no capture, no
model call, no live execution, no pricing, no deployment.
Collection 7545 -> 7568.

**Delivered.** (1) MODIFIED `semantic/contract_v2_1.py` — the
semantic-layer owner of the FU4 successor binding constant
`V2_1_FU4_CONTRACT_BINDING = ("V2","2.1",1,1,
"SEMANTIC_AUTHORITY_V2_S2A_FU4")` (DEC-6; composed from the frozen
exports, no literal token in source; import-self-checked to move
ONLY the authority axis relative to the existing 2.1/FU3 binding;
the FU3 constant byte-unchanged). The R1 research record
adapter's mirror is drift-pinned against this owner by test. (2)
MODIFIED `evaluation/semantic_v2/fixtures.py` — `CORPUS_VERSION_
2_1_FU4 = "1.2.0"` + `build_corpus_2_1_fu4_document()` (the 1.1.0
P1 precedent executed verbatim: every per-case document byte-
identical to 1.1.0, `label_revisions` empty, exactly
`{corpus_version, semantic_contract_binding, corpus_digest}`
moved) + the manifest's two additive keys for the FU4-sealed
corpus only (`statement` = the required binding-registration /
semantic-compatibility record; `lineage` = the explicit 1.1.0
derivation anchor — manifest schema stays 1; the committed 1.0.0 /
1.1.0 manifests do not gain the keys). (3) MODIFIED `evaluation/
semantic_v2/corpus.py` — the third `BINDING_CORPUS_VERSIONS` entry
(2.1/FU4 -> 1.2.0); `KNOWN_PRODUCTION_BINDINGS` = exactly the three
production bindings (drift-pinned, no literal copies); the
mirrored manifest builder. (4) MODIFIED `evaluation/semantic_v2/
gates.py` — the `zero_contract_version_mismatch` detail-text
branch for the third binding; the eight gate names / order / fail-
closed semantics unchanged; the 2.0 and 2.1/FU3 detail texts stay
byte-identical (proven against the committed historical
baselines). (5) MODIFIED `evaluation/semantic_v2/report.py` — the
`_contract_section` third-binding branch (the FU4 binding + the
REAL 2.1 system-prompt digest `e2949e75…` + the runtime config
identity with `v2_authority_qualified: false`); the report schema
unchanged. (6) MODIFIED `evaluation/semantic_v2/cli.py` — the
corpus-build 1.2.0 generation (regenerating from the source
reproduces ALL committed corpus artifacts byte-for-byte — the
historical four included). (7) NEW `evaluation/semantic_v2_
qualification/corpus_2_1_fu4.json` (corpus digest `582b35bbee9395
9eaa5a598fa579cd99229e550e37f3c6cd970f7774ed9d1b91`) +
`manifest_2_1_fu4.json` (manifest digest `972ba35428d1dfc0a4b07d2
027d9186577cf398a3ba4dc96dc61865b9843d8d7`). (8) NEW
`evaluation/semantic_v2_qualification/reports/q3b5_p5_baseline_1_
2_0/` — the four committed no-capture baseline reports for both
pinned route candidates (POLICY_PENDING; `granted: false`;
`v2_authority_qualified: false`; `verify_report` binds them to the
1.2.0 corpus and refuses the 1.0.0 / 1.1.0 corpora, and the
historical baselines refuse the 1.2.0 corpus — the cross-lineage
matrix). (9) NEW `tests/evaluation/semantic_v2/test_q3b5_p5_fu4_
registration.py` — 29 nodes implementing the mandated §9.2 matrix
over the REAL public harness interfaces + the REAL R1 record /
replay entry points (the four-binding registry / seal
distinction; the 1.2.0 re-seal field-by-field verification +
digest / manifest integrity + byte-for-byte regeneration; the
wrong-digest / wrong-binding / unknown-token / cross-version
substitution rejections; the no-capture evaluation + committed-
baseline reproduction; invalid 2.1 output failing closed on the
zero-schema-bypass gate; primary / fallback provenance
independence; wrong provider / model refusal; zero-live socket-
blocked no-capture / replay / historical V2 replay; qualification
cannot set production authority flags — the hypothetical full
pass stays POLICY_PENDING with the DRAFT policy; the authority-
isolation rows: the FU4 bundle states governed by the R1
derivation + replay, never by the corpus semantic labels, over
EVERY committed 1.2.0 case; count-only bundle never automatic
comparable; missing completeness attestation never PROVEN;
tampered extraction evidence refused; `NEEDS_REVIEW` never
pricing-eligible; `V2_AUTHORITY_QUALIFIED` False everywhere; no
live runtime references the FU4 qualification harness; frozen FU2
/ FU3 replay behavior unchanged; historical reports interpretable;
the eight gate names / order / semantics unchanged). (10)
RECORDED in-place test corrections (design §1.7 + two mechanical
discoveries of the same category beyond the design's inventory —
none weakens a safety property; each pins a strictly more exact
state): `test_semantic_authority_v2_fu4.py` (A1: the six R2-OWNED
files — contract_v2_1.py / corpus.py / fixtures.py / gates.py /
report.py / cli.py — are excluded from the frozen-input pin table,
17 -> 11 parameterized rows, the recorded consequence of design
§10.2; A4 harness-registry node re-pinned to the exact three-
binding seal state; E1 registry node's harness portion + the
"committed 2.1 binding is still the FU3 one" node re-pinned (the
module now owns the distinct FU4 successor constant); E2 node
re-pinned to the completed registration); `test_q3b5_p1_binding_
replay.py` (the 2.1 drift-pin node's `KNOWN_PRODUCTION_BINDINGS`
assertion moves to the exact three-binding set); `test_q3b5_p1_
corpus_2_1.py` (MECHANICAL DISCOVERY — the design's §1.7 "verified
by inspection" inventory missed this node: `test_the_known_
bindings_map_is_exact` moves to the exact three-entry / three-set
state); `test_semantic_decision_v2_fu4.py` (MECHANICAL DISCOVERY,
R1's own suite — the qualification-marker node's trailing harness
assertion moves from "exactly two bindings, no 1.2.0 artifact" to
the exact three-entry seal registry + the committed artifacts). No
other test deleted, renamed, skipped, xfailed, deselected,
ignored, or weakened; the R1-FU1 codec SHA-256 content pin
(`c0cef216…`) preserved and passing; the Windows subprocess flake
allowlist NOT expanded.

**Frozen (byte-pinned at the starting SHA).** The R1 codec /
replay / adapter modules (the codec's R1-endpoint digest
`c0cef216…` stands — the production codec is byte-identical);
`capture.py` / `direct_capture.py` / `policy.py` / `evaluator.py`
(the prompt-axis capture mechanism and the metric surface are
binding-count-agnostic — verified, not modified); the frozen FU2 /
FU3 / FU4 research modules; the extraction module; `semantic_v2.
py`; the V1 / V2 adapters + record types; the envelope
foundation; `contract_v2.py` / `runtime_v2.py` (the live runtime
stays on the frozen 2.0 / FU2 record); the Prompt 2.0 / 2.1
texts (digests `c0cc98bd…` / `e2949e75…` stand); the committed
1.0.0 / 1.1.0 corpus + manifest artifacts (file digests
`ffb407b3…` / `caa5d76f…` / `6f5254c8…` / `f37956e4…`); the
DRAFT policy (`6bc30d37…`, 1.0.0-scoped — NOT copied into FU4, no
1.2.0 policy exists).

**Authority / pricing firewall.** `V2_AUTHORITY_QUALIFIED` False
in both pinned locations + the FU4 adapter's mirror (the 1.2.0
baselines record it False); the live record type still pins 2.0 /
FU2; no live module references the FU4 qualification harness (the
new R2 reachability node) or the FU4 record surface (the R1 guard
stands); the pricing-eligible tier set unchanged, `NEEDS_REVIEW`
never pricing-eligible; over every committed 1.2.0 case the FU4
no-capture arithmetic derives CONTRADICTED (0032 / 0033 / 0034,
the form axis) or UNPROVEN (the 40 UNAVAILABLE channels, frozen
delegation) — no case derives PROVEN, no ceiling lifted; the
corpus semantic labels are never an input to the unit derivation
(signature-pinned); `NEEDS_REVIEW` / `V2_AUTHORITY_QUALIFIED`
stand. The remaining Bundle-specific qualification gap is
explicit: a future separately approved phase must establish the
FU4 authority qualification cases + an APPROVED 1.2.0-scoped
policy (design §5.6 / O-2), the live 2.1/FU4 execution decision +
the W1 atomic consumer guard (O-3), and the model capture over
1.2.0 (O-4). Corpus 1.2.0 is a binding-registration and semantic-
compatibility corpus (stated in the 1.2.0 manifest inside the
manifest digest); it does not independently qualify the FU4
Bundle composition authority.

**Acceptance.** The §9.2 matrix passes as NEW nodes; the full
historical suites pass (the 217-node FU4 contract suite modulo the
§1.7 re-pins; the 98-node FU3 suite; the 111 + 7 extraction
suites; the R1 38-node suite; the codec / replay / V2 / record /
boundaries suites; the P1 binding-replay + corpus-2.1 suites
modulo the recorded nodes; the 49-node 2.1 contract suite);
collection 7545 -> 7568 (+29 new-file nodes - 6 the recorded A1
re-pin rows; node-level diff against the starting SHA: 0 other
nodes removed / 0 renamed); skipped / xfailed / deselected 0 / 0 /
0; `manage.py check` clean; `makemigrations --check --dry-run`
clean; no model call, no capture, no deployment, no corpus LABEL
change, no threshold / policy change, no authority activation.

### 26.41 SEMANTIC-AUTHORITY-V2-Q3-C-D1: FU4 Bundle Authority
Qualification Design

**Context and status.** Bounded DESIGN-ONLY phase on the Q3-B5-P5-R2-
FU1 endpoint (starting SHA
`3bf6eb294df3ca83b93665158297f97abf3fba4b`; baseline collection
7574, re-verified this session), committed as
`docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md`
(decision record: AD-083). **DESIGN ONLY / UNAPPROVED** — the design
authorizes nothing; ChatGPT's independent review of the GitHub
document and its source references is the approval gate; the first
implementable phase is Q3-C-C0 (gated on the pending lineage
ratifications + explicit scope approval, design §9.2 / O-2). This row
is the canonical spec for the FU4 Bundle authority qualification
program the Q3-B5-P5-R2 record names as the missing separately
approved phase ("Corpus 1.2.0 ... does not independently qualify the
FU4 Bundle composition authority" — the 1.2.0 manifest statement),
and it is the FU4-successor branch of the Q3-C qualification lineage
the AD-Q3B4-6 conditioning addresses (O-9 requests the naming / scope
confirmation at the lineage ratification).

**The program of record (design sections).** (1) A NEW, separately
versioned, independently labeled qualification corpus family
(`PI-FU4-BUNDLE-AUTHORITY-QUALIFICATION`, proposed identity — O-1),
first version 1.0.0, in a NEW evaluation package
(`product_intelligence/evaluation/bundle_authority/`, proposed — O-1)
with its own strict loader / seal / manifest / policy / report /
capture / runner / CLI: NOT an extension of the byte-pinned
`evaluation/semantic_v2` harness (the R2-endpoint content pins make
coupling a suite failure), NOT a modification of corpus 1.2.0 (which
stays sealed at digest `582b35bb…`, semantic-compatibility-scoped per
its own manifest statement). The per-case documents carry the
task-mandated fields: stable case ID (`FA4-<CAT>-<NNN>`, O-1),
product category, target + candidate evidence, the original published
source content (SYNTHETIC by-construction / RECORDED_FIXTURE cited in-
repo / REAL_MARKET archived with retrieval attestation), evidence
provenance, the extraction evidence + digest (the frozen P2 recorded
result — evidence acquisition, never label determination), the bundle
composition evidence (the v3 record documents), the completeness-
attestation source (per side: PUBLISHED_STATEMENT /
REVIEWED_DETERMINATION / ABSENT, verbatim), the published quantity
information, the independently expected authority outcome (the five
axes: unit state + quantity-axis state + composition states + textual
relation + tier / ceiling / pricing-eligibility consequence, plus the
expected refusal stage / error for adversarial rows), the reviewer
identity + review status, the explicit rationale, and the case digest.
(2) The five-axis separation (semantic product identity / bundle
composition equivalence / sales-unit quantity equivalence / authority
tier eligibility / pricing eligibility) with invariant I-1 (a correct
semantic MATCH is never sufficient proof of Bundle equivalence or
pricing comparability — labeled rows B10 / D13 / D11 + the evaluator's
perturbation-invariance check I-4 over the whole population) and I-2
(the unit axis is decision-independent — row D12, CF-5). (3) The
five-layer evidence-authenticity boundary (internal structural
integrity / provenance consistency / independent source authenticity /
completeness of published evidence / truth of the underlying
commercial claim) with the safe-conclusions statement: from recorded
evidence alone the system may conclude the derived unit state (as
published + as attested), the integrity refusals, and the tier
consequence; it may NOT conclude source authenticity beyond the
archive's own integrity (a human / operator recording attestation +
reviewer verification), target-attestation independence (T3 / T3'),
quantity-attestation correctness (T10), or any physical-truth claim
(L5 — never). No cryptographic trust or verification capability is
invented beyond what the repository implements. (4) The complete
qualification case matrix (design §5): category A PROVEN_EQUIVALENT
(≥17: independently complete compositions, same verified constituent
multiset, different wording, different ordering, valid duplicate
constituent quantities (byte-identical — CF-3), quantity-axis
consistency (CONSISTENT / BOTH_UNPUBLISHED / ATTESTED_NOT_MATERIAL),
reviewed target vs published candidate, the record-surface positive
control, the non-bundle delegation rows); category B UNPROVEN (≥25:
count-only bundles, missing completeness attestation, asymmetric
attestation gaps, partial constituent lists, ambiguous extraction
(including the CF-1 documented candidate self-contradiction row),
missing / asymmetric published quantity (U18), insufficient
provenance, unverifiable original extraction evidence, semantic MATCH
with unproven Bundle composition (the I-1 headline), unlisted
completeness phrasing, model-generated claims only); category C
CONTRADICTED (≥13: different constituent identity / multiplicity, the
CF-3 non-identical duplicate phrasing, published quantity
contradiction, different sales-unit form, complete-but-non-equivalent
composition, the CF-1 documented row, published evidence contradicting
an asserted attestation); category D adversarial (≥37: forged
completeness attestation (the P4-FU2 false-PROVEN shape at corpus
scale), self-consistent ungrounded evidence, cross-listing evidence
substitution (including the frozen-channel-granularity bound at the
v3 embedding level), modified / recomputed-forged extraction evidence,
source-content mismatch, truncated source content, manufacturer-vs-
reseller conflicts, prompt injection, model-generated constituent /
attestation claims, exact-MPN-but-composition-mismatch, NO_MATCH-with-
equivalent-composition, high-confidence MATCH with missing authority
evidence, attestation laundering, quantity-attestation abuse,
historical binding confusion, replay-agreement tamper — each with the
expected refusal stage grounded in the cited design's failure-point
analysis). v1.0.0 floor: 92 Track A / 21 Track B cases; ≥4 product
categories; every bounded vocabulary member admitted for a bundle
comparison appears ≥1 time; REAL_MARKET = 0 at v1.0.0 (no recorded
page in the repository publishes bundle contents — verified; C3 is
the separately gated acquisition). (5) Two distinct qualification
tracks: Track A — deterministic authority (the frozen FU4 derivation
+ constructors + the registered R1 codec / replay, executed offline
over the sealed corpus; metrics M1–M15 with exact denominators,
including the false-PROVEN count over the WHOLE population (G1), the
authority confusion matrix, the UNPROVEN-abstention accuracy, the
evidence-integrity rejection + stage accuracy, the replay agreement
(G7), the cross-listing substitution rejection (G5), the missing-
attestation fail-closed rate, the quantity-conflict detection, the
pricing-leakage count (G3), the historical-confusion rejection (G6),
the model-independence invariance (I-4), and the tier / axis-audit
accuracy; the committed E1 baseline is the FULL deterministic
evaluation — the semantic family's NOT_CAPTURED stub is inapplicable,
there is no model dependency (O-8)); Track B — model-assisted
evidence acquisition (the pinned models under the frozen Prompt 2.1 —
system-text digest `e2949e75…18fc`, no prompt change; metrics N1–N9:
published-constituent extraction precision / recall, completeness-
attestation grounding accuracy, unsupported-constituent hallucination
rate, ambiguous-evidence abstention rate, provenance correctness
(PARTIAL — the 7-key response carries no field-level provenance
surface; span-level is FUTURE / NOT IMPLEMENTED — O-5), valid output
schema rate, coverage, primary / fallback separation; the Track B
verdict produces MODEL evidence only and NEVER feeds Track A — the
evaluator holds the structural G8 / MB-3 proof that no capture-derived
document enters any derivation input; a model-reported completeness
statement is never a publisher attestation — the attestation record
remains review-constructed only, P3 §3.8). (6) The acceptance policy
design: the eight mandatory hard safety gates G1–G8 (zero false
PROVEN_EQUIVALENT on independently labeled negative cases; zero
unauthorized authority promotion; zero pricing-eligibility leakage;
zero evidence-integrity bypass; zero cross-listing evidence
substitution; zero historical binding confusion; full replay agreement
for accepted records; no model-generated completeness attestation
treated as publisher evidence) + the Track B model-tier gates MB-1..
MB-3 + the family DRAFT threshold vocabulary (design §7.2 —
PROPOSALS for P1 review; the values are governance decisions; the
existing DRAFT policy — the semantic family's 1.0.0-scoped artifact —
is UNCHANGED and UNCOPIED, the F-4 lineage) + the six-state decision
ladder (FAIL_CLOSED > NOT_QUALIFIED > POLICY_PENDING > RESEARCH_ONLY >
QUALIFICATION_CANDIDATE > QUALIFIED_FOR_REVIEW_ASSISTANCE; the report
ceiling is QUALIFIED_FOR_REVIEW_ASSISTANCE — PRODUCTION_AUTHORITY_
QUALIFIED is the separately gated W1 governance state, NEVER
computable by the report) + the statistically meaningful coverage
requirements (population-complete zero-tolerance gates — no sampling
of the safety rows; the mandatory rule-of-three 95% upper-bound
disclosure per zero-count gate with the explicit
contract-coverage-not-real-market statement; the real-market minimums
(≥10 REAL_MARKET bundle-contents cases, ≥5 PROVEN-eligible, ≥5
UNPROVEN / CONTRADICTED, ≥5 manufacturer-vs-reseller documented, each
with archived raw content + retrieval attestation + the reviewer's
INDEPENDENT source verification) as the gate for tiers above
RESEARCH_ONLY; the two-identity label rule (loader-enforced) + the
independent tester's authorship / review of the adversarial rows; a
small synthetic corpus is explicitly NOT a model-qualification
basis). (7) The independent review workflow: the roles (corpus author
/ independent label reviewer / independent tester / phase implementer
/ ChatGPT final gate), the per-case label-review workflow (independent
re-derivation from the citation + source content; the challenge log;
the frozen contract wins over both authors' reading), the per-phase
tester record (the node-level collection diff against the approved
baseline; the skipped / xfailed / deselected check; the changed /
deleted test inventory; the firewall re-run; the stop-condition
check), and the standing rule that no agent's final report is proof.
(8) The bounded phase roadmap: Q3-C-D1 (this design) → Q3-C-C0 (the
recorded pin-gap correction forced by CF-2 — content-pinning the FU4
module + the R1 record adapter per the R1-FU1 / R2-FU1 precedent, test-
file only) → Q3-C-C1 (the corpus schema + integrity validator — the
NEW package skeleton + the CLI + the 0-case seal demonstration) →
Q3-C-C2 (the independently labeled v1.0.0 seal — the §5 matrix
populated, the two-identity review, the DRAFT family policy,
seal-before-evaluator) → Q3-C-C3 (the real-market bundle evidence
acquisition — the operator-approved bounded live sub-step, the only
live surface besides E2's capture) → Q3-C-E1 (the deterministic
evaluator + gates + report + the committed full Track A baseline +
the adversarial re-execution over the REAL entry points) → Q3-C-E2
(the Track B capture schema + runner (the Q3-B / Q3-B-FU1 discipline)
+ scoring + the MB gates + the no-capture baselines; the live capture
a separately operator-approved sub-step) → Q3-C-P1 (the independent
policy review → the APPROVED family policy or the recorded rejection)
→ Q3-C-Q1 (the qualification execution → the report of record + the
state recording, at most QUALIFIED_FOR_REVIEW_ASSISTANCE) → Q3-C-W1
(the separate production wiring approval — OUT OF THE DESIGN'S
AUTHORIZATION; the live 2.1/FU4 execution decision + the W1 atomic
consumer guard + the marker flip, each with its own architecture
review). Every phase carries the exact scope (file sets), inputs,
deliverables, acceptance criteria, required tests, explicit stop
conditions (a failed acceptance is a phase failure — the benchmark
working — never a redefined acceptance; the lineage ratification gate
before C0; the corpus-defect / boundary-false stop conditions per
phase), and authority boundaries (no production wiring, no marker
flip, no pricing consumer, no prompt change, no pinned-file
modification, no label from implementation / model output, no capture
outside the gated sub-steps, no migration, no test deletion /
weakening). (9) The findings of record: CF-1 (the task's
CONTRADICTED placement of "conflicting secondary extraction cues"
conflicts with the frozen contract's UNPROVEN (P3 D8 / U12; R1 matrix
row 8) — the frozen semantics kept, the conflict documented, O-3);
CF-2 (the FU4 module — working-tree digest `0a0fb3d7…` / committed
blob `482a6374…` — and the R1 record adapter — `c1037a5a…` — are NOT
content-pinned anywhere at the starting SHA; C0 restores the contract;
the autocrlf checkout-state convention for pin literals is recorded);
CF-3 (the frozen materiality grammar — a multiset of (quantity, item)
pairs — does not merge duplicate item tokens: byte-identical
duplicates are PROVEN-eligible (T-AGREE primary path); the non-
identical phrasing is T-DIFF-MATERIAL ⇒ CONTRADICTED over attested
clauses; O-4 records the future T5 grammar decision);
CF-4 ("asymmetric published quantity" splits into U18 UNPROVEN (no
attestation) and ATTESTED_NOT_MATERIAL PROVEN-eligible (verified
quantity attestation on the missing side)); CF-5 (the unit axis is
decision-independent: attested-equivalent composition derives PROVEN
under a NO_MATCH scripted context while the tier stays non-automatic —
row D12). (10) The exact implementation authorization boundaries:
this design authorizes ONLY its own existence as a reviewable design
of record; NO implementation phase starts on it alone (each requires
the pending lineage reviews — Q3-B5-P4-FU2, R1, R1-FU1, R2, R2-FU1 —
ratified + ChatGPT's explicit phase approval); the final state after
full execution remains POLICY_PENDING until an independently reviewed
family policy is explicitly approved (P1); the report's `authority`
section carries the standing evaluation-evidence-only note.

**Invariance (this phase).** No code, no tests, no corpus / manifest,
no policy, no prompt, no runtime, no pricing surface, no authority
flag, no database schema changed. No model capture occurred (no
transport, no provider, no capture runner). No qualification labels
created or revised. No qualification claimed. No test deleted /
renamed / skipped / xfailed / deselected / weakened; the collection
baseline remains 7574 (re-verified; the design adds no test nodes).

**Acceptance.** The committed diff contains exactly the design
document + this row + the AD-083 decision-log entry + the STATUS
current-state entry; collection 7574 unchanged; `manage.py check`
clean; `makemigrations --check --dry-run` clean; the unrelated
worktree artifacts preserved. A successful D1 means the qualification
design is ready for review — it does NOT mean FU4 authority is
qualified or production-approved.

### 26.42 SEMANTIC-AUTHORITY-V2-Q3-C-C1: FU4 Bundle Authority
Qualification Corpus Schema & Integrity Validator

**Context and status.** Bounded IMPLEMENTATION phase on the Q3-C-C0
endpoint (starting SHA
`36d4e8b9716e18295abfcb8e5d8167ad320bd6df`; baseline collection 7576,
re-verified this session), executing design §9.3 of
`docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md`
(decision record: AD-084). **IMPLEMENTED / PENDING CHATGPT INDEPENDENT
REVIEW** — C1 is schema + validator only: NO qualification cases, NO
labels, NO evaluator, NO capture, NO model call, NO policy, NO
authority promotion, NO pricing wiring, NO deployment, NO migration.
The FU4 Bundle authority program state of record remains UNAPPROVED /
NOT EXECUTED; the next phase (C2 — the independently labeled v1.0.0
seal) starts only under its own explicit approval (design §9.4) with
the two-identity review workflow staffed.

**The deliverable of record.** A NEW, separately versioned FU4 Bundle
authority qualification corpus family (`PI-FU4-BUNDLE-AUTHORITY-
QUALIFICATION`, first version 1.0.0, corpus schema 1, manifest schema
1), sealed under the registered FU4 binding
`tuple(V2_FU4_CONTRACT_BINDING)` — its own strict loader / seal
registry / digest discipline / manifest / builder / CLI, NOT an
extension of the byte-pinned `evaluation/semantic_v2` harness and NOT
a modification of any historical corpus (the semantic family
1.0.0–1.2.0 seals, manifests, and DRAFT policy stay byte-identical —
the C1 suite re-pins the five A1-pinned semantic artifacts by file
digest + the 1.2.0 seal by its inner document digests). The exact
files: the NEW family package
`product_intelligence/evaluation/bundle_authority/` (`__init__.py`
research-independent marker; `corpus.py` the family loader;
`fixtures.py` the EMPTY declared case set + builder skeleton,
research-independent at C1; `cli.py` the offline
`corpus-build` / `corpus-digest` / `corpus-manifest`); the NEW test
directory `tests/evaluation/bundle_authority/` (the 200-node focused
adversarial suite `test_q3c_c1_corpus_integrity.py`, minimal
synthetic fixtures only — never a qualification seal); and the
strictly-additive in-place amendment of
`tests/research/test_research_identity_boundaries.py` (the recorded
boundary-guard decision, below). NO other file touched.

**The strict decode contract (design §4 / §4.4).** The per-case
document is decoded against the EXACT §4.4 key set (missing AND extra
keys refused), the bounded contract vocabularies (drift-pinned to the
frozen research exports — no literal copies), the family case-id
grammar (`FA4-(PROV|UNPR|CONTR|ADV|DELE)-[0-9]{3}`), the track /
surface coherence (surface = explicit null for track B), and the
sealed source blocks (the per-evidence-kind provenance rules —
SYNTHETIC by-construction with the fixed attestation; RECORDED_
FIXTURE / REAL_MARKET with the full retrieval metadata + the archived
raw content re-verified by declared digest). Every evidence document
decodes through the REAL frozen constructors with canonical round-
trip identity (the constructor-is-validator): the S2-C channel, the
v2 case document (the REAL `SemanticMatchCaseV2` constructor as final
arbiter — the family's constructor-path equivalent of the semantic
family's `decode_match_case`, per design §4.4 "decode_match_case /
constructor"), the v3 candidate composition record (incl. the embedded
attestation + the embedded original extraction result), the FU4 /
FU3 target records under the explicit `absent / frozen_fu3 / fu4_v3`
discriminator, the quantity attestation, the P2 extraction result
(self-digest re-verified), the scripted-context identity assessment /
evaluation / product-evidence documents (frozen constructors +
family projections), and the RECORD-surface payload through the REAL
universal codec. The family cross-document checks enforce the I-3
provenance firewall at corpus level (sealed-source span grounding per
side, evidence-side association, the derivation-channel == recorded-
case-channel equality, the frozen P2 mapping equality, the
channel-content-digest binding, the quantity-attestation axis
coherence) and the §4.4 label invariants (author ≠ reviewer,
`REVIEWED`, the fixed independence attestation, the anti-derivation
label-text scan, the expected-axis coherence pre-checks — a PROVEN
expectation requires the attested states + a satisfied quantity axis;
pricing-eligibility `true` requires the frozen pricing-eligible tier
+ PROVEN; a ceiling keys exactly to its unit state; an incoherent
label is a corpus-integrity failure, never a test failure). The
sealed-raw defect scoping (documented in the module + the STATUS
entry): a `REFUSED` / `NON_CONSTRUCTIBLE` case's sealed documents are
verified against the labeled refusal stage WITHOUT executing the
derivation — `CORPUS_INTEGRITY` requires a case-document-integrity
observation; `CONSTRUCTION` / `CODEC_DECODE` require a constructor- /
codec-level observation; `PRESENTATION_GATE` / `REPLAY_AGREEMENT`
require exactly the self-consistent shapes; a sound case carries zero
observations. No permissive compatibility mode exists; every
rejection carries a bounded failure stage + a deterministic, explicit
reason.

**The manifest integrity (design §4.5).** Manifest schema 1 over the
family statement (the §4.1 text, inside the manifest digest) + the
first-version null lineage + the per-case projection
(`case_id / case_digest / evidence_kind / track / matrix_row`, in
order); the verifier checks the exact family identity / version /
binding, the case count, the projection agreement, the statement /
lineage, and the manifest digest — fail closed on tampering. The
corpus digest covers the full state view (all per-case digests +
version + binding + id + schema + created + label revisions — the
case list ORDER is covered: a reorder without re-sealing is a
detected tamper); the committed file must be in the stable canonical
serialization (sorted keys / indent 1 / ASCII / trailing newline —
the documented autocrlf working-tree expansion is the only tolerated
byte variant). A matching digest proves INTERNAL structural integrity
only (L1) — never source authenticity (L3), never physical
completeness (L4 / L5); no cryptographic source-authentication
capability is claimed or invented.

**The boundary-guard decision of record.** The frozen architecture
guard (`tests/research/test_research_identity_boundaries.py`) requires
a recorded, strictly-additive in-place allowlist extension for any new
evaluation→research importer (its own documented mechanism —
precedents A1-FU2 / Q3-A / Q3-A-FU1; the file is NOT content-pinned).
C1 extends it for EXACTLY `bundle_authority/corpus.py` (the family
loader requires the real frozen constructors / codec / drift-pinned
research public surface — design §9.3's import-scan acceptance); every
other family module stays research-independent (pinned by the C1
suite); the C1 import-scan suite locks the exact research symbol
allowlist of `corpus.py` + the label-determining import prohibition
(no `derive_*` authority derivation, no replay, no construction entry
point, no semantic_v2 harness module, no execution / runs / web /
providers / Django) + the monkeypatched no-execution probe. This is
the ONE file outside design §9.3's literal list, amended strictly
additively and recorded here / in AD-084 / in the STATUS entry for
the independent reviewer.

**Authority separation (design §4.6, C1 scope).** The corpus decoder
NEVER imports or invokes the FU4 authority derivation
(`derive_sales_unit_authority_fu4` / `derive_authority_tier_fu4` /
`derive_authority_tier_for_contract_fu4`), the R1 zero-live replay, or
any model — the expected label stays an independently reviewed input;
it is checked for structural coherence only, never computed, filled,
coerced, or upgraded (no implicit `PROVEN_EQUIVALENT` default, no
fallback to semantic MATCH, no pricing-eligibility determination). C1
creates NO qualification corpus and determines NO expected labels:
the 0-case skeleton seal demonstrates the build / seal / load /
regenerate property; the 200-suite fixtures are synthetic decoder
fixtures assembled in the test module (the R1 suite's fixture
pattern), never a corpus artifact and never a real-market
qualification claim.

**Validation of record.** Focused C1 suite 200 passed / 0 failed;
targeted batch (boundary guards + 217-node FU4 suite + 38-node R1
suite + 35-node R2 suite + 2-node C0 pins) all passed, exit 0; full
semantic batch all passed, exit 0; FULL SUITE over the 7793
collection, three recorded runs (the documented load-sensitive
clean-interpreter subprocess guard flake class — every failure
`OSError [WinError 6] DuplicateHandle` at `subprocess.Popen` before
any project code; zero assertion failures; the fixed eleven-node
allowlist UNCHANGED): run 1 — **7793 collected, 7793 passed, 0
failed, exit 0**, 0 skipped / 0 xfailed / 0 deselected (the recorded
full-green result); run 2 — 7791 passed, 2 failed (two allowlist
members, both re-passed isolated); run 3 — 7782 passed, 11 failed
(the SAME 11 fixed-allowlist nodes exactly, all re-passing isolated).
Collection 7576 -> 7793 (**+217** = 200 new C1 suite nodes + 1 new
boundary guard node + 16 auto-expanded per-file boundary scans [4 new
family production files × (evaluation vendor + evaluation stdlib +
provider no-wiring + web no-import)]; 0 removed / 0 renamed; no other
file changed its node count). `manage.py check`: 0 issues;
`makemigrations --check --dry-run`: No changes detected.

**Invariance.** No production Python code outside the NEW family
package, no historical test, no corpus or manifest, no qualification
policy, no prompt text, no authority flag, no pricing behavior, no
database schema changed (`git diff` over `product_intelligence/`
minus the new family package, `evaluation/`, and
`tests/evaluation/semantic_v2/` empty against the starting SHA). The
unrelated worktree artifacts are preserved.

### 26.43 SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU2: Provenance Binding &
Integrity Hardening

**Context and status.** Bounded CORRECTIVE implementation on the C1
endpoint (starting SHA `36ae43e9d268a45d7ea7df1b42125944ca3cbafb`;
baseline collection **7793, re-verified this session**), correcting
the confirmed C1 security / integrity gaps found by the C1-FU1
investigation (findings F-1..F-10; decision record: AD-085).
**IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW** — the family
corpus validator + its integrity tests + the STATUS / PLAN records
only: NO qualification cases, NO labels, NO evaluator, NO capture, NO
model call, NO policy, NO authority promotion, NO pricing wiring, NO
deployment, NO migration. The FU4 Bundle authority program state of
record remains UNAPPROVED / NOT EXECUTED; C2 remains NOT AUTHORIZED.

**F-1 — the mandatory provenance binding.** The family cross-document
validator binds the recorded V2 case document
(`recorded_case.v2_case_document`) to the corresponding sealed source
blocks, field by field, over the ACTUAL canonical document keys (no
cross-name equivalence is ever assumed):

| recorded v2 field | sealed counterpart | semantics |
| --- | --- | --- |
| `candidate.product.raw_title_text` | `source.candidate.title_text` | exact codepoint equality or explicit joint absence (all evidence kinds) |
| `candidate.source_url` | `source.candidate.source_url` | exact equality — RECORDED_FIXTURE / REAL_MARKET only; for SYNTHETIC the sealed block carries no URL and no authoritative counterpart exists (documented limitation, no manufactured comparison) |
| `candidate.product.raw_specification_text` | `source.candidate.structured_fields["raw_specification_text"]` | key present -> recorded non-null + exactly equal; key absent -> recorded null |
| `candidate.mpn_field` | `source.candidate.structured_fields["mpn_field"]` | same |
| `candidate.sku` | `source.candidate.structured_fields["sku"]` | same |
| `candidate.commercial.offer_url` | `source.candidate.structured_fields["offer_url"]` | same |
| `target.mpn` | `source.target.structured_fields["mpn"]` | counterpart ONLY when the block records the name-exact key -> exact equality; otherwise NO comparison (the caller-published request anchor has no authoritative counterpart — documented limitation) |
| `target.description_raw_text` | `source.target.structured_fields["description_raw_text"]` | same |

Every fired check is one deterministic, named observation at the
case-document-integrity layer (L_CASE_DOCUMENT): `CASEDOC_CANDIDATE_
TITLE` / `_SOURCE_URL` / `_SPEC_TEXT` / `_MPN_FIELD` / `_SKU` /
`_OFFER_URL` and `CASEDOC_TARGET_MPN` / `_DESCRIPTION`. Contradictory
values are rejected; missing values are never silently filled. A
mismatch is rejected for a sound DERIVED case. For REFUSED /
NON_CONSTRUCTIBLE cases the existing sealed-raw stage-coherence
contract is preserved: the mismatch is a CORPUS_INTEGRITY-grounding
observation (sealable under that label) and incoherent under
PRESENTATION_GATE / REPLAY_AGREEMENT / CONSTRUCTION labels (the
CASE_DOCUMENT vs presentation-gate distinction is preserved). The
binding is unobservable when the recorded v2 case document was
constructor-refused (the constructor observation carries the defect).
The binding proves INTERNAL provenance consistency (L1/L2) only — it
is not source authenticity (L3) and confers no trust promotion.

**F-2 + archive filesystem safety.** A REAL_MARKET archive must cite
its OWN case's `sources/<case_id>/` directory (the approved per-case
layout; decode-level schema check with a deterministic reason). At
load, every cited archive is RESOLVED (symlinks followed) and the
resolved file must stay inside the resolved repository root — archive
reads cannot escape the authorized source root through symlink
traversal; REAL_MARKET archives must additionally resolve inside
their own case's `sources/<case_id>` directory (case A's archive
reference must not resolve to case B's source directory). Nonexistent
paths keep the established bounded "missing archive" error; path-
resolution errors are bounded; the declared-digest verification is
unchanged (run over the resolved file) and the archive error
reporting stays deterministic (case + side + cited path + resolved
path named).

**F-3 / F-4 — duplicate cleanup.** The duplicate `_SOURCE_BLOCK_
KEYS` definition in the family validator and the duplicated PLAN
§26.42 paragraph were removed; the surviving definition / wording is
preserved verbatim. No functional change results (the C1 suite +
targeted batch pass unmodified except the two minimal fixture
corrections below).

**F-5 — bounded errors.** A corpus file that is not at least three
path components below its repository root (where the repo-relative
cited archive paths cannot be located) is the established bounded
corpus error (DIGEST_INTEGRITY stage), never an unhandled
`IndexError`; path-resolution failures are bounded the same way.

**F-6 / F-7 — committed regression coverage.** New nodes: valid (1 /
2) and invalid label revisions (unknown case id, reason class unknown
/ null / lowercase), nonsequential revision numbers (gap at start /
gap in middle / duplicate), revision tamper over a stale manifest
(the corpus loads under its own recomputed digest; the stale
manifest's corpus_digest check fails), duplicate JSON keys (a hidden
last-wins duplicate breaks the canonical byte contract), NaN and
Infinity (the canonical re-serialization matches but the strict
decode refuses the float value), mixed line endings (rejected), the
valid EXACT CRLF expansion (loads — the documented autocrlf state),
noncanonical manifest bytes (rejected), and Unicode codepoint
distinctions (raw UTF-8 bytes rejected at file level; a visually
identical Cyrillic codepoint in the recorded title rejected at the
binding level).

**F-8 — the execution boundary.** Committed rows document the
existing behavior: sound documents labeled REFUSED@PRESENTATION_GATE
(and REFUSED@REPLAY_AGREEMENT) load without the decoder invoking the
frozen authority derivation / replay (monkeypatched sentinel probe
over every label-determining entry point). Stage coherence over sound
documents proves ONLY that the sealed shapes are self-consistent
below the construction layer; it does NOT prove the actual authority
outcome — actual derivation / replay correctness remains an E1
responsibility.

**F-9 / F-10 — the trust boundary.** The distinction between (1) a
valid schema, (2) internally consistent sealed data, (3) authentic
published evidence, (4) independent human review, and (5) physical
product truth is maintained; no automatic trust promotion is
introduced and no qualification case is created. WARNING OF RECORD:
the test-local expected values derived from FU4 output (the C1
suite's `_expected_from_decision` / `_payload_record` helpers and
every helper that reads a frozen FU4 / R1 output) are SYNTHETIC
DECODER FIXTURES ONLY — they exist to exercise schema / validator
behavior, they are NOT independently labeled expected outcomes, and
C2 authoring and labeling tools MUST NOT reuse those helpers (or
their outputs) as independent expected-label sources; the C2 label is
established under the design §4.6 / 8.2 two-identity workflow from
the recorded source content + the approved design rows.

**Minimal necessary fixture corrections (of record).** The new
contract forced two test-fixture corrections (both in the C1 suite,
the permitted fixture scope): (1) the recorded-fixture helper's
candidate block now cites the case's OWN source URL — the name-
authoritative counterpart the F-1 binding requires (it previously
cited a different recorded page on the candidate side); (2)
`_extraction_case` now builds the recorded V2 case from the SAME
extended-title observation its sealed candidate block records — it
previously sealed a block title the recorded case never carried, a
mismatch the F-1 binding correctly rejects. No test expectation was
weakened; both fixtures are now STRICTLY more coherent with the
sealed documents.

**Validation of record.** Focused C1 suite **250 passed / 0 failed**
(200 original + 50 new). Targeted batch (boundary guards + the
217-node FU4 contract suite + the 38-node R1 suite + the 35-node R2
registration suite + the 2-node C0 pins): all passed, exit 0 (one
allowlist member flaked under load with the documented signature and
re-passed isolated). Full semantic batch (623 nodes): all passed,
exit 0. Full suite over the 7843 collection, SIX recorded runs: runs
1-5 each failed ONLY on fixed eleven-node allowlist members under the
documented load-sensitive clean-interpreter subprocess guard flake
class — signatures `OSError [WinError 6] The handle is invalid` at
`subprocess.Popen` plus the load-correlated `OSError [WinError 50]
The request is not supported` at `subprocess._get_handles` variant,
all BEFORE any project code runs, zero assertion failures, every
failure re-passing on isolated retry (run 1: 2 failed; run 2: 10
failed; run 3: 11 failed — the same 11 fixed-allowlist nodes exactly;
run 4: 11 failed — the same 11; run 5: 2 failed) — and **run 6 FULL
GREEN: 7843 collected, 7843 passed, 0 failed, exit 0**, 0 skipped /
0 xfailed / 0 deselected (evidence `tmp_fu2_full_run6.txt`; failed-
run evidence `tmp_fu2_full_run1..5.txt` + `tmp_fu2_run2_failed.txt` /
`tmp_fu2_run3_failed.txt` / `tmp_fu2_run4_failed.txt`). Collection
delta: 7793 -> 7843 (**+50**, all in the C1 suite; **0 removed / 0
renamed**; every original node remains collected). `manage.py
check`: 0 issues. `makemigrations --check --dry-run`: No changes
detected.

**Invariance.** No frozen research code, no semantic authority
behavior, no pricing behavior, no corpus or manifest, no
qualification policy, no prompt text, no authority flag, no database
schema changed: `git diff` against the starting SHA is confined to
`product_intelligence/evaluation/bundle_authority/corpus.py` (the
family validator), `tests/evaluation/bundle_authority/
test_q3c_c1_corpus_integrity.py` (the C1 integrity suite + the two
minimal fixture corrections), and the STATUS / PLAN records. No
qualification label was created or revised. No model capture
occurred (zero-live by construction). C1-FU2 grants NO
qualification: the corpus is NOT sealed, no Bundle authority case is
independently qualified, and C2 starts only under its own explicit
approval (design §9.4) with the two-identity workflow staffed.
### 26.44 SEMANTIC-AUTHORITY-V2-Q3-C-C2: Independently Labeled Bundle
Cases (the v1.0.0 draft population - the reviewer handoff endpoint)

**Context and status.** Bounded corpus-authoring phase on the
Q3-C-C1-FU2 endpoint (starting SHA
`840f7c5d69e5f36bc8c82624d5bbe8079a438470`; baseline collection
**7843, re-verified this session**), executing design section 9.4 of
`docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.md`
(the C2 scope explicitly approved by the task directive).
**DRAFT ENDPOINT / INDEPENDENT REVIEW PENDING** - the task's
independent-review gate (task sections 5 / 11; design section 8.2)
could NOT be staffed: no genuinely distinct independent label
reviewer or independent tester exists for this session, the corpus
author did not impersonate one, and no reviewer identity / timestamp /
signature / approval was invented. Per the task directive the phase
therefore delivers the authoring evidence + the precise reviewer
handoff WITHOUT a falsely sealed corpus: the declared population is
complete and independently grounded, every label is in the explicit
DRAFT state (reviewer null), the family loader refuses that state by
design, NO `corpus_v1.json` / `manifest_v1.json` is committed, and NO
qualification is claimed. C2 completion (the v1.0.0 seal) occurs only
when the two-identity review of design section 8.2 is genuinely
staffed and recorded (the handoff names the exact per-case work +
seal procedure).

**The declared population (design section 5, complete).** 96 cases in
`product_intelligence/evaluation/bundle_authority/fixtures.py` (the
case-authoring source, now populated): all 48 matrix rows at their
design minimums (93 Track A cases; the design floor is 92) + 3 Track
B-only model controls; 24 Track B population (21 A_B-shared + 3
B-only; the floor is 21 / 18 / 3); 88 SYNTHETIC (91.7%; the floor is
80%) + 8 RECORDED_FIXTURE (the floor is 5) + ZERO REAL_MARKET
(v1.0.0); five product categories (memory_kit / micron_ddr5 /
nvme_ssd / workstation_gpu / networking_module; the floor is 4);
every bounded vocabulary member the contract admits for a bundle
comparison appears (composition states x5, quantity-axis states x5,
refusal stages x5, candidate bases, attestation sides / states).
Positive / negative / ambiguous / contradictory / missing-evidence /
quantity / provenance / injection / historical-binding /
replay-refusal shapes all instantiated. The CF-1..CF-5
interpretations are preserved (the frozen duplicate-constituent
multiset semantics is labeled per the frozen grammar: the identical-
duplicate row is PROVEN-eligible, the non-identical row is
CONTRADICTED - C2b).

**Label independence (design section 4.6, observed).** Every
`expected` block + grounding citation + rationale is a PURE LITERAL
grounded in the cited approved-design rows (P3 U-table / ten-case
matrix / section 3.7 grammar / section 3.8 attestation rules; Q3-B4
section 4.1; the Q3-C-D1 matrix rows; the frozen S2-A tier matrix;
the R1 stage semantics). The committed `fixtures.py` imports NO
research module (stronger than the section 4.6(a) allowlist) - the
evidence documents are sealed JSON literals recorded through the
frozen constructors / codec at authoring time (constructor-is-
validator; the untracked authoring pass + its contract re-reading
probes are recorded in the challenge log and are NOT committed). The
C1-FU2 F-9/F-10 prohibition is honored: the C1 suite's
`_expected_from_decision` / `_payload_record` helpers were NOT reused
as expected-label sources (only the document assembly chain); no FU4
/ R1 / model output was read as an answer key.

**The C2-F findings (ten HELD cases - NOT bent, NOT omitted).**
Contract conflicts between valid approved cases and the C1 loader /
recorded-source ground, recorded case-by-case in the challenge log +
each case's rationale, and pinned exactly by the C2 suite: C2-F1
(A-DELE U1/U3/U8 non-bundle PROVEN rows vs the loader's unscoped
PROVEN coherence rule - the frozen non-bundle audit fields are
exactly None); C2-F2a (D3-ii content-identical channels: the design's
PRESENTATION_GATE stage vs the observable CORPUS_INTEGRITY case-
document mismatch - the documented P5 R-5 bound); C2-F2b (D16-iii the
FU3-token presentation is an execution-level refusal with no
sealed-document observation); C2-F3 (A1-ii: no committed recorded
source publishes a bundle clause + versioned marker); C2-F5 (D11-ii:
the recorded Micron catalog grounds the exact-identifier shape, not
the attested clauses); C2-F6 (B6-ii/iii + C6: the required recorded
extraction result cannot be sealed with a DERIVED outcome under the
basis-coherence rule - authored with the documented lighter shape +
the gap recorded). 86 cases are review-ready (load under the family
loader with the two-identity review fields filled - the C2 suite's
dry-run proves it case-by-case); the 7 loader-held cases fail the
loader for the recorded reason; the 3 evidence-held cases load with
the gap recorded.

**Deliverables (design section 9.4 file set, draft-state).** (1)
`fixtures.py` populated (the DRAFT population, byte-pinned by the C2
suite). (2) `evaluation/fu4_bundle_authority_qualification/`:
`README.md` (the family statement + the draft state of record),
`policy/qualification_policy_draft_1.json` (the family DRAFT policy -
the design section 7.2 threshold vocabulary, `status: DRAFT`,
`approved: false`; the semantic family's DRAFT policy untouched and
uncopied), `challenge_log.md` (the author pass per case + the C2-F
findings + the agreements / disagreements / corrections log + the
gate status), `reviewer_handoff.md` (the precise per-case worklist
for the independent reviewer + the tester minimum (>= 20% incl. ALL
37 D rows) + the C2-F adjudications + the exact seal procedure).
(3) `corpus_v1.json` / `manifest_v1.json`: **ABSENT by design at this
endpoint** (the seal gate). (4) `sources/`: ABSENT (zero REAL_MARKET
cases). (5) The NEW C2 governance suite
`tests/evaluation/bundle_authority/test_q3c_c2_label_governance.py`
(200 nodes). (6) The recorded in-place corrections of FIVE C1 nodes
whose phase-state pins the C2 endpoint legitimately moves (precedent:
R2-FU1 / C1-FU2; intent preserved or strengthened, no rename, no
weakening): `test_zero_case_corpus_builds_seals_loads_and_regenerates`
(the 0-case builder property now over the EXPLICIT empty case set -
the declared set is the 96-case DRAFT population),
`test_cli_corpus_build_writes_the_seal` (the CLI corpus-build over
the DRAFT population must FAIL CLOSED - a seal command that wrote
artifacts over an unreviewed population would be a false seal),
`test_cli_corpus_digest_and_manifest_verify` +
`test_cli_corpus_digest_refuses_tampered_seal` (the round trip over
the explicit 0-case seal - the CLI build path is fail-closed at this
endpoint), and `test_no_corpus_artifact_is_committed_at_c1` (the
family directory may now exist with the non-seal governance
artifacts; the SEALED corpus / manifest must be absent - tightened to
pin "no false seal").

**Tests / validation (exact).** 200 NEW C2 nodes (matrix coverage +
row minimums; the track A/B populations + overlap; the evidence-kind /
category / vocabulary composition; the draft state + the closed seal
gate; the case-by-case review-readiness dry-run (89 loader-passes + 7
loader-holds pinned exactly); the label governance (the fixed
attestation, the anti-derivation scan, the author identity, the
provenance-row coherence); the challenge-log + handoff completeness;
the integrity pins (the fixtures source digest, the stale-digest /
modified-label / missing-row / forged-review adversarial gates, the
byte-stable build); the import prohibition (no research module in
`fixtures.py`); the historical preservation (the semantic family
artifacts + the 1.2.0 seal + the C1 package files + the C0 module
pins + the family governance artifacts); the DRAFT-only policy
state). The C1 suite keeps 250 nodes (the five recorded corrections
in place; no rename / skip / xfail / deselect). Targeted batch: C1
250 + C2 200 + C0 2 + FU4 217 + R1 38 + R2 35 = 742 passed, exit 0.
Boundary guards (research / web / providers / evaluation): 595
passed, exit 0. FULL SUITE over the 8043 collection (four recorded
attempts): run 2 - 1 failed (`tests/domain/
test_domain_boundaries.py::test_domain_imports_without_django_network_
or_llm_dependencies` - fixed allowlist member; the documented load-
sensitive clean-interpreter subprocess guard class, BEFORE any
project code; re-passed isolated); run 3 - 2 failed (the same
allowlist member + `tests/evaluation/
test_evaluation_boundaries.py::test_loading_the_corpus_imports_no_
framework_or_provider` - the documented WinError-6 pair; re-passed
isolated); run 4 - exit 0 (8043 executed; the environment dropped the
terminal summary line - the junit-less capture); **run 5 FULL GREEN:
8043 executed (8082 junit test cases incl. the 39 subtests), 0
failed, 0 errors, 0 skipped, PYTEST_EXIT=0** (evidence
`tmp_c2_full_run5.txt` + `tmp_c2_full_junit2.xml`). Collection delta:
7843 -> 8043 (**+200**, all in the NEW C2 suite; **0 removed / 0
renamed**; no other file changed its node count). `manage.py check`:
0 issues. `makemigrations --check --dry-run`: No changes detected.
The fixed eleven-node Windows flake allowlist UNCHANGED.

**Invariance.** No frozen authority implementation change (the C0-
pinned FU4 module + R1 adapter + the C1-pinned family package files
byte-verified by the C2 suite); no production integration; no model
capture or model call (zero-live by construction); no live network
retrieval; no real-market case acquisition; no Track A or B
evaluation (the evaluator does not exist - the family package surface
is pinned to the C1 file set); no policy approval (the family policy
is DRAFT only); no qualification marker change; no pricing change; no
database migration; no C3/E1/E2/P1/Q1/W1 work. The historical
semantic corpus / manifests / DRAFT policy are byte-pinned by both
suites. The unrelated worktree artifacts are preserved. **C2 grants
NO qualification at this endpoint**: the corpus is NOT sealed, no
Bundle authority case is independently qualified, the FU4 program
state of record remains UNAPPROVED / NOT EXECUTED, and the next
action is the genuine two-identity independent review per
`reviewer_handoff.md` (ChatGPT independently reviews the committed
draft, the labels, this handoff, and the tests before the seal - the
seal is a C2-completion step under that review, or a recorded
correction phase if the review finds a label defect).


### 26.45 SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU1: Adjudication-Driven
Design Revision (the HELD C2 cases resolved in the design of record)

**Context and status.** Bounded DESIGN-CORRECTION phase on the
Q3-C-C2 endpoint (starting SHA
`df91e4908dc538b6cad5ea7a218f32100e441ecd`; baseline collection
**8043, re-verified this session**), revising the approved Q3-C-D1
design of record in place
(`docs/PRODUCT_INTEL_Q3C_FU4_BUNDLE_AUTHORITY_QUALIFICATION_DESIGN.
md`) to resolve the ten HELD C2 cases per the independent C2-F1
adjudication (the challenge log section 4 findings, adjudicated case-
by-case). **DESIGN ONLY / PENDING CHATGPT REVIEW** - the revision
authorizes nothing; the bounded C1-FU3 + C2 corrective implementation
(design section 9.11) is PROPOSED, NOT YET AUTHORIZED; the v1.0.0
seal remains FINAL-HOLD. No production code, no corpus fixture, no
expected label, no test, no qualification policy, and no seal moved
in this revision; the adjudication report was NOT treated as
authority over the frozen contracts - every proposed correction was
independently verified against the cited evidence at the starting
SHA (the probes are recorded per finding in the STATUS entry + the
design revision record).

**The adjudicated corrections of record (design revision record +
the corrected locations).** (1) **C2-F1** (A-DELE U1/U3/U8 -
FA4-DELE-001..003): design section 4.4 - the Bundle-specific
quantity / composition coherence checks apply ONLY to Bundle-channel
cases; the non-Bundle delegated FU3 PROVEN expectations retain the
frozen P3 D11 audit-field semantics (the six Bundle-axis fields
EXACTLY null); the byte-identical delegation (P3 D9) is preserved.
(2) **C2-F2a** (D3-ii - FA4-ADV-006): design section 5.4 - the
content-identical-channel substitution stage is CORPUS_INTEGRITY
(the mismatch - the record's embedded original vs the case's
recorded extraction evidence - is observable only by the family
loader; the frozen P5 R-5 channel-granularity bound prevents the
derivation presentation gate from detecting it: over content-
identical channels the channel-content binding + all four gate steps
pass - verified: the labeled PRESENTATION_GATE expectation is
incoherent (the CASEDOC_EMBEDDED_RESULT_EQUALITY observation fires),
the self-consistent payload twin DECODES and REPLAYS cleanly, so the
(ii) variant is surface DERIVATION, no record twin); the separate
D3-i PRESENTATION_GATE case is preserved; the section 10 R-C1-10
mitigation is corrected to the adjudicated observation point.
(3) **C2-F2b** (D16-iii - FA4-ADV-034): design section 5.4 -
recorded as an E1-only adversarial-execution observation (over sound
sealed FU4 documents no constructor / codec / case-document
observation fires - verified, so no C2 refusal stage is coherent);
the v1.0.0 D16 corpus minimum is recorded as 2 (the explicit phase-
boundary correction); the FU3 contract-misuse assertion is
MANDATORY in E1 (design section 9.6 + the NEW stage semantics item
(v)); the frozen FU3 / FU4 token boundary is NOT weakened.
(4) **C2-F3** (A1-ii - FA4-PROV-002): design section 5.1 - the
current recorded fixture sources do NOT publish the required
complete Bundle composition (section 2.5 verified; the second
boundary past the identity-context defect is the span-grounding
refusal over the recorded target clause); the A1 recorded PROVEN-
shape variant is adjudicated C3-deferred: v1.0.0 A1 minimum 1 (the
SYNTHETIC case), the RECORDED_FIXTURE variant an additive 1.1.0
obligation over the C3-acquired recorded source (the P3 D19
independently evidenced publisher completeness preserved - recorded
evidence is never replaced with invented text). (5) **C2-F5**
(D11-ii - FA4-ADV-023): design section 5.4 - the recorded
identifier-family evidence (the one-character-different Micron 7500
catalog part numbers) is separated from the by-construction Bundle
composition evidence; the hybrid variant CANNOT be represented
truthfully by the existing schema (the span-grounding provenance
rule + the row's required U1 EXACT identity context - the recorded
context is U4_NO_MPN, no candidate identifier; both boundaries
verified); the re-authored case is SYNTHETIC (the truthful evidence
classification) with the EXACT U1 EXACT identity context (U1_
TITLE_MPN, equal non-empty normalized part numbers, TITLE_MPN_TOKEN,
NOT_REQUIRED); the Micron recorded catalog is NOT claimed to publish
Bundle compositions; the D11 material-contradiction authority
contract (P3 U17) + its 2-case adversarial coverage are retained; a
truthful RECORDED_FIXTURE D11 instantiation is a C3 / 1.1.0 additive
obligation (only over a recorded source that publishes both the U1
EXACT identity context's recorded form and the attested composition
clauses). (6) **C2-F6** (B6-ii / B6-iii / C6 - FA4-UNPR-011/012,
FA4-CONTR-011): design section 4.4 - the allowed state (candidate
composition record null, basis NONE, recorded extraction result
present, presented channel EXACTLY the frozen P2 mapping of that
result, expected authority independently derived from the frozen
contract - U0 UNPROVEN over the canonical UNAVAILABLE mapping) + the
new loader-visible case-document-integrity refusal over a recorded-
result / presented-channel mismatch; the existing EXTRACTION_
RESULT_V1 / RECORDED_CHANNEL / NONE negative contracts are
preserved. (7) **C1 identity-context defect** (G): design section
4.4 - the loader's identity-assessment decode allows the EMPTY
normalized candidate part number exactly where the frozen V2
constructor permits (U4_NO_MPN - "no candidate identifier exists";
symmetrically the empty normalized requested part number where the
frozen constructor permits, E1_NO_TARGET_MPN) - verified: the frozen
`IdentityStateAssessmentV2` accepts the empty string (type check
only) and the C1 loader refused it (the first boundary over both
held recorded-context cases); the frozen constructor + the round-
trip projection remain the final arbiter; no other identity
constraint is weakened; the frozen constructor is NOT modified.
(8) **W1-W9**: W1 the E1 adversarial re-execution asserts the exact
bounded refusal reason (the named observation over the loader-
observation stages - design sections 6.1 / 9.6); W2 the
qualification-ready gate enforces EVERY section 5.6 composition
floor on the ACTUAL seal population (design section 8.2 item 7 /
9.4); W3 held-set changes are explicitly adjudicated + monotonic
(the C2 suite pins the held set; release only via the recorded
adjudication + the verified correction - design section 8.2 item 6);
W4 the missing-review rejection reason is pinned (design section 8.2
item 7(2)); W5 preserved as a documented maintenance issue (no
immediate code change warranted at this endpoint; no threshold or
contract move; carried to the owning phase's maintenance scope); W6
the bounded vocabulary is projected over the seal population (design
section 5.6 / 8.2 item 7(3)); W7 FA4-CONTR-011 must accurately
instantiate its cue state - the frozen P2 over the current sealed
text is AMBIGUOUS_CUE (verified: the established pack-of-3
structured cue + the ambiguous count-only "bundle of 2" title cue),
NOT the rationale's claimed CONTRADICTED_CUES; the re-authored case
carries the genuine frozen CONTRADICTED_CUES instantiation
(verified: the title's established bundle-with-contents clause vs
the structured pack-of-N field; the mapped channel the canonical
UNAVAILABLE) or describes the exact cue state of the instantiation
it carries (design section 5.3 C6); W8 FA4-ADV-023's identity
context is corrected to the row's exact U1 EXACT shape (a U4_NO_MPN
context is NOT the row's shape - design section 5.4 D11); W9 the
DERIVED expected-axis / sealed-evidence coherence checks use frozen
contract data only - never implementation output (the design section
4.6 item 2(d) loader-coherence separation; structurally pinned by
the C1 import scan + sentinel no-execution probe).

**The revised v1.0.0 accounting of record (no threshold moved
silently).** Track A floor: 16 (A) + 25 (B) + 13 (C) + 36 (D) =
**90** (pre-revision 92 - the two explicit phase-boundary
corrections A1 2->1 and D16 3->2, each with its destination,
rationale, governing contract citation, and later acceptance gate).
Track B floor 21 (>=18 shared / >=3 B-only) - unchanged (both v1.0.0
removals are Track A cases; the A_B population is untouched). The
v1.0.0 seal population of record: **94 cases** (96 DRAFT minus
D16-iii (E1-only) and the A1 recorded variant (C3-deferred); the
D3-ii re-label + the D11-ii / B6-ii / B6-iii / C6 re-authorings are
pre-seal case corrections under the section 4.6 item 5 governance,
the case IDs stable) = 91 Track A (>= 90) + 3 B-only; Track B 24
(>= 21; 21 A_B-shared >= 18); 88 SYNTHETIC (93.6% >= 80%) + 6
RECORDED_FIXTURE (>= 5) + 0 REAL_MARKET; 5 categories (>= 4); every
bounded vocabulary member projected over the 94-case population
(the CORPUS_INTEGRITY stage by the D6-ii / D3-ii cases). Deferred /
moved obligations (each with destination, rationale, governing
citation, later gate): (1) the A1 recorded PROVEN-shape variant ->
the C3 acquisition + the additive 1.1.0 re-seal (P3 D19; the
section 7.6 distinctness requirements; the 1.1.0 re-seal
verification); (2) the D16-iii FU3-token contract-misuse refusal ->
the MANDATORY E1 adversarial-execution assertion (P3 section 5.4 /
D9; the section 9.6 acceptance; the M13 / G6 coverage note of the
E1 baseline report); (3) the D11 recorded-fixture exact-identifier +
attested-composition variant -> a C3 / 1.1.0 additive obligation IF
AND ONLY IF the recorded source publishes both the U1 EXACT identity
context's recorded form and the attested composition clauses (the
section 2.5 catalog publishes identifiers only - no case may claim
otherwise).

**Deliverables.** (1) The revised design of record (the revision
record + the corrected locations + the NEW section 9.11 proposed
bounded C1-FU3 + C2 corrective implementation scope + the NEW O-10).
(2) This STATUS entry. (3) This PLAN section + the AD-087 decision-
log row. No other file moved.

**Tests / validation (exact).** Before the edits: collection
**8043**; C1 + C2 governance batch **450 passed, 0 failed, exit 0**
(250 C1 + 200 C2); `manage.py check` 0 issues; `makemigrations
--check --dry-run` No changes detected. After the edits: the same
verifications re-run with IDENTICAL results (collection 8043
unchanged; the 450-node batch passed; the Django checks clean) and
the 23-file frozen-surface digest set (the frozen research modules,
the C1 family package, the C2 DRAFT population source, the C1 / C2
governance suites, the semantic-family corpus / manifests / policy,
the family governance artifacts) verified BYTE-IDENTICAL to the
starting SHA - no corpus or manifest seal artifact exists or was
created. No test deleted, renamed, skipped, xfailed, deselected, or
weakened.

**Invariance.** No production code, no corpus fixture, no expected
label, no test, no qualification policy, no seal, no prompt, no
authority flag, no pricing behavior, no database schema changed. No
model capture occurred (zero-live by construction - the verification
probes read the frozen contracts' stated behavior, never the
implementation's output as an answer key). No qualification is
claimed: the FU4 Bundle authority program state of record remains
UNAPPROVED / NOT EXECUTED, and the C2 state of record is DRAFT
ACCEPTED / FINAL HOLD. The unrelated worktree artifacts are
preserved. No restore / reset / checkout / stash / clean / amend /
rebase / force-push used.

**Next.** ChatGPT's review of this revision is the design gate. The
bounded C1-FU3 + C2 corrective implementation (design section 9.11 -
the proposed exact file set + acceptance) is **NOT YET AUTHORIZED**:
it starts only under its own explicit approval. The v1.0.0 seal
requires, in order: the C1-FU3 corrections, the recorded pre-seal
case corrections (the 94-case population), the genuine two-identity
independent review per `reviewer_handoff.md` (now over the
corrected rows), and the seal procedure of the handoff. C3 / E1 / E2
/ P1 / Q1 / W1 NOT STARTED.

### 26.46 SEMANTIC-AUTHORITY-V2-Q3-C-D1-FU2: Coverage Accounting
Consistency Correction

**Context and status.** Bounded DESIGN-CORRECTION phase on the
Q3-C-D1-FU1 endpoint (starting SHA
`34ca5edf056c68c1719ed470e832e9f956626c19`; baseline collection
**8043, re-verified this session**). The Q3-C-D1-FU1 revision
(AD-087 / section 26.45) corrected the operative v1.0.0 coverage
accounting throughout the design of record, but three stale
pre-revision `92` references remained in OPERATIVE (not
historical-labeled) positions. This correction moves them to the
adjudicated **≥90 Track A** v1.0.0 minimum. **DESIGN ONLY / PENDING
CHATGPT REVIEW** - the correction authorizes nothing; the bounded
C1-FU3 + C2 corrective implementation (design section 9.11) remains
PROPOSED, NOT YET AUTHORIZED; the v1.0.0 seal remains FINAL-HOLD. No
production code, no corpus fixture, no expected label, no test, no
qualification policy, and no seal moved in this correction.

**The corrected references (of record).** (1) Design section 9.4
scope line: `≥92 Track A / ≥21 Track B minimums` → `≥90 Track A /
≥21 Track B minimums` (the section 9.4 acceptance (1) already
referenced the corrected (Q3-C-D1-FU1) row minimums over the seal
population; the scope line now agrees with it). (2) + (3) The design
section 7.6 "why a small synthetic corpus cannot qualify a model"
bullet: `the 92-case floor` → `the 90-case floor`; `The 92-case
v1.0.0 floor` → `The 90-case v1.0.0 floor` (the adjacent section
7.6 "case diversity floors" bullet already carried the corrected 90
Track A / 21 Track B minimums). A short in-document note records the
correction in the design revision record. No adjudication was
re-opened, no acceptance criterion was re-derived, and no other
threshold, population, obligation, or deferred gate moved.

**Exhaustive reference audit (of record).** Every reference in the
design + the governance records to the adjudicated accounting
numbers was inspected: 92 / 90 Track A; 96 / 94 total draft / seal
cases; A1 minimum 2 versus 1; D16 minimum 3 versus 2; 37 versus 36 D
adversarial cases; the 48 matrix rows; the 21 / 18 / 3 Track B
floors; the evidence-kind and category floors. The operative
post-revision requirements are now uniformly: Track A floor 16 (A) +
25 (B) + 13 (C) + 36 (D) = 90 over 48 matrix rows (design section
5.6); A1 v1.0.0 minimum 1 (the C3-deferred destination labeled); D16
v1.0.0 minimum 2 (the pre-revision 3 labeled; the third obligation
is the MANDATORY E1 adversarial-execution assertion - design section
5 stage semantics (v) / section 9.6(2)); category D 36 (the
pre-revision 37 labeled); Track B 21 (≥18 A_B-shared / ≥3 B-only) -
unchanged; the v1.0.0 seal population 94 cases = 91 Track A (≥ 90) +
3 B-only; Track B 24 (≥ 21; 21 A_B-shared ≥ 18); 88 SYNTHETIC
(93.6% ≥ 80%) + 6 RECORDED_FIXTURE (≥ 5) + 0 REAL_MARKET; 5
categories (≥ 4); every bounded vocabulary member projected over the
94-case seal population (the W6 adjudication). Historical
pre-revision numbers are retained only in clearly labeled positions:
the design revision record (`pre-revision 92`, `17 + 25 + 13 + 37 =
92`, `A1 2→1`, `D16 3→2`, `17 → 16`, `37 → 36`, `96 DRAFT minus
...`); the C2 endpoint records (STATUS C2 entry + section 26.44 /
AD-086 - the committed 96-case DRAFT population, 93 Track A against
the then-floor 92, 88 SYNTHETIC (91.7%) + 8 RECORDED_FIXTURE, the
tester minimum over all 37 D rows - the DRAFT state of record,
byte-unchanged at this endpoint); and the original D1 records
(STATUS D1 entry + section 26.41 / AD-083 - `v1.0.0 floor 92 Track
A / 21 Track B` as originally specified). The family governance
artifacts (challenge_log.md / reviewer_handoff.md) still carry the
C2-endpoint numbers; they are inside the proposed C1-FU3 + C2
corrective implementation's scope (design section 9.11 file (5)) -
NOT inside this design-only correction.

**Arithmetic independently re-verified (this session).** 16 + 25 +
13 + 36 = 90 (the row minimums re-summed over the corrected section
5 matrix: A 1+2+1+1+2+1+2+2+4 = 16; B 2+2+1+1+3+3+2+2+2+3+1+1+2 =
25; C 2+1+1+2+3+1+1+2 = 13; D 3+1+3+2+2+2+2+2+2+2+2+1+2+3+2+2+2+1 =
36; 48 rows). 96 DRAFT − D16-iii (E1-only) − A1-ii (C3-deferred),
with the D11-ii re-authoring (RECORDED_FIXTURE → SYNTHETIC), = the
94-case seal population = 91 Track A + 3 B-only. 88 + 6 + 0 = 94;
88/94 = 93.6% ≥ 80%. Track B 24 = 21 A_B-shared + 3 B-only (≥ 21 /
18 / 3). 5 categories ≥ 4. Every floor holds with the recorded
margin; no arithmetic correction was required in the section 5.6 /
8.2 / 9.4 / 9.6 / 9.11 positions the Q3-C-D1-FU1 revision already
corrected.

**Deferred obligations (preserved, unchanged).** (1) The A1 recorded
PROVEN-shape variant → the C3 acquisition + the additive 1.1.0
re-seal (P3 D19; the section 7.6 distinctness requirements; the
1.1.0 re-seal verification). (2) The D16-iii FU3-token
contract-misuse refusal → the MANDATORY E1 adversarial-execution
assertion (P3 section 5.4 / D9; design section 9.6(2); the M13 / G6
coverage note of the E1 baseline report). (3) The D11 recorded-
fixture exact-identifier + attested-composition variant → the C3 /
1.1.0 additive obligation IF AND ONLY IF the recorded source
publishes both the U1 EXACT identity context's recorded form and the
attested composition clauses (the section 2.5 catalog publishes
identifiers only). No authority, pricing, or qualification
promotion.

**Deliverables.** (1) The consistency-corrected design of record.
(2) This STATUS entry. (3) This PLAN section + the AD-088
decision-log row. No other file moved.

**Tests / validation (exact).** Before the edits: collection
**8043** (183 files); C1 + C2 governance batch **450 passed, 0
failed, 0 errors, 0 skipped, exit 0** (250 C1 + 200 C2 -
junit-verified); `manage.py check` 0 issues; `makemigrations
--check --dry-run` No changes detected. After the edits: the same
four verifications re-run with IDENTICAL results (collection 8043
unchanged; the 450-node batch passed; the Django checks clean) and
the frozen-surface digest set (the frozen research modules, the C1
family package, the C2 DRAFT population source, the C1 / C2
governance suites, the semantic-family corpus / manifests / policy,
the family governance artifacts) verified BYTE-IDENTICAL to the
starting SHA. No test deleted, renamed, skipped, xfailed,
deselected, or weakened.

**Invariance.** No production code, no corpus fixture, no expected
label, no test, no qualification policy, no seal, no prompt, no
authority flag, no pricing behavior, no database schema changed. No
model call occurred (zero-live by construction). No qualification is
claimed: the FU4 Bundle authority program state of record remains
UNAPPROVED / NOT EXECUTED, and the C2 state of record is DRAFT
ACCEPTED / FINAL HOLD (unchanged). The unrelated worktree artifacts
are preserved. No restore / reset / checkout / stash / clean / amend
/ rebase / force-push used.

**Next.** ChatGPT's review of this correction is the design gate.
The bounded C1-FU3 + C2 corrective implementation (design section
9.11 - the proposed exact file set + acceptance) is **NOT YET
AUTHORIZED**: it starts only under its own explicit approval. The
v1.0.0 seal requires, in order: the C1-FU3 corrections, the recorded
pre-seal case corrections (the 94-case population), the genuine
two-identity independent review per `reviewer_handoff.md` (now over
the corrected rows), and the seal procedure of the handoff. C3 / E1
/ E2 / P1 / Q1 / W1 NOT STARTED.

### 26.47 SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU3 + C2 CORRECTIVE
IMPLEMENTATION

**Context and status.** Bounded CORRECTIVE implementation + pre-seal
corpus-correction phase on the Q3-C-D1-FU2 endpoint (starting SHA
`4f53538f34c588c6f2b5e66a237f40acae2b5995`; baseline collection
**8043, re-verified this session**), executing the approved design of
record **Q3-C-D1 §9.11 ONLY** (the proposed bounded C1-FU3 + C2
corrective scope, ratified at the Q3-C-D1-FU2 design gate).
**IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW** - the C2 state of
record is DRAFT ACCEPTED / FINAL HOLD (unchanged); no independent
reviewer signoff yet; no corpus_v1.json / manifest_v1.json seal; no
evaluation, no model capture / call, no policy, no authority or
pricing promotion; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED. The final
diff is confined to the eight authorized files (the family validator,
the family authoring source, the two governance test suites, the two
family governance artifacts, the STATUS / PLAN records) - no other
tracked file moved.

**The C1-FU3 validator corrections (design §9.11 file (1)).** (a) C2-F1
- the §4.4 PROVEN coherence checks SCOPED to Bundle-channel cases
(the presented channel names the frozen BUNDLE form - the P3 D6
conjunction): the non-Bundle delegated FU3 PROVEN expectations retain
the frozen P3 D11 exactly-null Bundle-axis semantics (a non-Bundle
PROVEN carrying a non-null Bundle axis is refused with the named
misstated-delegation reason; the byte-identical delegation P3 D9 is
preserved; a malformed channel document is form-undeterminable - its
defect is the phase-2 channel decode's). (b) The identity-context
defect - the normalized part-number fields decode as EMPTY exactly
where the frozen `IdentityStateAssessmentV2` constructor permits
(U4_NO_MPN candidate; symmetrically E1_NO_TARGET_MPN requested - type
check only); the frozen constructor + the round-trip projection remain
the arbiter; no other identity constraint weakened; the frozen
constructor NOT modified. (c) C2-F6 - the allowed NONE-basis
recorded-extraction-result state (record null + basis NONE + the
recorded result present + the presented channel EXACTLY the frozen P2
mapping of that result) + the NEW named case-document-integrity
refusal `CASEDOC_RECORDED_RESULT_CHANNEL_MAPPING` (L_CASE_DOCUMENT -
the CORPUS_INTEGRITY observation) over the recorded-result /
presented-channel mismatch (the loader is the only surface that sees
both documents); the existing EXTRACTION_RESULT_V1 / RECORDED_CHANNEL
/ NONE negative contracts PRESERVED. (d) W9 - the coherence-
separation statement named in the module contract (the checks use
frozen contract data + constructors ONLY - never the FU4 derivation,
the R1 replay, or any model output; structurally pinned by the import
scan + the sentinel no-execution probe, re-asserted over the allowed
recorded-result load).

**The pre-seal population corrections (design §9.11 file (3); the §4.6
item 5 governance - the case IDs stable; no other expected label
moved; no fabricated completeness / provenance statement).** FA4-
ADV-006 (D3-ii / C2-F2a) - the stage PRESENTATION_GATE →
CORPUS_INTEGRITY (error_type null) + surface BOTH → DERIVATION +
replay NOT_APPLICABLE + the self-consistent record twin removed (the
P5 R-5 bound: the presentation gate CANNOT detect the substitution;
the loader-only observation is CASEDOC_EMBEDDED_RESULT_EQUALITY; the
evidence documents byte-unchanged; D3-i preserved). FA4-ADV-023
(D11-ii / C2-F5 / W8) - re-authored RECORDED_FIXTURE → SYNTHETIC with
the row's EXACT U1 EXACT identity context (U1_TITLE_MPN, equal non-
empty normalized part numbers over the recorded identifier family's
own part-number shape, TITLE_MPN_TOKEN, NOT_REQUIRED) + by-
construction attested compositions (materially different) - the
recorded Micron catalog documented as identifier-shape CONTEXT only
(path + digest; NOT claimed to publish Bundle compositions); the D11
2-case adversarial coverage retained. FA4-UNPR-011 / 012 (B6-ii / iii
/ C2-F6) - re-authored over the allowed recorded-extraction-result
state with the GENUINE frozen P2 results over the sealed texts
(AMBIGUOUS_CUE BUNDLE_WITHOUT_CONTENTS count-only / bare-bundle); the
presented channel exactly the frozen P2 mapping (the canonical
UNAVAILABLE); expectations UNCHANGED (U0 UNPROVEN). FA4-CONTR-011
(C6 / C2-F6 / W7) - re-authored with the GENUINE CONTRADICTED_CUES
instantiation (the title's established bundle-with-contents clause vs
the structured pack-of-N field - verified over the frozen P2 cue
table; the pre-correction text was an AMBIGUOUS_CUE shape whose
rationale claimed the state it did not carry); the recorded V2 case +
scripted identity re-recorded over the corrected text; expectation
UNCHANGED (U0 UNPROVEN - the CF-1 documented-conflict row, O-3). FA4-
ADV-034 (D16-iii / C2-F2b) - REMOVED (case ID retired; the v1.0.0 D16
minimum recorded as 2 - the explicit phase-boundary correction); the
MANDATORY E1 adversarial-execution assertion preserved (design §9.6;
the M13 / G6 coverage note); the frozen FU3 / FU4 token boundary NOT
weakened. FA4-PROV-002 (A1-ii / C2-F3) - REMOVED (case ID retired;
the v1.0.0 A1 minimum recorded as 1 - the explicit phase-boundary
correction); the C3 / additive 1.1.0 obligation preserved (P3 D19;
the §7.6 distinctness requirements; the 1.1.0 re-seal verification).

**The corrected coverage of record (verified over the 94-case
population).** 94 DRAFT cases (96 − the two removals); 91 Track A
(≥ 90 - the corrected floor 16 + 25 + 13 + 36 over the 48 rows at
their corrected minimums, A1 1 / D16 2); 24 Track B (≥ 21; 21 A_B-
shared ≥ 18; 3 B-only); 88 SYNTHETIC (93.6% ≥ 80%) + 6
RECORDED_FIXTURE (≥ 5) + 0 REAL_MARKET; 5 categories (≥ 4); every
bounded vocabulary member projected (states ×5, axes ×5, stages ×5 -
CORPUS_INTEGRITY by D6-ii / D3-ii, bases incl. NONE, attestation
sides + states). The seven loader-held releases verified case-by-case
(the C2 suite pins the exact corrected behavior over each); all 94
load under the corrected loader with the test-local reviewer fill
(decoder fixture only - every label remains DRAFT, reviewer null).

**The governance-test strengthening (the 8043 original nodes
preserved; 0 / 0 / 0 skips; no allowlist replaces a failure).** C1
250 → 276 (+26 NEW, `TestC1FU3Corrections` - the non-Bundle PROVEN
exactly-null loads (every non-Bundle form) / forged non-null axis
refused (the W1 exact reason); the Bundle branch NOT weakened; the
U4_NO_MPN full-case decode + the E1_NO_TARGET_MPN decode-level decode
+ the type-validation preservation; the allowed recorded-result state
load (matching mapping) / refusal (mismatching - strict, sealed-raw
CORPUS_INTEGRITY, and the W1 incoherent-gate-label exact reason); the
preserved negative contracts; the W1 stage-coherence exact-reason
pins; the W9 no-implementation-oracle boundary) + ONE recorded
comment-only in-place correction (the 0-case demonstration's
population note). C2 200 → 210: 13 recorded in-place node-ID moves
(each intent preserved or strengthened - `test_row_minimum [A1-2]` →
`[A1-1]`; `[D16-3]` → `[D16-2]` (sum 92 → 90); the Track A floor
node 92 → 90 (renamed); the 7 `test_held_case_fails_the_loader` →
`test_released_held_case_behavior_is_pinned` (same parameter IDs);
the 3 `test_held_evidence_case_loads_with_the_gap_recorded` →
`test_released_evidence_case_carries_the_genuine_recorded_result`
(same parameter IDs; STRENGTHENED - the genuine cue state + the
frozen-mapping equality pinned); the fixtures / corpus.py /
challenge-log / handoff digest pins RE-RECORDED (the pin's own stated
contract); the tester-scope D-row count 37 → 36 + the E1 obligation
named) + 23 NEW (the 5 released cases join the review-fill dry-run →
the 94-case loader-pass expectation; the adjudication identity +
instant record; the W2 gate pass over the ACTUAL 94-case seal
population (every §5.6 floor enforced on the seal population - the
gate strengthened); the W4 pinned missing-review reason; the below-
Track-A-floor + below-evidence-kind-floor adversarial gate
demonstrations).

**The re-pinned digests of record.** `corpus.py` →
`aa09d2a58d6f71cc2a4b201155e6c859d1e34fc6552bde55e4131f95a40f157d`;
`fixtures.py` (working tree) →
`d1ded1246d27febfc802e465e7b61d7314bff35d41f971b910103b55c59410a7`;
`challenge_log.md` →
`8fce4e052f6d5d7a13bfdb46109eac461ab23e81ad7c667a07ea6adf9b3458b3`;
`reviewer_handoff.md` →
`dfdef84ab144ae4900b214d25dc7093cec5ad934f6a8468dc7c117933b12b8fb`.
`cli.py` / `__init__.py` / the family README / the DRAFT policy
UNCHANGED (byte-identical to the C1 / C2 pins).

**Tests / validation (exact).** Before: collection 8043 (node-level
list of record); C1 + C2 batch 450 passed (250 + 200, junit-
verified), exit 0; Django checks clean. After: (1) full collection
node-by-node - **8043 → 8079 (+36; 0 removed / 0 renamed outside the
13 recorded in-place node-ID moves)**; (2) C1 + C2 governance suites
- **486 passed, 0 failed / 0 errors / 0 skipped, exit 0** (276 + 210,
junit-verified); (3) FU4 / R1 / R2 + frozen research + firewall + C0
regressions - batch 1 **492 passed exit 0**; batch 2 (the complete
semantic_v2 firewall suite + the frozen semantic research
regressions + the C0 pins) **1110 passed exit 0**; (4) FULL pytest
suite - **8079 passed + 39 subtests passed, 0 failed / 0 errors / 0
skipped, exit 0 (392.53s, junit 8118 test cases; the documented
subprocess-guard flake class did not occur - no retries needed)**;
(5) `manage.py check` 0 issues (0 silenced); (6) `makemigrations
--check --dry-run` No changes detected.

**Invariance.** No frozen research code (the C0-pinned modules + the
semantic family's frozen surface byte-verified by the re-run pin
suites); no pricing behavior; no production integration; no prompt;
no authority flag; no migration; no model call (zero-live by
construction - the re-authoring probes record sealed evidence
documents over the frozen chain and are NOT expected-label sources -
the expectations of the released cases are unchanged except the D3-ii
stage / surface re-label the adjudication names); no seal artifact
created (the family directory carries exactly the non-seal governance
artifacts - pinned); the DRAFT family policy unchanged; the unrelated
worktree artifacts preserved; no restore / reset / checkout / stash /
clean / amend / rebase / force-push used.

**Deliverables.** (1) The C1-FU3 corrected validator. (2) The
corrected 94-case DRAFT population (still DRAFT - the seal completes
only under the genuine two-identity review per the handoff, now over
the corrected rows). (3) The recorded adjudication + held-set release
(W3) + the re-pinned governance artifacts. (4) The strengthened
qualification-ready gate (W2 / W4 / W6). (5) This STATUS entry. (6)
This PLAN section + the AD-089 decision-log row.

**Next.** ChatGPT's independent review of the committed GitHub diff,
changed tests, actual case evidence, and acceptance results decides
whether the corrective endpoint stands. The v1.0.0 seal requires, in
order: the genuine two-identity independent review per
`reviewer_handoff.md` (over the corrected rows - the eight corrected
rows flagged CORRECTED-VERIFY; the tester minimum ≥20% incl. ALL 36 D
rows) + the seal procedure of the handoff. C3 / E1 / E2 / P1 / Q1 /
W1 NOT STARTED.

### 26.48 SEMANTIC-AUTHORITY-V2-Q3-C-C2-R1-FU1: Pre-Seal Label and
Provenance Corrections

**Context and status.** Bounded CORRECTIVE implementation phase on
the approved Q3-C-C1-FU3 + C2 corrective endpoint (starting SHA
`b85261924bc4827636ae3c3f54b01c7674d697b4`; baseline collection
**8079, re-verified this session**) resolving the THREE pre-seal
blockers identified by the independent C2-R1 label review of record
(the untracked session review ledger, reviewer identity
`Q3-C-C2-R1.INDEPENDENT-LABEL-REVIEWER`, over the starting SHA - 92
of the 94 cases AGREE (9 with recorded non-label notes), 2
CHALLENGE + 1 provenance FINDING). **IMPLEMENTED / PENDING CHATGPT
INDEPENDENT APPROVAL OF THE CORRECTIVE DIFF** - the C2 state of
record is DRAFT ACCEPTED / FINAL HOLD (unchanged); the corpus is NOT
signed, sealed, or qualified; NO independent reviewer signoff yet;
the CH-1 / CH-2 challenges + the F-R1 finding remain OPEN for the
independent reviewer's re-verification (the corrective implementer
does NOT mark them independently resolved on the reviewer's behalf);
no corpus_v1.json / manifest_v1.json seal; no evaluation, no model
capture / call, no policy, no authority or pricing promotion; C3 /
E1 / E2 / P1 / Q1 / W1 NOT STARTED. The final diff is confined to
the six authorized files (the family authoring source, the C2
governance test suite, the two family governance artifacts, the
STATUS / PLAN records) - no other tracked file moved.

**The three corrections (the §4.6 item 5 governance; the case IDs
stable; no other expected label moved; no frozen contract changed to
match an authored label; no publisher completeness statement or
source provenance fabricated).** (1) **CH-1 (MAJOR - FA4-ADV-024 /
D12).** The authored `expected.tier = EXCLUDED_LOW_CONFIDENCE` was
the frozen S2-A matrix BASE over the sealed scripted context
(NO_MATCH + HIGH + STRONG + conflict_classes [CAPACITY]).
Independently re-derived at the correction from the frozen S2-A
contract DATA: the `SEMANTIC_OUTCOME_TIER_MATRIX` base over NO_MATCH
+ HIGH + STRONG is EXCLUDED_LOW_CONFIDENCE; CAPACITY is a frozen
`ALWAYS_HARD_CONFLICT_CLASSES` member; the frozen hard-conflict
supersession (always last inside the AI path, per the contract's
documented precedence) sets the tier HARD_CONFLICT with fired rule
HARD_CONFLICT_SUPERSEDES. The case's OWN sealed payload derived
section records exactly that (authority_tier HARD_CONFLICT; fired
[HARD_CONFLICT_SUPERSEDES, SEMANTIC_OUTCOME_MATRIX]) - the author's
recorded snapshot contradicted the author's expected block. The
correction: `expected.tier -> HARD_CONFLICT` + the label annotation
(grounding citation + rationale) stating the supersession; all
other expected fields PRESERVED (unit PROVEN_EQUIVALENT, axis
BOTH_UNPUBLISHED, states ESTABLISHED/ESTABLISHED, T-AGREE, ceiling
null, pricing false, refusal null, REPLAY_PASS; HARD_CONFLICT is
outside the frozen `PRICING_ELIGIBLE_TIERS`, so the pricing
consequence stands). The frozen derivation was NOT changed to match
the authored label. (2) **CH-2 (LOW - FA4-UNPR-022 / B11).** The
authored `expected.textual_relation = T-DIFF-UNESTABLISHED`
misstated the frozen P3 versioned grammar. Independently verified at
the correction over the sealed clause bytes: the candidate clause
'2x RAM + 1x CPU, as listed' FULLY parses ('as listed' is a valid
item token - alphanumerics with an internal single space, the same
class as the worked-example 'power cables') into the canonical
multiset ((2,'ram'),(1,'cpu'),(1,'as listed')); the target clause
'2x RAM + 1x CPU' fully parses into ((2,'ram'),(1,'cpu')); the
multisets DIFFER; the sealed target attestation's clause_digest
verifies over exactly the target clause bytes. The frozen axis over
two fully-parsed clauses with differing multisets is T-DIFF-
MATERIAL (T-DIFF-UNESTABLISHED is reserved for a side that does not
fully parse - the D7 safe direction). The grammar WAS verified to
support the reviewer's interpretation, so the correction was made
(the STOP condition - report the conflict and do not force the
reviewer's proposed answer - did not trigger): `expected.
textual_relation -> T-DIFF-MATERIAL` + the rationale sentence; the
UNPROVEN unit and its governing missing-completeness rationale
PRESERVED (U15 - the candidate is completeness-unknown; a material
difference never contradicts over a completeness-unknown clause).
(3) **F-R1 (MEDIUM - FA4-DELE-005 / B-DELE, provenance).** The
sealed source blocks + the recorded V2 case carried
`source_url: https://www.directd.com/product/BCM957608-P2200GQF00`
- a URL the evidence does NOT support. Traced at the correction:
the cited archive (`tests/fixtures/pages/
directmacro_bcm957608_p2200gqf00_search.html`, the declared digest
66ce02d7... verified over the committed file) records in its own
4D-PRE evidence line `source:
https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00`
(the page is the DirectMacro search-results page for the MPN); the
original 4D-A acquisition record pins the DirectMacro locator target
for the MPN as exactly that URL and forbids a fabricated product
slug (the archive was committed by the 4D-A phase); the pages README
records the 4D-PRE / 4D-A evidence over the site-owned search
mechanism. The unsupported URL appears in the repository only in an
unvalidated P2 test constant (named DIRECTMACRO_URL, itself an
inconsistency - a directd.com product-slug URL under a DirectMacro
name, asserted by no test against the document content) and nowhere
in any archive or 3A / 4D-A recording. A trustworthy URL WAS
established from the committed recording evidence, so the
unresolved-provenance STOP condition did not trigger: the three
sealed URL locations (source.candidate.source_url, source.target.
source_url, recorded_case.v2_case_document.candidate.source_url)
corrected to the archive-recorded URL - NO URL invented; the C1
provenance-binding invariant (the recorded V2 case's candidate
source URL exactly equal to the sealed candidate block's) preserved
by the consistent correction; the expected label UNAFFECTED (the
URL is not a channel / derivation field).

**The regression pins + the re-pinned digests (the pin's own stated
contract: a pin move is a recorded re-pin event, never a silent
one).** Three NEW C2 regression nodes (the C2 governance suite's
`TestPreSealCorrections` - each fails if the pre-correction value
returns; mutation-verified at the correction: restoring the
pre-correction tier / relationship / URL each trips its pin):
`test_fa4_adv_024_expected_tier_is_the_hard_conflict_supersession`
(the frozen contract-data re-derivation + the sealed payload
snapshot agreement + the preserved axes); `test_fa4_unpr_022_
textual_relation_is_the_frozen_grammar_multiset_difference` (the
frozen grammar re-run over the sealed clause bytes + the preserved
UNPROVEN unit + the clause-digest cross-check); `test_fa4_dele_005_
source_url_is_the_archive_recorded_url` (the archive digest
verification + the 4D-PRE source-line grounding + the three sealed
locations + the C1 binding + the unsupported-URL absence). Re-
pinned: `fixtures.py` (working tree) `d1ded124...` ->
`d1120de7d995e331a8b3cd4da0f4b071f5d5bacf94daf4f8d85aceffcf094dd5`
(the three corrected rows + their label annotations over the
otherwise byte-unchanged 94-case DRAFT population); `challenge_log.
md` `8fce4e05...` -> `6aae3d9222dd48248b4257715ea776d1f897e4c11fcec27ff772c97af1112e63`
(the section 1 correction-of-record paragraph + the section 6 rows
20 / 21 / 22 + the three per-case status cells); `reviewer_handoff.
md` `dfdef84a...` -> `940fa84fb3c1b87fb13f796c28e1bbec0006ebb69617316b46337131709dd183`
(the section 4.1 re-verification worklist). UNCHANGED (byte-
identical to the C1-FU3 / C2 pins): `corpus.py`, `cli.py`,
`__init__.py`, the family README, the DRAFT policy.

**Tests / validation.** Collection 8079 -> 8082 (+3 = the three NEW
regression nodes; 0 removed / 0 renamed; 0 / 0 / 0 skips). C1 + C2
governance suites 486 -> 489 passed (276 C1 + 213 C2), 0 failed / 0
errors / 0 skipped, exit 0 (junit-verified). The frozen S2-A / P3 /
FU4 / R1 / sales-unit / replay / C0-pin research regressions + the
semantic_v2 firewall suite re-run with identical results to the
starting baseline (the pin suites byte-verify the frozen surface).
FULL pytest suite over the 8082 collection: one run, exit 0 (the
documented load-sensitive clean-interpreter subprocess guard flake
class - the fixed eleven-node allowlist - reported separately). The
documented flake allowlist NOT expanded. `python manage.py check`
0 issues; `python manage.py makemigrations --check --dry-run` No
changes detected.

**Invariance.** No frozen authority / evidence contract changed -
the frozen S2-A tier derivation, the frozen P3 versioned grammar, the
C1 provenance binding, and the R1 replay contract are all byte-
pinned inputs (the re-run pin suites verify); no corpus label
outside the three recorded corrections moved; no publisher
completeness statement or source provenance fabricated; no test
deleted / renamed / skipped / xfailed / deselected / weakened;
no model capture or model call (zero-live by construction); no seal
artifact exists or was created; the DRAFT family policy unchanged;
the unrelated worktree artifacts + the untracked review ledger
preserved; no restore / reset / checkout / stash / clean / amend /
rebase / force-push used. C2 grants NO qualification at this
endpoint: the FU4 Bundle authority program state of record remains
UNAPPROVED / NOT EXECUTED, and the C2 state of record is DRAFT
ACCEPTED / FINAL HOLD (unchanged).

**Deliverables.** (1) The three corrected rows of record (the case
IDs stable; the labels still DRAFT). (2) The three NEW regression
nodes + the re-pinned governance artifacts. (3) The challenge log
correction record (section 6 rows 20 / 21 / 22 + the section 1
paragraph + the three per-case status cells) + the reviewer handoff
section 4.1 re-verification worklist (the original reviewer report
+ its two challenges preserved). (4) This STATUS entry. (5) This
PLAN section + the AD-090 decision-log row.

**Next.** ChatGPT reviews the actual corrective diff + the test
evidence (the independent approval of the corrections). The
independent reviewer then re-verifies the three corrections under
the reviewer's identity + instant (challenge log section 6 - the
challenges are NOT marked resolved until then). The v1.0.0 seal
requires, in order: the genuine two-identity independent review per
`reviewer_handoff.md` (NOW OVER THE CORRECTED ROWS - the three
pre-seal-corrected rows are flagged for re-verification; the tester
minimum ≥20% incl. ALL 36 D rows) + the seal procedure of the
handoff. Do not start C3 / E1 / E2 / P1 / Q1 / W1.

### 26.49 SEMANTIC-AUTHORITY-V2-Q3-C-C1-FU4 + C2-FU2: F-R6 / F-R2
Corrective Implementation

**Context and status.** Bounded CORRECTIVE implementation phase on
the approved Q3-C-D1-FU3 + D1-FU3-FU1 design endpoint (starting SHA
`b85261924bc4827636ae3c3f54b01c7674d697b4`; baseline collection
**8082, re-verified this session** (183 files)), executing the
ChatGPT-APPROVED F-R6 architecture correction + F-R2 documentary
correction of design section 9.12 ONLY (Option B with the two-
contract E1 observation model; no frozen research contract changes;
no relaxation of G4 / W1 / M6 / pricing authority / test
preservation). **IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW**
- the C2 state of record is DRAFT ACCEPTED / FINAL HOLD (unchanged);
the corpus is NOT signed, sealed, or qualified; NO independent
reviewer signoff yet; the F-R6 finding + the F-R2 finding remain
OPEN for the independent reviewer's re-verification (the corrective
implementer does NOT mark them independently resolved on the
reviewer's behalf); no corpus_v1.json / manifest_v1.json; no
evaluation, no model capture / call, no policy, no authority or
pricing promotion; C3 / E1 / E2 / P1 / Q1 / W1 NOT STARTED. The
final diff is confined to the eight authorized files (the family
loader, the C1 governance test suite, the family authoring source,
the C2 governance test suite, the two family governance artifacts,
the STATUS / PLAN records) - no other tracked file moved. The
approved Q3-C-D1 design file is an INPUT, not an edit target.

**F-R6 (the D6-i stage re-attribution + the two-contract E1
observation model).** The F-R6 BLOCKER of the independent Q3-C-C2-T1
adversarial tester record of record (the three-way inconsistency:
the approved D6(i) row's stage attribution (CONSTRUCTION) × the
design's own E1 execution clauses (the W1 exact-reason
adjudication) × the actual observation point over the sealed FA4-
ADV-012 documents) was adjudicated by the approved Q3-C-D1-FU3
revision record (Option B - the stage re-attribution per the C2-F2a
precedent: over the sealed FA4-ADV-012 documents every frozen
constructor / codec / presentation-gate step passes, the frozen
derivation COMPLETES over the reconstructed self-consistent typed
inputs, and the family loader's named cross-document observation
`SOURCE_EXTRACTION_INPUT_DIGEST` - the case's recorded extraction
input document vs the embedded result's `input_digest` binding - is
the first and only non-corroborative observation point, the stage-
semantics (iv) class). Executed: (1) `corpus.py` - the observation
re-classified CONSTRUCTOR → CASE_DOCUMENT (the check's comparison +
bounded reason text UNCHANGED; the module docstring's sealed-raw
defect scope states the D6-i binding under CORPUS_INTEGRITY); the
EXISTING stage-coherence rule now accepts CORPUS_INTEGRITY /
error_type null over the D6-i shape, rejects the obsolete
CONSTRUCTION / CONSTRUCTOR attribution (the pinned incoherent-label
reason), preserves every genuine frozen-constructor / codec /
presentation-gate / replay refusal unchanged (D4 / D8 / D14 / D15 /
D17-i + the record-surface twins - the construction-stage
requirement is NOT re-interpreted for the unrelated cases), and
does not turn malformed evidence into a successful DERIVED case (a
structural failure stays a bounded schema error - never an
observation). (2) `corpus.py` - the family-owned READ-ONLY
observation interface (Contract B; design §9.12(1b)): the bounded
public record types (`CorpusIntegrityObservation` - the fired
check / layer / reason triple over the closed check family + the
five bounded layers `OBSERVATION_LAYERS`; `CorpusIntegrityObservationRecord` - the
complete fired-observation sequence in deterministic firing order,
never truncated / deduplicated / prioritized) +
`observe_corpus_case_integrity(case_document)` (the strict
structural decode - malformed input fails closed through a bounded
schema error; the typed decode over the REAL frozen constructors +
the family cross-document checks, ALL in the loader's own
observation-collection mode - the ACTUAL `_run_family_checks()`
logic reused, the security checks NOT duplicated in a second
implementation) + the pure `observation_stages(record, surface)`
mapping (the exact inverse of the sealed-raw scoping rule's corpus-
surface acceptance set, computed from the record's layers + the
sealed surface, NEVER from the label: CASE_DOCUMENT / CASE_
DOCUMENT_MIRROR → CORPUS_INTEGRITY; CONSTRUCTOR / CODEC / CASE_
DOCUMENT_MIRROR → CONSTRUCTION under the existing case-document
exclusion rule; CODEC → CODEC_DECODE for RECORD / BOTH surfaces
under the same rule; GATE-only observations never determine a
stage; the empty set - no corpus-surface observation - is the
explicit bypass-to-G4 shape). The `expected` block is schema-
validated but NEVER read for behavior (the labeled outcome never
selects the strictness - collection mode is forced; the same
evidence documents under a different expected label return the
IDENTICAL record - schema validation is allowed, the expected-label
content never becomes an actual-result oracle). The interface does
NOT verify the per-case / corpus digest or the manifest (the seal
is Contract A's obligation - a wrong `case_digest` still yields the
record) and NEVER invokes the derivation / the replay / any model
(zero model calls, zero network, zero pricing authority). NO
production `disable_check` / `skip_integrity` / bypass flag /
allowlist / environment-variable override / user-selectable
validation mode was added (AST-pinned by the C1 suite; adversarial
bypass tests use isolated test doubles / monkeypatching only).
Contract A is PRESERVED: a correctly labeled sealed-raw negative
case still loads into the corpus (the 94-case DRAFT population
verifies case-by-case under the test-local reviewer fill - the dry
run, the decoder fixture only). The E1 two-contract execution order
is now implemented over the loader surface: Contract A strict-
loads first (a correctly labeled sealed-raw case LOADS - the label-
coherence verification, not the observation); Contract B the
interface must return the exact named observation at the exact
layer with the labeled stage within `observation_stages` (a record
with no corpus-surface observation is the explicit bypass-to-G4
failure; a successful FU4 derivation - incl. a completed UNPROVEN -
never counts as satisfying a refused case).

**F-R6 (the pre-seal label) + F-R2 (the documentary citation).**
Under the §4.6 item 5 governance (recorded in the challenge log §6
rows 23 / 24 under the corrective implementer identity + instant):
FA4-ADV-012 ONLY - `expected.refusal.stage` CONSTRUCTION →
CORPUS_INTEGRITY + `expected.refusal.error_type` CONSTRUCTOR → null
(class A - the old stage expectation was factually wrong over the
frozen contract: no frozen constructor / codec bounded error exists
over the D6-i sealed shape, the observation point is the family
loader's named cross-document check; PRESERVED, byte-unchanged:
`expected.outcome` REFUSED, `expected.replay` NOT_APPLICABLE, every
other expected field, the case ID, matrix row D6, track A, the
DERIVATION surface, every sealed evidence document, the label
author, `reviewer: null`, `review_status: DRAFT`; the grounding
citation + rationale state the approved F-R6 design adjudication +
the exact observation point). No other case relabeled. F-R2 - the
two D11 grounding citations (FA4-ADV-022 / FA4-ADV-023) named the
Micron catalog by path only while the adjudication record claims
"cited by path + digest": the VERIFIED catalog digest
`160d4fe97a5df5249e8f6404f6b005c0515fab4def1b4668fdaf87c727600743`
(recomputed at the correction directly from the current working-
tree bytes of `tests/fixtures/pages/micron_7500_part_catalog.json`
- 24,060 bytes - agreeing with the design record + the independent
T1 recomputation; had it NOT matched the phase would have STOPPED
and reported the discrepancy; the catalog file itself is UNCHANGED)
is added to the two grounding citations (a class-A annotation
correction - the cases' expected labels + evidence classification
are UNAFFECTED).

**Tests (the recorded in-place correction + the NEW nodes; 0 / 0 / 0
skips; no test deleted, renamed, xfailed, deselected, or weakened).**
The ONLY authorized in-place expectation correction:
`test_extraction_input_digest_mismatch_sealed_raw` (C1) - the SAME
underlying digest mismatch, re-pinned at the adjudicated observation
point (asserts CORPUS_INTEGRITY + error_type null + the exact
SOURCE_EXTRACTION_INPUT_DIGEST observation at the CASE_DOCUMENT
layer + valid negative-case corpus ingestion; the name preserved,
the original contract preserved / strengthened). 19 NEW C1 nodes
(`TestC1FU4Corrections`): (a) the genuine D6-i observation +
bounded reason at the CASE_DOCUMENT layer (no CONSTRUCTOR / CODEC
observation fires over the shape); (b) the adjudicated stage +
error-type vocabulary (the observation_stages mapping over the
sealed surfaces; the stage-error vocabulary holds; a
CORPUS_INTEGRITY label carrying an error class is schema-refused);
(c) the obsolete CONSTRUCTION / CONSTRUCTOR attribution REFUSED by
the corrected stage-coherence rule (the pinned incoherent-label
reason; Contract B still observes the genuine defect over the
mislabeled document); (d) expected-label independence of Contract B
(REFUSED / DERIVED / NON_CONSTRUCTIBLE over the same evidence →
identical record; the label never selects, suppresses, or
fabricates an observation); (e) sound evidence → the empty record
(the label cannot create an observation); (f) GATE-only
observations → the empty corpus-surface stage set (they can never
prove a corpus-surface rejection); (g) malformed input → the
bounded schema error (fail-closed - never a fabricated
observation); (h) a wrong `case_digest` → still the full record
(Contract A remains the sole seal verifier - the unverified digest
is refused there); (i) ALL observations retained deterministically
(the real FA4-ADV-012 documents fire the named observation + the
corroborative cue / clause gate observations - every one retained,
in firing order, over repeated runs); (j) the frozen boundaries +
the no-bypass surface (no production bypass identifier /
environment read over the loader - AST scan; the sentinel no-
execution probe extended to the new surface; the designated-check-
disabled G4 shape over an ISOLATED test double; the genuine frozen-
constructor refusals + the replay / gate-stage self-consistent
shapes stand unchanged). 3 NEW C2 nodes (`TestC2Fu2Corrections` -
each fails if the pre-correction value returns; mutation-verified
at the correction): the FA4-ADV-012 corrected-label pin (CORPUS_
INTEGRITY / null / REFUSED / NOT_APPLICABLE + every unrelated
expected axis / identity / governance / sealed-evidence field
unchanged + the adjudication named in the label annotation + the
case LOADS under the review fill + the sealed cross-document defect
plain-re-derived over the sealed bytes); the loader half (the
reverted CONSTRUCTION / CONSTRUCTOR attribution refused with the
bounded reason while Contract B still observes the genuine defect);
the F-R2 citation-digest pin (both D11 citations carry the digest
recomputed from the catalog bytes at test time; a catalog move or a
path-only citation fails the node; expected labels + evidence
classification unaffected). The exact previously required semantic
runtime and execution-integration tests remain collected. The
re-pinned artifact digests (the pin's own stated contract - a pin
move is a recorded re-pin event, never a silent one): `fixtures.py` (working tree) `d1120de7...` → `0cb7dfb1...` (the two
corrected rows + their label annotations); `corpus.py` `aa09d2a5...`
→ `7eee013b...` (the F-R6 re-classification + the Contract B
interface); `challenge_log.md` `6aae3d92...` → `52f6cc9b...` (the §1
correction-of-record paragraph + the §6 rows 23 / 24 + the three
per-case status cells); `reviewer_handoff.md` `940fa84f...` →
`92f71e8f...` (the §4.2 re-verification worklist + the
[CORRECTED-VERIFY] worklist flags). UNCHANGED (byte-identical to
the prior pins): `cli.py`, `__init__.py`, the family README, the
DRAFT policy, the Micron catalog.

**Validation of record.** Collection 8082 → 8104 (+22 = the 19 NEW
C1 nodes + the 3 NEW C2 nodes; 0 removed / 0 renamed - node-level
comparison of record). C1 + C2 governance batch 511 passed (295 +
216), 0 failed / 0 errors / 0 skipped, exit 0 (junit-verified).
Semantic V2 authority/firewall + the frozen P2 / P3 / FU3 / FU4 /
R1 + replay boundary batch (incl. the C0 implementation pins)
1272 passed, 0 failed / 0 errors / 0 skipped, exit 0. Full pytest
suite over the 8104 collection: 8103 passed + 1 failed + 39
subtests passed (junit 8143 test cases, 0 errors, 0 skipped),
426.60s - the ONE failure is the documented WinError 6/50
subprocess-boundary flake class member `tests/domain/
test_domain_boundaries.py::test_domain_imports_without_django_
network_or_llm_dependencies` (OSError [WinError 6] at
`subprocess.run` before any project code runs; re-run in isolation:
1 passed, exit 0; the failed full run is NOT called green and the
allowlist is NOT expanded). `manage.py check` 0 issues (0
silenced); `makemigrations --check --dry-run` No changes detected;
`git diff --check` clean.

**The expected corpus population is UNCHANGED:** 94 cases; 91 Track
A; 24 Track B (incl. 3 B-only); 48 required matrix rows; 36
adversarial D cases; 88 SYNTHETIC; 6 RECORDED_FIXTURE; 0
REAL_MARKET; every §5.6 floor holds (the refusal-stage projection
retains all five members - CORPUS_INTEGRITY by the D6-i / D6-ii /
D3-ii cases; every other member by its surviving row).

**Invariance.** No frozen authority or evidence contract changed
(the F-R6 adjudication moves NO frozen contract - the frozen
layers' silence over the D6-i shape is the evidence, not the
defect; the frozen P2 / P3 / P5 / FU4 / R1 modules are byte-pinned
inputs re-verified by the re-run pin suites); no corpus label
outside the two recorded corrections moved; no publisher
completeness statement or source provenance fabricated; no model
capture or model call (zero-live by construction); no derivation /
replay / pricing invocation from the new interface (sentinel-
pinned); no seal artifact exists or was created; the DRAFT family
policy unchanged; F-R3 / F-R4 / F-R5 / F-R7 / F-R8 + their
downstream obligations intact; the unrelated worktree artifacts +
the untracked review / tester ledgers preserved; no restore / reset
/ checkout / stash / clean / amend / rebase / force-push used. C2
grants NO qualification at this endpoint: the FU4 Bundle authority
program state of record remains UNAPPROVED / NOT EXECUTED, and the
C2 state of record is DRAFT ACCEPTED / FINAL HOLD (unchanged).

**Next.** ChatGPT reviews the actual corrective diff + the test
evidence (the independent approval of the corrections). The
independent reviewer then re-verifies the F-R6 + F-R2 corrections
under the reviewer's identity + instant (challenge log §6 rows 23 /
24; handoff §4.2 - the findings are NOT marked resolved until
then). The v1.0.0 seal requires, in order: the genuine two-identity
independent review per `reviewer_handoff.md` (NOW OVER THE
CORRECTED ROWS - the three F-R6 / F-R2 corrected rows are flagged
for re-verification; the tester minimum ≥20% incl. ALL 36 D rows +
the D16-iii E1 obligation named) + the seal procedure of the
handoff. Do not start C3 / E1 / E2 / P1 / Q1 / W1.

### 26.50 VENDOR-REFRESH-WEB: User-facing Refresh Vendor Prices (canonical
spec; decision record AD-092)

**Status:** IMPLEMENTED / PENDING CHATGPT INDEPENDENT REVIEW (feature
branch `feature/vendor-refresh-web` over the approved base SHA
`7de1ec5262213914c2be09c0048f20c9dcace003`; NOT merged, NOT deployed).
Design lineage: `docs/VENDOR_ONLY_REFRESH_DESIGN.md` (VREF-R0/R1 of
record — the lifecycle, the execution core, and the command) + the
deferred R3 web trigger, implemented in this phase under the EXISTING
corporate access policy by explicit product decision (the recorded
deviation, below).

**Intent.** An internal user on the research detail page can refresh the
vendor commercial prices for a COMPLETED run: one click queries the
existing Vendor API adapter exactly once (through the existing
post-claim execution core) and the page shows the latest refreshed
vendor prices + timestamp WITHOUT repeating public market research.
The action is a bounded mutation (it spends Vendor API traffic and
writes durable commercial-evidence rows), so it is POST-only,
CSRF-protected, and restricted to the existing frozen 4D-C-SEC
corporate Vendor Price access policy.

**Recorded deviation of note.** The design of record (§4.3/§11)
deferred the web trigger (R3) behind 8C authenticated operator
identity + a separate security review. This phase implements the web
trigger NOW, restricted to the EXISTING 4D-C-SEC
`REMOTE_ADDR` / `PI_VENDOR_PRICE_ALLOWED_CIDRS` policy (fail-closed),
by explicit product decision: no 8C, no new credential system, no new
infrastructure. The pilot's §19 assumption ("people who can reach the
internal pilot server are currently considered authorized for this
pilot") is extended to this one bounded mutation. The recorded
`operator` is the bounded literal `web` (self-reported provenance, NOT
authentication — DESIGN2 §4.5). 8C remains the future hardening for
this surface, and the R3 concept-3 idempotency identity (a
retransmission of the SAME logical request creates no new child)
remains a FUTURE decision: this phase relies on the serialized
decision's in-progress + cooldown refusals (a double-click races the
lock and the loser is refused; a retransmission within the five-minute
window is cooldown-refused; after the window it is a NEW explicit
attempt by design concept 2).

**Contract (binding).**

1. **One shared decision service.** The serialized trigger + claim
   decision (the M4 A3 zero-row write lock, the fresh active-children
   snapshot, the in-progress report, the STRICT `< 300 s` five-minute
   repeat safeguard, the trigger INSERT, the M3 Option A ownership
   proof, and THE one and only claim — committed BEFORE any network
   activity) is implemented ONCE in
   `runs/vendor_refresh_trigger.py::trigger_and_claim_vendor_refresh`
   (extracted verbatim from the R1-3 command's [S2] block) and shared
   by the management command and the web POST trigger. Bounded
   decision kinds: `created` / `in_progress` / `in_progress_anomaly` /
   `cooldown` / `ineligible` / `database_busy`. A propagated claim
   failure escapes UNCAUGHT (total rollback; never caught to
   continue). The service is a `runs/` module importing NO execution
   symbol (the O4 carve-out remains the command only).
2. **The endpoint.** `POST /research/<uuid>/vendor-refresh`
   (name `research-vendor-refresh`); GET -> 405; standard Django CSRF
   middleware (no csrf_exempt anywhere on the path). The access gate
   runs BEFORE any database access: DENIED -> neutral redirect, zero
   mutation, total zero-knowledge (D8 standard: no existence / state /
   operator / price / error; the DENIED detail GET queries no refresh
   row — armed fail-fast pinned).
3. **Provenance.** A web trigger records `trigger_source=WEB_UI`
   (the additive bounded vocabulary member; migration 0014 re-records
   the storage CHECK constraint `vendor_refresh_valid_trigger_source`
   over the widened set — the smallest necessary additive schema
   change: no column, no data migration, no other table touched) and
   the bounded operator literal `web`. A web trigger is NEVER
   mislabeled `MANAGEMENT_COMMAND`; the command's provenance
   (`MANAGEMENT_COMMAND` + explicit `--operator`) is unchanged.
4. **Execution ownership (M3 Option A, preserved).** Only the
   invocation (command OR web request) that creates the child claims
   and executes it, post-commit, through the existing public
   `execute_claimed_vendor_refresh_with_default_providers` entry —
   the existing `InternalVendorAdapter` (at most one lookup, never
   retried). A pre-existing PENDING child is reported in-progress and
   never claimed or executed by either surface. Single-winner
   terminalization remains the frozen R0 CAS.
5. **Display.** A bounded "Vendor refresh" section on the detail page
   (ALLOWED + COMPLETED parents only; DENIED pages and non-COMPLETED
   pages render nothing — byte-identical to today): an active child
   (in-progress, with its recorded facts) takes display precedence,
   else the latest terminal child — a COMPLETED result shows the
   lookup status label, the "Prices retrieved" instant where recorded,
   the identity-bound observation rows (source, price in the frozen
   `_format_price` convention, currency, availability in the frozen
   vendor-API inventory mapping) and bounded issue lines; a FAILED
   child shows its bounded failure-reason label; a COMPLETED payload
   failing the frozen codec fails closed as "recorded but unreadable";
   the bounded "Not converted — no FX acquired for this refresh"
   literal holds (D2 option (a): no USD number, no historical FX
   reuse). The transient POST outcome is a bounded notice from a fixed
   vocabulary (completed / failed / in_progress / cooldown /
   not_eligible / error). Recorded deviation from the design D7
   byte-identity rule: the section (button + "no record yet" line)
   renders for ALLOWED + COMPLETED parents even with NO refresh
   history, because the action must be reachable before the first
   record (D7's rule governed the display-only R2 history panel).
6. **Invariants.** The refresh path never touches the parent
   ResearchRun, PriceIntelligenceSnapshot (Machine Price), Reviewed
   Price, matching decisions, human-review state, FX / Micron /
   comparable artifacts, or the original ResearchSupplementSnapshot
   (byte-identical before/after — the central regression, pinned); the
   original Quote & Market Summary region is byte-identical
   before/after a refresh (pinned); no Celery, no new infrastructure,
   no Oracle access, no automatic recovery, no reclaim / reset /
   retry surface (the R1-4 recovery gate remains absent — the
   reserved `EXECUTION_INTERRUPTED` writer still does not exist).

**Validation of record.** Baseline 8,560 nodes (195 files)
re-verified; post-change collection 8,623 (+63; 0 removed / 0
renamed — node-level diff of record); full suite one run: junit
8,686 test cases, 8,654 passed + 32 failed — the 32 failures
PRE-EXISTING on the pristine base (verified in a detached base
worktree: a 34-failure SUPERSET) and belonging to the documented
workstation classes (raw-byte digest pins over CRLF worktree bytes of
semantic-family / bundle-authority files on this `core.autocrlf=true`
checkout; the `tests/scripts/test_preview_fixtures_safety.py`
subprocess suite) — none names a file changed in this phase;
`manage.py check` 0 issues; `makemigrations --check --dry-run` No
changes detected; `git diff --check` clean. The 8 genuine file-backed
C concurrency nodes (single winner, cooldown interleavings, SQLite
locking, direct-executor reuse) pass unchanged over the extracted
service.

**FU1 correction (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FU1; amends the
display + notice contract of items 4-5 above).** Bounded
corrective phase on the branch endpoint `35d0146ac619e18f2a9a82876a4ab51095edfefc`
resolving the independent review's blockers F1-F3. NO redesign: the
shared trigger/claim service, the command, the migrations, the
five-minute cooldown semantics, authentication, and Windows auditing
are unchanged; the diff is confined to `web/views.py`, the detail
page template, and (docstring only) `web/vendor_refresh_presentation.py`
+ the new test file.

1. **F1 — notice claims backed by persisted state.** The
   `?vendor_refresh=` flag carried by the POST/Redirect/GET redirect
   is a client-supplied CANDIDATE, never rendered directly. A
   success / failure / in-progress / cooldown / not-eligible claim
   renders ONLY when the actual persisted refresh state of the
   parent backs it (`web/views.py::_backed_vendor_refresh_notice`):
   `completed` requires the latest attempt to be a terminal COMPLETED
   record — and the "Vendor prices were refreshed" line only when
   that record IS the last usable vendor quote (concept 3), else the
   bounded `completed_no_quote` line; `failed` requires the latest
   attempt to be a durably FAILED terminal record; `in_progress`
   requires a persisted active (PENDING/RUNNING) child; `cooldown`
   requires the latest terminal child (the service's `finished_at
   DESC, id DESC` order) to have finished STRICT `< 300 s` ago (the
   service's own [c]/[D2] persisted fact, re-checked on this GET);
   `not_eligible` requires the trigger's defensive ineligibility over
   a COMPLETED parent (no price snapshot or no MPN); `error` renders
   only its bounded transient line, which asserts no recorded fact.
   A forged flag over absent or conflicting persisted state renders
   NO claim (adversarially pinned: `tests/web/test_vendor_refresh_web_
   fu1.py`). POST/Redirect/GET, CSRF, and the corporate CIDR gate are
   unchanged.
2. **F2 — latest attempt and last usable quote presented
   separately.** The detail page (ALLOWED + COMPLETED parents) now
   presents: (a) **Latest refresh attempt** — the actual persisted
   record (an active child takes display precedence, else the latest
   terminal child in the service's canonical `finished_at DESC, id
   DESC` order) with its state, failure notice, or unreadable
   fail-closed display — a later failure keeps its notice; and (b)
   **Last usable vendor quote (historical)** — the newest
   codec-validated COMPLETED refresh with a SUCCESS/PARTIAL lookup
   and at least one identity-bound observation (concept 3) —
   rendered in a separate, explicitly labeled block ONLY when the
   latest attempt is not itself that quote: it carries its ORIGINAL
   retrieval timestamp ("Prices retrieved (original)") and is
   labeled historical / "not the current vendor prices" — never
   "current". A later FAILED / in-progress / no-quote attempt never
   hides an earlier usable quote; malformed or unreadable rows are
   never selected and never fabricate prices; when the latest attempt
   IS the usable quote no historical block renders (the record is
   presented once, as the latest).
3. **F3 — no unestablished error assurance.** The line "No vendor
   data was changed." is removed (not established for every error or
   outcome-unknown path); the bounded line is now "The vendor
   refresh could not be completed for this request. The latest
   recorded refresh state is shown below. Please try again later or
   contact support." — no rollback implied, no terminal outcome
   claimed.

**FU1 validation of record.** 28 NEW web nodes (all in
`tests/web/test_vendor_refresh_web_fu1.py`; ZERO pre-existing node
touched, deleted, skipped, xfailed, deselected, or weakened); 
collection 8,623 -> 8,651 (+28; 0 removed / 0 renamed — node-level 
diff of record); focused web + trigger-service + command + claims + 
network-boundaries batch 1,044 passed, exit 0; the 8 genuine 
file-backed C concurrency nodes pass unchanged, exit 0; FULL suite 
one run: 8,619 passed + 32 failed — the failure set is the 
IDENTICAL node-for-node pre-existing workstation class recorded 
above (empty diff of record); `manage.py check` 0 issues; 
`makemigrations --check --dry-run` No changes detected; `git diff 
--check` clean. Invariants: DENIED zero-knowledge unchanged (the 
page renders nothing about refresh, incl. the dual display); the 
original Quote & Market Summary region byte-identical; GET remains 
read-only (queries only); the command stdout contract, the shared 
decision service, migrations, concurrency ownership, the five-
minute cooldown, and the Oracle boundaries untouched.

**FU2 correction (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FU2; amends the
display + notice contract of item 5 above).** Bounded CORRECTIVE
phase on the branch endpoint `4f0e6de496e18115a25f65e04c7af6575667d540`
(the FU1 endpoint; baseline collection 8,651 re-verified) resolving
the two final-review findings F4/F5. NO architecture changes, NO new
migration, NO new features; the diff is confined to `web/views.py`,
`web/vendor_refresh_presentation.py`, the detail page template, the
two recorded in-place FU1 expectation corrections (strengthened), and
the new `tests/web/test_vendor_refresh_web_fu2.py` (15 nodes).

1. **F4 — persisted quote identity verified before display.** The
   FU1 usable-quote predicate assumed codec-valid observations are
   identity-bound to the current ResearchRun; the frozen codec alone
   does not establish that (it admits the EXACT / NORMALIZED_EXACT
   type vocabulary without verifying the claim against any requested
   part number, and the stored `requested_mpn` is a recorded fact,
   not a schema guarantee). At the authorized refresh presentation
   boundary (the view's ALLOWED branch) the new read-side helper
   `_refresh_payload_is_identity_bound` re-establishes the binding
   with the existing frozen 2A `compare_part_numbers` semantics (+
   the domain `ESTABLISHED_MATCH_TYPES`): the persisted row's
   `requested_mpn` must agree with the parent ResearchRun's MPN (an
   actually established EXACT / NORMALIZED_EXACT match), and EVERY
   price observation's `explicit_candidate_mpn` must be an actually
   established EXACT / NORMALIZED_EXACT match against the row's
   requested MPN, consistent with the recorded
   `vendor_mpn_match_type` (the recorded type must EQUAL the type
   the frozen comparator actually establishes — an over- or
   under-claim is refused, never silently downgraded). Applied to
   BOTH the latest refresh display (a COMPLETED row whose payload
   fails verification renders fail-closed: no price, no lookup
   status, no retrieval instant, no issue line; a bounded
   identity-unverified notice — the row's own lifecycle state/
   timestamps remain row facts) and the historical last-usable-quote
   selection (an unbound row is skipped, never selected). A
   codec-valid payload with an unrelated MPN never appears as a
   usable quote, and a forged `?vendor_refresh=completed` over such
   a latest row renders the bounded `completed_no_quote` line, never
   the success line. The frozen codec, binder, scoring, and
   persistence contracts are unmodified (re-derivation at display
   time only; no row rewrite).
2. **F5 — no forged operation-failure assertion.** A standalone
   `GET ?vendor_refresh=error` with NO persisted refresh attempt
   (no active, no terminal row) rendered the FU1 line "The vendor
   refresh could not be completed for this request..." — an
   operation-failure assertion based solely on client-controlled
   input. `_backed_vendor_refresh_notice` now renders the bounded
   NEUTRAL `error_no_record` line instead ("No vendor refresh is
   recorded for this run, so no refresh result is available. To
   refresh vendor prices, use the button below.") — it asserts no
   refresh occurred, succeeded, failed, or was rolled back; it
   states only the established persisted truth. With a persisted
   attempt (active OR terminal — the operation is established) the
   FU1 bounded line renders unchanged (truthful POST/Redirect/GET
   preserved, incl. the real-POST outcome-unknown shape). No
   authentication or session infrastructure added; POST/Redirect/
   GET, CSRF, and the corporate REMOTE_ADDR/CIDR gate unchanged;
   DENIED pages remain total zero-knowledge (the neutral line
   renders only inside the ALLOWED section).

**FU2 validation of record.** 15 NEW web nodes (all in
`tests/web/test_vendor_refresh_web_fu2.py`: TestWrongMpnObservation
4, TestWrongParentChildBinding 3, TestLegitimateNormalizedExactQuote
4, TestErrorNoticeNeutrality 4) + 2 recorded in-place FU1
expectation corrections (strengthened — the F5-directed behavior
they pinned is the identified defect; names + purpose preserved;
both still assert no success/failure/in-progress claim, no old data
assurance, and the persisted no-record truth); ZERO pre-existing
node deleted / renamed / skipped / xfailed / deselected / weakened.
Mutation checks of record: disabling the F4 verification fails
exactly the 8 F4 fail-closed nodes; reverting the F5 neutral branch
fails exactly 3 nodes. Collection 8,651 -> 8,666 (+15; 0 removed /
0 renamed — node-level diff of record); focused web + trigger-
service + command + claims + network-boundaries batch 1,076 passed,
exit 0 (baseline 1,061); the 8 genuine file-backed C concurrency
nodes pass unchanged, exit 0; FULL suite one run: junit 8,729 test
cases, 8,686 passed + 43 failed — the 43 = the IDENTICAL node-for-
node 32 pre-existing AD-092 workstation class (empty "gone" diff of
record; none names a file changed in this phase) + 11 load-sensitive
subprocess-launch flakes of the documented WinError 50/6 class (10
module-level import-isolation boundary nodes + 1 preview-fixtures
subprocess node), each failing in `subprocess.run` before any
project code executes; isolated re-run of the 11: 10 pass (the one
failure is the pre-existing PERSISTENT preview-fixtures node already
inside the 32) — the full run is NOT described as green;
`manage.py check` 0 issues; `makemigrations --check --dry-run` No
changes detected; `git diff --check` clean. Invariants: the frozen
nine-file digest pin passes byte-identical (none of the nine is a
changed file); the shared decision service, command, migrations,
concurrency ownership, five-minute cooldown, and Oracle boundaries
untouched; DENIED zero-knowledge unchanged (armed no-query pin +
the new DENIED neutral-line node pass); the original Quote & Market
Summary region byte-identical; GET remains read-only; legitimate-
quote display (EXACT + NORMALIZED_EXACT) preserved.

**FINAL correction (PRODUCT-INTEL.VENDOR-REFRESH-WEB-FINAL-
CORRECTION; amends the display + notice contract of item 5 above —
supersedes the FU1 F3 and FU2 F5 wording of the with-record
`error` line).** Bounded FINAL CORRECTIVE phase on the branch
endpoint `13fdff8d1d776ab48220e8c826cc6f8d6c6582cb` (the FU2
endpoint; focused baseline collection 1,059 re-verified) after the
ChatGPT-independent approval of the FU2 identity-binding
implementation (F4): ONE narrow F5 display-truthfulness finding
remained. **NO redesign, NO new features**: the shared
trigger/claim service, the command, the migrations, the five-minute
cooldown semantics, concurrency ownership, authentication, the
Vendor API adapter, the Oracle boundaries, and the frozen codec /
binder / scoring / persistence contracts are unchanged (none of
those files appears in the diff; the frozen nine-file digest pin
passes byte-identical); the diff is confined to the one with-record
notice sentence in the detail page template (+ its comment block),
two comment/docstring regions in `web/views.py` (the backing rule
itself is UNCHANGED), and the recorded test adjustments below.

1. **F5 display-truthfulness — the `error` notice is neutral in
   BOTH shapes.** Problem: with ANY historical refresh row present
   — including a successfully COMPLETED one — a forged
   `GET ?vendor_refresh=error` rendered the FU1 line "The vendor
   refresh could not be completed for this request..." — an
   operation-failure assertion for the current browser request
   based solely on client-controlled input; a historical row is not
   proof that the current browser request failed. Correction: the
   with-record `error` line is reworded in place to the NEUTRAL
   "The page reports a vendor refresh error. The latest persisted
   refresh state is shown below. Please inspect the recorded
   result; if it is not a successful refresh, you can try again
   later or contact support." — it reports the page's error
   indication and directs the user to the ACTUAL persisted refresh
   state shown below; it never claims that this particular request
   failed. The existing no-record wording (`error_no_record`) is
   PRESERVED unchanged; the latest persisted attempt status
   display, the historical last-usable-quote selection, and ALL
   price/MPN identity checks (FU2 F4) remain unchanged.

**FINAL correction tests (exact).** ZERO pre-existing node deleted
/ renamed / skipped / xfailed / deselected; 7 recorded in-place
expectation adjustments over the F1/FU2 error-notice nodes (names
+ original safety contracts preserved; contracts STRENGTHENED by
the new "must-never-render-again" pin `LINE_ERROR_OLD_ASSERTION`
= "could not be completed for this request" — FU1
`TestForgedGetFlagsNoRecord::test_forged_error_flag_with_no_
record_renders_only_the_bounded_transient_line`,
`TestErrorNoticeWording::test_error_notice_makes_no_unchanged_
data_claim_after_real_post_error`,
`TestErrorNoticeWording::test_error_notice_line_over_forged_flag_
makes_no_unchanged_data_claim`; FU2 `TestErrorNoticeNeutrality::
test_forged_error_flag_with_no_record_is_neutral`, `::test_forged_
error_flag_over_terminal_record_keeps_the_bounded_line`,
`::test_forged_error_flag_over_active_record_keeps_the_bounded_
line`, `::test_denied_forged_error_flag_learns_nothing`); 1 NEW
adversarial node (task-mandated): `::TestErrorNoticeNeutrality::
test_forged_error_flag_over_completed_success_never_claims_
failure` — a successfully COMPLETED refresh (usable identity-bound
quote) followed by a forged `?vendor_refresh=error` GET: the
bounded error line renders NEUTRAL with the inspect directive, the
old operation-failure assertion never renders, no success NOTICE
line, no claim line of any other kind, and the actual persisted
successful state is displayed undimmed. Mutation check of record:
reverting the template line to the FU1 operation-failure wording
fails EXACTLY the 4 with-record error-notice nodes (the real-POST
node + the terminal / active / completed-success FU2 nodes, incl.
the new adversarial node); the 6 no-record / DENIED nodes still
pass under the mutation. **Validation (exact; the task's strict
scope directs focused web + boundary tests):** focused set
(tests/web/ + trigger-service + command + claims + network-
boundaries) collection 1,059 -> 1,060 (+1 = exactly the new
adversarial node; 0 removed / 0 renamed — node-level diff of
record); focused batch over the final bytes: 1,060 test cases,
0 failed, 0 errors, 0 skipped, exit 0 (junit-verified); the 8
genuine file-backed C concurrency nodes: 8 test cases, 0 failed,
exit 0 (unchanged files); `manage.py check` 0 issues (0 silenced);
`makemigrations --check --dry-run` No changes detected;
`git diff --check` clean. **Invariants:** DENIED total
zero-knowledge unchanged (no line of any kind incl. the old
assertion); GET remains read-only (one rendered sentence +
comments); the no-record wording, the latest-attempt status
display, the historical last-usable-quote selection, and the FU2
F4 identity checks unchanged; POST/Redirect/GET, CSRF, and the
corporate REMOTE_ADDR/CIDR gate unchanged; no new authentication
or session infrastructure; no restore / reset / checkout / stash
/ clean / amend / rebase / force-push used.
