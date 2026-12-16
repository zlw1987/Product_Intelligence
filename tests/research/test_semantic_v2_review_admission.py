"""PRODUCT-INTEL.SEMANTIC-V2-B1 — the pure V2 review admission engine.

Acceptance tests for ``derive_v2_advisory_classification`` /
``is_v2_review_admissible`` (contract ``v2-review-admission/1``) over the
decoded V2-PERF ledger record of record (``SemanticDecisionRecordV2Perf``)
+ the correctly bound frozen 3C assessment.

Pure research layer: NO Django, NO database, NO network, NO live model
calls. Every record here is built through the frozen PERF record
constructor (which re-validates the strict structured V2 response —
hard-conflict MATCHes are unconstructible, and the constructor refusal is
the safety that is tested, never weakened).

Mandatory acceptance coverage (B1 task items 1-20, the pure layer's
share; the persisted-evidence share lives in
``tests/execution/test_semantic_v2_b1_persisted_evidence.py``):

1.  U1 title-MPN MATCH admission
2.  U2 SKU MATCH admission
3.  U3 partial-boundary MATCH admission
4.  U4 description-only MATCH admission (A1 persisted RAW channel)
5.  U4 insufficient evidence refusal (GROUNDED_EVIDENCE_BAR_NOT_MET)
6.  U4 recorded agreement without an applicable evidence channel
    (AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE)
7.  U5 near-miss MATCH admission under the frozen eligibility mapping
8.  REVIEWABLE conflict classified as SUSPECTED, never SAME_PRODUCT
9.  ALWAYS_HARD conflict refusal (the frozen constructor / codec
    refusal — the impossible record is never manufactured)
10. Recorded NO_MATCH refusal
11. Recorded UNCERTAIN refusal
12. Recorded RUNTIME_FAILURE refusal (never reinterpreted as NO_MATCH)
13. Absent ledger refusal (NO_LEDGER_RECORD)
14. Wrong target / source / assessment / run binding
15. Wrong record contract or malformed payload
16. (persisted share) tampered ledger digest
17. Same source/target but wrong persisted assessment evidence
18. (persisted share) schema-1 / schema-2 read compatibility
19. No modification of original V1 review eligibility
20. No candidate-to-price authority promotion
"""

from __future__ import annotations

import ast
import dataclasses
import sys
import uuid
from pathlib import Path

import pytest

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import EvidenceDecision
from product_intelligence.research import (
    ALWAYS_HARD_CONFLICT_CLASSES,
    CandidateEvidenceSourceV2,
    CandidateObservationFactV2,
    CandidateProductEvidenceV2,
    ConflictClass,
    ExtractionMethod,
    FALLBACK_MODEL_V2_PERF,
    FALLBACK_PROVIDER_V2_PERF,
    ListingObservation,
    PRIMARY_MODEL_V2_PERF,
    PRIMARY_PROVIDER_V2_PERF,
    REVIEWABLE_CONFLICT_CLASSES,
    AttemptOutcome,
    AttemptRole,
    IdentityStateAssessmentV2,
    IdentityStateV2,
    ListingIdentityAssessment,
    ProductEvidenceProfileV2,
    SemanticAttributeDimensionV2,
    SemanticAttributeV2,
    SemanticDecisionAttempt,
    SemanticDecisionAttemptPerf,
    SemanticDecisionRecordV2Perf,
    SemanticEvaluationStateV2,
    SemanticEvaluationV2,
    SemanticFailureClass,
    SemanticFallbackReason,
    SemanticReasonCodeV2,
    UncertainSubstateV2,
    V2Confidence,
    V2SemanticDecision,
    V2_PERF_CONTRACT_BINDING,
    assess_listing_identity,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    canonical_payload_digest,
    decode_semantic_decision_record,
    derive_authority_tier,
    derive_identity_state_v2,
    encode_semantic_decision_record,
    normalize_listing_observation,
)
from product_intelligence.research.matching import (
    is_human_review_eligible_assessment,
)
from product_intelligence.research.semantic_decision_record import (
    SemanticDecisionCodecError,
)
from product_intelligence.research.semantic_decision_v1 import (
    SemanticDecisionAttempt,
)
from product_intelligence.research.semantic_decision_v2 import (
    FALLBACK_MODEL_V2,
    FALLBACK_PROVIDER_V2,
    PRIMARY_MODEL_V2,
    PRIMARY_PROVIDER_V2,
    SemanticDecisionRecordV2,
)
from product_intelligence.research.semantic_v2 import (
    SemanticMatchResponseV2,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2_REVIEW_ADMISSION_CONTRACT,
    V2AdmissionReason,
    V2AdvisoryClassification,
    V2AdvisoryClass,
    V2ReviewAdmissionError,
    derive_v2_advisory_classification,
    is_v2_review_admissible,
)

MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "product_intelligence"
    / "research"
    / "semantic_v2_review_admission.py"
)
PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "product_intelligence"

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"
RUN_ID = str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Scenario builders (the real frozen 3C chain — no invented interfaces)
# ---------------------------------------------------------------------------


def _observation(**kw) -> ListingObservation:
    base = dict(
        source_url=URL,
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Generic drive",
        price_text="1500",
        currency_text="USD",
        availability_text="In stock",
        condition_text="New",
    )
    base.update(kw)
    return ListingObservation(**base)


#: The five V2-eligible substate shapes over the frozen 3C chain.
OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
OBS_U2 = _observation(sku_text="SKU-100")
OBS_U3 = _observation(manufacturer_part_number_text="MZ-QL23T800-B")
OBS_U5_NM1 = _observation(manufacturer_part_number_text="MZ-QL23T800B")
OBS_U5_NM2 = _observation(manufacturer_part_number_text="MZ-QL23T801")
OBS_U4 = _observation(product_title="Enterprise NVMe SSD 3.84TB U.2")
OBS_U4_DESC = _observation(
    product_title="Enterprise NVMe SSD 3.84TB U.2",
    description_text=(
        "3.84TB enterprise NVMe SSD, U.2 15mm, PCIe Gen4 x4, "
        "6900/4100 MB/s sequential read/write."
    ),
)
OBS_C1 = _observation(manufacturer_part_number_text="XYZ-999-AAA")


def _assessment(obs: ListingObservation) -> ListingIdentityAssessment:
    return assess_listing_identity(
        REQUEST, normalize_listing_observation(obs)
    )


def _context(obs: ListingObservation) -> IdentityStateAssessmentV2:
    return derive_identity_state_v2(_assessment(obs))


def _profile(obs: ListingObservation) -> ProductEvidenceProfileV2:
    return build_v2_product_evidence_profile(
        observation=normalize_listing_observation(obs).observation,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )


def _case(obs: ListingObservation, *, case_id: str = "sv2b1-0") -> object:
    assessment = _assessment(obs)
    context = _context(obs)
    return build_semantic_match_case_v2(
        case_id=case_id,
        request=REQUEST,
        assessment=assessment,
        context=context,
        product_evidence=_profile(obs),
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )


def _perf_attempt(
    number: int = 1,
    outcome: AttemptOutcome = AttemptOutcome.OK,
    *,
    latency_ms: int = 84728,
    prompt_tokens: int | None = 1234,
    completion_tokens: int | None = 2475,
    finish_reason: str | None = "stop",
) -> SemanticDecisionAttemptPerf:
    role = AttemptRole.PRIMARY if number == 1 else AttemptRole.FALLBACK
    return SemanticDecisionAttemptPerf(
        role=role,
        attempt_number=number,
        provider=(
            PRIMARY_PROVIDER_V2_PERF
            if number == 1
            else FALLBACK_PROVIDER_V2_PERF
        ),
        model=(
            PRIMARY_MODEL_V2_PERF
            if number == 1
            else FALLBACK_MODEL_V2_PERF
        ),
        outcome=outcome,
        latency_ms=latency_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        finish_reason=finish_reason,
    )


def _build_record(
    obs: ListingObservation,
    *,
    case_id: str = "sv2b1-0",
    run_id: str = RUN_ID,
    assessment_index: int = 0,
    evaluation_state: SemanticEvaluationStateV2 = (
        SemanticEvaluationStateV2.EVALUATED
    ),
    decision: V2SemanticDecision | None = V2SemanticDecision.MATCH,
    confidence: V2Confidence | None = V2Confidence.HIGH,
    reason_code: SemanticReasonCodeV2 | None = (
        SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
    ),
    conflict_classes: frozenset[ConflictClass] = frozenset(),
    matched_attributes: tuple[SemanticAttributeV2, ...] = (),
    conflicting_attributes: tuple[SemanticAttributeV2, ...] = (),
    attempts: tuple | None = None,
    fallback_used: bool = False,
    fallback_reason=None,
    error_type=None,
    product=None,
) -> tuple[ListingIdentityAssessment, SemanticDecisionRecordV2Perf]:
    assessment = _assessment(obs)
    context = _context(obs)
    profile = _profile(obs)
    case = _case(obs, case_id=case_id)
    if product is not None:
        case = type(case)(**{**case.__dict__, "candidate_product": product})
    if evaluation_state is SemanticEvaluationStateV2.EVALUATED:
        evaluation = SemanticEvaluationV2.evaluated(
            decision, confidence, conflict_classes
        )
    elif evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE:
        evaluation = SemanticEvaluationV2.runtime_failure()
    else:
        evaluation = SemanticEvaluationV2.not_evaluated()
    tier = derive_authority_tier(
        context, evaluation, case.context_provenances, profile
    )
    if attempts is None:
        if evaluation_state is SemanticEvaluationStateV2.EVALUATED:
            attempts = (_perf_attempt(),)
        elif evaluation_state is SemanticEvaluationStateV2.RUNTIME_FAILURE:
            attempts = (
                _perf_attempt(
                    1,
                    AttemptOutcome.TIMEOUT,
                    latency_ms=300000,
                    prompt_tokens=None,
                    completion_tokens=None,
                    finish_reason=None,
                ),
                _perf_attempt(
                    2,
                    AttemptOutcome.TIMEOUT,
                    latency_ms=300000,
                    prompt_tokens=None,
                    completion_tokens=None,
                    finish_reason=None,
                ),
            )
            fallback_used = True
            # Two-attempt record: the fallback reason must be recorded
            # (the bounded record contract).
            if fallback_reason is None:
                fallback_reason = SemanticFallbackReason.TIMEOUT
        else:
            attempts = ()
    ev = evaluation_state is SemanticEvaluationStateV2.EVALUATED
    record = SemanticDecisionRecordV2Perf.build(
        run_id=run_id,
        assessment_index=assessment_index,
        source_url=case.candidate_source_url,
        case=case,
        evaluation_state=evaluation_state,
        decision=decision if ev else None,
        confidence=confidence if ev else None,
        reason_code=reason_code if ev else None,
        conflict_classes=conflict_classes,
        matched_attributes=matched_attributes,
        conflicting_attributes=conflicting_attributes,
        missing_critical_attributes=(),
        attempts=attempts,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
        error_type=error_type,
        actual_provider=PRIMARY_PROVIDER_V2_PERF if ev else None,
        actual_model=PRIMARY_MODEL_V2_PERF if ev else None,
        evaluation_started_at=(
            None if evaluation_state is not (
                SemanticEvaluationStateV2.EVALUATED
            ) and evaluation_state is not (
                SemanticEvaluationStateV2.RUNTIME_FAILURE
            )
            else "2026-02-10T12:00:00Z"
        ),
        evaluation_finished_at=(
            None if evaluation_state is not (
                SemanticEvaluationStateV2.EVALUATED
            ) and evaluation_state is not (
                SemanticEvaluationStateV2.RUNTIME_FAILURE
            )
            else "2026-02-10T12:01:24.728000Z"
        ),
        product_evidence_quality=tier.product_evidence_quality,
        relationship_authority=tier.relationship_authority,
        authority_tier=tier.tier,
        fired_rules=tier.fired_rules,
    )
    return assessment, record


