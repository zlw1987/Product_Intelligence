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

* It grants no authority: no identity, no confirmation, no price. The
  B2-A deliverables below (the persisted admission record codec, the
  shared verified-admission-evidence entry, the pure confirmation
  verifier) are the VERIFICATION and REPRESENTATION half of the
  v2-review-admission/1 contract — the site-specific LOADING (fresh
  run / snapshot / ledger-row reads, the digest-against-column check)
  is owned by the site layers (the execution-layer bound admission
  entry; the runs-owned producer and confirmation service), which
  compose these pure rules over the same typed inputs (one rule, site-
  specific loading wrappers). No model query, no row reload, no price
  arithmetic, no candidate write happens in this module.
* The ``V2_ADVISORY_VARIANT_VERIFIED`` class is part of the frozen
  vocabulary but is NEVER derived here and can never be persisted in
  this phase: before SV2-C ships the attestation input is explicitly
  ``None`` (the ``VariantSimilarityTableV2`` does not exist), any
  non-None attestation fails closed, and the strict admission-record
  decode refuses a VERIFIED class (no attestation may be fabricated).
* The ``LEDGER_PENDING`` reason is part of the frozen vocabulary but is
  NEVER emitted here: Option B is NOT YET APPROVED, and the synchronous
  flow of record persists every V2-executed candidate's ledger row before
  admission can run. An absent row is ``NO_LEDGER_RECORD`` — the
  recorded evidence is UNAVAILABLE at the applicable binding; row
  absence is NOT proof that the candidate was never V2-executed. When
  the row exists and explicitly records ``NOT_EVALUATED`` (the
  persisted record of "no semantic call happened"), that is a distinct
  recorded state mapping to the same bounded reason. Never a silent
  pass, never a reinterpretation of an executed outcome.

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
  admitted, ``NO_LEDGER_RECORD`` (recorded evidence unavailable — an
  absent row is not proof of non-execution in either direction);
* row records ``NOT_EVALUATED`` (no semantic call happened) -> not
  admitted, ``NO_LEDGER_RECORD`` (a DISTINCT recorded state: the row is
  the persisted record of "no semantic call happened"; the contract
  interpretation rule keeps it distinct from "executed, not admitted");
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

from product_intelligence.domain.models import ResearchRequest
from product_intelligence.research import (
    ALWAYS_HARD_CONFLICT_CLASSES,
    REVIEWABLE_CONFLICT_CLASSES,
    CandidateEvidenceSourceV2,
    CandidateProductDimensionV2,
    CandidateSalesUnitEvidenceV2,
    ConflictClass,
    PackagingEvidenceStateV2,
    SalesUnitKindV2,
    SemanticAttributeDimensionV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2Confidence,
    V2SemanticDecision,
    build_candidate_commercial_evidence_v2,
    build_candidate_product_evidence_v2,
    derive_identity_state_v2,
)
from product_intelligence.research.matching import ListingIdentityAssessment
from product_intelligence.research.semantic_decision_v2 import (
    V2_CONTRACT_BINDING,
    SemanticDecisionRecordV2,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    V2_PERF_CONTRACT_BINDING,
    SemanticDecisionRecordV2Perf,
)

