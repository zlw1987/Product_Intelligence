"""Research core.

This is where the caller-independent research engine lives: product
resolution, price intelligence, comparable-product research, and evidence
handling. The engine consumes `product_intelligence.domain.ResearchRequest` and
knows nothing about how that request arrived.

The layer stays free of persistence, transports, vendors, and benchmark data:
no Django, no HTTP, no provider, and no import of
`product_intelligence.evaluation`. The run lifecycle is *not* here — it is a
persisted record and lives in `product_intelligence.runs` (AD-025).

That rule is why extraction takes a document *string* rather than a
`FetchedPage`: the fetch boundary lives in `providers/`, and the two halves of
the 3A slice meet in whatever code holds both rather than by one importing the
other. The core can therefore be exercised with a string literal, and it opens
no socket to do it.

Status: PRODUCT-INTEL.2A implemented the deterministic part-number identity
comparison in `identity`, and 2A-FU1 narrowed its normalization so that
separator *position* is preserved rather than deleted. It compares two part
numbers it is handed; it finds no candidates, resolves no product, and reads no
description.

PRODUCT-INTEL.3A added `listings` and `extraction`: the raw
`ListingObservation` contract and the deterministic extractor that reads
`schema.org` JSON-LD and flat product meta tags out of a document. It observes
text and converts nothing — no `Decimal`, no currency, no vocabulary, no
arithmetic. Extraction never calls the 2A comparator: an extractor that decided
identity would be judging its own evidence.

PRODUCT-INTEL.3B added `normalization`: `normalize_listing_observation`, which
turns a raw `ListingObservation`'s commercial attributes — price, currency,
availability, condition, seller — into a deterministic, comparable
`NormalizedListingObservation`, or abstains with a recorded
`NormalizationIssue` when the raw text cannot be converted without guessing.
Money becomes `Decimal` only here, never in extraction. No currency is
converted, no listing is accepted or rejected, and no aggregate is computed —
those are 3C and 4A.

PRODUCT-INTEL.3C added `matching`: `assess_listing_identity`, which decides
whether a normalised listing belongs to the requested product. It uses the
existing 2A comparator on explicit MPN fields only, after narrow ``mpn:``
wrapper cleanup. SKU and title text alone never produce ACCEPTED. PARTIAL
matches are explicitly rejected. No LLM call, no persistence, no orchestration.

PRODUCT-INTEL.4A added `aggregation`: `aggregate_listing_prices`, which
takes a ``ResearchRequest`` and pre-built ``ListingIdentityAssessment``
values, classifies each as price-eligible or excluded, groups eligible
prices by (currency, known-condition), and computes deterministic
statistics (count/low/median/high/market-range) per group. No FX,
no outlier removal, no availability policy, no unit price. UNKNOWN
condition is excluded. Multiple non-comparable buckets produce
AMBIGUOUS. The result retains every input assessment.

PRODUCT-INTEL.4B added `price_result_codec`: versioned encode/decode of
``PriceAggregationResult`` as opaque JSON for persistence in
``PriceIntelligenceSnapshot``. Strict schema, Decimal preserved as strings,
fail-closed decode wrapping constructor failures as ``PriceResultCodecError``.
SEMANTIC-V2-A1 made it a version dispatcher: schema 1 (frozen, byte-
identical: the 13-key observation) and schema 2 (the additive per-
observation ``description_text`` key, nullable, always present); unknown
versions fail closed; ``CURRENT_PRICE_RESULT_SCHEMA_VERSION`` is the
frozen publication constant (advanced to 2 under the gated SV2-A1
approval only).

PRODUCT-INTEL.6A added `specifications`: the Product Specification Framework —
deterministic, caller-independent, Django-free specification resolution. Defines
SpecificationDefinition, SpecificationValue, SpecificationObservation,
NormalizedSpecificationObservation, SpecificationResolution, CategorySchema,
ProductSpecificationSet, and resolve_specification(). No extraction, no LLM call,
no persistence, no network, no category-specific fields.

PRODUCT-INTEL.6B added `enterprise_ssd`: the first category-specific schema
using the frozen 6A framework. 12-field Enterprise SSD schema v1 with
strict deterministic normalization. No extraction, no resolution, no
authority inference, no manufacturer-specific rules.

PRODUCT-INTEL.6C added `enterprise_ssd_extraction`: deterministic structured
extraction of Enterprise SSD specification observations from document text.
Supports embedded JavaScript JSON product data arrays (JSON.parse patterns).
No arbitrary text mining, no LLM, no JavaScript execution. Composite values
preserved. Only labels demonstrated by real manufacturer fixtures are mapped.
6C execution (`execution/specification_evidence.py`) composes extraction
with PageFetcher acquisition, 6B normalization, and 6A resolution.

PRODUCT-INTEL.7A added `comparable_candidates`: candidate discovery contracts
(ComparableCandidateObservation, ComparableCandidateSource,
ComparableCandidateAssessment, ComparableCandidate, deduplication). Added
`enterprise_ssd_candidate_extraction`: pure extraction of candidate product
records from embedded JSON product data. 7A execution
(`execution/comparable_discovery.py`) composes source acquisition, extraction,
target-self exclusion, and identity deduplication.

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A added `semantic_authority_v2`: the
frozen Semantic Authority Contract V2 — pure vocabulary and state/authority
derivation over the frozen 3C ``ListingIdentityAssessment`` (V2 states and
sub-states, bounded NM-1/NM-2 near-miss relationship signals, structured
conflict taxonomy, distinct context provenance classes, the authority-tier
matrix as data, and the future UI display vocabulary). CONTRACT ONLY: it is
called by nothing in production (no execution / semantic / runs / web /
providers wiring), it changes no V1 behavior, and it performs no I/O.

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU1 corrected the S2-A contract:
the authority prerequisites are now two ORTHOGONAL dimensions —
``ProductEvidenceQuality`` (bounded product/description evidence, never
model-derived) and ``RelationshipAuthority`` (state-specific identifier
relationship; NOT_APPLICABLE for U4_NO_MPN, so U4 auto-authority never
requires ``MANUFACTURER_RELATION_AUTHORITY``) — and every frozen contract
mapping is a runtime-immutable tuple of immutable entries with a pure
lookup function (no mutable global state).

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-A-FU2 made the identifier-
relationship gate STATE/SUB-STATE-SPECIFIC: reaching
``AI_ASSISTED_COMPARABLE`` is now governed by the frozen
``SUBSTATE_RELATIONSHIP_REQUIREMENTS`` table (one
``RelationshipRequirement`` per permitted (sub-state, primary signal)
combination, pure fail-closed lookup ``substate_relationship_requirement``,
import-self-checked for completeness) — U1_TITLE_MPN (NOT_REQUIRED) and
U2 + SKU_EQUALS_TARGET (NOT_APPLICABLE: frozen-2A identical to the
target) do NOT require ``MANUFACTURER_RELATION_AUTHORITY``; U2 +
SKU_NOT_TARGET, U3, U5 + NM-1, and U5 + NM-2 (the frozen NM-2 ceiling)
do. U4 behavior is unchanged; the relationship-authority derivation itself
(dimension B) is unchanged from FU1.

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B added the persisted semantic-
decision artifact and its strict versioned codec + pure replay: the
``semantic_decision_record`` module (the immutable ``SemanticDecisionRecord``
artifact covering ALL semantic outcomes — MATCH / NO_MATCH / UNCERTAIN /
runtime failure / not evaluated — with the exact contract-version binding,
the deterministic V2 context, the bounded product-evidence profile, the
recorded prompt input, the recorded semantic output, the bounded runtime
provenance with mirrored route/attempt vocabularies, derived audit
snapshots, and self-verifying canonical digests), the
``semantic_decision_codec`` module (strict schema-v1 encode/decode:
exact field set, strict enums, fail-closed on unknown schema/enum, no
floats, canonical payload digest), and the ``semantic_decision_replay``
module (pure zero-live reconstruction: the historical evaluation + the S2-A
authority inputs + the re-derivation agreement proof, refusing explicitly
any contract binding it does not know). S2-B is persistence/codec only:
nothing in production execution writes or reads the artifact yet (live
wiring is S2-C), no authority changes, no deployment.

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B-FU1 decoupled the durable
persistence ENVELOPE from the semantic contract it contains: the
``semantic_decision_record`` module is now the version-independent envelope
foundation (canonical encoding discipline, strict decode helpers, the
universal persistence binding, the bounded error vocabulary, and the
``SemanticDecisionContractAdapter`` extension point); the ``semantic_
decision_codec`` module is the universal envelope codec (the envelope
schema version gate, the universal framing — declared envelope version,
binding, contract dispatch key — the no-float discipline, and the adapter
REGISTRY with fail-closed dispatch on the recorded (envelope schema
version, semantic contract version) pair); the ``semantic_decision_replay``
module is the universal zero-live replay dispatch (gate on the exact
recorded contract binding, then explicit version-specific adapter
dispatch). ALL Semantic V1 assumptions — the V1 contract identity (V1 /
prompt 1.1 / input+output schema v1 / authority contract S2-A-FU2), the
V1 pinned route, the V1 section shapes, the V1 record
(``SemanticDecisionRecordV1``), the V1 replay, and the V1 run-binding
check — now live in the first registered adapter, ``semantic_decision_
v1``. The persistence envelope (the runs row + migration, the service,
the codec framing, the replay dispatch) owns no assumption that any
particular semantic contract, prompt, or provider/model route is the only
possible one; interpretation of a recorded artifact still requires a
registered, explicitly supported version-specific adapter, and unknown or
future semantic contracts fail closed. The envelope's version axes are
independent: payload/envelope schema version != semantic contract version
!= prompt version != input/output schema versions != runtime route.

PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-C freezes the FINAL Semantic V2
runtime contract in code and wires V2 semantic execution (evidence /
provenance ONLY — zero new production authority). The final V2 input
contract (``SemanticMatchCaseV2`` — target / candidate listing /
deterministic identity context / context provenance / authority-side
product evidence), the explicit V2 eligibility predicate (frozen S2-A
DETERMINISTIC_UNCERTAIN only: U1 / U2 / U3 / U4 / U5, including the
bounded near-miss states), the safe product-evidence builder (the
model's matched_attributes can never become authority facts; STRONG is
reachable only from facts grounded in LISTING_PRODUCT_TITLE or
REVIEWED_PRODUCT_CONTEXT), and the final strict structured V2 output
contract (bounded reason codes, bounded structured attributes,
structured ConflictClass set, fail-closed coherence) live in
``semantic_v2``. The V2 persistence adapter (``semantic_decision_v2`` —
``SemanticDecisionRecordV2``, the V2 contract identity, the V2 pinned
route, the V2 zero-live replay) is the SECOND registered adapter at the
same explicit extension point; the envelope, the row, the migration, and
the service are unchanged. The V2 route is NOT qualified for the new
contract (``V2_AUTHORITY_QUALIFIED`` = False): Qualification V3 comes
after S2-C, and no production authority code path treats a V2 output as
pricing-authoritative.
"""