def _matched(
    dimension: SemanticAttributeDimensionV2, detail: str
) -> SemanticAttributeV2:
    return SemanticAttributeV2(dimension=dimension, detail=detail)


# ===========================================================================
# 1. Contract identity — the versioned vocabulary is frozen
# ===========================================================================


class TestContractIdentity:
    def test_the_contract_identifier_is_versioned(self) -> None:
        assert V2_REVIEW_ADMISSION_CONTRACT == "v2-review-admission/1"

    def test_the_advisory_class_vocabulary_is_exactly_three_members(self) -> None:
        assert {c.value for c in V2AdvisoryClass} == {
            "V2_ADVISORY_SAME_PRODUCT",
            "V2_ADVISORY_VARIANT_SUSPECTED",
            "V2_ADVISORY_VARIANT_VERIFIED",
        }

    def test_the_non_admission_reason_vocabulary_is_bounded(self) -> None:
        assert {r.value for r in V2AdmissionReason} == {
            "NO_LEDGER_RECORD",
            "LEDGER_PENDING",
            "RECORDED_NO_MATCH",
            "RECORDED_UNCERTAIN",
            "RECORDED_RUNTIME_FAILURE",
            "GROUNDED_EVIDENCE_BAR_NOT_MET",
            "AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE",
            "HARD_CONFLICT_POLICY",
        }

    def test_the_classification_carries_the_contract_version(self) -> None:
        assessment, record = _build_record(OBS_U1)
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.contract_version == V2_REVIEW_ADMISSION_CONTRACT

    def test_the_result_is_immutable(self) -> None:
        assessment, record = _build_record(OBS_U1)
        classification = derive_v2_advisory_classification(assessment, record)
        with pytest.raises(dataclasses.FrozenInstanceError):
            classification.advisory_class = V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT

    def test_the_classification_is_a_proposal_not_identity_authority(self) -> None:
        """The result references evidence; it asserts no deterministic
        identity and no price fact (no EvidenceDecision surface, no
        price fields — the field set is the contract shape)."""
        assessment, record = _build_record(OBS_U1)
        classification = derive_v2_advisory_classification(assessment, record)
        assert {f.name for f in dataclasses.fields(classification)} == {
            "contract_version",
            "advisory_class",
            "admission_provenance",
            "not_admitted_reason",
            "recorded_evaluation_state",
            "recorded_decision",
            "recorded_confidence",
            "recorded_conflict_classes",
            "recorded_sales_unit_channel",
            "grounded_evidence_bar_met",
            "agreement_grounded",
        }


# ===========================================================================
# 2. The module is pure research (source-level firewall)
# ===========================================================================


def _imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            modules.add(node.module)
    return modules


def _extract_admission_entry_block(source: str) -> str | None:
    """Return the source of the B1-FU1 F2 ``admit_v2_review_from_
    persisted_run`` function, or ``None`` if absent. Used by the
    firewall test to confirm the bound admission entry is the ONLY
    production-code caller of the pure classification: the function is
    exactly one named caller of ``derive_v2_advisory_classification``."""
    tree = ast.parse(source)
    for node in tree.body:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "admit_v2_review_from_persisted_run"
        ):
            return ast.get_source_segment(source, node) or ""
    return None


#: The classifier symbols whose production CALL SITES the firewall
#: verifies (B1-FU2 F2; extended by SV2-B2-A with the persisted
#: admission record codec, the shared verified-admission-evidence
#: entry, and the pure confirmation verifier — the B2-A approved call
#: sites are the runs-owned review service only, documented below).
_CLASSIFIER_CALL_SITES: frozenset[str] = frozenset(
    {
        "derive_v2_advisory_classification",
        "is_v2_review_admissible",
        # SV2-B2-A (contract v2-review-admission/1, sections 4.2 / 4.3):
        "verify_v2_admission_evidence",
        "verify_v2_review_confirmation",
        "decode_v2_review_admission_record",
        "encode_v2_review_admission_record",
        # SV2-B2-B (the single-sourced structural provenance binding —
        # the confirmation verifier's check 7 + the web supplementary
        # pre-filter):
        "v2_candidate_provenance_fields_bind",
    }
)


def _top_level_function(path: Path, name: str):
    """The top-level function node named ``name`` in one production
    file (AST), or ``None`` if absent."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == name
        ):
            return node
    return None


#: SV2-B2-A: the EXACT narrow runs/ -> pure-research/ import set of the
#: authority-owning review service (contract section 6.4 — "re-pinned
#: by the boundary tests (the recorded runs->research allowlist)").
#: NO runs/ -> execution/ import is introduced: the runs layer owns its
#: loads (model query + digest verification + strict codec dispatch);
#: the pure research layer owns the verification rules (one rule, site-
#: specific loading wrappers). Re-pinned here AND in
#: tests/runs/test_research_run_boundaries.py::test_runs_research_
#: import_allowlist (two pins, one recorded truth).
# SV2-B2-B (recorded B2-B evolution): the B2-A confirm-guard call
# sites (decode_v2_review_admission_record / verify_v2_review_
# confirmation) moved to the SHARED V2 persisted-state verification
# (runs/semantic_v2_price_authority.py — the trusted price-authority
# service; one verification rule, not separately evolving
# confirmation and pricing rules), so the review service's recorded
# import set carries the producer symbols only.
_B2A_RUNS_RESEARCH_IMPORT_ALLOWLIST: dict[str, frozenset[str]] = {
    "product_intelligence.research.price_result_codec": frozenset(
        {"PriceResultCodecError", "decode_price_aggregation_result"}
    ),
    "product_intelligence.research.semantic_decision_codec": frozenset(
        {"SemanticDecisionCodecError", "canonical_payload_digest", "decode_semantic_decision_record"}
    ),
    "product_intelligence.research.semantic_v2_review_admission": frozenset(
        {
            "V2_REVIEW_ADMISSION_CONTRACT",
            "V2AdvisoryClass",
            "V2ReviewAdmissionRecord",
            "encode_v2_review_admission_record",
            "is_v2_review_admissible",
            "verify_v2_admission_evidence",
        }
    ),
}

#: SV2-B2-B (recorded B2-B evolution): the trusted V2 price-authority
#: service (runs/semantic_v2_price_authority.py) — the runs-owned
#: half of the version-first price boundary (the trusted
#: persisted-state verification + the partition over it). The shared
#: V2 persisted-state verification REUSES the B2-A confirmation
#: verification logic (ONE rule — the confirm guard and the price
#: partition both run it); the versioned reviewed-price/2 +
#: compact-quote/2 pure boundary and the variant-offer projection are
#: the research-layer half it invokes. The exact recorded narrow
#: import set (re-pinned in
#: tests/runs/test_research_run_boundaries.py::test_runs_research_
#: import_allowlist — two pins, one recorded truth).
_B2B_RUNS_PRICE_AUTHORITY_IMPORT_ALLOWLIST: dict[str, frozenset[str]] = {
    "product_intelligence.research.compact_quote": frozenset(
        {"CompactQuoteProjectionError"}
    ),
    "product_intelligence.research.matching": frozenset(
        {"ListingIdentityAssessment"}
    ),
    "product_intelligence.research.price_result_codec": frozenset(
        {
            "PriceAggregationResult",
            "PriceResultCodecError",
            "decode_price_aggregation_result",
        }
    ),
    "product_intelligence.research.semantic_decision_codec": frozenset(
        {"SemanticDecisionCodecError", "canonical_payload_digest", "decode_semantic_decision_record"}
    ),
    "product_intelligence.research.semantic_v2_price_authority": frozenset(
        {
            "REVIEWED_PRICE_V2_CONTRACT",
            "SUSPECTED_VARIANT_OFFER_LABEL",
            "ReviewedPriceIndexAuthorization",
            "V2PartitionRefusal",
            "V2PartitionRefusalReason",
            "V2ReviewPricePartitions",
            "V2VariantOffer",
            "format_v2_sales_unit_evidence",
        }
    ),
    "product_intelligence.research.semantic_v2_review_admission": frozenset(
        {
            "V2AdvisoryClass",
            "V2ReviewAdmissionDecodeError",
            "V2ReviewCandidateIdentity",
            "decode_v2_review_admission_record",
            "v2_candidate_provenance_fields_bind",
            "verify_v2_review_confirmation",
        }
    ),
    "product_intelligence.research.working_quote_policy": frozenset(
        {"has_hard_identity_conflict"}
    ),
}


def _bound_admission_entry_function(path: Path):
    """The top-level ``admit_v2_review_from_persisted_run`` function
    node of the bound-entry file (AST), or ``None`` if absent."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "admit_v2_review_from_persisted_run"
        ):
            return node
    return None