__all__ = [
    "V2_REVIEW_ADMISSION_CONTRACT",
    "V2AdmissionReason",
    "V2AdvisoryClassification",
    "V2AdvisoryClass",
    "V2ConfirmationResult",
    "V2ReviewAdmissionDecodeError",
    "V2ReviewAdmissionError",
    "V2ReviewAdmissionRecord",
    "V2ReviewCandidateIdentity",
    "V2VerifiedAdmissionEvidence",
    "decode_v2_review_admission_record",
    "derive_v2_advisory_classification",
    "encode_v2_review_admission_record",
    "verify_v2_record_evidence_binding",
    "is_v2_review_admissible",
    "verify_v2_admission_evidence",
    "verify_v2_review_confirmation",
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
    """Recorded semantic evidence is UNAVAILABLE at the applicable
    binding: either no V2-PERF row exists for this (run, assessment_
    index) — row absence is NOT proof that the candidate was never
    V2-executed; it only means no recorded evidence is available to
    classify — or the persisted row explicitly records NOT_EVALUATED
    (a distinct recorded state: the persisted record of "no semantic
    call happened"). Never a silent pass, never a reinterpretation of
    an executed outcome."""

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
    section 4.1 + open question SV2-A.1).

    B1-FU1 F3 (PACKAGING_QUANTITY / BUNDLE): UNAVAILABLE is an
    explicit unknown state — it does NOT establish a matched packaging
    or bundle observation, and the derivation never claims a
    normalized unit price or packaging equivalence from missing
    evidence. An OBSERVED channel of the relevant kind is required for
    grounding. B1-FU2 F3 (packaging quantity): a recorded packaging
    KIND alone does not establish a packaging QUANTITY — the
    PACK_QUANTITY channel always carries the bounded count (the
    constructor requires it), but the TRAY_OR_FACTORY_PACK channel
    carries it only when published; a TRAY_OR_FACTORY_PACK with an
    unknown quantity is NOT grounded evidence of a matched quantity.
    Absent that, the agreement claim is ungrounded and g2 fails
    closed for the affected attribute (UNAUTHORIZED to silently pass).
    Unknown packaging alone does not disqualify an otherwise-grounded
    product admission — it only fails the specific attribute's
    grounding."""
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
        # B1-FU1 F3: the sales-unit channel must be OBSERVED AND of
        # the dimension-appropriate kind. UNAVAILABLE is an explicit
        # unknown — it does NOT establish a matched packaging or
        # bundle observation, and the derivation never claims a
        # normalized unit price or packaging equivalence from missing
        # evidence. The OBSERVED channel's bounded contract and kind
        # determine whether a packaging/bundle agreement is grounded.
        sales_unit = commercial.sales_unit
        if sales_unit.state is not PackagingEvidenceStateV2.OBSERVED:
            return False
        if dimension is SemanticAttributeDimensionV2.PACKAGING_QUANTITY:
            # PACKAGING_QUANTITY: a bounded, RECORDED quantity grounds
            # the agreement — an OBSERVED channel of PACK_QUANTITY
            # (the constructor always carries the count) or
            # TRAY_OR_FACTORY_PACK with the count published. A recorded
            # packaging KIND alone never establishes a packaging
            # QUANTITY: a TRAY_OR_FACTORY_PACK with an unknown quantity
            # is NOT grounded evidence of a matched quantity (B1-FU2
            # F3), and no unit price is normalized from the absence.
            # SINGLE_UNIT carries no quantity and BUNDLE is not a
            # packaging-quantity channel.
            if sales_unit.kind not in (
                SalesUnitKindV2.PACK_QUANTITY,
                SalesUnitKindV2.TRAY_OR_FACTORY_PACK,
            ):
                return False
            return sales_unit.quantity is not None
        # BUNDLE: the OBSERVED channel of BUNDLE kind.
        return sales_unit.kind is SalesUnitKindV2.BUNDLE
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


def _evidence_binding_mismatch(
    observed: object,
    persisted: object,
    field_label: str,
) -> str | None:
    """Compare an observed value against its persisted twin via
    ``canonical()`` (the bounded structured form), returning the
    mismatch reason or ``None`` on agreement. ``None`` observed /
    persisted values compare as joint absence; a one-sided absence or
    value mismatch fails closed. The string form is identical enough
    to be used in a ``V2ReviewAdmissionError`` message."""
    if observed is None and persisted is None:
        return None
    if observed is None:
        return f"{field_label}: observation published none, but the recorded case carries {persisted!r}"
    if persisted is None:
        return f"{field_label}: observation published {observed!r}, but the recorded case carries none"
    observed_canonical = observed.canonical()
    persisted_canonical = persisted.canonical()
    if observed_canonical != persisted_canonical:
        return (
            f"{field_label}: observation evidence ({observed_canonical!r}) "
            f"disagrees with the recorded case evidence "
            f"({persisted_canonical!r}); the record describes a foreign "
            "observation (caller / tamper defect — fail closed)"
        )
    return None


def _candidate_product_evidence_binds(
    observation: object,
    case: object,
) -> None:
    """B1-FU1 F1 (product evidence binding): reconstruct the
    candidate product evidence the main-flow builder would produce
    from the bound observation and require exact agreement with the
    persisted case's ``candidate_product``. This binds the persisted
    case to the candidate that was actually extracted (RAW description,
    the published brand, every supported structured product fact, and
    the raw title channel) — a record built from a different
    observation fails closed, never best-effort classified.

    The bounded facts the live builder publishes are the page-published
    structured fields the 3A extractor carries (today exactly brand);
    every other product dimension stays explicit None in both the
    reconstructed and the persisted evidence, so the comparison fails
    closed only on a real disagreement, never on a documented
    absence.
    """
    expected = build_candidate_product_evidence_v2(observation)
    persisted = case.candidate_product
    # RAW title: the bounded named channel; both sides carry it
    # verbatim (the builder mirrors the observation title; absence on
    # both sides is joint absence).
    if (expected.raw_title_text or None) != (persisted.raw_title_text or None):
        raise V2ReviewAdmissionError(
            "the recorded case's candidate product raw_title_text "
            f"({persisted.raw_title_text!r}) does not bind the "
            f"observation's title ({observation.product_title or None!r}); "
            "the record describes a foreign observation (caller / "
            "tamper defect — fail closed)"
        )
    # RAW description (SEMANTIC-V2-A1 channel): the bounded named
    # channel; absent on both sides is joint absence.
    if (expected.raw_specification_text or None) != (
        persisted.raw_specification_text or None
    ):
        raise V2ReviewAdmissionError(
            "the recorded case's candidate product raw_specification_text "
            f"({persisted.raw_specification_text!r}) does not bind the "
            "observation's description_text "
            f"({observation.description_text or None!r}); the record "
            "describes a foreign observation (caller / tamper defect "
            "— fail closed)"
        )
    # Every supported structured product fact (the nine bounded
    # dimensions). The live builder publishes at most BRAND today;
    # any persisted fact at any dimension is verifiable against the
    # observation's publisher-side source.
    for dimension in CandidateProductDimensionV2:
        field = dimension.value.lower()
        mismatch = _evidence_binding_mismatch(
            getattr(expected, field),
            getattr(persisted, field),
            f"candidate_product.{field}",
        )
        if mismatch is not None:
            raise V2ReviewAdmissionError(mismatch)


def _candidate_commercial_evidence_binds(
    observation: object,
    case: object,
) -> None:
    """B1-FU1 F1 (commercial evidence binding): reconstruct the
    candidate commercial evidence the main-flow builder would produce
    from the bound observation and require exact agreement with the
    persisted case's ``candidate_commercial``. This binds the
    persisted case to the observation's published commercial fields
    (price / currency / condition / availability / seller / offer URL)
    AND to the persisted sales-unit channel state and provenance — a
    record built from a different observation, or a tampered channel
    state, fails closed.
    """
    expected = build_candidate_commercial_evidence_v2(observation)
    persisted = case.candidate_commercial
    for field in (
        "condition",
        "price",
        "currency",
        "availability",
        "seller",
    ):
        mismatch = _evidence_binding_mismatch(
            getattr(expected, field),
            getattr(persisted, field),
            f"candidate_commercial.{field}",
        )
        if mismatch is not None:
            raise V2ReviewAdmissionError(mismatch)
    if (expected.offer_url or None) != (persisted.offer_url or None):
        raise V2ReviewAdmissionError(
            "the recorded case's candidate commercial offer_url "
            f"({persisted.offer_url!r}) does not bind the "
            f"observation's offer URL ({observation.offer_url_text or None!r}); "
            "the record describes a foreign observation (caller / "
            "tamper defect — fail closed)"
        )
    # Sales-unit channel: the bounded structured form is compared as
    # a whole (state + kind + quantity + raw_detail + provenance) — a
    # tampered UNAVAILABLE -> OBSERVED transition, or a changed kind /
    # quantity, is caught here.
    if expected.sales_unit.canonical() != persisted.sales_unit.canonical():
        raise V2ReviewAdmissionError(
            "the recorded case's candidate commercial sales_unit channel "
            f"({persisted.sales_unit.canonical()!r}) does not bind the "
            "observation's reconstructed channel "
            f"({expected.sales_unit.canonical()!r}); the record "
            "describes a foreign observation (caller / tamper defect "
            "— fail closed)"
        )


def _target_description_binds(request: ResearchRequest, case: object) -> None:
    """B1-FU1 F1 (target request binding): the persisted case's
    ``target.description_raw_text`` must equal the caller's published
    request description (or both be absent). The request is the
    authoritative input through the appropriate existing
    request/snapshot input — no reviewed target context is invented
    here, and no fact is reconstructed from a non-existent
    artifact."""
    expected = request.description or None
    persisted = case.target.description_raw_text
    if expected is None and persisted is None:
        return
    if expected is None or persisted is None:
        raise V2ReviewAdmissionError(
            "the recorded case's target description "
            f"({persisted!r}) does not bind the request's description "
            f"({expected!r}); the request / snapshot inputs disagree "
            "(caller / tamper defect — fail closed)"
        )
    if expected != persisted:
        raise V2ReviewAdmissionError(
            "the recorded case's target description "
            f"({persisted!r}) does not bind the request's description "
            f"({expected!r}); the persisted case does not describe "
            "this request (caller / tamper defect — fail closed)"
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


def _require_v2_perf_record(record: object) -> None:
    """Gate: the supplied ledger record is the decoded V2-PERF record
    of record under the SUPPORTED V2-PERF contract binding — verified
    BEFORE any V2-specific record field is accessed.

    The bound admission entry (``admit_v2_review_from_persisted_run``
    in ``product_intelligence/execution/semantic_decision_persistence
    .py``) calls this over the row its verified load path returned,
    before the complete candidate evidence binding (which reads
    ``record.case``); the pure derivation calls this over the supplied
    record; the confirmation verifier (``verify_v2_review_confirmation``)
    calls this BEFORE any of the record's binding fields are
    interpreted (B2-A-FU2 F2: a wrong record contract produces the
    bounded gate refusal, never an attribute-access failure or a
    misread binding). A wrong record contract (a V1 row, an unknown /
    future semantic contract) or a wrong five-axis binding is a caller /
    tamper defect — the admission boundary interprets the V2-PERF row
    only and fails closed.
    """
    if not isinstance(record, SemanticDecisionRecordV2Perf):
        raise V2ReviewAdmissionError(
            "the applicable ledger record must be the decoded V2-PERF "
            f"record of the site's own verified load path, got "
            f"{type(record).__name__}; the admission boundary "
            "interprets the V2-PERF row only and fails closed on every "
            "other record contract"
        )
    _require(
        (
            record.semantic_contract_version,
            record.prompt_version,
            record.input_schema_version,
            record.output_schema_version,
            record.authority_contract_version,
        )
        == V2_PERF_CONTRACT_BINDING,
        "the persisted record's five-axis contract binding is not "
        "the V2-PERF binding of record; the admission boundary "
        "interprets the V2-PERF row only and fails closed",
    )


def _verify_record_binding(
    assessment: ListingIdentityAssessment,
    record: SemanticDecisionRecordV2Perf,
    run_id: str | uuid.UUID | None,
    assessment_index: int | None,
    request_description: str | None,
    expected_contract_binding: tuple[str, str, int, int, str] = (
        V2_PERF_CONTRACT_BINDING
    ),
) -> None:
    """The applicable source / target / assessment / run / contract
    binding validation over the persisted record (each failure is a
    caller / tamper defect — fail closed).

    B1-FU1 F1 (PURE-FUNCTION SCOPE): this function validates the
    frozen binding primitives the rule-level tests already exercise
    (contract, S2-A re-derivation, target MPN, source URL, the basic
    candidate identifier fields, raw title, run/index, and the
    optional target description). The COMPLETE candidate evidence
    binding (the recorded ``candidate_product`` /
    ``candidate_commercial`` channels agreeing with the evidence
    reconstructed from the bound observation) is enforced by the
    B1-FU1 F2 bound admission entry (``admit_v2_review_from_
    persisted_run`` in
    ``product_intelligence/execution/semantic_decision_persistence.py``)
    — the only authorized integration with the persisted snapshot —
    which calls ``_verify_complete_evidence_binding`` below.

    The two-stage design preserves the pure classification rule tests
    for hypothetical structured evidence (they construct a synthetic
    ``case.candidate_product`` / ``case.candidate_commercial`` to
    exercise the g1 / g2 rules in isolation, without any observation-
    side reconstruction): the pure function does not refuse those
    tests, while the real main-flow admission boundary refuses any
    record that disagrees with the reconstructed observation.
    """
    observation = assessment.normalized_listing.observation
    case = record.case

    # 2. Contract binding (defense in depth — the record constructor
    #    already enforces the binding; a tampered hand-built
    #    record cannot bypass its own validation, and this re-check
    #    keeps the boundary explicit about WHICH contract it
    #    interprets. The expected binding is the V2-PERF binding of
    #    record by default (every existing caller is unchanged); the
    #    shared evidence-binding rule (SV2-F-FU1 F1) supplies the
    #    frozen V2 binding for earlier V2 rows of the same record
    #    family).
    _binding = (
        record.semantic_contract_version,
        record.prompt_version,
        record.input_schema_version,
        record.output_schema_version,
        record.authority_contract_version,
    )
    if expected_contract_binding == V2_PERF_CONTRACT_BINDING:
        _require(
            _binding == V2_PERF_CONTRACT_BINDING,
            "the persisted record's five-axis contract binding is not the "
            "V2-PERF binding of record; the admission boundary interprets "
            "the V2-PERF row only and fails closed",
        )
    else:
        _require(
            _binding == expected_contract_binding,
            "the persisted record's five-axis contract binding is not "
            "the expected frozen binding of the record's contract "
            "family; the shared evidence-binding rule interprets the "
            "frozen binding only and fails closed",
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
    #    anchor — it must bind the assessment's requested part number,
    #    AND the recorded target description (the request description
    #    the run is bound to) must bind the supplied request
    #    description when one is provided. No reviewed target context
    #    is invented and no fact is reconstructed from an artifact that
    #    does not exist — the description, when supplied, is the
    #    caller's existing request/snapshot input.
    _require(
        case.target.mpn == assessment.requested_part_number,
        "the persisted record's target MPN does not bind the "
        "assessment's requested part number; the record describes a "
        "foreign target (caller / tamper defect — fail closed)",
    )
    if request_description is not None:
        # The bound request description (the existing request /
        # snapshot input) is checked against the persisted
        # ``target.description_raw_text``. ``None`` on both sides is
        # joint absence (an absent description is explicit ``None``
        # on the case, never an empty sentinel).
        persisted_desc = case.target.description_raw_text
        if (request_description or None) != (persisted_desc or None):
            raise V2ReviewAdmissionError(
                "the recorded case's target description "
                f"({persisted_desc!r}) does not bind the request's "
                f"description ({request_description!r}); the request / "
                "snapshot inputs disagree (caller / tamper defect — "
                "fail closed)"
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
    #    frozen case builder applies) — including the RAW title
    #    channel, the V2 twin of the V1 binding primitive's
    #    candidate_title check. A record built from a different
    #    observation (a foreign or stale candidate) fails closed.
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


def _verify_complete_evidence_binding(
    assessment: ListingIdentityAssessment,
    record: SemanticDecisionRecordV2Perf,
) -> None:
    """B1-FU1 F1 (COMPLETE candidate evidence binding — the main-flow
    admission boundary, shared by the bound admission entry and the
    trusted display surface through
    ``verify_v2_record_evidence_binding``): the recorded ``candidate_product`` and
    ``candidate_commercial`` evidence must agree with the bounded
    structured form reconstructed from the bound observation via the
    existing ``build_candidate_product_evidence_v2`` /
    ``build_candidate_commercial_evidence_v2``. This is the F1
    repair the original derivation missed: a MATCH record evaluated
    against one description must not classify against a different
    observation with the same URL, MPN, SKU and title.

    Scope (the existing helper functions
    ``_candidate_product_evidence_binds`` /
    ``_candidate_commercial_evidence_binds`` enforce):

    * RAW description (``CandidateProductEvidenceV2.
      raw_specification_text`` — the A1 channel);
    * published brand (the one candidate-side structured dimension
      the live builder publishes);
    * every supported structured product fact across the nine bounded
      dimensions (a recorded fact whose observation-side source is
      absent fails closed);
    * published price, currency, condition, availability, seller and
      offer URL;
    * sales-unit channel state and provenance (a tampered
      UNAVAILABLE -> OBSERVED transition, or a changed kind /
      quantity, is caught here).

    This is the MAIN-FLOW boundary check: the bound admission entry
    (``admit_v2_review_from_persisted_run``) calls it after the
    record / assessment / run / index / target-description binding.
    The pure classification function does NOT call it (so the
    rule-level tests for hypothetical structured evidence remain
    possible). Hypothetical structured evidence that is not
    reconstructible from the current persisted observation MUST NOT
    pass the real main-flow admission boundary — enforced here.
    """
    observation = assessment.normalized_listing.observation
    case = record.case
    _candidate_product_evidence_binds(observation, case)
    _candidate_commercial_evidence_binds(observation, case)


def verify_v2_record_evidence_binding(
    assessment: ListingIdentityAssessment,
    record: object,
    *,
    run_id: str | uuid.UUID | None = None,
    assessment_index: int | None = None,
    request_description: str | None = None,
) -> None:
    """The SHARED complete trusted evidence binding (one rule, site-
    specific loading wrappers — SV2-F-FU1 F1).

    The B1 bound admission entry (``admit_v2_review_from_persisted_
    run``) and the trusted read-only display surface (``runs/
    semantic_v2_review_surface.py``) both verify a decoded ledger
    record against one assessment with THIS single rule. The run /
    index / source-URL binding alone is NOT sufficient — a stale or
    foreign semantic record can share all three while describing a
    different target or candidate product evidence; the complete rule
    is:

    1. the record-contract gate — the decoded V2-PERF record of the
       record under its five-axis binding (the frozen B1 gate), or
       the frozen V2 record under its own five-axis binding (the V2
       adapter's contract — enforced by the record constructor, re-
       checked here as defense in depth); any other record contract
       is refused with the frozen B1 gate refusal;
    2. the COMPLETE candidate evidence binding (B1-FU1 F1) — the
       recorded ``candidate_product`` / ``candidate_commercial``
       channels agree with the evidence reconstructed from the bound
       observation (raw title, raw description, every structured
       product fact, price / currency / condition / availability /
       seller / offer URL, the sales-unit channel);
    3. the applicable source / target / assessment / run / contract
       binding (the frozen B1 binding rule) — the five-axis contract
       binding of the record's frozen contract family, the S2-A re-
       derivation agreement with the recorded deterministic context
       (state, substate, primary signal, all signals, the frozen
       normalized keys), the target MPN / description binding, the
       source URL binding (universal + recorded case + observation),
       the candidate identifier fields, and the optional explicit run
       / index binding.

    The CLASSIFICATION DERIVATION is NOT part of this rule: the B1
    classifier firewall (exactly one production derivation call site,
    inside the bound admission entry) is preserved — this is an
    identity-claim-free verification, never an admission decision.

    A failure is a ``V2ReviewAdmissionError`` (a caller / tamper
    defect — fail closed); an assessment outside the frozen 3C
    contract raises ``ValueError`` from the frozen S2-A re-derivation
    (also fail closed at the call site). Pure: stdlib + research
    only; no Django, no I/O, no model query; grants no authority.
    """
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, got "
            f"{type(assessment).__name__}"
        )
    if isinstance(record, SemanticDecisionRecordV2Perf):
        # The frozen B1 gate (the row of record): the decoded V2-PERF
        # record under the supported V2-PERF five-axis binding.
        _require_v2_perf_record(record)
        expected_contract_binding = V2_PERF_CONTRACT_BINDING
    elif isinstance(record, SemanticDecisionRecordV2):
        # The frozen V2 contract (the earlier V2 row): its own five-
        # axis binding, enforced by the record constructor and re-
        # checked here as defense in depth. The SAME complete binding
        # rule — the display never invents a weaker definition of
        # evidence equivalence.
        _require(
            (
                record.semantic_contract_version,
                record.prompt_version,
                record.input_schema_version,
                record.output_schema_version,
                record.authority_contract_version,
            )
            == V2_CONTRACT_BINDING,
            "the persisted record's five-axis contract binding is not "
            "the frozen V2 binding of record; the shared evidence-"
            "binding rule interprets the record's own frozen V2 "
            "contract only and fails closed",
        )
        expected_contract_binding = V2_CONTRACT_BINDING
    else:
        # Any other record contract: the frozen B1 gate refusal.
        _require_v2_perf_record(record)
    _verify_complete_evidence_binding(assessment, record)
    _verify_record_binding(
        assessment,
        record,
        run_id,
        assessment_index,
        request_description,
        expected_contract_binding=expected_contract_binding,
    )


def derive_v2_advisory_classification(
    assessment: ListingIdentityAssessment,
    ledger_record: SemanticDecisionRecordV2Perf | None,
    variant_attestation: object | None = None,
    *,
    run_id: str | uuid.UUID | None = None,
    assessment_index: int | None = None,
    request_description: str | None = None,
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
      the recorded evidence is UNAVAILABLE; absence is an outcome, not
      an error, and an absent row is NOT proof that the candidate was
      never V2-executed — the explicit ``NOT_EVALUATED`` row is the
      distinct recorded state of "no semantic call happened").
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
    * ``request_description`` — B1-FU1 F1: the caller's request
      description (the existing request / snapshot input — the run's
      canonical ``ResearchRequest.description``). When provided, it is
      enforced against the persisted target request description at
      binding validation. ``None`` (the pure default) preserves
      rule-level tests that focus on the decision table rather than
      the target request binding; the trusted integration MUST supply
      the request description it loaded alongside the assessment.

    The derivation re-runs the frozen S2-A state derivation on the
    assessment and requires agreement with the record's persisted
    context (a mismatch is a caller / tamper defect — fail closed); it
    validates the applicable source / target / assessment / contract /
    evidence binding; it never trusts an advisory class supplied by a
    caller or a model (no such field exists on the record — the class
    is derived from the recorded decision, the recorded conflict
    classes, the re-derived substate, and the (g1)/(g2) grounded bar);
    and it applies exactly the section 4.1 rules (module docstring:
    the complete decision table).

    Pure: stdlib + research only. No Django, no I/O, no clock, no
    network, no model query, no database row reload.
    """
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, "
            f"got {type(assessment).__name__}"
        )
    if ledger_record is not None:
        # The record type + the supported V2-PERF contract are gated
        # BEFORE any V2-specific record field is accessed (the bound
        # admission entry applies the same gate to the row its
        # verified load path returned).
        _require_v2_perf_record(ledger_record)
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
        # Recorded evidence UNAVAILABLE: an absent row is not proof
        # that the candidate was never V2-executed (execution in a
        # context that did not persist a row leaves no recorded
        # evidence in either direction). The row is the
        # semantic-execution evidence; its absence is a bounded
        # outcome, never a silent pass, and an explicit NOT_EVALUATED
        # row remains a distinct recorded state (handled below).
        return _not_admitted(substate, V2AdmissionReason.NO_LEDGER_RECORD, None)

    _verify_record_binding(
        assessment,
        ledger_record,
        run_id,
        assessment_index,
        request_description,
    )
    record = ledger_record

    state = record.evaluation_state
    decision = record.decision
    conflicts = record.conflict_classes

    if state is SemanticEvaluationStateV2.NOT_EVALUATED:
        # A DISTINCT recorded state: the row explicitly records that
        # no semantic call happened (the deterministic state
        # governs). Unlike an absent row — which proves nothing about
        # execution — this row is the persisted record of
        # non-execution. Bounded, re-derivable, never a silent pass.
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
    request_description: str | None = None,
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
    tamper defect). The trusted integration MUST supply the
    ``request_description`` it loaded alongside the assessment.
    """
    classification = derive_v2_advisory_classification(
        assessment,
        ledger_record,
        variant_attestation,
        run_id=run_id,
        assessment_index=assessment_index,
        request_description=request_description,
    )
    return classification.advisory_class in _ADMITTED_ADVISORY_CLASSES
# ===========================================================================
# SV2-B2-A — the persisted admission representation (contract
# v2-review-admission/1, section 4.3) + the shared verified-admission
# evidence + the pure confirmation verifier (section 4.2)
#
# B2-A1 / B2-A2 / B2-A4 deliverables of the v2-review-admission/1
# contract that the B1 phase left as "later SV2-B slices under the same
# contract version":
#
# * ``V2ReviewAdmissionRecord`` + ``encode_v2_review_admission_record`` /
#   ``decode_v2_review_admission_record`` — the typed, strict codec of the
#   additive immutable ``v2_review_admission`` field on the review
#   candidate (the persisted classification + the verified ledger-row
#   identity it binds). Strict decode fails closed on any malformed,
#   foreign, or out-of-phase shape (exact key set, bounded vocabularies,
#   canonical identities, the V2-PERF five-axis binding).
# * ``V2VerifiedAdmissionEvidence`` + ``verify_v2_admission_evidence`` —
#   the SHARED PURE verification entry over a present, decoded ledger
#   record and the site-verified row identity facts: the record-contract
#   gate, the COMPLETE candidate evidence binding, and the derivation —
#   single-sourced with the pure rules — returning the classification
#   TOGETHER WITH the verified persisted record identity and provenance
#   (the row UUID + the verified payload digest + the recorded five-axis
#   binding), which the classification label alone does not carry. The
#   site-specific loading wrappers (the execution-layer bound admission
#   entry; the runs-owned producer and confirmation service) own the
#   loads and the digest-against-column check; this entry owns the
#   verification over the typed inputs.
# * ``V2ReviewCandidateIdentity`` + ``V2ConfirmationResult`` +
#   ``verify_v2_review_confirmation`` — the pure confirmation verifier
#   (the complete input contract of section 4.2): the (policy, class)
#   contract, the ledger binding, the provenance binding, the
#   re-derivation, and the equality of the re-derived classification with
#   the candidate's IMMUTABLE persisted classification. A failure is a
#   bounded result (ok=False + reason), never a silent pass; a caller-
#   supplied classification can never bypass the verification (the
#   persisted field is a cache of a verifiable derivation, never an
#   independent authority).
#
# All of it is PURE (stdlib + research imports only; no Django, no I/O,
# no clock, no network, no model query, no database row reload). All of
# it grants NO authority: no identity, no confirmation, no price.
# ===========================================================================


class V2ReviewAdmissionDecodeError(V2ReviewAdmissionError):
    """The persisted ``v2_review_admission`` field (or any supplied
    admission-metadata payload) is malformed, foreign, or out of phase for
    this contract version: the strict decode fails closed. Distinct from
    the bounded non-admission OUTCOMES (which are in-vocabulary states) —
    this is a representation defect the service maps to its bounded
    error (never a silent pass, never a best-effort read)."""


#: The exact persisted key set of the admission-metadata payload (any
#: missing or extra key is a decode failure — the shape is versioned, not
#: extensible in place).
_ADMISSION_RECORD_KEYS: Final[frozenset[str]] = frozenset(
    {
        "contract_version",
        "advisory_class",
        "admission_provenance",
        "ledger_row_id",
        "ledger_payload_digest",
        "ledger_contract_binding",
        "recorded_evaluation_state",
        "recorded_decision",
        "recorded_confidence",
        "recorded_conflict_classes",
        "grounded_evidence_bar_met",
        "agreement_grounded",
        "recorded_sales_unit_channel",
        "attestation_row_id",
        "attestation_provenance_class",
    }
)

#: The bounded sales-unit channel key set (the same shape the persisted
#: V2 case records under ``candidate_commercial.sales_unit``).
_SALES_UNIT_CHANNEL_KEYS: Final[frozenset[str]] = frozenset(
    {"state", "kind", "quantity", "raw_detail", "source"}
)


def _canonical_uuid_string(value: object, path: str) -> str:
    if not isinstance(value, str):
        raise V2ReviewAdmissionDecodeError(
            f"{path} must be a canonical UUID string, "
            f"got {type(value).__name__}"
        )
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        raise V2ReviewAdmissionDecodeError(
            f"{path} is not a canonical UUID string: {value!r}"
        ) from None
    if str(parsed) != value:
        raise V2ReviewAdmissionDecodeError(
            f"{path} is not in canonical UUID string form: {value!r}"
        )
    return value


def _payload_digest_string(value: object, path: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise V2ReviewAdmissionDecodeError(
            f"{path} must be a 64-character lowercase hex SHA-256 digest, "
            f"got {value!r}"
        )
    return value


def _strict_enum(value: object, enum: type, path: str):
    if not isinstance(value, str):
        raise V2ReviewAdmissionDecodeError(
            f"{path} must be a string vocabulary member, "
            f"got {type(value).__name__}"
        )
    try:
        return enum(value)
    except ValueError:
        raise V2ReviewAdmissionDecodeError(
            f"{path} is not a member of the bounded {enum.__name__} "
            f"vocabulary: {value!r}"
        ) from None


def _strict_bool_or_none(value: object, path: str) -> bool | None:
    if value is None:
        return None
    if type(value) is not bool:
        raise V2ReviewAdmissionDecodeError(
            f"{path} must be bool or null, got {type(value).__name__}"
        )
    return value


def _decode_sales_unit_channel(data: object, path: str) -> CandidateSalesUnitEvidenceV2:
    """Strict decode of the recorded sales-unit channel state (the same
    bounded shape the persisted V2 case records; the channel
    constructor's invariants fail closed on the rest)."""
    if not isinstance(data, dict):
        raise V2ReviewAdmissionDecodeError(
            f"{path} must be the recorded sales-unit channel mapping, "
            f"got {type(data).__name__}"
        )
    if set(data) != _SALES_UNIT_CHANNEL_KEYS:
        raise V2ReviewAdmissionDecodeError(
            f"{path} keys {sorted(data)} do not equal the bounded "
            f"sales-unit channel key set {sorted(_SALES_UNIT_CHANNEL_KEYS)}"
        )
    state = _strict_enum(data["state"], PackagingEvidenceStateV2, f"{path}.state")
    kind = None
    if data["kind"] is not None:
        kind = _strict_enum(data["kind"], SalesUnitKindV2, f"{path}.kind")
    quantity = data["quantity"]
    if quantity is not None:
        if type(quantity) is not int or quantity < 1:
            raise V2ReviewAdmissionDecodeError(
                f"{path}.quantity must be a positive int or null, "
                f"got {quantity!r}"
            )
    raw_detail = data["raw_detail"]
    if raw_detail is not None and (
        not isinstance(raw_detail, str) or not raw_detail
    ):
        raise V2ReviewAdmissionDecodeError(
            f"{path}.raw_detail must be a non-empty string or null, "
            f"got {raw_detail!r}"
        )
    source = None
    if data["source"] is not None:
        source = _strict_enum(
            data["source"], CandidateEvidenceSourceV2, f"{path}.source"
        )
    return CandidateSalesUnitEvidenceV2(
        state=state,
        kind=kind,
        quantity=quantity,
        raw_detail=raw_detail,
        source=source,
    )


def _decode_sales_unit_channel_safe(
    data: object, path: str
) -> CandidateSalesUnitEvidenceV2:
    """The bounded channel decode with the constructor invariants wrapped
    into the versioned decode error (a cross-field-impossible channel is
    a malformed payload, not a programming defect)."""
    try:
        return _decode_sales_unit_channel(data, path)
    except (ValueError, TypeError) as exc:
        raise V2ReviewAdmissionDecodeError(str(exc)) from None


@dataclass(frozen=True)
class V2ReviewAdmissionRecord:
    """The typed, immutable persisted V2 review-admission metadata
    (contract ``v2-review-admission/1``, section 4.3 — the exact shape of
    the additive ``v2_review_admission`` field on the review candidate).

    It is the PERSISTED record of one admitted classification: the
    contract version, the admission provenance (the S2-A substate), the
    advisory class, the ledger reference (row UUID + the recorded
    five-axis binding + the verified payload digest), the recorded
    decision / confidence / conflict classes, the grounded-bar result
    (U4 same-product only), the recorded sales-unit channel state, and
    the EXPLICIT attestation absence of this phase. It is an
    identity-claim-free proposal record: it references the persisted,
    verified ledger evidence; it asserts no deterministic identity and no
    price fact. Construction and decode fail closed on every shape the
    contract does not define for this phase (in particular the VERIFIED
    class — unconstructible before SV2-C — and any non-null attestation
    reference — no attestation may be fabricated).
    """

    contract_version: str
    advisory_class: V2AdvisoryClass
    admission_provenance: UncertainSubstateV2
    ledger_row_id: str
    ledger_payload_digest: str
    ledger_contract_binding: tuple[str, str, int, int, str]
    recorded_evaluation_state: SemanticEvaluationStateV2
    recorded_decision: V2SemanticDecision
    recorded_confidence: V2Confidence
    recorded_conflict_classes: frozenset[ConflictClass]
    grounded_evidence_bar_met: bool | None
    agreement_grounded: bool | None
    recorded_sales_unit_channel: CandidateSalesUnitEvidenceV2
    attestation_row_id: None
    attestation_provenance_class: None

    def __post_init__(self) -> None:
        if self.contract_version != V2_REVIEW_ADMISSION_CONTRACT:
            raise ValueError(
                "contract_version must be the versioned admission "
                f"contract {V2_REVIEW_ADMISSION_CONTRACT!r} (any future "
                f"change is a new version), got {self.contract_version!r}"
            )
        if (
            self.advisory_class is not V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
            and self.advisory_class
            is not V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        ):
            raise ValueError(
                "a persisted admission record of this phase carries "
                "V2_ADVISORY_SAME_PRODUCT or V2_ADVISORY_VARIANT_SUSPECTED "
                f"only (the VERIFIED tier is unconstructible before "
                f"SV2-C; no attestation may be fabricated), got "
                f"{self.advisory_class!r}"
            )
        if not isinstance(self.admission_provenance, UncertainSubstateV2):
            raise TypeError(
                "admission_provenance must be an UncertainSubstateV2 member "
                f"(the admitted classification was V2-executed under a "
                f"recorded substate), got {self.admission_provenance!r}"
            )
        _canonical_uuid_string(self.ledger_row_id, "ledger_row_id")
        _payload_digest_string(self.ledger_payload_digest, "ledger_payload_digest")
        binding = self.ledger_contract_binding
        if (
            not isinstance(binding, tuple)
            or len(binding) != 5
            or binding != V2_PERF_CONTRACT_BINDING
        ):
            raise ValueError(
                "ledger_contract_binding must be the recorded V2-PERF "
                f"five-axis contract binding {V2_PERF_CONTRACT_BINDING!r}; "
                f"the admission record of this phase binds the V2-PERF "
                f"row only, got {binding!r}"
            )
        if (
            self.recorded_evaluation_state
            is not SemanticEvaluationStateV2.EVALUATED
            or self.recorded_decision is not V2SemanticDecision.MATCH
        ):
            raise ValueError(
                "a persisted admission record requires the recorded "
                "EVALUATED / MATCH evaluation (an admitted classification "
                "is a recorded MATCH under the frozen decision table)"
            )
        if not isinstance(self.recorded_confidence, V2Confidence):
            raise TypeError(
                "recorded_confidence must be a V2Confidence member "
                f"(the recorded MATCH carries a strict confidence), got "
                f"{self.recorded_confidence!r}"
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
        if self.recorded_conflict_classes & ALWAYS_HARD_CONFLICT_CLASSES:
            raise ValueError(
                "a persisted admission record cannot carry an "
                "ALWAYS_HARD conflict class: a hard conflict is a "
                "structured NO_MATCH and is unadmissible (tamper "
                "defense — such a record is refused)"
            )
        if self.advisory_class is V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED:
            if not (
                self.recorded_conflict_classes & REVIEWABLE_CONFLICT_CLASSES
            ):
                raise ValueError(
                    "a persisted V2_ADVISORY_VARIANT_SUSPECTED record "
                    "requires at least one recorded REVIEWABLE conflict "
                    "class (the suspected-variant discovery is from the "
                    "recorded evaluation itself)"
                )
        if not isinstance(
            self.recorded_sales_unit_channel, CandidateSalesUnitEvidenceV2
        ):
            raise TypeError(
                "recorded_sales_unit_channel must be the recorded "
                "CandidateSalesUnitEvidenceV2 channel state (the state is "
                "always explicit on the persisted V2 case), got "
                f"{self.recorded_sales_unit_channel!r}"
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
                    "a U4 same-product admission record requires the "
                    "(g1) + (g2) grounded-bar audit to be present and met"
                )
        else:
            if (
                self.grounded_evidence_bar_met is not None
                or self.agreement_grounded is not None
            ):
                raise ValueError(
                    "the grounded-bar audit applies to U4 same-product "
                    "admission only; every other record carries it "
                    "explicitly absent"
                )
        if self.attestation_row_id is not None:
            raise ValueError(
                "attestation_row_id must be explicit None in this phase "
                "(the SV2-C attestation table does not exist; no "
                "attestation may be fabricated)"
            )
        if self.attestation_provenance_class is not None:
            raise ValueError(
                "attestation_provenance_class must be explicit None in "
                "this phase (the SV2-C attestation table does not exist; "
                "no attestation may be fabricated)"
            )


def encode_v2_review_admission_record(
    record: V2ReviewAdmissionRecord,
) -> dict[str, object]:
    """Encode the typed admission record into the persisted JSON shape
    (the exact key set ``decode_v2_review_admission_record`` refuses to
    deviate from). The producer encodes over the VERIFIED persisted
    evidence at creation time — the value written exactly once into the
    immutable ``v2_review_admission`` field."""
    if not isinstance(record, V2ReviewAdmissionRecord):
        raise TypeError(
            "record must be V2ReviewAdmissionRecord, "
            f"got {type(record).__name__}"
        )
    return {
        "contract_version": record.contract_version,
        "advisory_class": record.advisory_class.value,
        "admission_provenance": record.admission_provenance.value,
        "ledger_row_id": record.ledger_row_id,
        "ledger_payload_digest": record.ledger_payload_digest,
        "ledger_contract_binding": list(record.ledger_contract_binding),
        "recorded_evaluation_state": record.recorded_evaluation_state.value,
        "recorded_decision": record.recorded_decision.value,
        "recorded_confidence": record.recorded_confidence.value,
        "recorded_conflict_classes": sorted(
            conflict.value for conflict in record.recorded_conflict_classes
        ),
        "grounded_evidence_bar_met": record.grounded_evidence_bar_met,
        "agreement_grounded": record.agreement_grounded,
        "recorded_sales_unit_channel": (
            record.recorded_sales_unit_channel.canonical()
        ),
        "attestation_row_id": None,
        "attestation_provenance_class": None,
    }


def decode_v2_review_admission_record(payload: object) -> V2ReviewAdmissionRecord:
    """Strictly decode the persisted ``v2_review_admission`` JSON payload
    into the typed record (fail closed — the service maps a decode
    failure to its bounded error; it is NEVER a silent pass and NEVER a
    best-effort read).

    The strictness is the representation boundary: the exact key set;
    the bounded vocabularies; the canonical row-UUID / digest /
    five-axis-binding identities; the admitted-class / grounded-bar /
    hard-conflict invariants of the persisted classification; and the
    explicit attestation absence of this phase.
    """
    if not isinstance(payload, dict):
        raise V2ReviewAdmissionDecodeError(
            "the persisted admission payload must be a JSON object, "
            f"got {type(payload).__name__}"
        )
    if set(payload) != _ADMISSION_RECORD_KEYS:
        missing = sorted(_ADMISSION_RECORD_KEYS - set(payload))
        extra = sorted(set(payload) - _ADMISSION_RECORD_KEYS)
        raise V2ReviewAdmissionDecodeError(
            "the persisted admission payload keys deviate from the "
            f"versioned shape (contract {V2_REVIEW_ADMISSION_CONTRACT!r}): "
            f"missing={missing} extra={extra}"
        )
    if payload["contract_version"] != V2_REVIEW_ADMISSION_CONTRACT:
        raise V2ReviewAdmissionDecodeError(
            "the persisted admission payload carries an unsupported "
            f"contract version {payload['contract_version']!r}; the "
            f"boundary interprets {V2_REVIEW_ADMISSION_CONTRACT!r} only "
            "(any future change is a new version)"
        )
    advisory_class = _strict_enum(
        payload["advisory_class"], V2AdvisoryClass, "advisory_class"
    )
    if (
        advisory_class is not V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        and advisory_class is not V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
    ):
        raise V2ReviewAdmissionDecodeError(
            "the persisted admission payload carries the advisory class "
            f"{advisory_class!r}, which is unconstructible in this phase "
            "(the VERIFIED tier is deferred to SV2-C; no attestation may "
            "be fabricated)"
        )
    admission_provenance = _strict_enum(
        payload["admission_provenance"], UncertainSubstateV2, "admission_provenance"
    )
    ledger_row_id = _canonical_uuid_string(
        payload["ledger_row_id"], "ledger_row_id"
    )
    ledger_payload_digest = _payload_digest_string(
        payload["ledger_payload_digest"], "ledger_payload_digest"
    )
    binding_raw = payload["ledger_contract_binding"]
    if (
        not isinstance(binding_raw, list)
        or len(binding_raw) != 5
        or type(binding_raw[0]) is not str
        or type(binding_raw[1]) is not str
        or type(binding_raw[2]) is not int
        or type(binding_raw[3]) is not int
        or type(binding_raw[4]) is not str
    ):
        raise V2ReviewAdmissionDecodeError(
            "ledger_contract_binding must be the five recorded axes "
            "(str, str, int, int, str), got "
            f"{binding_raw!r}"
        )
    ledger_contract_binding = tuple(binding_raw)  # type: ignore[arg-type]
    recorded_evaluation_state = _strict_enum(
        payload["recorded_evaluation_state"],
        SemanticEvaluationStateV2,
        "recorded_evaluation_state",
    )
    recorded_decision = _strict_enum(
        payload["recorded_decision"], V2SemanticDecision, "recorded_decision"
    )
    recorded_confidence = _strict_enum(
        payload["recorded_confidence"], V2Confidence, "recorded_confidence"
    )
    conflicts_raw = payload["recorded_conflict_classes"]
    if not isinstance(conflicts_raw, list):
        raise V2ReviewAdmissionDecodeError(
            "recorded_conflict_classes must be a JSON array, "
            f"got {type(conflicts_raw).__name__}"
        )
    conflict_classes = frozenset(
        _strict_enum(item, ConflictClass, "recorded_conflict_classes")
        for item in conflicts_raw
    )
    grounded_evidence_bar_met = _strict_bool_or_none(
        payload["grounded_evidence_bar_met"], "grounded_evidence_bar_met"
    )
    agreement_grounded = _strict_bool_or_none(
        payload["agreement_grounded"], "agreement_grounded"
    )
    recorded_sales_unit_channel = _decode_sales_unit_channel_safe(
        payload["recorded_sales_unit_channel"], "recorded_sales_unit_channel"
    )
    if payload["attestation_row_id"] is not None:
        raise V2ReviewAdmissionDecodeError(
            "attestation_row_id must be explicit null in this phase "
            "(the SV2-C attestation table does not exist; no attestation "
            "may be fabricated)"
        )
    if payload["attestation_provenance_class"] is not None:
        raise V2ReviewAdmissionDecodeError(
            "attestation_provenance_class must be explicit null in this "
            "phase (the SV2-C attestation table does not exist; no "
            "attestation may be fabricated)"
        )
    # The constructor invariants (admitted class / EVALUATED-MATCH /
    # hard-conflict refusal / grounded-bar rule / five-axis binding) run
    # last and fail closed on any cross-field impossibility.
    try:
        return V2ReviewAdmissionRecord(
            contract_version=V2_REVIEW_ADMISSION_CONTRACT,
            advisory_class=advisory_class,
            admission_provenance=admission_provenance,
            ledger_row_id=ledger_row_id,
            ledger_payload_digest=ledger_payload_digest,
            ledger_contract_binding=ledger_contract_binding,
            recorded_evaluation_state=recorded_evaluation_state,
            recorded_decision=recorded_decision,
            recorded_confidence=recorded_confidence,
            recorded_conflict_classes=conflict_classes,
            grounded_evidence_bar_met=grounded_evidence_bar_met,
            agreement_grounded=agreement_grounded,
            recorded_sales_unit_channel=recorded_sales_unit_channel,
            attestation_row_id=None,
            attestation_provenance_class=None,
        )
    except (ValueError, TypeError) as exc:
        raise V2ReviewAdmissionDecodeError(
            f"the persisted admission payload is cross-field impossible "
            f"under the versioned contract: {exc}"
        ) from None


@dataclass(frozen=True)
class V2VerifiedAdmissionEvidence:
    """The verified persisted record identity and provenance together
    with the classification derived over it (the B2-A2 deliverable: the
    B2 services require the VERIFIED PERSISTED RECORD IDENTITY and
    provenance, not only a classification label).

    * ``classification`` — the derived v2-review-admission/1
      classification over the verified inputs (the pure rules,
      single-sourced with the derivation).
    * ``ledger_row_id`` / ``ledger_payload_digest`` — the row-level
      identity facts the SITE's owning load path verified (the row it
      loaded by (run, assessment_index) and its digest anchor, checked
      against the payload — the whole-artifact tamper verification is the
      load boundary's job; this record binds the verified facts into the
      evidence so a downstream service can refuse a candidate whose
      persisted metadata names a different row or digest).
    * ``ledger_contract_binding`` — the record's recorded five-axis
      contract binding (the V2-PERF binding of record, gated).
    * ``run_id`` / ``assessment_index`` / ``source_url`` — the universal
      binding the derivation verified against the record.
    """

    classification: V2AdvisoryClassification
    ledger_row_id: str
    ledger_payload_digest: str
    ledger_contract_binding: tuple[str, str, int, int, str]
    run_id: str
    assessment_index: int
    source_url: str

    def __post_init__(self) -> None:
        if not isinstance(self.classification, V2AdvisoryClassification):
            raise TypeError(
                "classification must be V2AdvisoryClassification, "
                f"got {type(self.classification).__name__}"
            )
        _canonical_uuid_string(self.ledger_row_id, "ledger_row_id")
        _payload_digest_string(self.ledger_payload_digest, "ledger_payload_digest")
        if (
            not isinstance(self.ledger_contract_binding, tuple)
            or len(self.ledger_contract_binding) != 5
            or self.ledger_contract_binding != V2_PERF_CONTRACT_BINDING
        ):
            raise ValueError(
                "ledger_contract_binding must be the recorded V2-PERF "
                f"five-axis contract binding {V2_PERF_CONTRACT_BINDING!r}, "
                f"got {self.ledger_contract_binding!r}"
            )
        _canonical_uuid_string(self.run_id, "run_id")
        if (
            isinstance(self.assessment_index, bool)
            or not isinstance(self.assessment_index, int)
            or self.assessment_index < 0
        ):
            raise ValueError(
                "assessment_index must be a non-negative int, got "
                f"{self.assessment_index!r}"
            )
        if not isinstance(self.source_url, str) or not self.source_url:
            raise ValueError(
                "source_url must be the non-empty bound source URL, "
                f"got {self.source_url!r}"
            )


def verify_v2_admission_evidence(
    assessment: ListingIdentityAssessment,
    ledger_record: SemanticDecisionRecordV2Perf,
    *,
    ledger_row_id: str,
    ledger_payload_digest: str,
    run_id: str | uuid.UUID,
    assessment_index: int,
    request_description: str | None,
) -> V2VerifiedAdmissionEvidence:
    """The SHARED PURE verified-admission-evidence entry (contract
    ``v2-review-admission/1``, B2-A2): over a PRESENT, decoded ledger
    record and the site-verified row identity facts, verify the record's
    identity and provenance and return the classification together with
    the verified persisted record identity.

    The site-specific loading wrappers own the LOADS — the execution-
    layer bound admission entry (B1) and the runs-owned producer and
    confirmation service (B2-A) — including the digest-against-column
    check (``canonical_payload_digest(row.payload) == row.payload_digest``
    over the row they loaded). This entry owns the VERIFICATION over the
    typed inputs, in the same order the pure rules require:

    1. the row identity facts are well-formed (canonical row UUID /
       64-hex digest / canonical run UUID / non-negative int index) and
       the record's universal binding agrees with the run / index
       supplied by the owning load path (fail closed — a coherent
       artifact under a foreign (run, index) address is refused);
    2. the record is the decoded V2-PERF record under the SUPPORTED
       five-axis V2-PERF contract binding (``_require_v2_perf_record`` —
       a wrong ledger adapter / contract is refused, never
       misinterpreted);
    3. the COMPLETE candidate evidence binding (``_verify_complete_
       evidence_binding`` — the main-flow boundary: the recorded
       ``candidate_product`` / ``candidate_commercial`` channels agree
       with the evidence reconstructed from the bound observation);
    4. the derivation (``derive_v2_advisory_classification`` — the
       frozen decision table: S2-A re-derivation agreement, target /
       source / assessment / run / index / request-description binding,
       recorded decision / confidence / conflict classes, the (g1)/(g2)
       grounded bar) runs over the verified inputs with the explicit run
       binding.

    Every failure is a ``V2ReviewAdmissionError`` (a caller / tamper
    defect — fail closed); a bounded non-admission OUTCOME (NO_MATCH /
    UNCERTAIN / RUNTIME_FAILURE / grounded-bar / hard-conflict policy /
    absent-row) is carried in the returned classification's
    ``not_admitted_reason`` — the distinction between a missing ledger
    and a recorded outcome is preserved by the CALLER (an absent row
    never reaches this entry; it is the ``NO_LEDGER_RECORD`` bounded
    outcome, not verified evidence).

    Pure: stdlib + research only. No Django, no I/O, no clock, no
    network, no model query, no database row reload. Grants no authority:
    the evidence is the verified input to the producer's admission
    decision and the confirmation re-verification, never an
    authorization token.
    """
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, "
            f"got {type(assessment).__name__}"
        )
    if ledger_record is None:
        raise V2ReviewAdmissionError(
            "the verified-admission-evidence entry requires a PRESENT "
            "decoded ledger record: an absent row is the bounded "
            "NO_LEDGER_RECORD outcome (recorded evidence unavailable), "
            "never verified evidence"
        )
    if (
        isinstance(assessment_index, bool)
        or not isinstance(assessment_index, int)
        or assessment_index < 0
    ):
        raise V2ReviewAdmissionError(
            "assessment_index must be a non-negative int (the owning "
            f"load path's row address), got {assessment_index!r}"
        )
    canonical_row_id = _canonical_uuid_string(ledger_row_id, "ledger_row_id")
    canonical_digest = _payload_digest_string(
        ledger_payload_digest, "ledger_payload_digest"
    )
    canonical_run_id = _canonical_run_id(run_id)

    # 1. The record's universal binding agrees with the owning load
    #    path's row address (the row the site loaded by (run,
    #    assessment_index) — a foreign artifact at a foreign address is
    #    refused here; the row-UUID / digest identity facts are bound
    #    into the returned evidence for the downstream services).
    _require(
        ledger_record.run_id == canonical_run_id
        and ledger_record.assessment_index == assessment_index,
        "the ledger record's universal binding does not agree with the "
        "row address the owning load path supplied; the record belongs "
        "to a different run or assessment (fail closed)",
    )
    _require_v2_perf_record(ledger_record)
    _verify_complete_evidence_binding(assessment, ledger_record)
    classification = derive_v2_advisory_classification(
        assessment,
        ledger_record,
        None,
        run_id=canonical_run_id,
        assessment_index=assessment_index,
        request_description=request_description,
    )
    return V2VerifiedAdmissionEvidence(
        classification=classification,
        ledger_row_id=canonical_row_id,
        ledger_payload_digest=canonical_digest,
        ledger_contract_binding=(
            ledger_record.semantic_contract_version,
            ledger_record.prompt_version,
            ledger_record.input_schema_version,
            ledger_record.output_schema_version,
            ledger_record.authority_contract_version,
        ),
        run_id=canonical_run_id,
        assessment_index=assessment_index,
        source_url=ledger_record.source_url,
    )


def v2_candidate_provenance_fields_bind(
    *,
    source_url: str,
    target_mpn: str,
    candidate_title: str,
    candidate_mpn_field: str,
    candidate_sku: str,
    evidence_source: str,
    assessment: ListingIdentityAssessment,
) -> bool:
    """The structural six-field provenance binding of one persisted V2
    candidate to one assessment (contract ``v2-review-admission/1``,
    B2-B additive; the SINGLE SOURCE of the confirmation verifier's
    provenance check 7).

    The same structural fields the V1 binding primitive checks — but
    WITHOUT the FU3B eligibility re-check: the V2-admitted assessments
    are precisely the ones the frozen V1 triple excludes (U4 / U5 and
    the out-of-triple shapes), so the V2 path must never route through
    the V1 predicate. A structural mismatch (stale / tampered /
    foreign candidate) returns False — fail closed; no rule is relaxed.
    """
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, got "
            f"{type(assessment).__name__}"
        )
    observation = assessment.normalized_listing.observation
    return (
        source_url == observation.source_url
        and target_mpn == assessment.requested_part_number
        and candidate_title == (observation.product_title or "")
        and candidate_mpn_field
        == (observation.manufacturer_part_number_text or "")
        and candidate_sku == (observation.sku_text or "")
        and evidence_source == assessment.candidate_evidence_source.value
    )


