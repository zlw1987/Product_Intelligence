"""The versioned V2 advisory classification and review-admission engine
(PRODUCT-INTEL.SEMANTIC-V2-B1 — contract ``v2-review-admission/1``).

This is the B1 bounded implementation of the Product Contract amendment
``docs/PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT.md`` sections
4.1 (SV2-C1 — the FU2/FU3/F4-corrected admission contract), 4.2 (SV2-C2 —
the versioned V2 admission boundary), and 4.3 (SV2-C2.5 — where the
advisory classification lives). It is a PURE research-layer module:
stdlib + research imports only; no Django, no I/O, no clock, no network,
no model query, no database row reload. It classifies ALREADY-RECORDED
V2 evidence into human-review proposals. It does not create identity
authority, confirmation authority, or pricing authority.

Scope of this phase (bounded; the rest of the SV2-B output contract is a
later gated slice):

* ``derive_v2_advisory_classification`` — the deterministic, fail-closed
  derivation over (the frozen 3C assessment, the persisted verified
  V2-PERF ledger record, the explicit variant-attestation input)
  producing the advisory class, the admission provenance (the re-derived
  S2-A uncertain substate), the bounded non-admission reason, the
  recorded decision / confidence / conflict classes, the grounded-bar
  result for ``U4_NO_MPN`` same-product, and the recorded sales-unit
  channel state from the persisted V2 case.
* ``is_v2_review_admissible`` — the admission predicate over the same
  persisted, verified inputs.

What this module is NOT (frozen for this phase):

* It creates no review candidate and persists nothing. Candidate
  creation, the additive ``v2_review_admission`` field, the runs-owned
  admission producer, the confirm-service re-verification, the
  partition rule, and the versioned price boundaries are later SV2-B
  slices under the same contract version.
* It is wired into no active production path: no execution / runs / web
  module imports it (guarded by tests).
* The ``V2_ADVISORY_VARIANT_VERIFIED`` class is part of the frozen
  vocabulary but is NEVER derived here: before SV2-C ships the
  attestation input is explicitly ``None`` (the ``VariantSimilarityTableV2``
  does not exist), and any non-None attestation fails closed. No
  attestation may be fabricated.
* The ``LEDGER_PENDING`` reason is part of the frozen vocabulary but is
  NEVER emitted here: Option B is NOT YET APPROVED, and the synchronous
  flow of record persists every V2-executed candidate's ledger row before
  admission can run. An absent row is ``NO_LEDGER_RECORD`` (never
  V2-executed — or, when the row explicitly records
  ``NOT_EVALUATED``, the persisted record of "no semantic call happened"),
  never a silent pass.

Classification rules (contract section 4.1, applied to the decoded,
digest-verified V2-PERF record only):

Binding validation (every failure raises ``V2ReviewAdmissionError`` —
caller / tamper defect, fail closed; a bounded non-admission outcome is
reserved for the in-vocabulary recorded states):

1. the record is a ``SemanticDecisionRecordV2Perf`` (the V2-PERF row of
   record); any other record contract is refused;
2. the record's five-axis contract binding equals
   ``V2_PERF_CONTRACT_BINDING`` (defense in depth — the record
   constructor already enforces it);
3. the S2-A identity state re-derived from the assessment
   (``derive_identity_state_v2`` — the frozen derivation, re-run)
   AGREES with the record's own persisted deterministic context
   (state, substate, primary signal, all signals, frozen normalized
   keys); a mismatch is a caller / tamper defect;
4. the record's target binds the assessment's requested part number;
5. the record's source URL (universal binding and recorded case) binds
   the assessment's observation source URL;
6. the recorded candidate identifier fields (MPN field, SKU, evidence
   source) bind the assessment's observation;
7. the optional explicit run binding (``run_id`` / ``assessment_index``)
   — supplied by the site's owning load path, never guessed — agrees
   with the record's universal binding when provided.

Decision table (recorded evaluation state / decision / conflict classes):

* no row (``ledger_record is None``)                       -> not
  admitted, ``NO_LEDGER_RECORD`` (never V2-executed);
* row records ``NOT_EVALUATED`` (no semantic call happened) -> not
  admitted, ``NO_LEDGER_RECORD`` (the row is the persisted record of
  non-execution; the contract interpretation rule keeps this distinct
  from "executed, not admitted");
* row records ``RUNTIME_FAILURE``                            -> not
  admitted, ``RECORDED_RUNTIME_FAILURE`` (NEVER reinterpreted as
  NO_MATCH — the frozen response discipline);
* recorded ``NO_MATCH``                                      -> not
  admitted, ``RECORDED_NO_MATCH`` (a hard conflict is a structured
  NO_MATCH; the classes ride along in the audit fields);
* recorded ``UNCERTAIN``                                     -> not
  admitted, ``RECORDED_UNCERTAIN``; carrying any ALWAYS_HARD class is
  unconstructible (the frozen coherence rule) and is re-refused
  ``HARD_CONFLICT_POLICY`` as tamper defense;
* recorded ``MATCH`` + any ALWAYS_HARD class                 -> not
  admitted, ``HARD_CONFLICT_POLICY`` (unconstructible at the frozen
  response / record constructors — defense in depth over a tampered
  row);
* recorded ``MATCH`` + >= 1 REVIEWABLE class, no ALWAYS_HARD ->
  ``V2_ADVISORY_VARIANT_SUSPECTED`` (discovered from the persisted
  evaluation itself; no pre-existing attested-variant record is
  required; not identity; a suspected variant is not verified cosmetic
  equivalence);
* recorded ``MATCH`` + no ALWAYS_HARD and no REVIEWABLE class
  (CONDITION-only conflicts are price dimensions, never identity)     ->
  ``V2_ADVISORY_SAME_PRODUCT``, except under ``U4_NO_MPN`` provenance
  which additionally requires the grounded bar:
  (g1) grounded published product evidence present in the recorded
  case — non-empty ``raw_specification_text`` (the A1 persisted RAW
  description channel; SOURCE AVAILABILITY, not verified semantic
  entailment), or a ``PUBLISHED_STRUCTURED_FIELD`` product-dimension
  fact beyond brand, or a ``REVIEWED_PRODUCT_CONTEXT`` candidate-side
  fact — else ``GROUNDED_EVIDENCE_BAR_NOT_MET``; then
  (g2) explainable recorded agreement — ``matched_attributes``
  non-empty and EVERY recorded matched attribute grounded in a
  persisted evidence channel under the bounded dimension-to-channel
  map — else ``AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE``.
  ``U1`` / ``U2`` / ``U3`` / ``U5`` provenance carry no grounded bar
  (the identifier evidence is in the frozen derivation).

The model's ``matched_attributes`` are explanations for human
inspection — never manufacturer facts, never automatic authority. The
derivation checks their traceability to persisted channels, never
their semantics; the truth of each matched attribute is the human's
tier-2 determination.

``U5_NEAR_MISS_MPN`` eligibility is the frozen S2-A derivation only
(NM-1 / NM-2 over the frozen normalized keys): an otherwise-excluded
C1 MPN conflict re-derives to ``DETERMINISTIC_CONFLICT`` and can never
agree with a U5 record — it is refused at binding validation, never
admitted. There is no edit-distance or similarity surface here.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Final

from product_intelligence.research import (
    ALWAYS_HARD_CONFLICT_CLASSES,
    REVIEWABLE_CONFLICT_CLASSES,
    CandidateEvidenceSourceV2,
    CandidateProductDimensionV2,
    CandidateSalesUnitEvidenceV2,
    ConflictClass,
    SemanticAttributeDimensionV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2Confidence,
    V2SemanticDecision,
    derive_identity_state_v2,
)
from product_intelligence.research.matching import ListingIdentityAssessment
from product_intelligence.research.semantic_decision_v2_perf import (
    V2_PERF_CONTRACT_BINDING,
    SemanticDecisionRecordV2Perf,
)

__all__ = [
    "V2_REVIEW_ADMISSION_CONTRACT",
    "V2AdmissionReason",
    "V2AdvisoryClassification",
    "V2AdvisoryClass",
    "V2ReviewAdmissionError",
    "derive_v2_advisory_classification",
    "is_v2_review_admissible",
]


V2_REVIEW_ADMISSION_CONTRACT: Final[str] = "v2-review-admission/1"
"""The versioned contract identifier of this admission boundary.

