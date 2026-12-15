# SV2-F Workstream A — Source-backed implementation inventory

Base: `b0d6602cb074b742ce500b33cdcdb1c342cd0855` (feature/vendor-refresh-web).
Read: CLAUDE.md, STATUS (current state of record), PLAN (AD-104..AD-111),
`docs/PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT.md` (SV2-F spec,
§4.7 variant projection, §6.5/§6.7), `tmp_rpuat_evidence.md` §6.4 (F-UX-1/2/3),
actual source (web, runs, research, execution) as cited below.

## 1. Findings of record (recovered verbatim)

- **F-UX-1** (tmp_rpuat_evidence.md §6.4): on a V2_PRIMARY run whose semantic
  evaluation admitted NO candidates, the report displays NOTHING about the
  semantic evaluation — no "evaluated, abstained" state, no per-candidate
  recorded decision, no "not semantically evaluated: incompatible MPN shape"
  state for C1 rows. A user cannot distinguish "the model evaluated this and
  proposed nothing" from "the model never ran".
- **F-UX-2** (§6.4): a listing that is V1-rejected then V2-confirmed appears
  BOTH in "Excluded listings" (with its V1 reason) and in the market table
  ("Quote only — AI-assisted"); the two presentations do not cross-reference.
- **F-UX-3** (§6.4, confirmed in `tmp_rpuat_web_uat_artifacts/
  P1_nomatch_ledger.html` line 595): corpus-derived candidates carry the
  manifest placeholder source URL `https://recorded-in-repo/see-provenance`
  (the frozen corpus records no URL; `tmp_rpuat_compare.py` line 223 is the
  construction default). It is a syntactically valid https URL, so the
  existing `_is_safe_href_url` (web/presentation.py) hyperlinks it as a
  trustworthy source — the recorded defect.

## 2. B2-B / B2-B-FU1 presentation requirements (frozen, already shipped)

- `runs/semantic_v2_price_authority.py::derive_v2_review_price_partitions` —
  the trusted runs-owned partition (V2_PRIMARY only; consumer-snapshot
  equivalence per B2-B-FU1 F1; refusals fail closed; READ-ONLY).
- `web/views.py::research_detail` (B2-B4 block, lines ~858-1100) —
  version-first policy dispatch; the V2 review surface (awaiting /
  confirmed / variant / rejected / unavailable groupings); the truthful
  `v2_price_note` per candidate; the variant-offer block.
- `web/presentation.py` — `ReviewCandidatePresentation` (the additive
  `advisory_class` / `v2_price_note` / `raw_description_evidence` fields are
  the B2-B pattern this task extends), `VariantOfferPresentation`,
  `_is_safe_href_url`, `_DisplayAssessment` (the three excluded-listings
  blocks + bucket evidence all render its `source_url` / `source_url_safe`).
- `web/templates/web/research_detail.html` — sections: Quote & Market
  Summary (rows carry `review_candidate_id` anchors + "Open source" links),
  AI-assisted evidence & review (policy-aware), Variant Offers, Micron alias,
  Advanced Evidence & Audit (three "Excluded listings" blocks under
  UNKNOWN / VERIFIED / AMBIGUOUS), Reviewed price, Comparables.
- `_ai_candidate_card.html` — the candidate card (source link, semantic
  confidence/reason, matched/conflicting attributes, review actions, the
  B2-B price note).

## 3. Persisted evidence (the data owners)

- **The semantic execution/provenance ledger** —
  `runs/models.py::SemanticDecisionRecord` (S2-B): one row per
  (run, assessment_index); `payload` (opaque versioned envelope) + separate
  `payload_digest` (the whole-artifact tamper anchor); immutable application
  contract (the single service-owned write path
  `execution/semantic_decision_persistence.py::persist_semantic_decision`).
  Absence semantics (frozen): "legacy semantic provenance unavailable under
  V2" — NOT NO_MATCH, NOT NOT_EVALUATED, NOT an AI failure.
- **The V2-PERF record** (the live shape — SEMANTIC-V2-PERF Phase 0):
  `research/semantic_decision_v2_perf.py::SemanticDecisionRecordV2Perf`
  (output schema 2; registered codec adapter). Sections: binding (run_id,
  assessment_index, source_url), contract (semantic contract / prompt /
  input / output / authority versions), case (the exact V2 input incl. the
  S2-A context), **evaluation** (`evaluation_state` EVALUATED /
  RUNTIME_FAILURE / NOT_EVALUATED, `decision` MATCH / NO_MATCH / UNCERTAIN,
  `confidence` HIGH / MEDIUM / LOW, `reason_code` — the frozen
  `SemanticReasonCodeV2` 16-member vocabulary — `conflict_classes`,
  `matched_attributes`, `conflicting_attributes`,
  `missing_critical_attributes`), **execution** (attempts, fallback,
  `error_type`, `actual_provider`, `actual_model`, instants), derived audit
  snapshots, integrity digests.
- **The V1 record** — `research/semantic_decision_v1.py::
  SemanticDecisionRecordV1` (contract "V1"; a different version-owned
  schema — never reinterpreted under the V2 contract; production live runs
  since S2-C persist V2-family rows only, so V1 rows are legacy/test shapes).