@dataclass(frozen=True)
class V2ReviewCandidateIdentity:
    """The persisted candidate row's structural fields for the pure
    confirmation verifier (contract ``v2-review-admission/1``, section
    4.2 — the ``candidate`` input, complete): the six provenance fields
    (``source_url``, ``target_mpn``, ``candidate_title``,
    ``candidate_mpn_field``, ``candidate_sku``, ``evidence_source``) plus
    the target description, the assessment index, the run identity, the
    review state, and the DECODED ``v2_review_admission`` classification
    as a typed record (the runs layer strictly decodes the JSON field
    before the call — a malformed field fails closed at the service,
    never at the web).

    The verifier re-checks every binding over PERSISTED, verified
    inputs; nothing supplied here is trusted as authority — in
    particular the decoded admission record is a CACHE of a verifiable
    derivation, never an independent authority (a re-derivation
    mismatch fails closed).
    """

    run_id: str
    assessment_index: int
    source_url: str
    target_mpn: str
    target_description: str
    candidate_title: str
    candidate_mpn_field: str
    candidate_sku: str
    evidence_source: str
    review_state: str
    v2_review_admission: V2ReviewAdmissionRecord

    def __post_init__(self) -> None:
        _canonical_uuid_string(self.run_id, "run_id")
        if (
            isinstance(self.assessment_index, bool)
            or not isinstance(self.assessment_index, int)
            or self.assessment_index < 0
        ):
            raise ValueError(
                "assessment_index must be a non-negative int, got "
                f"{self.assessment_index!r}"
            )
        for name in (
            "source_url",
            "target_mpn",
            "target_description",
            "candidate_title",
            "candidate_mpn_field",
            "candidate_sku",
            "evidence_source",
            "review_state",
        ):
            if not isinstance(getattr(self, name), str):
                raise TypeError(
                    f"{name} must be the persisted string field, "
                    f"got {type(getattr(self, name)).__name__}"
                )
        if self.review_state not in (
            "UNREVIEWED",
            "CONFIRMED",
            "REJECTED",
        ):
            raise ValueError(
                "review_state must be the persisted review-state "
                f"vocabulary member, got {self.review_state!r}"
            )
        if not isinstance(self.v2_review_admission, V2ReviewAdmissionRecord):
            raise TypeError(
                "v2_review_admission must be the DECODED typed admission "
                "record (the runs layer strictly decodes the JSON field "
                f"before the call), got {type(self.v2_review_admission).__name__}"
            )