Any future change is a new version — never an in-place edit (the
contract of record, section 4.2)."""


class V2ReviewAdmissionError(ValueError):
    """A bounded fail-closed defect of the v2-review-admission/1
    boundary: a wrong record contract, a binding mismatch between the
    supplied assessment / run binding and the persisted record, a
    re-derivation disagreement, or an out-of-phase attestation input.

    This is a caller / tamper defect — NOT an admission outcome. The
    in-vocabulary recorded states (absent row, NO_MATCH, UNCERTAIN,
    RUNTIME_FAILURE, grounded-bar failure, hard-conflict policy) are
    bounded non-admission RESULTS of the derivation, never exceptions.
    """


class V2AdvisoryClass(str, Enum):
    """The bounded advisory classes of the V2 review admission boundary
    (contract section 4.1 — the frozen vocabulary).

    A classification is a PROPOSAL only: tier-1 human-review admission.
    None of these classes is identity authority, and none is price
    authority; a confirmed same-product class is a HUMAN_CONFIRMED
    overlay only, under the later SV2-B slices."""

    V2_ADVISORY_SAME_PRODUCT = "V2_ADVISORY_SAME_PRODUCT"
    """Recorded MATCH, no ALWAYS_HARD and no REVIEWABLE conflict class,
    plus (under U4_NO_MPN provenance) the (g1)/(g2) grounded bar."""

    V2_ADVISORY_VARIANT_SUSPECTED = "V2_ADVISORY_VARIANT_SUSPECTED"
    """Recorded MATCH carrying >= 1 REVIEWABLE conflict class and no
    ALWAYS_HARD class. Discovered from the persisted evaluation itself;
    no pre-existing attested-variant record is required. Not identity;
    not verified cosmetic equivalence."""

    V2_ADVISORY_VARIANT_VERIFIED = "V2_ADVISORY_VARIANT_VERIFIED"
    """Vocabulary member only in this phase: the VERIFIED tier requires
    the bound SV2-C attestation row with independently verifiable
    provenance. Before SV2-C ships the attestation input is explicitly
    None, so this class is never derived here (any non-None attestation
    fails closed)."""


class V2AdmissionReason(str, Enum):
    """The bounded, recorded non-admission reasons (contract section
    4.1 — the frozen vocabulary).

    ``LEDGER_PENDING`` is part of the vocabulary (the Option B
    lifecycle display state) but is never emitted by this phase:
    Option B is not approved and the synchronous flow of record
    persists every V2-executed row before admission can run.
    """

    NO_LEDGER_RECORD = "NO_LEDGER_RECORD"
    """No V2-PERF row exists for this (run, assessment_index) — the
    candidate was never V2-executed (its derived state is verified /
    conflict / unevaluable), or the persisted row explicitly records
    NOT_EVALUATED (no semantic call happened). Never a silent pass."""

    LEDGER_PENDING = "LEDGER_PENDING"
    """V2 execution not yet complete (Option B lifecycle — not emitted
    by this phase; Option B is NOT YET APPROVED)."""

    RECORDED_NO_MATCH = "RECORDED_NO_MATCH"
    """The persisted record is a structured NO_MATCH."""

    RECORDED_UNCERTAIN = "RECORDED_UNCERTAIN"
    """The persisted record is UNCERTAIN."""

    RECORDED_RUNTIME_FAILURE = "RECORDED_RUNTIME_FAILURE"
    """The persisted record is a runtime failure — NEVER
    reinterpreted as NO_MATCH or anything else evidence-shaped."""

    GROUNDED_EVIDENCE_BAR_NOT_MET = "GROUNDED_EVIDENCE_BAR_NOT_MET"
    """U4_NO_MPN same-product without (g1) grounded published evidence
    in the recorded case (title-only stays below the bar)."""

    AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE = (
        "AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE"
    )
    """U4_NO_MPN same-product whose recorded MATCH agreement is not
    traceable to a persisted channel under the bounded
    dimension-to-channel map (g2)."""

    HARD_CONFLICT_POLICY = "HARD_CONFLICT_POLICY"
    """A recorded MATCH / UNCERTAIN carrying an ALWAYS_HARD class —
    unconstructible at the frozen response / record constructors;
    re-refused fail-closed as tamper defense (section 4.4)."""


#: The advisory classes that admit to a human-review proposal.
_ADMITTED_ADVISORY_CLASSES: Final[frozenset[V2AdvisoryClass]] = frozenset(
    {
        V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
        V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED,
    }
)

#: The (g1) structured option: the nine candidate product dimensions
#: MINUS BRAND — the one candidate-side structured dimension the live
#: builder already publishes; brand alone must never satisfy the
#: grounded bar (a merely existing brand proves no agreement).
_G1_STRUCTURED_DIMENSIONS: Final[tuple[CandidateProductDimensionV2, ...]] = (
    tuple(
        dimension
        for dimension in CandidateProductDimensionV2
        if dimension is not CandidateProductDimensionV2.BRAND
    )
)

#: The (g2) dimension-to-channel map: the nine product-fact dimensions
#: of the recorded output vocabulary onto the nine candidate product
#: evidence channels of the recorded case (shared enum values).
_PRODUCT_DIMENSION_BY_SEMANTIC: Final[
    dict[SemanticAttributeDimensionV2, CandidateProductDimensionV2]
] = {
    semantic: CandidateProductDimensionV2(semantic.value)
    for semantic in SemanticAttributeDimensionV2
    if semantic.value in {dimension.value for dimension in CandidateProductDimensionV2}
}

#: The (g2) title-grounded dimensions: BRAND / REVISION_OR_SUFFIX are
#: additionally grounded by non-empty raw title text.
_TITLE_GROUNDED_DIMENSIONS: Final[frozenset[CandidateProductDimensionV2]] = (
    frozenset(
        {
            CandidateProductDimensionV2.BRAND,
            CandidateProductDimensionV2.REVISION_OR_SUFFIX,
        }
    )
)


def _has_text(value: str | None) -> bool:
    """Non-empty observation text (the strip-or-None discipline of the
    frozen observation / case builders makes whitespace-only absence;
    a whitespace-only hand-crafted value is treated as absent —
    fail closed)."""
    return isinstance(value, str) and bool(value.strip())


def _reviewed_context_present(product: object) -> bool:
    """A candidate-side REVIEWED_PRODUCT_CONTEXT fact is present in the
    recorded product evidence (any of the nine dimensions)."""
    return any(
        fact is not None
        and fact.source is CandidateEvidenceSourceV2.REVIEWED_PRODUCT_CONTEXT
        for dimension in CandidateProductDimensionV2
        for fact in (getattr(product, dimension.value.lower()),)
    )


def _grounded_published_evidence_present(case: object) -> bool:
    """(g1) grounded published product evidence present in the recorded
    case: at least one of the three contract channels.

    The persisted RAW description / specification text establishes
    SOURCE AVAILABILITY only — that the page-published text was
    extracted and persisted in the recorded case — NOT independently
    verified semantic entailment (R6). Title-only evidence (no
    description / specification text, no structured fact, no reviewed
    context) stays below the bar."""
    product = case.candidate_product
    if _has_text(product.raw_specification_text):
        return True
    for dimension in _G1_STRUCTURED_DIMENSIONS:
        fact = getattr(product, dimension.value.lower())
        if (
            fact is not None
            and fact.source is CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD
        ):
            return True
    return _reviewed_context_present(product)


def _matched_attribute_grounded(attribute: object, case: object) -> bool:
    """(g2) one recorded matched attribute is grounded in a persisted
    evidence channel of the recorded case under the bounded
    dimension-to-channel map (the contract's fail-closed default,
    section 4.1 + open question SV2-A.1)."""
    product = case.candidate_product
    commercial = case.candidate_commercial
    dimension = attribute.dimension
    if dimension is SemanticAttributeDimensionV2.CONDITION:
        # The recorded condition fact — the persisted commercial
        # channel of the condition dimension.
        return commercial.condition is not None
    if dimension in (
        SemanticAttributeDimensionV2.PACKAGING_QUANTITY,
        SemanticAttributeDimensionV2.BUNDLE,
    ):
        # The persisted sales-unit channel state: ALWAYS recorded with
        # an explicit state (UNAVAILABLE or OBSERVED) — the channel
        # state is the grounded evidence the agreement claim points at
        # (its truth is the human's tier-2 determination, never the
        # derivation's).
        return isinstance(commercial.sales_unit, CandidateSalesUnitEvidenceV2)
    product_dimension = _PRODUCT_DIMENSION_BY_SEMANTIC[dimension]
    fact = getattr(product, product_dimension.value.lower())
    if fact is not None:
        return True
    if _has_text(product.raw_specification_text):
        return True
    if _reviewed_context_present(product):
        return True
    if (
        product_dimension in _TITLE_GROUNDED_DIMENSIONS
        and _has_text(product.raw_title_text)
    ):
        return True
    return False


def _agreement_grounded(record: SemanticDecisionRecordV2Perf) -> bool:
    """(g2) explainable recorded agreement: the recorded
    ``matched_attributes`` is non-empty and EVERY recorded matched
    attribute is grounded in a persisted evidence channel of the
    recorded case. A recorded MATCH whose agreement claim is traceable
    to no persisted channel fails closed."""
    if not record.matched_attributes:
        return False
    return all(
        _matched_attribute_grounded(attribute, record.case)
        for attribute in record.matched_attributes
    )


def _canonical_run_id(run_id: object) -> str:
    if isinstance(run_id, uuid.UUID):
        return str(run_id)
    if isinstance(run_id, str):
        try:
            return str(uuid.UUID(run_id))
        except ValueError:
            raise V2ReviewAdmissionError(
                f"the explicit run binding must be a UUID or canonical "
                f"UUID string, got {run_id!r}"
            ) from None
    raise TypeError(
        "run_id must be a UUID, a canonical UUID string, or None, "
        f"got {type(run_id).__name__}"
    )


@dataclass(frozen=True)
class V2AdvisoryClassification:
    """The bounded, immutable result of one v2-review-admission/1
    derivation.

    It is an identity-claim-free PROPOSAL record: it references the
    persisted, verified evidence (recorded decision / confidence /
    conflict classes / sales-unit channel state) and the re-derived
    admission provenance; it asserts no deterministic identity and no
    price fact. Its construction fails closed on shapes the contract
    does not define (e.g. an admitted class without its grounded-bar
    audit under U4 provenance)."""

    contract_version: str
    advisory_class: V2AdvisoryClass | None
    admission_provenance: UncertainSubstateV2 | None
    not_admitted_reason: V2AdmissionReason | None
    recorded_evaluation_state: SemanticEvaluationStateV2 | None
    recorded_decision: V2SemanticDecision | None
    recorded_confidence: V2Confidence | None
    recorded_conflict_classes: frozenset[ConflictClass]
    recorded_sales_unit_channel: CandidateSalesUnitEvidenceV2 | None
    grounded_evidence_bar_met: bool | None
    agreement_grounded: bool | None

    def __post_init__(self) -> None:
        if self.contract_version != V2_REVIEW_ADMISSION_CONTRACT:
            raise ValueError(
                "contract_version must be the versioned admission "
                f"contract {V2_REVIEW_ADMISSION_CONTRACT!r} (any future "
                f"change is a new version), got {self.contract_version!r}"
            )
        if self.advisory_class is not None and not isinstance(
            self.advisory_class, V2AdvisoryClass
        ):
            raise TypeError(
                "advisory_class must be V2AdvisoryClass or None, "
                f"got {type(self.advisory_class).__name__}"
            )
        if self.admission_provenance is not None and not isinstance(
            self.admission_provenance, UncertainSubstateV2
        ):
            raise TypeError(
                "admission_provenance must be an UncertainSubstateV2 "
                f"member or None, got {type(self.admission_provenance).__name__}"
            )
        if self.not_admitted_reason is not None and not isinstance(
            self.not_admitted_reason, V2AdmissionReason
        ):
            raise TypeError(
                "not_admitted_reason must be V2AdmissionReason or None, "
                f"got {type(self.not_admitted_reason).__name__}"
            )
        if (
            self.recorded_evaluation_state is not None
            and not isinstance(
                self.recorded_evaluation_state, SemanticEvaluationStateV2
            )
        ):
            raise TypeError(
                "recorded_evaluation_state must be "
                "SemanticEvaluationStateV2 or None, "
                f"got {type(self.recorded_evaluation_state).__name__}"
            )
        if self.recorded_decision is not None and not isinstance(
            self.recorded_decision, V2SemanticDecision
        ):
            raise TypeError(
                "recorded_decision must be V2SemanticDecision or None, "
                f"got {type(self.recorded_decision).__name__}"
            )
        if self.recorded_confidence is not None and not isinstance(
            self.recorded_confidence, V2Confidence
        ):
            raise TypeError(
                "recorded_confidence must be V2Confidence or None, "
                f"got {type(self.recorded_confidence).__name__}"
            )
        if not isinstance(self.recorded_conflict_classes, frozenset):
            raise TypeError(
                "recorded_conflict_classes must be a frozenset, "
                f"got {type(self.recorded_conflict_classes).__name__}"
            )
        for conflict in self.recorded_conflict_classes:
            if not isinstance(conflict, ConflictClass):
                raise TypeError(
                    "recorded_conflict_classes must contain only "
                    f"ConflictClass members, got {conflict!r}"
                )
        if self.recorded_sales_unit_channel is not None and not isinstance(
            self.recorded_sales_unit_channel, CandidateSalesUnitEvidenceV2
        ):
            raise TypeError(
                "recorded_sales_unit_channel must be "
                "CandidateSalesUnitEvidenceV2 or None, "
                f"got {type(self.recorded_sales_unit_channel).__name__}"
            )
        for name in ("grounded_evidence_bar_met", "agreement_grounded"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, bool):
                raise TypeError(
                    f"{name} must be bool or None, got {type(value).__name__}"
                )

        # Exactly one of advisory class / bounded reason — a
        # classification is either a proposal or an explained refusal,
        # never both, never neither.
        if (self.advisory_class is None) == (self.not_admitted_reason is None):
            raise ValueError(
                "exactly one of advisory_class / not_admitted_reason "
                "must be present (a proposal or a bounded refusal, "
                "never both, never neither)"
            )

        if self.advisory_class is not None:
            if self.advisory_class is V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED:
                raise ValueError(
                    "V2_ADVISORY_VARIANT_VERIFIED is unconstructible "
                    "before SV2-C ships: the attestation input is "
                    "explicitly None in this phase and no attestation "
                    "may be fabricated"
                )
            # An admitted classification was V2-executed under a
            # recorded substate and carries the recorded MATCH.
            if self.admission_provenance is None:
                raise ValueError(
                    "an admitted classification requires the admission "
                    "provenance (the re-derived S2-A substate the "
                    "candidate was V2-executed under)"
                )
            if (
                self.recorded_evaluation_state
                is not SemanticEvaluationStateV2.EVALUATED
                or self.recorded_decision is not V2SemanticDecision.MATCH
            ):
                raise ValueError(
                    "an admitted classification requires the recorded "
                    "EVALUATED / MATCH evaluation"
                )
            if (
                self.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
                and self.admission_provenance is UncertainSubstateV2.U4_NO_MPN
            ):
                if (
                    self.grounded_evidence_bar_met is not True
                    or self.agreement_grounded is not True
                ):
                    raise ValueError(
                        "a U4 same-product admission requires the "
                        "(g1) + (g2) grounded-bar audit to be present "
                        "and met"
                    )
            else:
                if (
                    self.grounded_evidence_bar_met is not None
                    or self.agreement_grounded is not None
                ):
                    raise ValueError(
                        "the grounded-bar audit applies to U4 same-"
                        "product only; every other outcome carries it "
                        "explicitly absent"
                    )
            return

        # Bounded refusal audit invariants.
        if (
            self.not_admitted_reason
            is V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET
        ):
            if (
                self.admission_provenance is not UncertainSubstateV2.U4_NO_MPN
                or self.grounded_evidence_bar_met is not False
                or self.agreement_grounded is not None
            ):
                raise ValueError(
                    "GROUNDED_EVIDENCE_BAR_NOT_MET requires the U4 "
                    "provenance with (g1) recorded as not met and (g2) "
                    "not yet evaluated"
                )
        elif (
            self.not_admitted_reason
            is V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE
        ):
            if (
                self.admission_provenance is not UncertainSubstateV2.U4_NO_MPN
                or self.grounded_evidence_bar_met is not True
                or self.agreement_grounded is not False
            ):
                raise ValueError(
                    "AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE "
                    "requires the U4 provenance with (g1) met and (g2) "
                    "recorded as not met"
                )
        else:
            if (
                self.grounded_evidence_bar_met is not None
                or self.agreement_grounded is not None
            ):
                raise ValueError(
                    "only the U4 grounded-bar outcomes carry the (g1) / "
                    "(g2) audit; every other bounded refusal carries it "
                    "explicitly absent"
                )


def _not_admitted(
    context_substate: UncertainSubstateV2 | None,
    reason: V2AdmissionReason,
    record: SemanticDecisionRecordV2Perf | None,
    *,
    g1: bool | None = None,
    g2: bool | None = None,
) -> V2AdvisoryClassification:
    """The bounded non-admission result (no candidate; the ledger
    record is preserved and the reason stays re-derivable)."""
    return V2AdvisoryClassification(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=None,
        admission_provenance=(
            context_substate if record is not None else None
        ),
        not_admitted_reason=reason,
        recorded_evaluation_state=(
            record.evaluation_state if record is not None else None
        ),
        recorded_decision=record.decision if record is not None else None,
        recorded_confidence=record.confidence if record is not None else None,
        recorded_conflict_classes=(
            record.conflict_classes if record is not None else frozenset()
        ),
        recorded_sales_unit_channel=(
            record.case.candidate_commercial.sales_unit
            if record is not None
            else None
        ),
        grounded_evidence_bar_met=g1,
        agreement_grounded=g2,
    )


def _admitted(
    context_substate: UncertainSubstateV2,
    advisory_class: V2AdvisoryClass,
    record: SemanticDecisionRecordV2Perf,
    *,
    g1: bool | None = None,
    g2: bool | None = None,
) -> V2AdvisoryClassification:
    """The bounded admission proposal (tier 1 — a review-queue row a
    human may inspect; zero identity authority, zero price authority)."""
    return V2AdvisoryClassification(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=advisory_class,
        admission_provenance=context_substate,
        not_admitted_reason=None,
        recorded_evaluation_state=record.evaluation_state,
        recorded_decision=record.decision,
        recorded_confidence=record.confidence,
        recorded_conflict_classes=record.conflict_classes,
        recorded_sales_unit_channel=(
            record.case.candidate_commercial.sales_unit
        ),
        grounded_evidence_bar_met=g1,
        agreement_grounded=g2,
    )


def _require(
    condition: bool,
    message: str,
) -> None:
    if not condition:
        raise V2ReviewAdmissionError(message)


def _verify_record_binding(
    assessment: ListingIdentityAssessment,
    record: SemanticDecisionRecordV2Perf,
    run_id: str | uuid.UUID | None,
    assessment_index: int | None,
) -> None:
    """The applicable source / target / assessment / run / contract
    binding validation over the persisted record (each failure is a
    caller / tamper defect — fail closed)."""
    observation = assessment.normalized_listing.observation
    case = record.case

    # 2. Contract binding (defense in depth — the record constructor
    #    already enforces the PERF binding; a tampered hand-built
    #    record cannot bypass its own validation, and this re-check
    #    keeps the admission boundary explicit about WHICH contract it
    #    interprets).
    _require(
        (
            record.semantic_contract_version,
            record.prompt_version,
            record.input_schema_version,
            record.output_schema_version,
            record.authority_contract_version,
        )
        == V2_PERF_CONTRACT_BINDING,
        "the persisted record's five-axis contract binding is not the "
        "V2-PERF binding of record; the admission boundary interprets "
        "the V2-PERF row only and fails closed",
    )

    # 3. S2-A re-derivation agreement with the recorded context.
    context = derive_identity_state_v2(assessment)
    _require(
        context.state is case.identity_state,
        "the re-derived S2-A identity state "
        f"({context.state.value}) disagrees with the recorded case "
        f"context ({case.identity_state.value}); the record does not "
        "describe this assessment's deterministic state (caller / "
        "tamper defect — fail closed)",
    )
    _require(
        context.substate is case.substate,
        f"the re-derived S2-A substate ({context.substate.value}) "
        f"disagrees with the recorded case context "
        f"({case.substate.value}); the record does not describe this "
        "assessment (caller / tamper defect — fail closed)",
    )
    _require(
        context.primary_relationship_signal
        is case.primary_relationship_signal,
        "the re-derived primary relationship signal disagrees with the "
        "recorded case context; the record does not describe this "
        "assessment (caller / tamper defect — fail closed)",
    )
    _require(
        context.relationship_signals == case.relationship_signals,
        "the re-derived relationship signals disagree with the "
        "recorded case context; the record does not describe this "
        "assessment (caller / tamper defect — fail closed)",
    )
    _require(
        context.normalized_requested_part_number
        == case.normalized_requested_part_number
        and context.normalized_candidate_part_number
        == case.normalized_candidate_part_number,
        "the re-derived frozen normalized keys disagree with the "
        "recorded case context; the record does not describe this "
        "assessment (caller / tamper defect — fail closed)",
    )

    # 4. Target binding: the recorded target MPN is the run's identity
    #    anchor — it must bind the assessment's requested part number.
    _require(
        case.target.mpn == assessment.requested_part_number,
        "the persisted record's target MPN does not bind the "
        "assessment's requested part number; the record describes a "
        "foreign target (caller / tamper defect — fail closed)",
    )

    # 5. Source binding: the universal binding and the recorded case
    #    must both bind the assessment's observation source URL.
    _require(
        record.source_url == case.candidate_source_url,
        "the persisted record's universal binding source URL disagrees "
        "with its recorded case; the artifact is internally "
        "inconsistent (fail closed)",
    )
    _require(
        record.source_url == observation.source_url,
        "the persisted record's source URL does not bind the "
        "assessment's observation; the record describes a foreign "
        "candidate (caller / tamper defect — fail closed)",
    )

    # 6. Assessment binding: the recorded candidate identifier fields
    #    are the observation's published fields (the same mapping the
    #    frozen case builder applies) — including the RAW title channel,
    #    the V2 twin of the V1 binding primitive's candidate_title
    #    check. A record built from a different observation (a foreign
    #    or stale candidate) fails closed.
    _require(
        case.candidate_mpn_field == observation.manufacturer_part_number_text
        and case.candidate_sku == observation.sku_text
        and case.candidate_evidence_source
        == assessment.candidate_evidence_source.value
        and case.candidate_product.raw_title_text
        == (observation.product_title or None),
        "the persisted record's recorded candidate fields (MPN field / "
        "SKU / evidence source / raw title) do not bind the "
        "assessment's observation; the record does not describe this "
        "assessment (caller / tamper defect — fail closed)",
    )

    # 7. The optional explicit run binding (supplied by the site's
    #    owning load path — the pure boundary never guesses a run).
    if run_id is not None:
        _require(
            record.run_id == _canonical_run_id(run_id),
            "the explicit run binding does not agree with the "
            "persisted record's universal binding; the record belongs "
            "to a different run (fail closed)",
        )
    if assessment_index is not None:
        _require(
            isinstance(assessment_index, int)
            and not isinstance(assessment_index, bool)
            and assessment_index == record.assessment_index,
            "the explicit assessment index binding does not agree with "
            "the persisted record's universal binding; the record "
            "belongs to a different assessment (fail closed)",
        )


def derive_v2_advisory_classification(
    assessment: ListingIdentityAssessment,
    ledger_record: SemanticDecisionRecordV2Perf | None,
    variant_attestation: object | None = None,
    *,
    run_id: str | uuid.UUID | None = None,
    assessment_index: int | None = None,
) -> V2AdvisoryClassification:
    """The deterministic, versioned V2 advisory classification over one
    correctly bound assessment and its persisted, verified V2-PERF
    ledger record (contract ``v2-review-admission/1``, section 4.2).

    * ``assessment`` — the frozen 3C ``ListingIdentityAssessment`` the
      candidate was evaluated under (the site's owning load path
      supplies it from the run's persisted snapshot; this function
      performs no model query and no row reload).
    * ``ledger_record`` — the decoded ``SemanticDecisionRecordV2Perf``
      row for the (run, assessment_index) — digest-verified and
      codec-strict under the site's own loading path
      (``load_semantic_decision`` / the runs-owned confirm-path load) —
      or explicit ``None`` when no row exists (``NO_LEDGER_RECORD`` —
      never V2-executed; absence is an outcome, not an error, and
      candidate absence is never evidence that semantic execution did
      or did not occur beyond the row's own recorded state).
    * ``variant_attestation`` — the bound SV2-C attestation row.
      BEFORE SV2-C SHIPS THIS MUST BE EXPLICIT ``None`` (no table
      exists): any non-None input fails closed (a VERIFIED
      classification requires the independently verifiable attestation
      of section 4.6 — no attestation may be fabricated, and the
      VERIFIED tier is deferred to SV2-C).
    * ``run_id`` / ``assessment_index`` — the optional explicit run
      binding the site's owning load path supplies from the row it
      loaded; when provided they must agree with the record's universal
      binding (fail closed).

    The derivation re-runs the frozen S2-A state derivation on the
    assessment and requires agreement with the record's persisted
    context (a mismatch is a caller / tamper defect — fail closed); it
    validates the applicable source / target / assessment / contract
    binding; it never trusts an advisory class supplied by a caller or
    a model (no such field exists on the record — the class is derived
    from the recorded decision, the recorded conflict classes, the
    re-derived substate, and the (g1)/(g2) grounded bar); and it applies
    exactly the section 4.1 rules (module docstring: the complete
    decision table).

    Pure: stdlib + research only. No Django, no I/O, no clock, no
    network, no model query, no database row reload.
    """
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, "
            f"got {type(assessment).__name__}"
        )
    if ledger_record is not None and not isinstance(
        ledger_record, SemanticDecisionRecordV2Perf
    ):
        raise V2ReviewAdmissionError(
            "the applicable ledger record must be the decoded V2-PERF "
            f"record of the site's own verified load path, got "
            f"{type(ledger_record).__name__}; the admission boundary "
            "interprets the V2-PERF row only and fails closed on every "
            "other record contract"
        )
    if variant_attestation is not None:
        raise V2ReviewAdmissionError(
            "the variant attestation input must be explicit None before "
            "SV2-C ships (no attested-variant table exists): the "
            "VERIFIED tier is deferred to SV2-C and no attestation may "
            "be fabricated — the boundary fails closed on any "
            "non-None attestation"
        )

    # The frozen S2-A derivation re-run on the assessment (out-of-
    # contract assessments raise ValueError from the frozen
    # derivation — fail closed, as for every V2 consumer).
    context = derive_identity_state_v2(assessment)
    substate = (
        context.substate
        if isinstance(context.substate, UncertainSubstateV2)
        else None
    )

    if ledger_record is None:
        # Never V2-executed: verified / conflict / unevaluable states
        # have no row by construction, and a V2-eligible state without
        # a row was not (yet in the synchronous flow of record)
        # executed. The row is the semantic-execution evidence; its
        # absence is a bounded outcome, never a silent pass, and never
        # read as "no evidence that execution occurred" in either
        # direction.
        return _not_admitted(substate, V2AdmissionReason.NO_LEDGER_RECORD, None)

    _verify_record_binding(
        assessment, ledger_record, run_id, assessment_index
    )
    record = ledger_record

    state = record.evaluation_state
    decision = record.decision
    conflicts = record.conflict_classes

    if state is SemanticEvaluationStateV2.NOT_EVALUATED:
        # The row explicitly records that no semantic call happened:
        # the persisted twin of "never V2-executed" (the deterministic
        # state governs). Bounded, re-derivable, never a silent pass.
        return _not_admitted(
            substate, V2AdmissionReason.NO_LEDGER_RECORD, record
        )

    if state is SemanticEvaluationStateV2.RUNTIME_FAILURE:
        # A runtime failure is SEMANTIC_UNAVAILABLE — NEVER
        # reinterpreted as NO_MATCH or anything else evidence-shaped.
        return _not_admitted(
            substate, V2AdmissionReason.RECORDED_RUNTIME_FAILURE, record
        )

    # state is EVALUATED: the record carries a strict structured
    # decision (the record constructor enforces decision / confidence /
    # reason presence).
    if decision is V2SemanticDecision.NO_MATCH:
        return _not_admitted(
            substate, V2AdmissionReason.RECORDED_NO_MATCH, record
        )

    if decision is V2SemanticDecision.UNCERTAIN:
        if conflicts & ALWAYS_HARD_CONFLICT_CLASSES:
            # Unconstructible at the frozen response / record
            # constructors — re-refused fail-closed over the persisted
            # record (tamper defense, section 4.4).
            return _not_admitted(
                substate, V2AdmissionReason.HARD_CONFLICT_POLICY, record
            )
        return _not_admitted(
            substate, V2AdmissionReason.RECORDED_UNCERTAIN, record
        )

    # decision is V2SemanticDecision.MATCH.
    if conflicts & ALWAYS_HARD_CONFLICT_CLASSES:
        # A hard conflict is a structured NO_MATCH and can never be
        # overridden or hidden by the semantic output; a persisted
        # MATCH carrying one is a tampered row — defense in depth.
        return _not_admitted(
            substate, V2AdmissionReason.HARD_CONFLICT_POLICY, record
        )

    if conflicts & REVIEWABLE_CONFLICT_CLASSES:
        # Suspected-variant discovery: from the persisted evaluation
        # itself; no pre-existing attested-variant record is required;
        # a suspected variant is not verified cosmetic equivalence and
        # is never SAME_PRODUCT on MPN similarity alone (the class is
        # derived from the recorded REVIEWABLE conflict, not from the
        # identifiers). The grounded bar does not apply to variants
        # (the contract binds it to U4 same-product admission only).
        return _admitted(
            substate,
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
            record,
        )

    # Recorded MATCH, no ALWAYS_HARD and no REVIEWABLE conflict class
    # (CONDITION-only classes are price dimensions, never identity):
    # the same-product proposal scope.
    if substate is UncertainSubstateV2.U4_NO_MPN:
        g1 = _grounded_published_evidence_present(record.case)
        if not g1:
            return _not_admitted(
                substate,
                V2AdmissionReason.GROUNDED_EVIDENCE_BAR_NOT_MET,
                record,
                g1=False,
            )
        g2 = _agreement_grounded(record)
        if not g2:
            return _not_admitted(
                substate,
                V2AdmissionReason.AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE,
                record,
                g1=True,
                g2=False,
            )
        return _admitted(
            substate,
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            record,
            g1=True,
            g2=True,
        )

    # U1 / U2 / U3 / U5 provenance: the FU3B-triple / near-miss
    # identifier evidence is in the frozen derivation — no grounded
    # bar (section 4.1). U5 eligibility is the frozen S2-A mapping
    # only (binding validation already proved the re-derived state
    # agrees with the recorded U5 context; out-of-shape C1 conflicts
    # can never agree and are refused there).
    return _admitted(
        substate, V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT, record
    )


def is_v2_review_admissible(
    assessment: ListingIdentityAssessment,
    ledger_record: SemanticDecisionRecordV2Perf | None,
    variant_attestation: object | None = None,
    *,
    run_id: str | uuid.UUID | None = None,
    assessment_index: int | None = None,
) -> bool:
    """The versioned V2 admission predicate (contract
    ``v2-review-admission/1``, section 4.2): True exactly when the
    derivation over the persisted, verified inputs yields an admitted
    advisory class (``V2_ADVISORY_SAME_PRODUCT`` /
    ``V2_ADVISORY_VARIANT_SUSPECTED`` / ``V2_ADVISORY_VARIANT_VERIFIED``
    — the last unconstructible before SV2-C).

    A candidate would be created ONLY when this returns True over the
    persisted, verified inputs. No in-memory-only evidence is
    admissible: if the ledger row is not persisted, there is no
    admission. The predicate is the admission decision only — it
    creates nothing and grants no authority (candidate creation is a
    later SV2-B slice; this phase wires it into no production path).

    The same fail-closed binding validation as the derivation applies
    (a wrong record contract or a binding mismatch raises
    ``V2ReviewAdmissionError`` — it never returns False for a caller /
    tamper defect).
    """
    classification = derive_v2_advisory_classification(
        assessment,
        ledger_record,
        variant_attestation,
        run_id=run_id,
        assessment_index=assessment_index,
    )
    return classification.advisory_class in _ADMITTED_ADVISORY_CLASSES