- **The trusted read mechanism** (existing, reused — not duplicated):
  `research/semantic_decision_codec.py` (digest verification + strict decode
  + adapter dispatch) and `execution/semantic_decision_persistence.py::
  load_semantic_decision` (row -> digest -> strict decode). Web may NOT
  import execution submodules (the frozen boundary guard
  `tests/web/test_web_boundaries.py`), so the ledger read is composed in a
  new RUNS-OWNED display service (the `derive_v2_review_price_partitions`
  precedent: runs composes research primitives + runs models).
- **The admission boundary** (frozen B1): `research/semantic_v2_review_
  admission.py::derive_v2_advisory_classification` — PURE, zero I/O, the
  single-sourced rules; returns exactly one of an admitted
  `V2AdvisoryClass` or a bounded `V2AdmissionReason` (NO_LEDGER_RECORD /
  LEDGER_PENDING / RECORDED_NO_MATCH / RECORDED_UNCERTAIN /
  RECORDED_RUNTIME_FAILURE / GROUNDED_EVIDENCE_BAR_NOT_MET /
  AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE / HARD_CONFLICT_POLICY);
  raises `V2ReviewAdmissionError` fail-closed on binding / tamper defects.
- **The review candidate** — `runs/models.py::AiAssistedReviewCandidate`
  (mutable review state; `v2_review_admission` — the versioned admission
  metadata, strictly decoded by `decode_v2_review_admission_record`; the
  (run, assessment_index) stable binding + source_url + provenance fields).
  V1_FIRST: produced by the FU3B path; V2_PRIMARY: produced by
  `runs/ai_assisted_review.py::create_v2_review_candidates` (admitted
  classes only, inside the publication transaction).
- **The deterministic context** — re-derived on read by the frozen S2-A
  `research/semantic_v2.py::derive_identity_state_v2` /
  `is_v2_semantic_eligible` (DETERMINISTIC_UNCERTAIN U1..U5 = the V2
  population; VERIFIED / CONFLICT / UNEVALUABLE = not evaluated). Never
  stored separately: deterministic code owns identity.

## 4. Display mapping (intended UI <- persisted owner)

| Display field | Owner (persisted, verified) |
| --- | --- |
| Evaluated population / summary counts | the run's `SemanticDecisionRecord` rows (digest-verified, strictly decoded, V2-family, source-URL-bound to the verified assessment at the recorded index) + the eligible-assessment population re-derived from the run's own verified `PriceIntelligenceSnapshot` decode |
| Product title / seller / source identity | the verified assessment observation (same snapshot the price section renders) |
| Deterministic identity disposition | re-derived S2-A state/substate (U1..U5 / V_EXACT / C1 / E1-E2) + the persisted 3C `rejection_reason` — deterministic code, not the model |
| Semantic decision / confidence / reason | the ledger record's `evaluation` section (recorded, verbatim) |
| Matched / conflicting / missing dimensions | the ledger record's structured attribute lists (verbatim values; display translation in web/presentation only) |
| Provider / model / prompt provenance | the ledger record's `execution` + `contract` sections |
| Review-admission disposition | V2_PRIMARY: the persisted candidate row (admitted — strict metadata decode + ledger-row cross-check) OR the pure re-derivation's bounded refusal reason (refused); V1_FIRST / unknown policy: the policy fact "V2 recorded evidence only — not wired to the review workflow" |
| Human-review state | `AiAssistedReviewCandidate.review_state` (+ `reviewed_at`) when a candidate exists at (run, index) |
| Price-eligibility notes | the existing frozen B2-B surface (untouched) |
| Source-link state | the persisted observation `source_url` through the existing safe-URL rule + the bounded recorded-placeholder recognition (F-UX-3) |

## 5. States vs the persisted contract (explicit limitations)

Representable truthfully (no schema / framework added):
- Not invoked — see limitation below (NOT representable as a distinct claim;
  the explicit unavailable state is used instead — recorded here as the exact
  limitation, per Workstream A).
- Pending / in progress — the run lifecycle supports it: persisted
  `ResearchRun.state` in (CREATED, RUNNING) => "research has not completed;
  no recorded semantic evaluation yet".
- Completed — run terminal + verified snapshot + >= 1 verified ledger row.
- Completed with no review-admissible candidates — same, with zero persisted
  candidate rows (the F-UX-1 core state; the summary stays visible).
- Unavailable or failed — (a) terminal run with no decodable /
  request-mismatched snapshot; (b) eligible candidates with zero verified
  ledger rows (frozen absence semantics); (c) individual rows whose digest /
  decode / binding fails (row-level unavailable; never reinterpreted as a
  decision); (d) FAILED / PARTIALLY_COMPLETED runs.
- No applicable candidates — verified snapshot with zero
  DETERMINISTIC_UNCERTAIN assessments (the V2 runtime is constructed lazily
  and makes zero calls in that case — the persisted state supports the
  claim: no eligible rows, no ledger rows).

Limitation (recorded, explicit unavailable state used): "evaluation not
invoked" is NOT distinguishable from "invoked but not persisted" for a
V2-eligible candidate with no ledger row — the frozen S2-B absence semantics
say absence is recorded-evidence-unavailable, not proof of non-execution.
The display therefore never claims "not invoked" from absence; it shows the
explicit "no recorded semantic evaluation evidence" state.

Count reconciliation identities (persisted populations, each counted once):
- eligible = verified_rows_at_eligible_indices + assessments_without_recorded_evidence
- recorded_rows = verified + unverified (digest / decode / binding / contract)
- evaluated = MATCH + NO_MATCH + UNCERTAIN
- review candidates are a SEPARATE persisted population (never counted as
  evaluations); admitted = candidate rows at verified MATCH indices.