from product_intelligence.research.aggregation import (
    PriceAggregateBucket,
    PriceAggregationExclusion,
    PriceAggregationExclusionReason,
    PriceAggregationResult,
    aggregate_listing_prices,
)
from product_intelligence.research.extraction import extract_listing_observations
from product_intelligence.research.identity import (
    ASCII_WHITESPACE,
    CANONICAL_SEPARATOR,
    PRESERVED_SEPARATORS,
    STRUCTURAL_CHARACTERS,
    PartNumberMatchAssessment,
    compare_part_numbers,
    compare_request_to_candidate,
    normalize_part_number,
)
from product_intelligence.research.listings import (
    ExtractionMethod,
    ListingObservation,
    MAX_DESCRIPTION_TEXT_LENGTH,
)
from product_intelligence.research.matching import (
    EvidenceSource,
    IdentityRejectionReason,
    ListingIdentityAssessment,
    assess_listing_identity,
    assess_listing_identities,
)
from product_intelligence.research.normalization import (
    NormalizationIssue,
    NormalizationIssueCode,
    NormalizedAvailability,
    NormalizedCondition,
    NormalizedListingObservation,
    normalize_listing_observation,
    normalize_listing_observations,
)
from product_intelligence.research.price_result_codec import (
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    PRICE_RESULT_SCHEMA_VERSION,
    PRICE_RESULT_SCHEMA_VERSION_2,
    PriceResultCodecError,
    decode_price_aggregation_result,
    encode_price_aggregation_result,
    encode_price_aggregation_result_v2,
)
from product_intelligence.research.enterprise_ssd import (
    ENTERPRISE_SSD_SCHEMA,
    ENTERPRISE_SSD_SCHEMA_ID,
    ENTERPRISE_SSD_SCHEMA_VERSION,
    normalize_enterprise_ssd_observation,
    normalize_enterprise_ssd_observations,
)
from product_intelligence.research.enterprise_ssd_extraction import (
    extract_enterprise_ssd_specification_observations,
)
from product_intelligence.research.comparable_candidates import (
    ComparableCandidate,
    ComparableCandidateAssessment,
    ComparableCandidateObservation,
    ComparableCandidateSource,
    CandidateDisposition,
    deduplicate_candidate_assessments,
)
from product_intelligence.research.enterprise_ssd_candidate_extraction import (
    extract_enterprise_ssd_candidate_observations,
)
from product_intelligence.research.comparable_research_results import (
    AUTHORITY_FATAL_OUTCOMES,
    AuthorityAttemptResult,
    AuthorityAuditOutcomeKind,
    ComparableCandidateResult,
    ComparableResearchResult,
    ComparableResultKind,
    DatasheetAttemptResult,
    DatasheetAuditOutcomeKind,
    EvidenceLayer,
    EvidenceSourceReference,
    FieldAssessmentResult,
    ProductEnrichmentAudit,
)
from product_intelligence.research.enterprise_ssd_similarity import (
    ComparisonState,
)
from product_intelligence.research.comparable_result_codec import (
    COMPARABLE_RESULT_SCHEMA_VERSION,
    ComparableResultCodecError,
    decode_comparable_result,
    encode_comparable_result,
)
from product_intelligence.research.specifications import (
    CategorySchema,
    NormalizedSpecificationObservation,
    ProductSpecificationSet,
    ResolutionState,
    SourceAuthority,
    SpecificationDefinition,
    SpecificationObservation,
    SpecificationResolution,
    SpecificationValue,
    SpecificationValueKind,
    resolve_specification,
)
from product_intelligence.research.semantic_authority_v2 import (
    ALWAYS_HARD_CONFLICT_CLASSES,
    AUTHORITY_TIER_BADGES,
    AuthorityDecisionV2,
    AuthorityRuleV2,
    AuthorityTier,
    CandidateProductEvidenceSource,
    COMPATIBILITY_WORDING_VOCABULARY,
    CONTEXT_PROVENANCE_CAPABILITIES,
    ConflictClass,
    ConflictSeverity,
    ConflictSubstateV2,
    ContextCapability,
    ContextProvenance,
    DETERMINISTIC_STATE_POLICIES,
    DeterministicStatePolicy,
    FORBIDDEN_MARKET_EVIDENCE_HEADLINE,
    HumanReviewStateV2,
    IdentityRelationshipSignal,
    IdentityStateAssessmentV2,
    IdentityStateV2,
    LEAD_MARKET_EVIDENCE_SUMMARY_TEMPLATE,
    LEGACY_MACHINE_VERIFIED_LINE_TEMPLATE,
    MARKET_EVIDENCE_TIERS,
    NEAR_MISS_SUBSTITUTION_WITHOUT_RELATION_AUTHORITY,
    NearMissShape,
    PRICING_ELIGIBLE_SUMMARY_TEMPLATE,
    PRICING_ELIGIBLE_TIERS,
    PRICE_DIMENSION_ONLY_CONFLICT_CLASSES,
    ProductEvidenceDimension,
    ProductEvidenceFactV2,
    ProductEvidenceProfileV2,
    ProductEvidenceQuality,
    RelationshipAuthority,
    RelationshipRequirement,
    REVIEWABLE_CONFLICT_CLASSES,
    SEMANTIC_OUTCOME_TIER_MATRIX,
    SemanticEvaluationStateV2,
    SemanticEvaluationV2,
    STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_DIMENSIONS,
    STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_FACTS,
    SUBSTATE_RELATIONSHIP_REQUIREMENTS,
    TierSummaryV2,
    UNAVAILABLE_IS_NEVER_NO_MATCH,
    UncertainSubstateV2,
    UnevaluableSubstateV2,
    UI_ATTENTION_ORDER,
    V2Confidence,
    V2SemanticDecision,
    VerifiedSubstateV2,
    authority_tier_badge,
    conflict_class_severity,
    context_provenance_capabilities,
    derive_authority_tier,
    derive_identity_state_v2,
    derive_product_evidence_quality,
    derive_relationship_authority,
    derive_tier_summary,
    deterministic_state_policy,
    has_relationship_authority,
    is_hard_conflict_class,
    is_near_miss_substitution,
    is_near_miss_truncation,
    is_price_dimension_only_class,
    is_reviewable_conflict_class,
    is_v2_semantic_entry_point,
    near_miss_shape,
    semantic_outcome_tier,
    substate_relationship_requirement,
)
from product_intelligence.research.semantic_v2 import (
    CandidateCommercialEvidenceV2,
    CandidateEvidenceSourceV2,
    CandidateObservationFactV2,
    CandidateProductDimensionV2,
    CandidateProductEvidenceV2,
    CandidateSalesUnitEvidenceV2,
    PackagingEvidenceStateV2,
    REASON_CODE_RULES,
    ReviewedTargetContextV2,
    SALES_UNIT_EVIDENCE_UNAVAILABLE,
    SalesUnitKindV2,
    SemanticAttributeDimensionV2,
    SemanticAttributeV2,
    SemanticMatchCaseV2,
    SemanticMatchResponseV2,
    SemanticReasonCodeRuleV2,
    SemanticReasonCodeV2,
    SemanticV2ParseError,
    TargetEvidenceV2,
    TargetIdentifierRelationKindV2,
    build_candidate_commercial_evidence_v2,
    build_candidate_product_evidence_v2,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    is_v2_semantic_eligible,
    parse_semantic_response_v2,
    semantic_reason_code_rule,
    validate_semantic_response_v2,
)
from product_intelligence.research.semantic_decision_record import (
    CanonicalDigestError,
    SemanticDecisionCodecError,
    SemanticDecisionContractAdapter,
    SemanticDecisionReplayError,
    canonical_sha256,
)
from product_intelligence.research.semantic_decision_v1 import (
    AttemptOutcome,
    AttemptRole,
    AUTHORITY_CONTRACT_VERSION,
    FALLBACK_MODEL_V1,
    FALLBACK_PROVIDER_V1,
    PRIMARY_MODEL_V1,
    PRIMARY_PROVIDER_V1,
    PROMPT_VERSION_V1,
    SEMANTIC_CONTRACT_VERSION,
    SEMANTIC_INPUT_SCHEMA_VERSION,
    SEMANTIC_OUTPUT_SCHEMA_VERSION,
    SEMANTIC_V1_ADAPTER,
    SemanticDecisionAttempt,
    SemanticDecisionReplay,
    SemanticDecisionRecordV1,
    SemanticFallbackReason,
    SemanticFailureClass,
    SemanticPromptInput,
    SemanticV1ContractAdapter,
    V1_CONTRACT_BINDING,
    record_input_digest,
    record_output_digest,
    reconstruct_identity_context,
    reconstruct_semantic_evaluation,
    replay_v1_record,
)
from product_intelligence.research.semantic_decision_v2 import (
    AUTHORITY_CONTRACT_VERSION_V2,
    FALLBACK_MODEL_V2,
    FALLBACK_PROVIDER_V2,
    PRIMARY_MODEL_V2,
    PRIMARY_PROVIDER_V2,
    PROMPT_VERSION_V2,
    SEMANTIC_CONTRACT_VERSION_V2,
    SEMANTIC_INPUT_SCHEMA_VERSION_V2,
    SEMANTIC_OUTPUT_SCHEMA_VERSION_V2,
    SEMANTIC_V2_ADAPTER,
    V2_AUTHORITY_QUALIFIED,
    SemanticDecisionReplayV2,
    SemanticDecisionRecordV2,
    SemanticV2ContractAdapter,
    V2_CONTRACT_BINDING,
    encode_v2_payload,
    record_input_digest_v2,
    record_output_digest_v2,
    reconstruct_identity_context_v2,
    reconstruct_semantic_evaluation_v2,
    replay_v2_record,
)
from product_intelligence.research.semantic_decision_codec import (
    SEMANTIC_DECISION_SCHEMA_VERSION,
    adapter_for_record,
    canonical_payload_digest,
    decode_semantic_decision_record,
    encode_semantic_decision_record,
    registered_envelope_schema_versions,
    registered_semantic_contract_adapter,
    supported_contract_bindings,
)
from product_intelligence.research.semantic_decision_replay import (
    SUPPORTED_CONTRACT_BINDINGS,
    replay_semantic_decision,
)
from product_intelligence.research.semantic_decision_v2_fu4 import (
    FALLBACK_MODEL_V2_FU4,
    FALLBACK_PROVIDER_V2_FU4,
    PRIMARY_MODEL_V2_FU4,
    PRIMARY_PROVIDER_V2_FU4,
    PROMPT_VERSION_V2_FU4,
    SEMANTIC_CONTRACT_VERSION_V2_FU4,
    SEMANTIC_INPUT_SCHEMA_VERSION_V2_FU4,
    SEMANTIC_OUTPUT_SCHEMA_VERSION_V2_FU4,
    SEMANTIC_V2_FU4_ADAPTER,
    V2_FU4_AUTHORITY_QUALIFIED,
    V2_FU4_CONTRACT_BINDING,
    SemanticDecisionReplayV2FU4,
    SemanticDecisionRecordV2FU4,
    SemanticV2FU4ContractAdapter,
    encode_v2_fu4_payload,
    record_input_digest_v2_fu4,
    record_output_digest_v2_fu4,
    reconstruct_identity_context_v2_fu4,
    reconstruct_semantic_evaluation_v2_fu4,
    replay_v2_fu4_record,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    AUTHORITY_CONTRACT_VERSION_V2_PERF,
    FALLBACK_MODEL_V2_PERF,
    FALLBACK_PROVIDER_V2_PERF,
    PERF_FINISH_REASON_MAX_LENGTH,
    PRIMARY_MODEL_V2_PERF,
    PRIMARY_PROVIDER_V2_PERF,
    PROMPT_VERSION_V2_PERF,
    SEMANTIC_CONTRACT_VERSION_V2_PERF,
    SEMANTIC_INPUT_SCHEMA_VERSION_V2_PERF,
    SEMANTIC_OUTPUT_SCHEMA_VERSION_V2_PERF,
    SEMANTIC_V2_PERF_ADAPTER,
    V2_PERF_AUTHORITY_QUALIFIED,
    V2_PERF_CONTRACT_BINDING,
    SemanticDecisionAttemptPerf,
    SemanticDecisionReplayV2Perf,
    SemanticDecisionRecordV2Perf,
    SemanticV2PerfContractAdapter,
    encode_v2_perf_payload,
    is_bounded_perf_finish_reason,
    record_input_digest_v2_perf,
    record_output_digest_v2_perf,
    reconstruct_identity_context_v2_perf,
    reconstruct_semantic_evaluation_v2_perf,
    replay_v2_perf_record,
)
from product_intelligence.research.semantic_authority_fu3 import (
    AUTHORITY_CONTRACT_VERSION_V2_FU3,
    AuthorityDecisionV2FU3,
    AuthorityRuleV2FU3,
    IDENTITY_RESOLUTION_BOUND_TABLE,
    IdentityResolutionBoundV2,
    KNOWN_AUTHORITY_CONTRACT_TOKENS,
    SalesUnitAuthorityV2,
    TargetSalesUnitEvidenceSourceV2,
    TargetSalesUnitEvidenceV2,
    TargetSalesUnitFormV2,
    UnknownAuthorityContractTokenError,
    derive_authority_tier_for_contract,
    derive_authority_tier_fu3,
    derive_identity_resolution_bound,
    derive_sales_unit_authority,
    identity_resolution_bound,
    is_known_authority_contract_token,
    sales_unit_authority_from_channel,
)
from product_intelligence.research.sales_unit_extraction import (
    SALES_UNIT_EXTRACTION_SCHEMA_VERSION,
    SalesUnitCueDisposition,
    SalesUnitCueField,
    SalesUnitCueReason,
    SalesUnitCueV1,
    SalesUnitExtractionIntegrityError,
    SalesUnitExtractionResult,
    SalesUnitExtractionState,
    SalesUnitIdentifierFieldNoteV1,
    extract_and_map_sales_unit_evidence,
    extract_sales_unit_evidence,
    sales_unit_channel_from_extraction,
)
from product_intelligence.research.semantic_authority_fu4 import (
    AUTHORITY_CONTRACT_VERSION_V2_FU4,
    AuthorityDecisionV2FU4,
    AuthorityRuleV2FU4,
    BUNDLE_COMPOSITION_EVIDENCE_VERSION_FU4,
    BundleCompositionEvidenceIntegrityError,
    BundleCompositionStateV2FU4,
    BundleQuantityAxisStateV2FU4,
    CandidateBundleCompositionEvidenceV2FU4,
    CandidateCompositionEvidenceBasisV2FU4,
    CompletenessBasisV2FU4,
    CompositionCompletenessAttestationV2FU4,
    EvidenceSideV2FU4,
    KNOWN_AUTHORITY_CONTRACT_TOKENS_FU4,
    QuantityCompletenessAttestationV2FU4,
    QuantityNonMaterialityReasonV2FU4,
    TargetSalesUnitEvidenceV2FU4,
    candidate_composition_from_channel,
    candidate_composition_from_extraction,
    classify_clause_closure,
    derive_authority_tier_for_contract_fu4,
    derive_authority_tier_fu4,
    derive_sales_unit_authority_fu4,
    derive_sales_unit_authority_fu4_case,
    extract_published_bundle_clause,
    is_known_authority_contract_token_fu4,
)
# PRODUCT-INTEL.SEMANTIC-V2-B1 (contract v2-review-admission/1) added the
# pure V2 advisory classification and review-admission engine:
# derive_v2_advisory_classification / is_v2_review_admissible over the
# persisted, verified V2-PERF ledger record + the correctly bound
# assessment (advisory proposal only — no candidate creation, no
# confirmation authority, no pricing authority); SV2-B2-A adds the
# persisted admission representation + the shared verified-admission-
# evidence entry + the pure confirmation verifier (verification and
# representation only — the site-specific loads remain owned by the
# execution / runs layers).
from product_intelligence.research.semantic_v2_review_admission import (
    V2_REVIEW_ADMISSION_CONTRACT,
    V2AdmissionReason,
    V2AdvisoryClassification,
    V2AdvisoryClass,
    V2ConfirmationResult,
    V2ReviewAdmissionDecodeError,
    V2ReviewAdmissionError,
    V2ReviewAdmissionRecord,
    V2ReviewCandidateIdentity,
    V2VerifiedAdmissionEvidence,
    decode_v2_review_admission_record,
    derive_v2_advisory_classification,
    encode_v2_review_admission_record,
    is_v2_review_admissible,
    verify_v2_admission_evidence,
    verify_v2_review_confirmation,
)