@dataclass(frozen=True)
class V2ConfirmationResult:
    """The bounded result of one pure V2 confirmation re-verification
    (contract ``v2-review-admission/1``, section 4.2): ``ok`` or a
    bounded failure reason — never a silent pass.

    ``rederived_advisory_class`` carries the re-derived advisory class
    when the derivation ran (audit: a refusal over a coherent re-
    derivation names the recorded non-admission; a binding defect names
    no class). The result grants no authority: the service applies the
    state transition only when ``ok`` is True, and the confirmation
    itself is the human's tier-2 decision (a suspected-variant
    confirmation is a human review decision only — it never implies
    same-product identity).
    """

    ok: bool
    reason: str | None
    rederived_advisory_class: V2AdvisoryClass | None

    def __post_init__(self) -> None:
        if type(self.ok) is not bool:
            raise TypeError(f"ok must be bool, got {type(self.ok).__name__}")
        if self.reason is not None and not isinstance(self.reason, str):
            raise TypeError(
                "reason must be str or None, "
                f"got {type(self.reason).__name__}"
            )
        if self.ok and self.reason is not None:
            raise ValueError("an ok result carries no failure reason")
        if not self.ok and self.reason is None:
            raise ValueError("a failed result carries the bounded reason")
        if (
            self.rederived_advisory_class is not None
            and not isinstance(self.rederived_advisory_class, V2AdvisoryClass)
        ):
            raise TypeError(
                "rederived_advisory_class must be V2AdvisoryClass or None, "
                f"got {type(self.rederived_advisory_class).__name__}"
            )