def _classifier_call_sites(path: Path) -> list[tuple[int, str]]:
    """B1-FU2 F2: AST-verified CALL SITES of the classifier symbols in
    one production file.

    Returns ``(line, symbol)`` for every ``ast.Call`` whose callee is
    (a) a bare name bound by a from-import to one of the symbols, or
    (b) an attribute access on a module alias that names one. This
    verifies ACTUAL invocations — a function name in a comment,
    string, docstring, annotation, or bare expression is not a call
    site and does not count. Outside the explicitly authorized bound
    admission entry, zero call sites are permitted in production
    code."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    name_to_symbol: dict[str, str] = {}
    module_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in _CLASSIFIER_CALL_SITES:
                    name_to_symbol[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if (
                    alias.name
                    == "product_intelligence.research.semantic_v2_"
                    "review_admission"
                ):
                    module_aliases.add(
                        alias.asname or alias.name.rsplit(".", 1)[-1]
                    )
    sites: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in name_to_symbol:
            sites.append((node.lineno, name_to_symbol[func.id]))
        elif isinstance(func, ast.Attribute) and func.attr in _CLASSIFIER_CALL_SITES:
            if isinstance(func.value, ast.Name) and func.value.id in module_aliases:
                sites.append((node.lineno, func.attr))
    return sites


class TestModulePurity:
    def test_imports_only_stdlib_and_product_intelligence(self) -> None:
        modules = _imported_modules(MODULE_PATH)
        disallowed = {
            module
            for module in modules
            if module.split(".")[0] != "product_intelligence"
            and module.split(".")[0] not in sys.stdlib_module_names
            and not module.split(".")[0].startswith("_")
        }
        assert not disallowed, f"imports {sorted(disallowed)}"

    def test_imports_no_forbidden_surface(self) -> None:
        modules = _imported_modules(MODULE_PATH)
        for forbidden in (
            "django",
            "product_intelligence.runs",
            "product_intelligence.providers",
            "product_intelligence.web",
            "product_intelligence.execution",
            "product_intelligence.evaluation",
            "product_intelligence.semantic",
        ):
            offending = {
                module
                for module in modules
                if module == forbidden or module.startswith(f"{forbidden}.")
            }
            assert not offending, f"imports {sorted(offending)}"

    def test_performs_no_network_or_file_io(self) -> None:
        modules = _imported_modules(MODULE_PATH)
        forbidden = {
            "requests",
            "httpx",
            "urllib",
            "urllib3",
            "socket",
            "ssl",
            "http",
            "sqlite3",
            "os",
            "shutil",
            "tempfile",
            "subprocess",
            "webbrowser",
        }
        offending = {
            module
            for module in modules
            for name in forbidden
            if module == name or module.startswith(f"{name}.")
        }
        assert not offending, f"imports I/O modules {sorted(offending)}"

    def test_reads_no_clock(self) -> None:
        source = MODULE_PATH.read_text(encoding="utf-8")
        for token in (
            "utcnow",
            "datetime.now",
            "time.time",
            "time.monotonic",
            "perf_counter",
            "timezone.now",
        ):
            assert token not in source, f"reads a clock: {token!r}"

    def test_owns_no_fuzzy_or_similarity_surface(self) -> None:
        """U5 eligibility is the frozen S2-A near-miss derivation only;
        there is no edit-distance / similarity / token surface here."""
        source = MODULE_PATH.read_text(encoding="utf-8")
        for token in (
            "difflib",
            "SequenceMatcher",
            "levenshtein",
            "jaro",
            "edit_distance",
        ):
            assert token not in source.lower(), token

    def test_imports_no_pricing_authority_surface(self) -> None:
        """A V2 outcome has no path to pricing authority through this
        module: it names no aggregation / price-result / review-write
        surface (item 20)."""
        modules = _imported_modules(MODULE_PATH)
        for forbidden in (
            "product_intelligence.research.aggregation",
            "product_intelligence.execution.aggregation",
            "product_intelligence.research.price_result_codec",
            "product_intelligence.runs",
        ):
            offending = {
                module
                for module in modules
                if module == forbidden or module.startswith(f"{forbidden}.")
            }
            assert not offending, f"imports {sorted(offending)}"

    def test_no_production_authority_surface_imports_the_module(self) -> None:
        """B1 wires the classifier into NO active production path: no
        execution / runs / web / semantic module references it (source-
        level firewall — the research package export surface is the
        public API, not a wiring).

        B1-FU1 F2 excepts ONE explicit integration: the bounded
        admission entry ``admit_v2_review_from_persisted_run`` in
        ``product_intelligence/execution/semantic_decision_persistence.py``
        — the trusted offline integration path that freshly loads the
        persisted ResearchRun (the caller instance contributes its
        identifier only), the run's OWN persisted snapshot through an
        explicit run-bound query, and the ledger via
        ``load_semantic_decision`` (B1-FU2 F1). The exception is
        named, the function name is checked for, the absence of every
        other classifier symbol in the file is still asserted, and
        (B1-FU2 F2) the ACTUAL call sites are verified at the AST
        level: exactly one production call of the pure derivation —
        inside the bound admission entry — and zero production calls
        of the admission predicate anywhere.

        SV2-B2-A evolves the firewall through EXACTLY two documented,
        AST-verified exceptions (the firewall is not removed and not
        replaced with a permissive scan — every other production file
        still names no classifier symbol and carries no call site):

        * the B1 bound admission entry (above — unchanged); and
        * ``product_intelligence/runs/ai_assisted_review.py`` — the
          runs-owned review service, the authority-owning site of the
          policy-first confirmation boundary (contract section 4.2,
          final gate R1) and the runs-owned V2 review-candidate
          producer (sections 4.2 / 4.9): the approved B2-A call sites
          — ``verify_v2_admission_evidence`` / ``is_v2_review_
          admissible`` / ``encode_v2_review_admission_record`` inside
          ``create_v2_review_candidates``, and ``decode_v2_review_
          admission_record`` / ``verify_v2_review_confirmation``
          inside the confirm guard — each exactly once, each inside
          its approved function; no raw-derivation call; the exact
          narrow runs/ -> pure-research/ import set (re-pinned in
          tests/runs/test_research_run_boundaries.py); no execution
          import.

        No V2_PRIMARY activation path exists outside the persisted
        policy column (default V1_FIRST): the producer and the
        confirmation guard run only where the contract authorizes
        them (mandatory negative checks N1 / N2 / N3)."""
        source_files = (
            list((PACKAGE_ROOT / "execution").glob("*.py"))
            + list((PACKAGE_ROOT / "runs").glob("*.py"))
            + list((PACKAGE_ROOT / "web").glob("*.py"))
            + list((PACKAGE_ROOT / "semantic").glob("*.py"))
            + [(PACKAGE_ROOT / "research" / "__init__.py")]
        )
        for path in source_files:
            if path.name == "__init__.py" and path.parent.name == "research":
                # The research package export is the sanctioned public
                # API surface (S2-A precedent: "called by nothing in
                # production" is proven by the scan of every OTHER
                # layer, not by the package face itself).
                continue
            source = path.read_text(encoding="utf-8")
            if (
                path.name == "semantic_decision_persistence.py"
                and "admit_v2_review_from_persisted_run" in source
            ):
                # The B1-FU1 F2 / B1-FU2 EXPLICIT exception: the bound
                # admission entry IS the trusted integration the task
                # authorizes (no production wiring — only the offline
                # integration tests in ``tests/execution/test_``
                # ``semantic_v2_b1_persisted_evidence.py`` exercise
                # it).
                assert (
                    "derive_v2_advisory_classification" in source
                    or "is_v2_review_admissible" in source
                ), path
                # The bound admission entry is the only authorized
                # caller of the pure classification in production
                # code. Every other classifier symbol remains
                # forbidden in this file (no inline
                # classification, no other entry points, no
                # is_v2_review_admissible use outside the one named
                # function).
                admission_block = _extract_admission_entry_block(source)
                assert admission_block is not None, path
                assert (
                    admission_block.count(
                        "derive_v2_advisory_classification"
                    )
                    == 1
                ), path
                # The admission predicate has NO production use: the
                # entry invokes the derivation directly (the predicate
                # is the pure-layer convenience over it).
                assert "is_v2_review_admissible" not in source, path
                # B1-FU2 F2: verify the ACTUAL call sites (AST), not
                # merely the presence of the function name in one
                # source block: exactly ONE production call site of
                # the pure derivation — inside the bound admission
                # entry — and ZERO call sites of the admission
                # predicate anywhere in the file.
                sites = _classifier_call_sites(path)
                assert len(sites) == 1, path
                line, symbol = sites[0]
                assert symbol == "derive_v2_advisory_classification", path
                entry = _bound_admission_entry_function(path)
                assert entry is not None, path
                assert entry.lineno <= line <= entry.end_lineno, path
                continue
            if path.name == "ai_assisted_review.py" and (
                "semantic_v2_review_admission" in source
            ):
                # SV2-B2-A EXPLICIT exception (documented + tested;
                # evolved by SV2-B2-B — recorded): the runs-owned
                # review service IS the authority-owning site of the
                # policy-first confirmation boundary (contract section
                # 4.2, final gate R1) and the runs-owned V2
                # review-candidate producer (sections 4.2 / 4.9). The
                # narrow runs/ -> pure-research/ import set is re-
                # pinned by test_runs_research_import_allowlist
                # (tests/runs/test_research_run_boundaries.py). The
                # ACTUAL call sites (AST) are exactly the approved B2-A
                # PRODUCER set, each exactly once, each inside its
                # approved function:
                #   * verify_v2_admission_evidence — the producer
                #     (create_v2_review_candidates): the shared pure
                #     verification (record gate + complete evidence
                #     binding + derivation) over the site-verified row
                #     identity facts;
                #   * is_v2_review_admissible — the producer (the
                #     contract admission predicate over the persisted,
                #     verified inputs);
                #   * encode_v2_review_admission_record — the producer
                #     (the immutable metadata written exactly once at
                #     creation).
                # SV2-B2-B: the B2-A confirm-guard call sites
                # (decode_v2_review_admission_record /
                # verify_v2_review_confirmation) MOVED to the SHARED
                # V2 persisted-state verification in
                # runs/semantic_v2_price_authority.py (one
                # verification rule, not separately evolving
                # confirmation and pricing rules — the confirm guard
                # now delegates to it; the price partition runs the
                # same rule at read time).
                expected_sites = {
                    "verify_v2_admission_evidence": "create_v2_review_candidates",
                    "is_v2_review_admissible": "create_v2_review_candidates",
                    "encode_v2_review_admission_record": "create_v2_review_candidates",
                }
                sites = _classifier_call_sites(path)
                assert {
                    symbol for _line, symbol in sites
                } <= set(expected_sites), sites
                for line, symbol in sites:
                    fn = _top_level_function(path, expected_sites[symbol])
                    assert (
                        fn is not None and fn.lineno <= line <= fn.end_lineno
                    ), (path, symbol, line)
                for symbol in expected_sites:
                    assert sum(
                        1 for _line, s in sites if s == symbol
                    ) == 1, (symbol, sites)
                # The raw derivation is NOT called in the runs service:
                # the service composes the shared verified-evidence
                # entry / confirmation verifier (one rule, site-
                # specific loading wrappers).
                assert "derive_v2_advisory_classification" not in source, path
                # The runs service imports the admission module through
                # the exact recorded narrow set (no other research
                # module, no execution import — the runs layer owns its
                # loads).
                tree = ast.parse(source)
                research_imports: dict[str, set[str]] = {}
                execution_imports: list[str] = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        if node.module.startswith(
                            "product_intelligence.research"
                        ):
                            research_imports.setdefault(node.module, set()).update(
                                a.asname or a.name for a in node.names
                            )
                        elif node.module.startswith(
                            "product_intelligence.execution"
                        ):
                            execution_imports.append(node.module)
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name.startswith(
                                "product_intelligence.execution"
                            ):
                                execution_imports.append(alias.name)
                assert not execution_imports, (path, execution_imports)
                assert research_imports == {
                    module: set(symbols)
                    for module, symbols in _B2A_RUNS_RESEARCH_IMPORT_ALLOWLIST.items()
                }, (path, research_imports)
                continue
            if path.parent.name == "web" and (
                "semantic_v2_review_admission" in source
            ):
                # SV2-B2-B EXPLICIT exception (documented + tested):
                # the web LIVE REPORT names the admission module for
                # the POLICY-AWARE DISPLAY ONLY — the strict decode of
                # each V2 candidate's persisted advisory class
                # (decode_v2_review_admission_record + its bounded
                # decode error) drives the review-section routing and
                # the truthful "AI match is a proposal" presentation.
                # The web NEVER calls the classifier / admission
                # predicate / verification rules / provenance binding
                # (zero AST call sites for those), and names no other
                # admission symbol (the price authority is the runs-
                # owned service + the versioned pure boundary, never
                # the web). The ONLY call site permitted in the web
                # layer is the display decode — exactly once.
                assert (
                    "derive_v2_advisory_classification" not in source
                    and "is_v2_review_admissible" not in source
                    and "verify_v2_review_confirmation" not in source
                    and "verify_v2_admission_evidence" not in source
                    and "encode_v2_review_admission_record" not in source
                    and "v2_candidate_provenance_fields_bind" not in source
                ), path
                web_sites = _classifier_call_sites(path)
                assert {symbol for _line, symbol in web_sites} <= {
                    "decode_v2_review_admission_record"
                }, web_sites
                assert sum(
                    1 for _line, symbol in web_sites
                    if symbol == "decode_v2_review_admission_record"
                ) == 1, web_sites
                web_tree = ast.parse(source)
                web_admission_imports: set[str] = set()
                for node in ast.walk(web_tree):
                    if (
                        isinstance(node, ast.ImportFrom)
                        and node.module
                        == "product_intelligence.research.semantic_v2_review_admission"
                    ):
                        web_admission_imports.update(
                            a.asname or a.name for a in node.names
                        )
                assert web_admission_imports == {
                    "V2ReviewAdmissionDecodeError",
                    "decode_v2_review_admission_record",
                }, (path, web_admission_imports)
                continue
            if path.name == "semantic_v2_price_authority.py" and (
                "semantic_v2_review_admission" in source
            ):
                # SV2-B2-B EXPLICIT exception (documented + tested):
                # the trusted V2 price-authority service (the runs-
                # owned half of the version-first price boundary —
                # contract section 4.7, R3 as amended by B2-B: the
                # production authority entry owns BOTH the trusted
                # persisted-state verification and the invocation of
                # the pure calculation over that verified state). The
                # shared V2 persisted-state verification
                # (verify_v2_confirmation_persisted_state) REUSES the
                # B2-A confirmation verification logic (ONE rule — the
                # confirm guard and the price partition both run it):
                #   * decode_v2_review_admission_record — the shared
                #     verification (the strict decode — a malformed
                #     field fails closed at the service, never at the
                #     web);
                #   * verify_v2_review_confirmation — the shared
                #     verification (the pure verifier: ledger binding
                #     + provenance binding + admission-class
                #     re-derivation + equality with the persisted
                #     classification);
                #   * v2_candidate_provenance_fields_bind — the web
                #     supplementary pre-filter wrapper
                #     (v2_candidate_structurally_binds — the single-
                #     sourced structural binding, no FU3B re-check).
                # The versioned reviewed-price/2 + compact-quote/2
                # pure boundary is the RESEARCH layer the service
                # invokes (the exact recorded narrow import set —
                # re-pinned by test_runs_research_import_allowlist);
                # the legacy v1 price-authority functions are NOT
                # imported or invoked here (N3 / negative case 21).
                expected_sites = {
                    "decode_v2_review_admission_record": "verify_v2_confirmation_persisted_state",
                    "verify_v2_review_confirmation": "verify_v2_confirmation_persisted_state",
                    "v2_candidate_provenance_fields_bind": "v2_candidate_structurally_binds",
                }
                sites = _classifier_call_sites(path)
                assert {
                    symbol for _line, symbol in sites
                } <= set(expected_sites), sites
                for line, symbol in sites:
                    fn = _top_level_function(path, expected_sites[symbol])
                    assert (
                        fn is not None and fn.lineno <= line <= fn.end_lineno
                    ), (path, symbol, line)
                for symbol in expected_sites:
                    assert sum(
                        1 for _line, s in sites if s == symbol
                    ) == 1, (symbol, sites)
                # The raw derivation is NOT called in the price
                # authority service: the service composes the shared
                # verified evidence / confirmation verifier (one
                # rule, site-specific loading wrappers).
                assert "derive_v2_advisory_classification" not in source, path
                assert "is_v2_review_admissible" not in source, path
                assert "verify_v2_admission_evidence" not in source, path
                assert "encode_v2_review_admission_record" not in source, path
                # The exact recorded narrow research import set (no
                # execution import — the runs layer owns its loads).
                tree = ast.parse(source)
                research_imports: dict[str, set[str]] = {}
                execution_imports: list[str] = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        if node.module.startswith(
                            "product_intelligence.research"
                        ):
                            research_imports.setdefault(node.module, set()).update(
                                a.asname or a.name for a in node.names
                            )
                        elif node.module.startswith(
                            "product_intelligence.execution"
                        ):
                            execution_imports.append(node.module)
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name.startswith(
                                "product_intelligence.execution"
                            ):
                                execution_imports.append(alias.name)
                assert not execution_imports, (path, execution_imports)
                assert research_imports == {
                    module: set(symbols)
                    for module, symbols in _B2B_RUNS_PRICE_AUTHORITY_IMPORT_ALLOWLIST.items()
                }, (path, research_imports)
                continue
            if path.name == "semantic_v2_review_surface.py" and (
                "semantic_v2_review_admission" in source
            ):
                # SV2-F-FU1 F1 EXPLICIT exception (documented + tested
                # — the recorded firewall-evolution pattern of B1-FU1
                # F2 / B2-A / B2-B): the trusted read-only semantic-
                # evaluation display surface (the runs-owned projection
                # of the persisted ledger / candidate / snapshot state
                # for the report presentation) reuses the EXISTING
                # complete trusted evidence-binding rule to verify
                # every V2-family ledger row before any fact of it is
                # displayed (the SV2-F independent-review F1 amendment:
                # the run / index / source-URL binding alone was
                # insufficient — a stale or foreign record can share
                # all three while describing a different target or
                # candidate product evidence). The surface names
                # exactly two admission-module symbols (the recorded
                # narrow set — re-pinned in
                # tests/runs/test_research_run_boundaries.py::
                # test_runs_research_import_allowlist):
                #   * verify_v2_record_evidence_binding — the shared
                #     pure COMPLETE evidence binding (the record-
                #     contract gate, the complete candidate evidence
                #     binding, the source / target / assessment / run
                #     / index / request-description / deterministic-
                #     context binding) — NOT a classifier symbol: it
                #     performs no classification derivation, so the B1
                #     classifier firewall (exactly one production
                #     derivation call site, inside the bound admission
                #     entry) is preserved;
                #   * V2AdvisoryClass — the persisted advisory-class
                #     vocabulary (the disposition dispatch over the
                #     verified persisted metadata the shared runs-
                #     owned read-side verification returns — the F2
                #     amendment reuses verify_v2_confirmation_
                #     persisted_state, never the classifier).
                # The ACTUAL call sites (AST) are verified: exactly
                # ONE production call of the shared binding rule —
                # inside _verify_ledger_row — and ZERO call sites of
                # any classifier symbol.
                tree = ast.parse(source)
                admission_imports: set[str] = set()
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.ImportFrom)
                        and node.module
                        == "product_intelligence.research.semantic_v2_"
                        "review_admission"
                    ):
                        admission_imports.update(
                            a.asname or a.name for a in node.names
                        )
                assert admission_imports == {
                    "V2AdvisoryClass",
                    "verify_v2_record_evidence_binding",
                }, (path, admission_imports)
                binding_sites = [
                    node.lineno
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id
                    == "verify_v2_record_evidence_binding"
                ]
                assert len(binding_sites) == 1, (path, binding_sites)
                fn = _top_level_function(path, "_verify_ledger_row")
                assert (
                    fn is not None
                    and fn.lineno <= binding_sites[0] <= fn.end_lineno
                ), (path, binding_sites[0])
                # The classifier is untouched: zero call sites of any
                # classifier symbol, and no raw-derivation / predicate
                # / verification / codec / provenance symbol named.
                assert not _classifier_call_sites(path), path
                for symbol in (
                    "derive_v2_advisory_classification",
                    "is_v2_review_admissible",
                    "verify_v2_review_confirmation",
                    "verify_v2_admission_evidence",
                    "encode_v2_review_admission_record",
                    "decode_v2_review_admission_record",
                    "v2_candidate_provenance_fields_bind",
                ):
                    assert symbol not in source, (path, symbol)
                continue
            assert "semantic_v2_review_admission" not in source, path
            assert "derive_v2_advisory_classification" not in source, path
            assert "is_v2_review_admissible" not in source, path
            # B1-FU2 F2: AST-verified call sites — the name-presence
            # asserts above remain, and this additionally proves no
            # production CALL of the classifier exists outside the
            # explicitly authorized bound admission entry.
            assert not _classifier_call_sites(path), path

    def test_the_frozen_v1_surface_is_untouched_by_b1(self) -> None:
        """Item 19: the V1 review-eligibility surface names no B1
        symbol (the V1 predicates are byte-identical in behavior; the
        source-level pin proves no V2 authority leaked into them).

        SV2-B2-A DOCUMENTED EXCEPTION (narrow, AST-verified): the
        runs-owned review service ``runs/ai_assisted_review.py`` IS the
        authority-owning site of the policy-first confirmation boundary
        and the V2 candidate producer (contract section 4.2 / 4.9) —
        it references the v2-review-admission/1 symbols through the
        EXACT narrow runs/ -> pure-research/ import set (re-pinned
        below and in tests/runs/test_research_run_boundaries.py). The
        V1 PREDICATE surface (``research/matching.py`` +
        ``research/identity.py``) remains untouched: it names no V2
        symbol and no B1 symbol — the V1 predicates stay the sole
        authority for V1 (FU3B) candidates."""
        for path in (
            PACKAGE_ROOT / "research" / "matching.py",
            PACKAGE_ROOT / "research" / "identity.py",
        ):
            source = path.read_text(encoding="utf-8")
            assert "semantic_v2_review_admission" not in source, path.name
            assert "V2AdvisoryClass" not in source, path.name
            assert "v2-review-admission" not in source, path.name
        # The runs service: the approved B2-A references ONLY — the
        # exact recorded narrow import set (no other research module,
        # no execution import, no V1-predicate extension).
        service_path = PACKAGE_ROOT / "runs" / "ai_assisted_review.py"
        service_source = service_path.read_text(encoding="utf-8")
        service_tree = ast.parse(service_source)
        service_research_imports: dict[str, set[str]] = {}
        for node in ast.walk(service_tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith("product_intelligence.research"):
                    service_research_imports.setdefault(
                        node.module, set()
                    ).update(a.asname or a.name for a in node.names)
        assert service_research_imports == {
            module: set(symbols)
            for module, symbols in _B2A_RUNS_RESEARCH_IMPORT_ALLOWLIST.items()
        }, (service_path, service_research_imports)
        for symbol in (
            "is_human_review_eligible_assessment",
            "is_review_candidate_binding_valid",
        ):
            assert symbol not in service_source, (
                service_path.name,
                symbol,
                "the V1 predicates are not extended; the service owns "
                "the review-write path only",
            )


# ===========================================================================
# 3. Item 19 — no modification of original V1 review eligibility
# ===========================================================================


class TestV1EligibilityUnchanged:
    @pytest.mark.parametrize(
        "obs,expected",
        [
            (OBS_U1, True),  # REJECTED + NO_EXPLICIT_MPN + TITLE_TEXT
            (OBS_U2, True),  # REJECTED + NO_EXPLICIT_MPN + SKU_FIELD
            (OBS_U3, True),  # REJECTED + PARTIAL_MPN_ONLY
            (OBS_U4, False),  # REJECTED + NO_EXPLICIT_MPN + NONE
            (OBS_U5_NM1, False),  # REJECTED + MPN_MISMATCH
            (OBS_U5_NM2, False),  # REJECTED + MPN_MISMATCH
            (OBS_C1, False),  # REJECTED + MPN_MISMATCH (out of shape)
        ],
        ids=[
            "u1-title-mpn",
            "u2-sku",
            "u3-partial",
            "u4-no-mpn",
            "u5-nm1",
            "u5-nm2",
            "c1-out-of-shape",
        ],
    )
    def test_the_frozen_v1_predicate_keeps_the_fu3b_triple(
        self, obs, expected
    ) -> None:
        assert is_human_review_eligible_assessment(_assessment(obs)) is expected

    def test_u4_and_u5_v2_admission_does_not_make_them_v1_eligible(self) -> None:
        """The V2 boundary is separate: the assessments the V2 engine
        admits that the V1 predicate excludes (U4 / U5) stay excluded
        from V1 (and the V1-eligible U1 / U2 / U3 stay V1-eligible) —
        no implicit V2 authority in the V1 predicate, no extension."""
        for obs in (OBS_U4, OBS_U5_NM1, OBS_U5_NM2):
            assessment = _assessment(obs)
            assert is_human_review_eligible_assessment(assessment) is False
            assert _context(obs).state is IdentityStateV2.DETERMINISTIC_UNCERTAIN


# ===========================================================================
# 4. Items 1-3, 7 — U1 / U2 / U3 / U5 MATCH admission
# ===========================================================================


class TestSameProductAdmission:
    @pytest.mark.parametrize(
        "obs,expected_provenance",
        [
            (OBS_U1, UncertainSubstateV2.U1_TITLE_MPN),
            (OBS_U2, UncertainSubstateV2.U2_SKU_ONLY),
            (OBS_U3, UncertainSubstateV2.U3_PARTIAL_BOUNDARY),
            (OBS_U5_NM1, UncertainSubstateV2.U5_NEAR_MISS_MPN),
            (OBS_U5_NM2, UncertainSubstateV2.U5_NEAR_MISS_MPN),
        ],
        ids=["u1-title-mpn", "u2-sku", "u3-partial", "u5-nm1", "u5-nm2"],
    )
    def test_recorded_match_admits_same_product(
        self, obs, expected_provenance
    ) -> None:
        assessment, record = _build_record(obs)
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is expected_provenance
        assert classification.not_admitted_reason is None
        assert is_v2_review_admissible(assessment, record) is True
        # The grounded bar does not apply outside U4 (the identifier
        # evidence is in the frozen derivation).
        assert classification.grounded_evidence_bar_met is None
        assert classification.agreement_grounded is None
        # The recorded audit fields ride along (display + audit only).
        assert classification.recorded_decision is V2SemanticDecision.MATCH
        assert classification.recorded_confidence is V2Confidence.HIGH
        assert classification.recorded_conflict_classes == frozenset()
        assert (
            classification.recorded_sales_unit_channel.state.value
            == "UNAVAILABLE"
        )

    def test_u2_sku_equals_target_signal_admits(self) -> None:
        """The frozen U2 primary-signal split: a SKU that establishes
        frozen-2A identity with the target (SKU_EQUALS_TARGET) is the
        same U2 provenance — admitted on the recorded MATCH like every
        other U2 shape (the signal is recorded, never authority)."""
        obs = _observation(sku_text="MZ-QL23T800")
        context = _context(obs)
        assert context.primary_relationship_signal.value == "SKU_EQUALS_TARGET"
        assessment, record = _build_record(obs)
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U2_SKU_ONLY
        )

    def test_u5_eligibility_is_the_frozen_derivation_only(self) -> None:
        """The near-miss shapes admitted are exactly the frozen S2-A
        NM-1 / NM-2; every other explicit MPN conflict is C1 (not
        V2-execution-eligible — no ledger row can describe it) and the
        engine refuses a C1 assessment against a U5 record (item 7 /
        'do not expand eligibility to otherwise excluded C1
        conflicts')."""
        assert _context(OBS_U5_NM1).primary_relationship_signal.value == (
            "NEAR_MISS_TRUNCATION"
        )
        assert _context(OBS_U5_NM2).primary_relationship_signal.value == (
            "NEAR_MISS_SUBSTITUTION"
        )
        c1 = _context(OBS_C1)
        assert c1.state is IdentityStateV2.DETERMINISTIC_CONFLICT
        assessment_u5, record_u5 = _build_record(OBS_U5_NM2)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(_assessment(OBS_C1), record_u5)

    def test_condition_only_conflict_is_a_price_dimension_not_identity(
        self,
    ) -> None:
        """A recorded MATCH + CONDITION (PRICE_DIMENSION_ONLY) is not a
        reviewable identity conflict: it stays in the same-product
        proposal scope (the frozen taxonomy — CONDITION is never
        identity)."""
        assessment, record = _build_record(
            OBS_U2, conflict_classes=frozenset({ConflictClass.CONDITION})
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.recorded_conflict_classes == frozenset(
            {ConflictClass.CONDITION}
        )

    def test_explicit_run_binding_agreement(self) -> None:
        """The site's owning load path supplies the run binding; when
        provided, it must agree with the record's universal binding."""
        assessment, record = _build_record(
            OBS_U1, run_id=RUN_ID, assessment_index=3
        )
        classification = derive_v2_advisory_classification(
            assessment,
            record,
            None,
            run_id=RUN_ID,
            assessment_index=3,
        )
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


# ===========================================================================
# 5. Items 4-6 — the U4 grounded bar over the A1 persisted RAW channel
# ===========================================================================


class TestU4GroundedBar:
    def test_description_only_match_admitted_on_the_a1_raw_channel(self) -> None:
        """Item 4: a strong description-only case is admitted WITHOUT
        any SV2-A2 structured field — the A1 persisted RAW
        description channel (raw_specification_text) satisfies (g1)
        alone, and a recorded agreement grounded in that channel
        satisfies (g2)."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        # The A1 channel is in the recorded case (source availability).
        assert (
            record.case.candidate_product.raw_specification_text
            == OBS_U4_DESC.description_text
        )
        # Zero structured product dimensions were derived (A1 is RAW
        # only — no SV2-A2 compensation).
        product = record.case.candidate_product
        assert product.capacity is None
        assert product.interface is None
        assert product.form_factor is None
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U4_NO_MPN
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is True
        assert is_v2_review_admissible(assessment, record) is True

    def test_title_only_stays_below_the_bar(self) -> None:
        """Item 5: absent description AND absent qualifying structured
        evidence does not silently pass g1 (title-only stays below the
        bar)."""
        assessment, record = _build_record(
            OBS_U4,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        assert record.case.candidate_product.raw_specification_text is None
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET
        )
        assert classification.grounded_evidence_bar_met is False
        assert classification.agreement_grounded is None
        assert is_v2_review_admissible(assessment, record) is False

    def test_brand_alone_never_satisfies_g1(self) -> None:
        """The one candidate-side structured dimension the live builder
        already publishes (brand) must not satisfy the grounded bar —
        a merely existing brand proves no agreement."""
        product = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=None,
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=CandidateObservationFactV2(
                value="Samsung",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            revision_or_suffix=None,
            raw_title_text=OBS_U4.product_title,
            raw_specification_text=None,
        )
        assessment, record = _build_record(
            OBS_U4,
            product=product,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET
        )

    def test_a_published_structured_fact_satisfies_g1(self) -> None:
        """The contract's second g1 channel: a PUBLISHED_STRUCTURED_FIELD
        product-dimension fact beyond brand (the SV2-A2 channel — the
        engine consumes the recorded case's channel, whatever phase
        supplied it)."""
        product = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=CandidateObservationFactV2(
                value="3840GB",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=None,
            revision_or_suffix=None,
            raw_title_text=OBS_U4.product_title,
            raw_specification_text=None,
        )
        assessment, record = _build_record(
            OBS_U4,
            product=product,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3840GB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is True

    def test_empty_matched_attributes_fail_g2(self) -> None:
        """Item 6: a recorded MATCH whose agreement names no recorded
        attribute is not explainable — the ledger record is preserved,
        no candidate."""
        assessment, record = _build_record(OBS_U4_DESC)
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is False

    @pytest.mark.parametrize(
        "dimension",
        [
            SemanticAttributeDimensionV2.PRODUCT_FAMILY,
            SemanticAttributeDimensionV2.GENERATION,
            SemanticAttributeDimensionV2.INTERFACE,
            SemanticAttributeDimensionV2.FORM_FACTOR,
            SemanticAttributeDimensionV2.PRODUCT_ROLE,
            SemanticAttributeDimensionV2.ACCESSORY_RELATION,
        ],
        ids=[d.value for d in (
            SemanticAttributeDimensionV2.PRODUCT_FAMILY,
            SemanticAttributeDimensionV2.GENERATION,
            SemanticAttributeDimensionV2.INTERFACE,
            SemanticAttributeDimensionV2.FORM_FACTOR,
            SemanticAttributeDimensionV2.PRODUCT_ROLE,
            SemanticAttributeDimensionV2.ACCESSORY_RELATION,
        )],
    )
    def test_ungrounded_product_agreement_fails_g2(self, dimension) -> None:
        """Item 6: (g1) met by one published structured fact (capacity,
        beyond brand) but the recorded agreement claims a DIFFERENT
        product dimension traceable to no persisted channel (no fact,
        no RAW text, no reviewed context) — the ungrounded agreement
        claim fails closed. BRAND / REVISION_OR_SUFFIX cannot be
        ungrounded under U4 (the persisted title is their additional
        channel; U4 requires a usable title by derivation) — pinned by
        the positive test below."""
        product = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=CandidateObservationFactV2(
                value="3840GB",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=None,
            revision_or_suffix=None,
            raw_title_text=OBS_U4.product_title,
            raw_specification_text=None,
        )
        assessment, record = _build_record(
            OBS_U4,
            product=product,
            matched_attributes=(_matched(dimension, "detail"),),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assert classification.grounded_evidence_bar_met is True
        assert classification.agreement_grounded is False

    def test_a_recorded_match_claiming_its_own_grounded_channel_passes_g2(
        self,
    ) -> None:
        """The mirror shape: the same structured-fact case with the
        agreement claiming the FACT's OWN dimension (capacity) is
        grounded by the non-null case fact — admitted."""
        product = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=CandidateObservationFactV2(
                value="3840GB",
                source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
            ),
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=None,
            revision_or_suffix=None,
            raw_title_text=OBS_U4.product_title,
            raw_specification_text=None,
        )
        assessment, record = _build_record(
            OBS_U4,
            product=product,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3840GB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True

    def test_g2_grounded_brand_and_revision_via_the_persisted_title(
        self,
    ) -> None:
        """BRAND / REVISION_OR_SUFFIX are additionally grounded by
        non-empty raw title text (the contract's bounded map)."""
        product_no_raw = CandidateProductEvidenceV2(
            product_family=None,
            generation=None,
            capacity=None,
            interface=None,
            form_factor=None,
            product_role=None,
            accessory_relation=None,
            brand=None,
            revision_or_suffix=None,
            raw_title_text=OBS_U4.product_title,
            raw_specification_text=None,
        )
        # g1 needs a qualifying channel: a capacity fact beyond brand.
        product_with_fact = type(product_no_raw)(
            **{
                **product_no_raw.__dict__,
                "capacity": CandidateObservationFactV2(
                    value="3840GB",
                    source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
                ),
            }
        )
        assessment, record = _build_record(
            OBS_U4,
            product=product_with_fact,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.BRAND, "Samsung"),
                _matched(
                    SemanticAttributeDimensionV2.REVISION_OR_SUFFIX, "-B"
                ),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.agreement_grounded is True

    def test_u4_empty_mpn_field_primary_signal_admits_on_the_raw_channel(
        self,
    ) -> None:
        """The frozen U4 primary-signal split: an explicit MPN field
        that carries no part-number content after the narrow wrapper
        cleanup derives U4 with EMPTY_MPN_FIELD (not NO_RELATION). The
        grounded bar applies identically: the A1 RAW channel admits the
        strong description-only case."""
        obs = _observation(
            manufacturer_part_number_text="mpn:",
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text="3.84TB enterprise NVMe drive",
        )
        context = _context(obs)
        assert context.primary_relationship_signal.value == "EMPTY_MPN_FIELD"
        assessment, record = _build_record(
            obs,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "3.84TB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.admission_provenance is (
            UncertainSubstateV2.U4_NO_MPN
        )
        assert classification.grounded_evidence_bar_met is True

    def test_g2_condition_requires_the_recorded_condition_channel(self) -> None:
        """CONDITION is grounded by the recorded condition fact only."""
        obs_absent = _observation(
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text="3.84TB enterprise drive",
            condition_text=None,
        )
        obs_present = _observation(
            product_title="Enterprise NVMe SSD 3.84TB U.2",
            description_text="3.84TB enterprise drive",
            condition_text="New",
        )
        assessment, record = _build_record(
            obs_absent,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CONDITION, "New"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        )
        assessment, record = _build_record(
            obs_present,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CONDITION, "New"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )

    def test_matched_attributes_are_explanations_not_manufacturer_facts(
        self,
    ) -> None:
        """The derivation checks the model's agreement for TRACEABILITY
        to persisted channels — never its semantics: an agreement on a
        dimension whose channel exists is grounded even when the model
        'misread' the published value (the truth is the human's tier-2
        determination, R6)."""
        assessment, record = _build_record(
            OBS_U4_DESC,
            matched_attributes=(
                _matched(SemanticAttributeDimensionV2.CAPACITY, "7.68TB"),
            ),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.agreement_grounded is True
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )


# ===========================================================================
# 6. Item 8 — suspected variants: REVIEWABLE conflicts, never SAME_PRODUCT
# ===========================================================================


class TestSuspectedVariant:
    @pytest.mark.parametrize(
        "conflict",
        sorted(REVIEWABLE_CONFLICT_CLASSES, key=lambda c: c.value),
        ids=lambda c: c.value,
    )
    @pytest.mark.parametrize(
        "obs",
        [OBS_U1, OBS_U2, OBS_U3, OBS_U4_DESC, OBS_U5_NM1, OBS_U5_NM2],
        ids=["u1", "u2", "u3", "u4", "u5-nm1", "u5-nm2"],
    )
    def test_recorded_match_with_reviewable_conflict_is_suspected(
        self, obs, conflict
    ) -> None:
        """Every REVIEWABLE conflict class, under every admitted
        provenance, yields SUSPECTED — discovered from the persisted
        evaluation itself (no pre-existing attested-variant record is
        required), and NEVER SAME_PRODUCT on identifier similarity
        alone."""
        assessment, record = _build_record(
            obs, conflict_classes=frozenset({conflict})
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        )
        assert classification.advisory_class is not (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        )
        assert classification.not_admitted_reason is None
        assert classification.recorded_conflict_classes == frozenset(
            {conflict}
        )
        assert is_v2_review_admissible(assessment, record) is True

    def test_u4_variant_admission_requires_no_grounded_bar(self) -> None:
        """The bar binds U4 same-product admission only: a U4 suspected
        variant with title-only evidence is still discovered (the
        contract's variant row names no g1/g2 requirement)."""
        assessment, record = _build_record(
            OBS_U4,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        )
        assert classification.grounded_evidence_bar_met is None
        assert classification.agreement_grounded is None

    def test_suspected_is_not_verified_and_never_identity(self) -> None:
        """A suspected variant is not verified cosmetic equivalence:
        the VERIFIED class is unconstructible in this phase (the
        attestation input is explicitly None)."""
        assessment, record = _build_record(
            OBS_U5_NM1,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is not (
            V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record, object())


# ===========================================================================
# 7. Item 9 — hard conflicts: the frozen constructor / codec refusal
# ===========================================================================


class TestHardConflictSafety:
    @pytest.mark.parametrize(
        "conflict",
        sorted(ALWAYS_HARD_CONFLICT_CLASSES, key=lambda c: c.value),
        ids=lambda c: c.value,
    )
    def test_a_match_with_an_always_hard_class_is_unconstructible(
        self, conflict
    ) -> None:
        """The actual frozen constructor refusal (sweep over ALL TEN
        ALWAYS_HARD members): 'a hard conflict is a structured NO_MATCH
        and can never be overridden or hidden by the semantic
        output'. The impossible record is never manufactured."""
        with pytest.raises(ValueError):
            SemanticMatchResponseV2(
                decision=V2SemanticDecision.MATCH,
                confidence=V2Confidence.HIGH,
                reason_code=(
                    SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
                ),
                matched_attributes=(),
                conflicting_attributes=(),
                missing_critical_attributes=(),
                conflict_classes=frozenset({conflict}),
            )

    @pytest.mark.parametrize(
        "conflict",
        sorted(ALWAYS_HARD_CONFLICT_CLASSES, key=lambda c: c.value),
        ids=lambda c: c.value,
    )
    def test_an_uncertain_with_an_always_hard_class_is_unconstructible(
        self, conflict
    ) -> None:
        with pytest.raises(ValueError):
            SemanticMatchResponseV2(
                decision=V2SemanticDecision.UNCERTAIN,
                confidence=V2Confidence.LOW,
                reason_code=(
                    SemanticReasonCodeV2.UNCERTAIN_IDENTIFIER_RELATION
                ),
                matched_attributes=(),
                conflicting_attributes=(),
                missing_critical_attributes=(),
                conflict_classes=frozenset({conflict}),
            )

    def test_the_perf_record_constructor_refuses_a_hard_match(self) -> None:
        """The persisted record re-runs the frozen response validation:
        a MATCH + ALWAYS_HARD PERF record is unconstructible end to
        end (the admission derivation's HARD_CONFLICT_POLICY re-check is
        defense in depth over shapes that cannot persist)."""
        with pytest.raises(ValueError):
            _build_record(
                OBS_U5_NM2,
                conflict_classes=frozenset({ConflictClass.CAPACITY}),
            )

    def test_a_no_match_with_a_hard_class_is_the_coherent_shape(self) -> None:
        """A hard conflict is a structured NO_MATCH: that record IS
        constructible, persists, and admits nothing (item 10)."""
        assessment, record = _build_record(
            OBS_U5_NM2,
            decision=V2SemanticDecision.NO_MATCH,
            reason_code=SemanticReasonCodeV2.NO_MATCH_CAPACITY,
            conflict_classes=frozenset({ConflictClass.CAPACITY}),
            matched_attributes=(),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_NO_MATCH
        )
        assert classification.recorded_conflict_classes == frozenset(
            {ConflictClass.CAPACITY}
        )

    def test_a_tampered_no_match_payload_decoding_as_match_is_refused(
        self,
    ) -> None:
        """Codec refusal (the persisted share of item 9 / 16): take a
        coherent NO_MATCH + CAPACITY record, tamper the ENCODED payload
        (decision -> MATCH), re-anchor the digest as an out-of-band
        rewrite would require — the strict codec still refuses, because
        the tampered record violates the frozen response coherence at
        construction (the payload cannot decode into a legal artifact).
        Without the digest re-anchor, the tamper is caught even earlier
        by the canonical digest anchor."""
        assessment, record = _build_record(
            OBS_U5_NM2,
            decision=V2SemanticDecision.NO_MATCH,
            reason_code=SemanticReasonCodeV2.NO_MATCH_CAPACITY,
            conflict_classes=frozenset({ConflictClass.CAPACITY}),
        )
        payload = encode_semantic_decision_record(record)
        tampered = {
            **payload,
            "evaluation": {**payload["evaluation"], "decision": "MATCH"},
        }
        # (a) the digest anchor catches the out-of-band rewrite...
        assert canonical_payload_digest(tampered) != (
            canonical_payload_digest(payload)
        )
        # ...and even with the digest re-anchored, the strict decode
        # refuses the incoherent record (never best-effort).
        with pytest.raises(SemanticDecisionCodecError):
            decode_semantic_decision_record(
                tampered, schema_version=1
            )


# ===========================================================================
# 8. Items 10-13 — recorded outcomes and the absent ledger
# ===========================================================================


class TestRecordedOutcomes:
    def test_recorded_no_match_refused(self) -> None:
        assessment, record = _build_record(
            OBS_U1,
            decision=V2SemanticDecision.NO_MATCH,
            reason_code=SemanticReasonCodeV2.NO_MATCH_OTHER,
            conflict_classes=frozenset({ConflictClass.OTHER_MATERIAL_CONFLICT}),
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_NO_MATCH
        )
        assert classification.recorded_decision is V2SemanticDecision.NO_MATCH
        assert classification.admission_provenance is (
            UncertainSubstateV2.U1_TITLE_MPN
        )
        assert is_v2_review_admissible(assessment, record) is False

    def test_recorded_uncertain_refused(self) -> None:
        assessment, record = _build_record(
            OBS_U1,
            decision=V2SemanticDecision.UNCERTAIN,
            reason_code=SemanticReasonCodeV2.UNCERTAIN_IDENTIFIER_RELATION,
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_UNCERTAIN
        )
        assert classification.recorded_decision is V2SemanticDecision.UNCERTAIN

    def test_recorded_runtime_failure_refused_never_no_match(self) -> None:
        """Item 12: a runtime failure is SEMANTIC_UNAVAILABLE — it is
        refused with its OWN bounded reason and its recorded decision
        is explicit None (never reinterpreted as NO_MATCH or anything
        else evidence-shaped)."""
        assessment, record = _build_record(
            OBS_U2,
            evaluation_state=SemanticEvaluationStateV2.RUNTIME_FAILURE,
            decision=None,
            confidence=None,
            reason_code=None,
            error_type=SemanticFailureClass.BOTH_UNAVAILABLE,
        )
        assert record.decision is None
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.RECORDED_RUNTIME_FAILURE
        )
        assert classification.recorded_decision is None
        assert classification.recorded_confidence is None
        assert classification.recorded_conflict_classes == frozenset()
        assert classification.admission_provenance is (
            UncertainSubstateV2.U2_SKU_ONLY
        )

    def test_not_evaluated_row_is_the_recorded_twin_of_never_executed(
        self,
    ) -> None:
        """A row that explicitly records NOT_EVALUATED (no semantic call
        happened — the deterministic state governs) is the persisted
        twin of 'never V2-executed': bounded NO_LEDGER_RECORD, never a
        silent pass, distinct from 'executed, not admitted'."""
        assessment, record = _build_record(
            OBS_U2,
            evaluation_state=SemanticEvaluationStateV2.NOT_EVALUATED,
            decision=None,
            confidence=None,
            reason_code=None,
        )
        classification = derive_v2_advisory_classification(assessment, record)
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert classification.recorded_evaluation_state is (
            SemanticEvaluationStateV2.NOT_EVALUATED
        )
        assert is_v2_review_admissible(assessment, record) is False

    def test_absent_ledger_refused(self) -> None:
        """Item 13: no row for this (run, assessment_index) is a
        bounded outcome — never an error, never a silent pass; the
        re-derived provenance is not claimed (the candidate was never
        V2-executed)."""
        assessment = _assessment(OBS_U4)
        classification = derive_v2_advisory_classification(assessment, None)
        assert classification.advisory_class is None
        assert classification.not_admitted_reason is (
            V2AdmissionReason.NO_LEDGER_RECORD
        )
        assert classification.admission_provenance is None
        assert classification.recorded_evaluation_state is None
        assert classification.recorded_decision is None
        assert classification.recorded_conflict_classes == frozenset()
        assert classification.recorded_sales_unit_channel is None
        assert is_v2_review_admissible(assessment, None) is False

    def test_ledger_pending_is_vocabulary_never_emitted_by_b1(self) -> None:
        """LEDGER_PENDING belongs to the Option B lifecycle (not
        approved): the synchronous B1 engine never emits it — an absent
        row is NO_LEDGER_RECORD, full stop."""
        assessment = _assessment(OBS_U4)
        classification = derive_v2_advisory_classification(assessment, None)
        assert classification.not_admitted_reason is not (
            V2AdmissionReason.LEDGER_PENDING
        )


# ===========================================================================
# 9. Items 14 / 17 — binding failures fail closed
# ===========================================================================


class TestBindingFailures:
    def test_wrong_record_contract_v2_output_schema_1_refused(self) -> None:
        """Item 15 (pure share): the admission boundary interprets the
        V2-PERF row only — a historical output-schema-1 V2 record is a
        different contract and is refused, never reinterpreted."""
        assessment = _assessment(OBS_U1)
        context = _context(OBS_U1)
        profile = _profile(OBS_U1)
        case = _case(OBS_U1, case_id="sv2b1-v2")
        evaluation = SemanticEvaluationV2.evaluated(
            V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
        )
        tier = derive_authority_tier(
            context, evaluation, frozenset(), profile
        )
        attempt = SemanticDecisionAttempt(
            role=AttemptRole.PRIMARY,
            attempt_number=1,
            provider=PRIMARY_PROVIDER_V2,
            model=PRIMARY_MODEL_V2,
            outcome=AttemptOutcome.OK,
        )
        record = SemanticDecisionRecordV2.build(
            run_id=RUN_ID,
            assessment_index=0,
            source_url=case.candidate_source_url,
            case=case,
            evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            decision=V2SemanticDecision.MATCH,
            confidence=V2Confidence.HIGH,
            reason_code=SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES,
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(attempt,),
            fallback_used=False,
            fallback_reason=None,
            error_type=None,
            actual_provider=PRIMARY_PROVIDER_V2,
            actual_model=PRIMARY_MODEL_V2,
            evaluation_started_at="2026-02-10T12:00:00Z",
            evaluation_finished_at="2026-02-10T12:01:24.728000Z",
            product_evidence_quality=tier.product_evidence_quality,
            relationship_authority=tier.relationship_authority,
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    def test_wrong_record_contract_non_perf_types_refused(self) -> None:
        """Item 15 (pure share): the admission boundary interprets the
        V2-PERF row only — every other record contract (a historical
        output-schema-1 V2 record, a V1 record, a non-record) is
        refused, never reinterpreted (the realistic V2 twin is the
        first test of this class)."""
        assessment = _assessment(OBS_U1)
        for other in ("not a record", 42, [1, 2], {}):
            with pytest.raises(V2ReviewAdmissionError):
                derive_v2_advisory_classification(assessment, other)

    def test_non_assessment_input_refused(self) -> None:
        _, record = _build_record(OBS_U1)
        with pytest.raises(TypeError):
            derive_v2_advisory_classification("assessment", record)

    def test_wrong_target_binding(self) -> None:
        """Item 14: the record's target MPN must bind the assessment's
        requested part number (a record describing a foreign target is
        a caller / tamper defect)."""
        foreign_request = ResearchRequest("MZ-QL23T802", "other product")
        foreign_obs = _observation(manufacturer_part_number_text="MZ-QL23T801")
        foreign_assessment = assess_listing_identity(
            foreign_request, normalize_listing_observation(foreign_obs)
        )
        foreign_context = derive_identity_state_v2(foreign_assessment)
        foreign_profile = build_v2_product_evidence_profile(
            observation=foreign_obs,
            context_provenances=frozenset(),
            matched_facts=frozenset(),
        )
        foreign_case = build_semantic_match_case_v2(
            case_id="sv2b1-foreign",
            request=foreign_request,
            assessment=foreign_assessment,
            context=foreign_context,
            product_evidence=foreign_profile,
            context_provenances=frozenset(),
            reviewed_target_context=None,
        )
        evaluation = SemanticEvaluationV2.evaluated(
            V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
        )
        tier = derive_authority_tier(
            foreign_context, evaluation, frozenset(), foreign_profile
        )
        record = SemanticDecisionRecordV2Perf.build(
            run_id=RUN_ID,
            assessment_index=0,
            source_url=foreign_case.candidate_source_url,
            case=foreign_case,
            evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            decision=V2SemanticDecision.MATCH,
            confidence=V2Confidence.HIGH,
            reason_code=SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES,
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(_perf_attempt(),),
            fallback_used=False,
            fallback_reason=None,
            error_type=None,
            actual_provider=PRIMARY_PROVIDER_V2_PERF,
            actual_model=PRIMARY_MODEL_V2_PERF,
            evaluation_started_at="2026-02-10T12:00:00Z",
            evaluation_finished_at="2026-02-10T12:01:24.728000Z",
            product_evidence_quality=tier.product_evidence_quality,
            relationship_authority=tier.relationship_authority,
            authority_tier=tier.tier,
            fired_rules=tier.fired_rules,
        )
        assessment = _assessment(OBS_U5_NM2)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    def test_wrong_source_binding(self) -> None:
        """Item 14: the record's source URL must bind the assessment's
        observation (a record describing a foreign candidate)."""
        foreign_obs = _observation(
            manufacturer_part_number_text="MZ-QL23T801",
            source_url="https://other.example.com/candidate",
        )
        _, record = _build_record(foreign_obs, case_id="sv2b1-src")
        assessment = _assessment(OBS_U5_NM2)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    def test_wrong_assessment_binding_same_source_and_target(self) -> None:
        """Item 17: same source URL and target, but the persisted
        assessment evidence differs (the record was built from a
        different observation) — the candidate field / raw title
        binding fails closed."""
        other_obs = _observation(
            sku_text="SKU-200",  # a different candidate at the same URL
        )
        _, record = _build_record(other_obs, case_id="sv2b1-other")
        assessment = _assessment(OBS_U2)  # SKU-100 at the same URL
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    def test_state_disagreement_is_a_caller_or_tamper_defect(self) -> None:
        """A record whose persisted S2-A context disagrees with the
        re-derivation (U2 record presented under a U1 assessment) is
        refused — never best-effort classified."""
        _, record = _build_record(OBS_U2, case_id="sv2b1-u2")
        assessment = _assessment(OBS_U1)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    def test_a_verified_assessment_cannot_carry_a_v2_record(self) -> None:
        """V2 has no reach over ACCEPTED listings (derived state
        DETERMINISTIC_VERIFIED is not a semantic entry point): the
        re-derivation cannot agree with any recorded U-state context."""
        exact_obs = _observation(manufacturer_part_number_text="MZ-QL23T800")
        assessment = _assessment(exact_obs)
        assert assessment.decision is EvidenceDecision.ACCEPTED
        _, record = _build_record(OBS_U1, case_id="sv2b1-acc")
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"run_id": str(uuid.uuid4())},
            {"run_id": "not-a-uuid"},
            {"assessment_index": 1},
        ],
        ids=["wrong-run", "malformed-run", "wrong-index"],
    )
    def test_wrong_explicit_run_binding(self, kwargs) -> None:
        """Item 14: the site's explicit run binding (run_id /
        assessment_index) must agree with the record's universal
        binding; a disagreement is a caller defect, fail closed."""
        assessment, record = _build_record(OBS_U1)
        with pytest.raises(V2ReviewAdmissionError):
            derive_v2_advisory_classification(assessment, record, None, **kwargs)

    def test_the_admission_predicate_raises_on_binding_defects(self) -> None:
        """The predicate fails closed with the same bounded error — a
        binding defect is never reported as 'not admissible' (that
        would hide a caller / tamper defect behind an in-vocabulary
        outcome)."""
        assessment, record = _build_record(OBS_U1)
        with pytest.raises(V2ReviewAdmissionError):
            is_v2_review_admissible(assessment, record, None, run_id=str(uuid.uuid4()))


# ===========================================================================
# 10. Item 15 — malformed payloads fail at the codec (persisted share:
#     the digest anchor; here: the strict decode)
# ===========================================================================


class TestMalformedPayload:
    @pytest.mark.parametrize(
        "mutate",
        [
            lambda p: {**p, "schema_version": 2},
            lambda p: {**p, "binding": {**p["binding"], "assessment_index": -1}},
            lambda p: {**p, "case": {**p["case"], "bogus_key": 1}},
            lambda p: {
                **p,
                "evaluation": {**p["evaluation"], "decision": "MAYBE"},
            },
            lambda p: {
                **p,
                "execution": {
                    **p["execution"],
                    "attempts": [
                        {**p["execution"]["attempts"][0], "latency_ms": 12.5}
                    ],
                },
            },
        ],
        ids=[
            "wrong-envelope-version",
            "negative-index",
            "extra-case-key",
            "unknown-enum",
            "float-in-payload",
        ],
    )
    def test_a_malformed_payload_never_decodes(self, mutate) -> None:
        """A corrupted / foreign payload is refused by the strict codec
        dispatch — the classifier only ever sees validated typed
        records, so a malformed payload can never reach it."""
        _, record = _build_record(OBS_U1)
        payload = encode_semantic_decision_record(record)
        with pytest.raises(SemanticDecisionCodecError):
            decode_semantic_decision_record(
                mutate(payload), schema_version=1
            )


# ===========================================================================
# 11. The attestation boundary (SV2-C deferred)
# ===========================================================================


class TestAttestationBoundary:
    def test_the_attestation_input_must_be_explicit_none(self) -> None:
        """No attestation may be fabricated: before SV2-C ships the
        attestation input is explicitly None, and any non-None input
        fails closed (the VERIFIED tier is deferred)."""
        assessment, record = _build_record(
            OBS_U5_NM1,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
        )
        for attestation in (object(), {}, "MANUFACTURER_SOURCE", 1):
            with pytest.raises(V2ReviewAdmissionError):
                derive_v2_advisory_classification(
                    assessment, record, attestation
                )

    def test_the_verified_class_is_unconstructible_in_this_phase(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                contract_version=V2_REVIEW_ADMISSION_CONTRACT,
                advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED,
                admission_provenance=UncertainSubstateV2.U5_NEAR_MISS_MPN,
                not_admitted_reason=None,
                recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
                recorded_decision=V2SemanticDecision.MATCH,
                recorded_confidence=V2Confidence.HIGH,
                recorded_conflict_classes=frozenset(
                    {ConflictClass.REVISION_OR_SUFFIX}
                ),
                recorded_sales_unit_channel=None,
                grounded_evidence_bar_met=None,
                agreement_grounded=None,
            )


# ===========================================================================
# 12. Result invariants (fail-closed construction)
# ===========================================================================


class TestResultInvariants:
    def _base(self, **kw) -> dict:
        fields = dict(
            contract_version=V2_REVIEW_ADMISSION_CONTRACT,
            advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
            not_admitted_reason=None,
            recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
            recorded_decision=V2SemanticDecision.MATCH,
            recorded_confidence=V2Confidence.HIGH,
            recorded_conflict_classes=frozenset(),
            recorded_sales_unit_channel=None,
            grounded_evidence_bar_met=None,
            agreement_grounded=None,
        )
        fields.update(kw)
        return fields

    def test_admitted_requires_the_provenance(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(**self._base(admission_provenance=None))

    def test_admitted_requires_the_recorded_match(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(recorded_decision=V2SemanticDecision.NO_MATCH)
            )
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    recorded_evaluation_state=(
                        SemanticEvaluationStateV2.RUNTIME_FAILURE
                    )
                )
            )

    def test_u4_same_product_admission_requires_the_met_bar_audit(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    admission_provenance=UncertainSubstateV2.U4_NO_MPN,
                    grounded_evidence_bar_met=None,
                    agreement_grounded=None,
                )
            )

    def test_the_bar_audit_applies_to_u4_same_product_only(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(grounded_evidence_bar_met=True)
            )
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
                    admission_provenance=UncertainSubstateV2.U4_NO_MPN,
                    grounded_evidence_bar_met=True,
                    agreement_grounded=True,
                )
            )

    def test_exactly_one_of_class_or_reason(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    not_admitted_reason=V2AdmissionReason.RECORDED_NO_MATCH
                )
            )
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    advisory_class=None,
                    admission_provenance=None,
                    recorded_evaluation_state=None,
                    recorded_decision=None,
                    recorded_confidence=None,
                    not_admitted_reason=None,
                )
            )

    def test_wrong_contract_version_refused(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(contract_version="v2-review-admission/2")
            )

    def test_u4_bar_refusal_audits_are_bounded(self) -> None:
        with pytest.raises(ValueError):
            V2AdvisoryClassification(
                **self._base(
                    advisory_class=None,
                    admission_provenance=None,
                    recorded_evaluation_state=None,
                    recorded_decision=None,
                    recorded_confidence=None,
                    not_admitted_reason=(
                        V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET
                    ),
                    grounded_evidence_bar_met=True,
                )
            )