__all__ = [
    "ALWAYS_HARD_CONFLICT_CLASSES",
    "ASCII_WHITESPACE",
    "AUTHORITY_TIER_BADGES",
    "AUTHORITY_FATAL_OUTCOMES",
    "AuthorityDecisionV2",
    "AuthorityRuleV2",
    "AuthorityTier",
    "CANONICAL_SEPARATOR",
    "CandidateProductEvidenceSource",
    "COMPATIBILITY_WORDING_VOCABULARY",
    "COMPARABLE_RESULT_SCHEMA_VERSION",
    "CURRENT_PRICE_RESULT_SCHEMA_VERSION",
    "ConflictClass",
    "ConflictSeverity",
    "ConflictSubstateV2",
    "ContextCapability",
    "ContextProvenance",
    "DETERMINISTIC_STATE_POLICIES",
    "DeterministicStatePolicy",
    "ENTERPRISE_SSD_SCHEMA",
    "ENTERPRISE_SSD_SCHEMA_ID",
    "ENTERPRISE_SSD_SCHEMA_VERSION",
    "FORBIDDEN_MARKET_EVIDENCE_HEADLINE",
    "HARD_CONFLICT_SUPERSEDES_HUMAN",
    "HumanReviewStateV2",
    "IdentityRelationshipSignal",
    "IdentityStateAssessmentV2",
    "IdentityStateV2",
    "LEAD_MARKET_EVIDENCE_SUMMARY_TEMPLATE",
    "LEGACY_MACHINE_VERIFIED_LINE_TEMPLATE",
    "MARKET_EVIDENCE_TIERS",
    "MAX_DESCRIPTION_TEXT_LENGTH",
    "NEAR_MISS_SUBSTITUTION_WITHOUT_RELATION_AUTHORITY",
    "NearMissShape",
    "PRESERVED_SEPARATORS",
    "PRICE_DIMENSION_ONLY_CONFLICT_CLASSES",
    "PRICE_RESULT_SCHEMA_VERSION",
    "PRICE_RESULT_SCHEMA_VERSION_2",
    "PRICING_ELIGIBLE_SUMMARY_TEMPLATE",
    "PRICING_ELIGIBLE_TIERS",
    "ProductEvidenceDimension",
    "ProductEvidenceFactV2",
    "ProductEvidenceProfileV2",
    "ProductEvidenceQuality",
    "RelationshipAuthority",
    "RelationshipRequirement",
    "REVIEWABLE_CONFLICT_CLASSES",
    "SEMANTIC_OUTCOME_TIER_MATRIX",
    "SemanticEvaluationStateV2",
    "SemanticEvaluationV2",
    "STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_DIMENSIONS",
    "STRONG_PRODUCT_EVIDENCE_MIN_MATCHED_FACTS",
    "STRUCTURAL_CHARACTERS",
    "SUBSTATE_RELATIONSHIP_REQUIREMENTS",
    "TierSummaryV2",
    "UNAVAILABLE_IS_NEVER_NO_MATCH",
    "UncertainSubstateV2",
    "UnevaluableSubstateV2",
    "UI_ATTENTION_ORDER",
    "V2Confidence",
    "V2SemanticDecision",
    "VerifiedSubstateV2",
    "authority_tier_badge",
    "conflict_class_severity",
    "context_provenance_capabilities",
    "derive_authority_tier",
    "derive_identity_state_v2",
    "derive_product_evidence_quality",
    "derive_relationship_authority",
    "derive_tier_summary",
    "deterministic_state_policy",
    "has_relationship_authority",
    "is_hard_conflict_class",
    "is_near_miss_substitution",
    "is_near_miss_truncation",
    "is_price_dimension_only_class",
    "is_reviewable_conflict_class",
    "is_v2_semantic_entry_point",
    "near_miss_shape",
    "semantic_outcome_tier",
    "substate_relationship_requirement",
    # S2-B: persisted semantic-decision artifact + strict codec + pure
    # replay. S2-B-FU1: the universal envelope (foundation / codec /
    # replay dispatch / adapter registry) is contract-agnostic; the
    # Semantic V1 contract adapter is the first registered version-
    # specific interpretation layer.
    "AttemptOutcome",
    "AttemptRole",
    "AUTHORITY_CONTRACT_VERSION",
    "CanonicalDigestError",
    "FALLBACK_MODEL_V1",
    "FALLBACK_PROVIDER_V1",
    "PRIMARY_MODEL_V1",
    "PRIMARY_PROVIDER_V1",
    "PROMPT_VERSION_V1",
    "SEMANTIC_CONTRACT_VERSION",
    "SEMANTIC_DECISION_SCHEMA_VERSION",
    "SEMANTIC_INPUT_SCHEMA_VERSION",
    "SEMANTIC_OUTPUT_SCHEMA_VERSION",
    "SEMANTIC_V1_ADAPTER",
    "SUPPORTED_CONTRACT_BINDINGS",
    "SemanticDecisionAttempt",
    "SemanticDecisionCodecError",
    "SemanticDecisionContractAdapter",
    "SemanticDecisionRecordV1",
    "SemanticDecisionReplay",
    "SemanticDecisionReplayError",
    "SemanticFallbackReason",
    "SemanticFailureClass",
    "SemanticPromptInput",
    "SemanticV1ContractAdapter",
    "V1_CONTRACT_BINDING",
    "adapter_for_record",
    "canonical_payload_digest",
    "canonical_sha256",
    "decode_semantic_decision_record",
    "encode_semantic_decision_record",
    "reconstruct_identity_context",
    "reconstruct_semantic_evaluation",
    "record_input_digest",
    "record_output_digest",
    "registered_envelope_schema_versions",
    "registered_semantic_contract_adapter",
    "replay_semantic_decision",
    "replay_v1_record",
    "supported_contract_bindings",
    # S2-C: the FINAL Semantic V2 contract (input / output / eligibility /
    # safe evidence builder) and the second registered persistence
    # adapter (SemanticDecisionRecordV2 + V2 replay).
    "REASON_CODE_RULES",
    "CandidateCommercialEvidenceV2",
    "CandidateEvidenceSourceV2",
    "CandidateObservationFactV2",
    "CandidateProductDimensionV2",
    "CandidateProductEvidenceV2",
    "CandidateSalesUnitEvidenceV2",
    "PackagingEvidenceStateV2",
    "ReviewedTargetContextV2",
    "SALES_UNIT_EVIDENCE_UNAVAILABLE",
    "SalesUnitKindV2",
    "TargetEvidenceV2",
    "TargetIdentifierRelationKindV2",
    "SemanticAttributeDimensionV2",
    "SemanticAttributeV2",
    "SemanticMatchCaseV2",
    "SemanticMatchResponseV2",
    "SemanticReasonCodeRuleV2",
    "SemanticReasonCodeV2",
    "SemanticV2ParseError",
    "build_candidate_commercial_evidence_v2",
    "build_candidate_product_evidence_v2",
    "build_semantic_match_case_v2",
    "build_v2_product_evidence_profile",
    "is_v2_semantic_eligible",
    "parse_semantic_response_v2",
    "semantic_reason_code_rule",
    "validate_semantic_response_v2",
    "AUTHORITY_CONTRACT_VERSION_V2",
    "FALLBACK_MODEL_V2",
    "FALLBACK_PROVIDER_V2",
    "PRIMARY_MODEL_V2",
    "PRIMARY_PROVIDER_V2",
    "PROMPT_VERSION_V2",
    "SEMANTIC_CONTRACT_VERSION_V2",
    "SEMANTIC_INPUT_SCHEMA_VERSION_V2",
    "SEMANTIC_OUTPUT_SCHEMA_VERSION_V2",
    "SEMANTIC_V2_ADAPTER",
    "V2_AUTHORITY_QUALIFIED",
    "SemanticDecisionReplayV2",
    "SemanticDecisionRecordV2",
    "SemanticV2ContractAdapter",
    "V2_CONTRACT_BINDING",
    "encode_v2_payload",
    "record_input_digest_v2",
    "record_output_digest_v2",
    "reconstruct_identity_context_v2",
    "reconstruct_semantic_evaluation_v2",
    "replay_v2_record",
    # Q3-B5-P5 R1: the FU4 record / replay adapter (the THIRD registered
    # adapter at the codec's explicit extension point — the separately
    # versioned FU4 authority binding (V2, 2.1, 1, 1,
    # SEMANTIC_AUTHORITY_V2_S2A_FU4), the versioned FU4 typed record
    # (the FU4 derived audit surface + the version-owned authority
    # evidence section), the strict FU4 payload codec, and the FU4 zero-
    # live replay). Registration is NOT qualification:
    # V2_FU4_AUTHORITY_QUALIFIED stays False; the live runtime, the
    # frozen V1 / V2 adapters, and every historical record are
    # unchanged.
    "FALLBACK_MODEL_V2_FU4",
    "FALLBACK_PROVIDER_V2_FU4",
    "PRIMARY_MODEL_V2_FU4",
    "PRIMARY_PROVIDER_V2_FU4",
    "PROMPT_VERSION_V2_FU4",
    "SEMANTIC_CONTRACT_VERSION_V2_FU4",
    "SEMANTIC_INPUT_SCHEMA_VERSION_V2_FU4",
    "SEMANTIC_OUTPUT_SCHEMA_VERSION_V2_FU4",
    "SEMANTIC_V2_FU4_ADAPTER",
    "V2_FU4_AUTHORITY_QUALIFIED",
    "V2_FU4_CONTRACT_BINDING",
    "SemanticDecisionReplayV2FU4",
    "SemanticDecisionRecordV2FU4",
    "SemanticV2FU4ContractAdapter",
    "encode_v2_fu4_payload",
    "record_input_digest_v2_fu4",
    "record_output_digest_v2_fu4",
    "reconstruct_identity_context_v2_fu4",
    "reconstruct_semantic_evaluation_v2_fu4",
    "replay_v2_fu4_record",
    # SEMANTIC-V2-PERF Phase 0 (A1): the versioned per-attempt
    # performance-instrumentation successor of the final V2 record —
    # the FOURTH registered adapter at the codec's explicit extension
    # point, claiming ONLY the recorded output-schema-2 binding (the
    # same semantic contract / prompt / input schema / authority axes;
    # the instrumented execution section carries the bounded
    # per-attempt latency, provider-reported token counts with
    # explicit null = unknown, and the bounded finish reason).
    # Registration is NOT qualification: V2_PERF_AUTHORITY_QUALIFIED
    # stays False; the frozen V1 / V2 / FU4 adapters, the live
    # routing, and every historical record (byte-identical decode +
    # replay) are unchanged.
    "AUTHORITY_CONTRACT_VERSION_V2_PERF",
    "FALLBACK_MODEL_V2_PERF",
    "FALLBACK_PROVIDER_V2_PERF",
    "PERF_FINISH_REASON_MAX_LENGTH",
    "PRIMARY_MODEL_V2_PERF",
    "PRIMARY_PROVIDER_V2_PERF",
    "PROMPT_VERSION_V2_PERF",
    "SEMANTIC_CONTRACT_VERSION_V2_PERF",
    "SEMANTIC_INPUT_SCHEMA_VERSION_V2_PERF",
    "SEMANTIC_OUTPUT_SCHEMA_VERSION_V2_PERF",
    "SEMANTIC_V2_PERF_ADAPTER",
    "V2_PERF_AUTHORITY_QUALIFIED",
    "V2_PERF_CONTRACT_BINDING",
    "SemanticDecisionAttemptPerf",
    "SemanticDecisionReplayV2Perf",
    "SemanticDecisionRecordV2Perf",
    "SemanticV2PerfContractAdapter",
    "encode_v2_perf_payload",
    "is_bounded_perf_finish_reason",
    "record_input_digest_v2_perf",
    "record_output_digest_v2_perf",
    "reconstruct_identity_context_v2_perf",
    "reconstruct_semantic_evaluation_v2_perf",
    "replay_v2_perf_record",
    "AuthorityAttemptResult",
    "AuthorityAuditOutcomeKind",
    "CandidateDisposition",
    "CategorySchema",
    "ComparableCandidate",
    "ComparableCandidateAssessment",
    "ComparableCandidateObservation",
    "ComparableCandidateResult",
    "ComparableCandidateSource",
    "ComparableResearchResult",
    "ComparableResultCodecError",
    "ComparableResultKind",
    "ComparisonState",
    "DatasheetAttemptResult",
    "DatasheetAuditOutcomeKind",
    "EvidenceLayer",
    "EvidenceSource",
    "EvidenceSourceReference",
    "ExtractionMethod",
    "FieldAssessmentResult",
    "IdentityRejectionReason",
    "ListingIdentityAssessment",
    "ListingObservation",
    "NormalizationIssue",
    "NormalizationIssueCode",
    "NormalizedAvailability",
    "NormalizedCondition",
    "NormalizedListingObservation",
    "NormalizedSpecificationObservation",
    "PartNumberMatchAssessment",
    "PriceAggregateBucket",
    "PriceAggregationExclusion",
    "PriceAggregationExclusionReason",
    "PriceAggregationResult",
    "PriceResultCodecError",
    "ProductEnrichmentAudit",
    "ProductSpecificationSet",
    "ResolutionState",
    "SourceAuthority",
    "SpecificationDefinition",
    "SpecificationObservation",
    "SpecificationResolution",
    "SpecificationValue",
    "SpecificationValueKind",
    "aggregate_listing_prices",
    "assess_listing_identity",
    "assess_listing_identities",
    "compare_part_numbers",
    "compare_request_to_candidate",
    "decode_comparable_result",
    "decode_price_aggregation_result",
    "deduplicate_candidate_assessments",
    "encode_comparable_result",
    "encode_price_aggregation_result",
    "encode_price_aggregation_result_v2",
    "extract_enterprise_ssd_candidate_observations",
    "extract_enterprise_ssd_specification_observations",
    "extract_listing_observations",
    "normalize_enterprise_ssd_observation",
    "normalize_enterprise_ssd_observations",
    "normalize_listing_observation",
    "normalize_listing_observations",
    "normalize_part_number",
    "resolve_specification",
    # S2-A-FU3 (Q3-B4-FU1): the separately versioned identity-resolution
    # and sales-unit firewall contract (token
    # SEMANTIC_AUTHORITY_V2_S2A_FU3). Contract-only: unreachable from the
    # live V2 runtime wiring; the frozen S2-A-FU2 derivation and all
    # historical replay behavior are unchanged.
    "AUTHORITY_CONTRACT_VERSION_V2_FU3",
    "AuthorityDecisionV2FU3",
    "AuthorityRuleV2FU3",
    "IDENTITY_RESOLUTION_BOUND_TABLE",
    "IdentityResolutionBoundV2",
    "KNOWN_AUTHORITY_CONTRACT_TOKENS",
    "SalesUnitAuthorityV2",
    "TargetSalesUnitEvidenceSourceV2",
    "TargetSalesUnitEvidenceV2",
    "TargetSalesUnitFormV2",
    "UnknownAuthorityContractTokenError",
    "derive_authority_tier_for_contract",
    "derive_authority_tier_fu3",
    "derive_identity_resolution_bound",
    "derive_sales_unit_authority",
    "identity_resolution_bound",
    "is_known_authority_contract_token",
    "sales_unit_authority_from_channel",
    "SALES_UNIT_EXTRACTION_SCHEMA_VERSION",
    "SalesUnitCueDisposition",
    "SalesUnitCueField",
    "SalesUnitCueReason",
    "SalesUnitCueV1",
    "SalesUnitExtractionIntegrityError",
    "SalesUnitExtractionResult",
    "SalesUnitExtractionState",
    "SalesUnitIdentifierFieldNoteV1",
    "extract_and_map_sales_unit_evidence",
    "extract_sales_unit_evidence",
    "sales_unit_channel_from_extraction",
    # S2-A-FU4 (Q3-B5-P4): the separately versioned bundle-composition
    # authority contract (token SEMANTIC_AUTHORITY_V2_S2A_FU4 — the
    # corrected Q3-B5-P3 design: Blocker A quantity completeness +
    # Blocker B composition completeness). Contract-only: unreachable
    # from the live V2 runtime wiring, the production codec, and the
    # replay registries; the frozen FU2 / FU3 / S2-C / extraction
    # contracts and all historical replay behavior are unchanged.
    "AUTHORITY_CONTRACT_VERSION_V2_FU4",
    "AuthorityDecisionV2FU4",
    "AuthorityRuleV2FU4",
    "BUNDLE_COMPOSITION_EVIDENCE_VERSION_FU4",
    "BundleCompositionEvidenceIntegrityError",
    "BundleCompositionStateV2FU4",
    "BundleQuantityAxisStateV2FU4",
    "CandidateBundleCompositionEvidenceV2FU4",
    "CandidateCompositionEvidenceBasisV2FU4",
    "CompletenessBasisV2FU4",
    "CompositionCompletenessAttestationV2FU4",
    "EvidenceSideV2FU4",
    "KNOWN_AUTHORITY_CONTRACT_TOKENS_FU4",
    "QuantityCompletenessAttestationV2FU4",
    "QuantityNonMaterialityReasonV2FU4",
    "TargetSalesUnitEvidenceV2FU4",
    "candidate_composition_from_channel",
    "candidate_composition_from_extraction",
    "classify_clause_closure",
    "derive_authority_tier_for_contract_fu4",
    "derive_authority_tier_fu4",
    "derive_sales_unit_authority_fu4",
    "derive_sales_unit_authority_fu4_case",
    "extract_published_bundle_clause",
    "is_known_authority_contract_token_fu4",
    # PRODUCT-INTEL.SEMANTIC-V2-B1 — contract v2-review-admission/1.
    "V2_REVIEW_ADMISSION_CONTRACT",
    "V2AdmissionReason",
    "V2AdvisoryClassification",
    "V2AdvisoryClass",
    "V2ReviewAdmissionError",
    "derive_v2_advisory_classification",
    "is_v2_review_admissible",
    # PRODUCT-INTEL.SEMANTIC-V2-B2-A — persisted admission
    # representation + shared verified evidence + pure confirmation
    # verifier (contract v2-review-admission/1, sections 4.2 / 4.3).
    "V2ConfirmationResult",
    "V2ReviewAdmissionDecodeError",
    "V2ReviewAdmissionRecord",
    "V2ReviewCandidateIdentity",
    "V2VerifiedAdmissionEvidence",
    "decode_v2_review_admission_record",
    "encode_v2_review_admission_record",
    "verify_v2_admission_evidence",
    "verify_v2_review_confirmation",
]