def _confirmation_failure(
    reason: str,
    rederived_advisory_class: V2AdvisoryClass | None = None,
) -> V2ConfirmationResult:
    return V2ConfirmationResult(
        ok=False, reason=reason, rederived_advisory_class=rederived_advisory_class
    )


#: The frozen review-policy vocabulary the verifier interprets (the
#: persisted ``review_engine_policy`` column, contract section 4.9 — the
#: same two-member vocabulary the runs model defines; the research layer
#: is persistence-free, so the literals live here under the versioned
#: contract, and any future change is a new contract version).
_V2_CONFIRMATION_POLICY_V1_FIRST: Final[str] = "V1_FIRST"
_V2_CONFIRMATION_POLICY_V2_PRIMARY: Final[str] = "V2_PRIMARY"


def verify_v2_review_confirmation(
    candidate: V2ReviewCandidateIdentity,
    assessment: ListingIdentityAssessment,
    ledger_record: SemanticDecisionRecordV2Perf | None,
    attestation: object | None,
    run_policy: str,
) -> V2ConfirmationResult:
    """The pure V2 confirmation re-verification (contract
    ``v2-review-admission/1``, section 4.2 — the complete input
    contract, complete).

    * ``candidate`` — the persisted candidate row's structural fields
      incl. the DECODED ``v2_review_admission`` typed record (see
      ``V2ReviewCandidateIdentity``).
    * ``assessment`` — the ``ListingIdentityAssessment`` at
      ``candidate.assessment_index`` from the runs-owned snapshot load
      (the run's OWN persisted snapshot, decoded at the recorded schema
      version).
    * ``ledger_record`` — the decoded ``SemanticDecisionRecordV2Perf``
      from the runs-owned ledger load (the row at the candidate's
      persisted (run, assessment_index), digest-verified and
      codec-strict by the caller), or explicit ``None`` (no row ⇒ fail
      closed — a V2 candidate with no persisted, verified ledger row is
      never confirmable).
    * ``attestation`` — EXPLICIT ``None`` in this phase (the SV2-C
      attestation table does not exist; any non-None input fails
      closed — no attestation may be fabricated).
    * ``run_policy`` — the run's PERSISTED ``review_engine_policy``
      (loaded by the service from the persisted run — never a
      caller-supplied value).

    Checks (all deterministic, all fail closed — a failure is a bounded
    ``V2ConfirmationResult``, never a silent pass, never an exception
    for an in-vocabulary persisted shape):

    1. the (policy, class) contract — the V1_FIRST confirm is the FROZEN
       V1 path (byte-identical: no ledger load, no verifier); this
       verifier is the V2_PRIMARY + non-null class path only, and it
       re-affirms the rule (a V1_FIRST invocation is out of contract and
       refused — N2);
    2. the attestation input is explicit None (this phase);
    3. the ledger record is present (a V2 candidate with no persisted,
       verified ledger row is never confirmable);
    4. the record is the V2-PERF record under the supported binding
       (the gate — B2-A-FU2 F2: applied BEFORE any of the record's
       binding fields are interpreted, so a wrong ledger adapter /
       contract, or an unknown / future record, is refused with the
       existing bounded gate refusal, never an attribute-access
       failure or a misread binding);
    5. the record's universal binding (run / index / source URL) agrees
       with the candidate's persisted identity (foreign or stale
       admission metadata is refused);
    6. the record's five-axis binding equals the candidate's persisted
       ledger contract binding (the row the metadata names is the row
       verified);
    7. the candidate's six provenance fields bind the assessment's
       observation (the same structural binding the V1 primitive uses —
       without the FU3B eligibility re-check, which the V2-admitted
       assessments are precisely the ones it excludes);
    8. the re-derived S2-A state equals the recorded context and the
       record's complete candidate evidence binding holds over the
       persisted observation (the frozen binding rules, single-sourced
       with the derivation);
    9. the classification is RE-DERIVED from the persisted, verified
       inputs and must EQUAL the candidate's immutable persisted
       classification (advisory class, provenance, recorded decision /
       confidence / conflict classes, sales-unit channel, grounded-bar
       audit — drift or tamper ⇒ fail closed); a recorded
       MATCH / UNCERTAIN carrying any ALWAYS_HARD class re-derives to
       the HARD_CONFLICT_POLICY refusal and is refused (the
       hard-conflict policy is enforced through the frozen decision
       table — no caller-supplied classification can bypass the
       verification).

    Pure: stdlib + research only. No Django, no I/O, no clock, no
    network, no model query, no database row reload.
    """
    if not isinstance(candidate, V2ReviewCandidateIdentity):
        raise TypeError(
            "candidate must be V2ReviewCandidateIdentity (the persisted "
            "candidate row's structural fields incl. the decoded "
            f"admission record), got {type(candidate).__name__}"
        )
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            "assessment must be ListingIdentityAssessment, "
            f"got {type(assessment).__name__}"
        )
    if not isinstance(run_policy, str):
        raise TypeError(
            "run_policy must be the persisted review-engine-policy "
            f"string, got {type(run_policy).__name__}"
        )

    # 1. The (policy, class) contract (N2 re-affirmed in the pure
    #    layer): the V1_FIRST confirm is the frozen V1 path — this
    #    verifier is the V2_PRIMARY + non-null class path only.
    if run_policy == _V2_CONFIRMATION_POLICY_V1_FIRST:
        return _confirmation_failure(
            "out of contract: the V1_FIRST confirm is the frozen V1 path "
            "(no ledger load, no verifier) — a non-null V2 admission on "
            "a V1_FIRST run is refused policy-first"
        )
    if run_policy != _V2_CONFIRMATION_POLICY_V2_PRIMARY:
        return _confirmation_failure(
            f"unknown persisted review engine policy {run_policy!r}; the "
            "verifier interprets the frozen two-member vocabulary only "
            "(fail closed)"
        )
    # 2. The attestation input is explicit None in this phase.
    if attestation is not None:
        return _confirmation_failure(
            "the attestation input must be explicit None in this phase "
            "(the SV2-C attestation table does not exist; no attestation "
            "may be fabricated)"
        )
    # 3. The ledger record is present.
    if ledger_record is None:
        return _confirmation_failure(
            "no persisted, verified ledger row at the candidate's (run, "
            "assessment_index): a V2 candidate with no ledger record is "
            "never confirmable (fail closed — the recorded evidence is "
            "unavailable, not proof of anything)"
        )
    # 4. The record is the V2-PERF record under the supported binding
    #    (B2-A-FU2 F2: the gate applies BEFORE any of the record's
    #    binding fields are interpreted — a wrong ledger adapter /
    #    contract, or an unknown / future record, produces the existing
    #    bounded gate refusal, never an attribute-access failure or a
    #    misread binding).
    try:
        _require_v2_perf_record(ledger_record)
    except V2ReviewAdmissionError as exc:
        return _confirmation_failure(str(exc))
    # 5. The record's universal binding agrees with the candidate's
    #    persisted identity.
    if (
        ledger_record.run_id != candidate.run_id
        or ledger_record.assessment_index != candidate.assessment_index
        or ledger_record.source_url != candidate.source_url
    ):
        return _confirmation_failure(
            "the bound ledger row does not agree with the candidate's "
            "persisted universal binding (run / assessment index / "
            "source URL); the admission metadata is foreign or stale "
            "(fail closed)"
        )
    # 6. The record's five-axis binding equals the persisted metadata's
    #    ledger contract binding.
    if (
        ledger_record.semantic_contract_version,
        ledger_record.prompt_version,
        ledger_record.input_schema_version,
        ledger_record.output_schema_version,
        ledger_record.authority_contract_version,
    ) != candidate.v2_review_admission.ledger_contract_binding:
        return _confirmation_failure(
            "the bound ledger row's five-axis contract binding does not "
            "equal the candidate's persisted ledger contract binding; "
            "the admission metadata names a different row (fail closed)"
        )
    # 7. The candidate's six provenance fields bind the assessment's
    #    observation (the structural binding the V1 primitive uses,
    #    without the FU3B eligibility re-check — single-sourced in
    #    ``v2_candidate_provenance_fields_bind``, B2-B).
    if not v2_candidate_provenance_fields_bind(
        source_url=candidate.source_url,
        target_mpn=candidate.target_mpn,
        candidate_title=candidate.candidate_title,
        candidate_mpn_field=candidate.candidate_mpn_field,
        candidate_sku=candidate.candidate_sku,
        evidence_source=candidate.evidence_source,
        assessment=assessment,
    ):
        return _confirmation_failure(
            "the candidate's persisted provenance fields do not bind the "
            "assessment's observation; the candidate is stale or "
            "tampered (fail closed)"
        )
    # 8. The frozen binding rules: the S2-A re-derivation agreement,
    #    the target / source / assessment / run / index /
    #    request-description binding, and the COMPLETE candidate
    #    evidence binding over the persisted observation.
    try:
        _verify_record_binding(
            assessment,
            ledger_record,
            candidate.run_id,
            candidate.assessment_index,
            candidate.target_description,
        )
        _verify_complete_evidence_binding(assessment, ledger_record)
    except V2ReviewAdmissionError as exc:
        return _confirmation_failure(
            f"the persisted ledger evidence no longer binds: {exc}"
        )
    # 9. The re-derivation, and its equality with the candidate's
    #    immutable persisted classification (drift / tamper ⇒ fail
    #    closed; a caller-supplied classification can never bypass the
    #    verification).
    try:
        rederived = derive_v2_advisory_classification(
            assessment,
            ledger_record,
            None,
            run_id=candidate.run_id,
            assessment_index=candidate.assessment_index,
            request_description=candidate.target_description,
        )
    except V2ReviewAdmissionError as exc:
        return _confirmation_failure(
            f"the admission re-derivation failed closed: {exc}"
        )
    persisted = candidate.v2_review_admission
    if rederived.advisory_class is None:
        return _confirmation_failure(
            "the re-derived admission is not the persisted class: the "
            "recorded evidence re-derives to the bounded refusal "
            f"{rederived.not_admitted_reason.value!r} (drift or tamper — "
            "fail closed; the persisted field is a cache of a verifiable "
            "derivation, never an independent authority)",
            rederived_advisory_class=None,
        )
    if (
        rederived.advisory_class is not persisted.advisory_class
        or rederived.admission_provenance is not persisted.admission_provenance
        or rederived.recorded_decision is not persisted.recorded_decision
        or rederived.recorded_confidence is not persisted.recorded_confidence
        or rederived.recorded_conflict_classes
        != persisted.recorded_conflict_classes
        or (
            rederived.recorded_sales_unit_channel is None
            or persisted.recorded_sales_unit_channel is None
            or rederived.recorded_sales_unit_channel.canonical()
            != persisted.recorded_sales_unit_channel.canonical()
        )
        or rederived.grounded_evidence_bar_met
        != persisted.grounded_evidence_bar_met
        or rederived.agreement_grounded != persisted.agreement_grounded
    ):
        return _confirmation_failure(
            "the re-derived classification disagrees with the candidate's "
            "immutable persisted admission metadata (advisory class / "
            "provenance / recorded decision / confidence / conflict "
            "classes / sales-unit channel / grounded-bar audit); drift "
            "or tamper — fail closed",
            rederived_advisory_class=rederived.advisory_class,
        )
    return V2ConfirmationResult(
        ok=True,
        reason=None,
        rederived_advisory_class=rederived.advisory_class,
    )
