"""Versioned V2 same-product price boundary (contract ``reviewed-price/2``
+ ``compact-quote/2``; reviewed product contract sections 4.7 / R3 as
amended by SEMANTIC-V2-B2-B).

This module is the PURE research-layer half of the B2-B price authority.
It owns:

* the typed authorization artifact (``ReviewedPriceIndexAuthorization``)
  that carries the VERIFIED PERSISTED CONTENT of one admitted
  same-product confirmation into the pure calculation;
* the versioned reviewed-price aggregation
  (``aggregate_reviewed_listing_prices_v2``) — the IDENTICAL frozen 4A
  bucket arithmetic (``(currency, condition)`` keys, Decimal prices, low /
  median / high, market range at count >= 3, confidence, exclusions,
  verification status) over the authorized index set, with the versioned
  origin semantics (HUMAN_CONFIRMED identity authority is the verified
  V2 authorization, NOT the frozen FU3B triple — the historical V1
  constructors and their FU3B invariants are untouched);
* the versioned human-confirmed projection (``project_human_confirmed_rows_v2``)
  — the same "Human Confirmed" row shape as the frozen v1 projection over
  the authorized index set;
* the bounded suspected-variant offer (``V2VariantOffer``) — display
  evidence only: the published price / currency / availability /
  condition exactly as persisted, the recorded conflict dimensions, the
  explicit sales-unit state (never unit-normalized), the source link
  and retrieval provenance, and the human review state. It carries no
  price arithmetic of any kind and never feeds a bucket, a median, a
  Machine Price, a Reviewed Price, or a Working Quote row;
* the partition container (``V2ReviewPricePartitions``) — the same
  assessment index is in AT MOST ONE partition (the constructor
  enforces it).

R3 AS AMENDED BY B2-B (binding): the artifact is NOT an unforgeable
capability. An unkeyed digest and a frozen dataclass do not establish
database row existence, authenticity, or actual human confirmation. This
module validates INTERNAL CONSISTENCY, PROVENANCE, the COMPLETE
BINDING OF THE EMBEDDED CONTENT TO THE ACTUAL CALCULATION INPUTS, and
SUPPORTED CONTRACT SHAPE (the digest anchor over the embedded payload;
the strict decode of the embedded payload equal to the embedded typed
record; the five-axis constant; the universal binding; the candidate
provenance fields binding the supplied assessment; the SAME_PRODUCT
class; the CONFIRMED state; the request description binding; and — the
existing B1 / B2 rules, single-sourced in
``semantic_v2_review_admission`` — the embedded ledger record's S2-A
re-derivation, complete candidate product / commercial evidence binding
over the supplied assessment, and the re-derived classification, which
must be the admitted SAME_PRODUCT class). It does NOT — and cannot —
independently establish database authorization: the trusted
persisted-state verification boundary (the runs-owned service in
``product_intelligence/runs/semantic_v2_price_authority.py``) is the
sole minting site, and the production authority entry owns BOTH the
trusted verification and the invocation of this pure projection over
that verified state. A caller who fabricates an artifact that is
internally consistent AND bound to the supplied calculation inputs
passes the pure in-memory checks; that is why the pure functions are
never the business-authority entry point and never accept a bare index,
a bare UUID, or any substitute for the artifact. The internal
consistency checks are NOT proof of database authenticity — a fully
consistent fabricated carrier may pass them; it merely gains no
production authority (the minting lineage is the authority, and it is
owned by the trusted persisted-state boundary, which also verifies the
complete equivalence of any consumer-supplied snapshot load with the
persisted row it freshly loads).

The V1 public APIs are unchanged: ``aggregate_reviewed_listing_prices`` /
``project_human_confirmed_rows`` keep their frozen FU3B invariants and
continue to reject everything they rejected before this module existed.
For an equivalent authorized input shape inside the V1 eligibility shape,
the v2 business projection (bucket contents, arithmetic, exclusions, and
quote rows) is equivalent to the v1 business projection — the
version-envelope metadata (the contract framing, the embedded
authorizations) legitimately differs and is excluded from that comparison.

Pure: stdlib + research imports only. No Django, no I/O, no clock, no
network, no model query, no ledger reload.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Final

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import (
    ConfidenceLevel,
    EvidenceDecision,
    VerificationStatus,
)
from product_intelligence.research.aggregation import (
    PriceAggregationExclusionReason,
    PriceAggregationResult,
    ReviewedListingOrigin,
    _compute_median,
    _determine_price_eligibility,
    _refuse_duplicate_assessments,
)
from product_intelligence.research.compact_quote import (
    CompactQuoteProjectionError,
    CompactQuoteRow,
    _combine_notes,
    _format_price,
    _map_public_listing_brand_new,
    _map_public_listing_inventory,
    _public_source_label,
)
from product_intelligence.research.fx_codec import FxObservationSnapshot
from product_intelligence.research.fx_math import compute_usd_equivalent
from product_intelligence.research.matching import ListingIdentityAssessment
from product_intelligence.research.normalization import NormalizedCondition
from product_intelligence.research.semantic_decision_codec import (
    SemanticDecisionCodecError,
    canonical_payload_digest,
    decode_semantic_decision_record,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionRecordV2Perf,
    V2_PERF_CONTRACT_BINDING,
)
from product_intelligence.research.semantic_v2 import (
    CandidateSalesUnitEvidenceV2,
    PackagingEvidenceStateV2,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2AdvisoryClass,
    V2ReviewAdmissionError,
    _verify_complete_evidence_binding,
    _verify_record_binding,
    derive_v2_advisory_classification,
)

# ---------------------------------------------------------------------------
# Versioned contracts
# ---------------------------------------------------------------------------

#: The versioned reviewed-price boundary contract (any future change is a
#: new version, never an in-place edit).
REVIEWED_PRICE_V2_CONTRACT: Final[str] = "reviewed-price/2"

#: The versioned human-confirmed projection contract.
COMPACT_QUOTE_V2_CONTRACT: Final[str] = "compact-quote/2"

#: The explicit suspected-variant offer label of this phase (the VERIFIED
#: tier is unconstructible before SV2-C; a self-reported basis never
#: carries it — N7).
SUSPECTED_VARIANT_OFFER_LABEL: Final[str] = (
    "Suspected variant — pending verification"
)

#: The bounded display for an unavailable sales-unit channel (an unknown
#: unit is never treated as a single unit and no per-unit price is
#: derived — C7).
SALES_UNIT_UNKNOWN_DISPLAY: Final[str] = "Sales unit unknown — not normalized"


# ---------------------------------------------------------------------------
# The typed authorization artifact (R3 as amended — NOT a capability)
# ---------------------------------------------------------------------------


def _canonical_uuid_artifact(value: object, path: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{path} must be a str UUID, got {type(value).__name__}")
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError(f"{path} must be a canonical UUID string, got {value!r}") from exc


def _digest_artifact(value: object, path: str) -> None:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{path} must be the 64-hex canonical digest, got {value!r}")
    try:
        int(value, 16)
    except ValueError as exc:
        raise ValueError(f"{path} must be the 64-hex canonical digest, got {value!r}") from exc


@dataclass(frozen=True)
class ReviewedPriceIndexAuthorization:
    """One per-index authorized same-product confirmation, CARRYING THE
    VERIFIED PERSISTED CONTENT (contract ``reviewed-price/2``).

    Minted ONLY by the trusted persisted-state verification boundary
    (the runs-owned service) over the run's own freshly loaded and
    verified state: the persisted run + policy, the run's own snapshot
    and canonical request, the actual persisted CONFIRMED candidate row,
    the bound ledger row (digest anchor + strict codec + five-axis
    V2-PERF binding), and the re-derived classification equal to the
    candidate's immutable persisted classification.

    This artifact is a typed CARRIER, not an unforgeable capability: an
    unkeyed digest and a frozen dataclass do not establish database row
    existence, authenticity, or actual human confirmation. The in-memory
    checks (``__post_init__`` + ``validate_reviewed_price_authorization``)
    validate INTERNAL CONSISTENCY, PROVENANCE, and SUPPORTED CONTRACT
    SHAPE only. They are necessary but NOT sufficient for price
    authority; the sufficient condition is the minting lineage (the
    trusted service over verified persisted state), which the pure layer
    neither re-performs nor claims.

    Fields:
        contract_version: exactly ``reviewed-price/2``.
        run_id: the persisted run UUID (the universal binding).
        assessment_index: the index into the run's persisted assessments.
        advisory_class: ``V2_ADVISORY_SAME_PRODUCT`` ONLY (a variant-class
            artifact is out of contract here — variants never reach
            same-product arithmetic).
        candidate_id: the persisted candidate row UUID.
        source_url / target_mpn / target_description / candidate_title /
            candidate_mpn_field / candidate_sku / evidence_source: the
            candidate's six structural provenance fields + the canonical
            target description (they bind the assessment's observation).
        review_state: ``CONFIRMED`` ONLY (the persisted human decision).
        ledger_row_id: the persisted ledger row UUID.
        ledger_row_schema_version: the ledger row's persisted envelope
            ``schema_version`` (the strict codec dispatch axis).
        ledger_payload: the ledger row's canonical payload (the decoded
            JSON object, embedded — the digest anchor runs over it).
        ledger_payload_digest: the row's verified payload digest (it
            equals ``canonical_payload_digest(ledger_payload)``).
        ledger_record: the strictly decoded
            ``SemanticDecisionRecordV2Perf`` (the embedded payload decodes
            to exactly this record).
        ledger_contract_binding: the recorded five-axis V2-PERF binding
            (the frozen constant).
    """

    contract_version: str
    run_id: str
    assessment_index: int
    advisory_class: V2AdvisoryClass
    candidate_id: str
    source_url: str
    target_mpn: str
    target_description: str
    candidate_title: str
    candidate_mpn_field: str
    candidate_sku: str
    evidence_source: str
    review_state: str
    ledger_row_id: str
    ledger_row_schema_version: int
    ledger_payload: dict
    ledger_payload_digest: str
    ledger_record: SemanticDecisionRecordV2Perf
    ledger_contract_binding: tuple[str, str, int, int, str]

    def __post_init__(self) -> None:
        if self.contract_version != REVIEWED_PRICE_V2_CONTRACT:
            raise ValueError(
                "contract_version must be "
                f"{REVIEWED_PRICE_V2_CONTRACT!r}, got {self.contract_version!r}"
            )
        _canonical_uuid_artifact(self.run_id, "run_id")
        if (
            isinstance(self.assessment_index, bool)
            or not isinstance(self.assessment_index, int)
            or self.assessment_index < 0
        ):
            raise ValueError(
                "assessment_index must be a non-negative int, got "
                f"{self.assessment_index!r}"
            )
        if self.advisory_class is not V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT:
            raise ValueError(
                "the reviewed-price/2 authorization carries "
                "V2_ADVISORY_SAME_PRODUCT only (variant-class confirmations "
                f"never reach same-product arithmetic), got {self.advisory_class!r}"
            )
        _canonical_uuid_artifact(self.candidate_id, "candidate_id")
        _canonical_uuid_artifact(self.ledger_row_id, "ledger_row_id")
        if (
            isinstance(self.ledger_row_schema_version, bool)
            or not isinstance(self.ledger_row_schema_version, int)
            or self.ledger_row_schema_version < 1
        ):
            raise ValueError(
                "ledger_row_schema_version must be the persisted envelope "
                f"schema version (>= 1), got {self.ledger_row_schema_version!r}"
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
                    f"{name} must be the persisted string field, got "
                    f"{type(getattr(self, name)).__name__}"
                )
        if not self.source_url:
            raise ValueError("source_url must be non-empty (the bound source)")
        if self.review_state != "CONFIRMED":
            raise ValueError(
                "review_state must be the persisted CONFIRMED state (the "
                f"human decision), got {self.review_state!r}"
            )
        if not isinstance(self.ledger_payload, dict):
            raise TypeError(
                "ledger_payload must be the canonical payload object, got "
                f"{type(self.ledger_payload).__name__}"
            )
        _digest_artifact(self.ledger_payload_digest, "ledger_payload_digest")
        if not isinstance(self.ledger_record, SemanticDecisionRecordV2Perf):
            raise TypeError(
                "ledger_record must be the strictly decoded "
                f"SemanticDecisionRecordV2Perf, got {type(self.ledger_record).__name__}"
            )
        if (
            not isinstance(self.ledger_contract_binding, tuple)
            or self.ledger_contract_binding != V2_PERF_CONTRACT_BINDING
        ):
            raise ValueError(
                "ledger_contract_binding must be the recorded five-axis "
                f"V2-PERF binding {V2_PERF_CONTRACT_BINDING!r}, got "
                f"{self.ledger_contract_binding!r}"
            )
        # -- Internal consistency (NOT database authorization) ------------
        # The digest anchor over the embedded payload.
        if (
            canonical_payload_digest(self.ledger_payload)
            != self.ledger_payload_digest
        ):
            raise ValueError(
                "the embedded ledger payload does not verify its own "
                "canonical digest anchor (internally inconsistent "
                "artifact — fail closed)"
            )
        # The strict decode of the embedded payload equals the embedded
        # typed record (the payload is not a stale / foreign encoding).
        try:
            decoded = decode_semantic_decision_record(
                self.ledger_payload,
                schema_version=self.ledger_row_schema_version,
            )
        except (SemanticDecisionCodecError, ValueError, TypeError) as exc:
            raise ValueError(
                "the embedded ledger payload does not decode strictly to "
                f"the embedded typed record (fail closed): {exc}"
            ) from None
        if decoded is not self.ledger_record and decoded != self.ledger_record:
            raise ValueError(
                "the embedded ledger payload decodes to a different typed "
                "record than the embedded one (internally inconsistent "
                "artifact — fail closed)"
            )
        # The universal binding agrees with the artifact's addressing.
        if (
            self.ledger_record.run_id != self.run_id
            or self.ledger_record.assessment_index != self.assessment_index
            or self.ledger_record.source_url != self.source_url
        ):
            raise ValueError(
                "the embedded ledger record's universal binding (run / "
                "assessment index / source URL) does not agree with the "
                "artifact's addressing (internally inconsistent — fail "
                "closed)"
            )


def validate_reviewed_price_authorization(
    artifact: ReviewedPriceIndexAuthorization,
    *,
    request: ResearchRequest,
    assessments: tuple[ListingIdentityAssessment, ...],
) -> ListingIdentityAssessment:
    """In-memory re-validation of one artifact against the supplied
    request + assessments (contract ``reviewed-price/2``).

    This is the pure calculation boundary's defense in depth: it checks
    the exact artifact type, the index range, the request binding (MPN
    AND description — the artifact's persisted target description must
    bind the supplied request, joint absence is agreement), the
    candidate's six provenance fields against the assessment at that
    index, and — reusing the existing B1 / B2 complete evidence-binding
    and classification rules (single-sourced in
    ``semantic_v2_review_admission``) — the embedded ledger record
    against the actual calculation input: the S2-A re-derivation, the
    target / source / run / index bindings, the COMPLETE candidate
    product evidence (raw title, raw description, structured
    dimensions) and commercial evidence (price, currency, condition,
    availability, seller, offer URL, sales-unit channel) over the
    supplied assessment, and the re-derived classification, which must
    be the admitted SAME_PRODUCT class (a record whose decision /
    confidence / conflict classes re-derive to a variant class or any
    bounded refusal is variant / non-admitted ledger content and is
    refused). It performs NO persisted-state verification of its own
    (no model query, no ledger reload) — row existence, database
    authenticity, and actual human confirmation were established by the
    trusted minting boundary and are NOT re-established here (R3: an
    internally consistent fabricated carrier bound to the supplied
    inputs still passes; it gains no production authority).

    Returns the bound assessment. Raises ``TypeError`` / ``ValueError``
    (fail closed) on any inconsistency.
    """
    if not isinstance(artifact, ReviewedPriceIndexAuthorization):
        raise TypeError(
            "the reviewed-price/2 boundary requires the typed "
            "ReviewedPriceIndexAuthorization artifact (the trusted "
            "persisted-state boundary's verified content); a bare index, "
            f"a bare UUID, or a substitute gains no price authority, got "
            f"{type(artifact).__name__}"
        )
    if not isinstance(request, ResearchRequest):
        raise TypeError(
            f"request must be ResearchRequest, got {type(request).__name__}"
        )
    if not isinstance(assessments, tuple):
        raise TypeError(
            "assessments must be the persisted assessments tuple, got "
            f"{type(assessments).__name__}"
        )
    idx = artifact.assessment_index
    if idx >= len(assessments):
        raise ValueError(
            f"the artifact's assessment index {idx} is out of range for "
            f"the supplied assessments ({len(assessments)}); stale binding "
            "is refused"
        )
    assessment = assessments[idx]
    if not isinstance(assessment, ListingIdentityAssessment):
        raise TypeError(
            f"assessments[{idx}] must be ListingIdentityAssessment, got "
            f"{type(assessment).__name__}"
        )
    if (
        artifact.target_mpn != request.manufacturer_part_number
        or assessment.requested_part_number != request.manufacturer_part_number
    ):
        raise ValueError(
            "the artifact's target MPN / the assessment's requested part "
            "number do not bind the supplied request (fail closed)"
        )
    # The request DESCRIPTION binding (joint absence is agreement — the
    # same semantics the B1/B2 record binding applies): the artifact
    # carries the candidate's persisted target description, which the
    # trusted minting boundary verified against the run's canonical
    # request; the supplied calculation request must agree with it, and
    # the embedded ledger's recorded target description is bound to it
    # by the record binding below. A request describing a different
    # target product is refused — the calculation inputs are not the
    # authorized inputs.
    if (artifact.target_description or None) != (request.description or None):
        raise ValueError(
            "the artifact's persisted target description does not bind "
            "the supplied request description (the calculation request "
            f"is not the authorized target — fail closed): artifact "
            f"{artifact.target_description!r} vs request "
            f"{request.description!r}"
        )
    observation = assessment.normalized_listing.observation
    if (
        observation.source_url != artifact.source_url
        or (observation.product_title or "") != artifact.candidate_title
        or (observation.manufacturer_part_number_text or "")
        != artifact.candidate_mpn_field
        or (observation.sku_text or "") != artifact.candidate_sku
        or assessment.candidate_evidence_source.value != artifact.evidence_source
    ):
        raise ValueError(
            f"the artifact's persisted candidate provenance fields do not "
            f"bind the assessment at index {idx} (stale or inconsistent "
            "artifact — fail closed)"
        )
    # -- The existing B1/B2 complete evidence-binding rules, reused ---
    # The embedded ledger record must bind the actual calculation input:
    # the five-axis contract, the S2-A re-derivation agreement, the
    # target (MPN + description) / source / run / index bindings, and
    # the COMPLETE candidate product + commercial evidence over the
    # supplied assessment (an identical structural field set with a
    # different description or price is a different observation and is
    # refused — the calculation may not run over evidence the ledger
    # does not describe).
    try:
        _verify_record_binding(
            assessment,
            artifact.ledger_record,
            artifact.run_id,
            idx,
            artifact.target_description or None,
        )
        _verify_complete_evidence_binding(assessment, artifact.ledger_record)
    except V2ReviewAdmissionError as exc:
        raise ValueError(
            f"the embedded ledger record's complete evidence binding "
            f"does not hold over the assessment at index {idx} (the "
            "supplied calculation inputs are not the recorded candidate "
            f"evidence — fail closed): {exc}"
        ) from None
    # -- The existing B1/B2 classification rule, reused ---------------
    # The embedded ledger's recorded decision / confidence / conflict
    # classes are RE-DERIVED through the frozen decision table and must
    # yield the admitted SAME_PRODUCT classification: a variant class
    # or any bounded refusal is variant / non-admitted ledger content
    # and confers no same-product calculation authority.
    try:
        rederived = derive_v2_advisory_classification(
            assessment,
            artifact.ledger_record,
            None,
            run_id=artifact.run_id,
            assessment_index=idx,
            request_description=artifact.target_description or None,
        )
    except V2ReviewAdmissionError as exc:
        raise ValueError(
            f"the embedded ledger record's admission re-derivation "
            f"failed closed over the assessment at index {idx}: {exc}"
        ) from None
    if rederived.advisory_class is not V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT:
        if rederived.advisory_class is not None:
            what = (
                f"the variant class {rederived.advisory_class.value}"
            )
        else:
            what = (
                f"the bounded refusal {rederived.not_admitted_reason.value}"
                if rederived.not_admitted_reason is not None
                else "no admitted classification"
            )
        raise ValueError(
            f"the embedded ledger record re-derives to {what}, not the "
            "admitted SAME_PRODUCT classification; variant / "
            "non-admitted ledger content never reaches same-product "
            f"calculation (fail closed) — at index {idx}"
        )
    return assessment


# ---------------------------------------------------------------------------
# reviewed-price/2 — the versioned reviewed aggregation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReviewedPriceEntryV2:
    """One assessment contributing to a v2 reviewed bucket, with the
    versioned origin semantics (contract ``reviewed-price/2``).

    The frozen business rule is preserved: DETERMINISTIC origin requires
    the deterministic ACCEPTED decision. HUMAN_CONFIRMED origin is the
    tier-2 human overlay — under the versioned boundary its identity
    authority is the verified V2 authorization (the result-level check
    against the embedded authorizations), NOT the frozen FU3B triple
    (which the historical V1 constructors keep, untouched). The
    underlying assessment is NEVER modified.
    """

    assessment: ListingIdentityAssessment
    origin: ReviewedListingOrigin

    def __post_init__(self) -> None:
        if not isinstance(self.assessment, ListingIdentityAssessment):
            raise TypeError(
                "assessment must be a ListingIdentityAssessment, got "
                f"{type(self.assessment).__name__}"
            )
        if not isinstance(self.origin, ReviewedListingOrigin):
            raise TypeError(
                "origin must be a ReviewedListingOrigin, got "
                f"{type(self.origin).__name__}"
            )
        if self.origin is ReviewedListingOrigin.DETERMINISTIC:
            if self.assessment.decision is not EvidenceDecision.ACCEPTED:
                raise ValueError(
                    "DETERMINISTIC origin requires an ACCEPTED assessment, "
                    f"but the assessment is {self.assessment.decision.value}"
                )


@dataclass(frozen=True)
class ReviewedPriceAggregationExclusionV2:
    """One listing excluded from v2 reviewed price aggregation (the
    versioned mirror of the historical exclusion, same reason
    vocabulary, versioned identity-authority rule)."""

    assessment: ListingIdentityAssessment
    reason: PriceAggregationExclusionReason
    origin: ReviewedListingOrigin | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.assessment, ListingIdentityAssessment):
            raise TypeError(
                "assessment must be a ListingIdentityAssessment, got "
                f"{type(self.assessment).__name__}"
            )
        if not isinstance(self.reason, PriceAggregationExclusionReason):
            raise TypeError(
                "reason must be a PriceAggregationExclusionReason, got "
                f"{type(self.reason).__name__}"
            )
        if self.origin is not None and not isinstance(
            self.origin, ReviewedListingOrigin
        ):
            raise TypeError(
                "origin must be a ReviewedListingOrigin or None, got "
                f"{type(self.origin).__name__}"
            )
        if (
            self.reason
            is PriceAggregationExclusionReason.IDENTITY_NOT_ACCEPTED
        ):
            if self.assessment.decision is EvidenceDecision.ACCEPTED:
                raise ValueError(
                    "IDENTITY_NOT_ACCEPTED requires a non-ACCEPTED "
                    f"decision, but the assessment is "
                    f"{self.assessment.decision.value}"
                )
            if self.origin is not None:
                raise ValueError(
                    "IDENTITY_NOT_ACCEPTED requires origin=None, got "
                    f"{self.origin.value}"
                )
        if self.reason in (
            PriceAggregationExclusionReason.NO_NUMERIC_PRICE,
            PriceAggregationExclusionReason.NO_COMPARABLE_CURRENCY,
            PriceAggregationExclusionReason.UNKNOWN_CONDITION,
        ):
            is_det_accepted = self.assessment.decision is EvidenceDecision.ACCEPTED
            if self.origin is None:
                raise ValueError(
                    f"price-level exclusion {self.reason.value} requires "
                    "origin DETERMINISTIC or HUMAN_CONFIRMED, got None"
                )
            if self.origin is ReviewedListingOrigin.DETERMINISTIC and not is_det_accepted:
                raise ValueError(
                    "origin=DETERMINISTIC requires an ACCEPTED assessment, "
                    f"but the assessment is {self.assessment.decision.value}"
                )
            # HUMAN_CONFIRMED identity authority is checked at the
            # result level against the embedded authorizations (the
            # versioned rule — the FU3B triple is the historical V1
            # constructor's invariant, untouched).
            normalized = self.assessment.normalized_listing
            if (
                self.reason
                is PriceAggregationExclusionReason.NO_NUMERIC_PRICE
                and normalized.price_amount is not None
            ):
                raise ValueError(
                    "NO_NUMERIC_PRICE requires a missing price, but "
                    f"price_amount is {normalized.price_amount}"
                )
            if (
                self.reason
                is PriceAggregationExclusionReason.NO_COMPARABLE_CURRENCY
                and normalized.price_amount is None
            ):
                raise ValueError(
                    "NO_COMPARABLE_CURRENCY requires a present price, but "
                    "price_amount is None"
                )
            if (
                self.reason
                is PriceAggregationExclusionReason.NO_COMPARABLE_CURRENCY
                and normalized.currency_code is not None
            ):
                raise ValueError(
                    "NO_COMPARABLE_CURRENCY requires a missing currency, "
                    f"but currency_code is {normalized.currency_code!r}"
                )
            if (
                self.reason
                is PriceAggregationExclusionReason.UNKNOWN_CONDITION
                and (normalized.price_amount is None or normalized.currency_code is None)
            ):
                raise ValueError(
                    "UNKNOWN_CONDITION requires a present price and "
                    "currency"
                )
            if (
                self.reason
                is PriceAggregationExclusionReason.UNKNOWN_CONDITION
                and normalized.condition is not NormalizedCondition.UNKNOWN
            ):
                raise ValueError(
                    "UNKNOWN_CONDITION requires the UNKNOWN condition, but "
                    f"condition is {normalized.condition.value}"
                )


@dataclass(frozen=True)
class ReviewedPriceAggregateBucketV2:
    """One comparable price group in a v2 reviewed result — the IDENTICAL
    frozen bucket arithmetic with the versioned entry type (contract
    ``reviewed-price/2``)."""

    currency_code: str
    condition: NormalizedCondition
    assessments: tuple[ListingIdentityAssessment, ...]
    entries: tuple[ReviewedPriceEntryV2, ...]
    count: int
    deterministic_count: int
    human_confirmed_count: int
    low: Decimal
    median: Decimal
    high: Decimal
    market_range_low: Decimal | None
    market_range_high: Decimal | None
    confidence: ConfidenceLevel

    def __post_init__(self) -> None:
        if not isinstance(self.currency_code, str) or not self.currency_code:
            raise ValueError("currency_code must be a non-empty string")
        if not isinstance(self.condition, NormalizedCondition):
            raise TypeError(
                "condition must be a NormalizedCondition, got "
                f"{type(self.condition).__name__}"
            )
        if not isinstance(self.assessments, tuple):
            raise TypeError("assessments must be a tuple")
        if not isinstance(self.entries, tuple):
            raise TypeError("entries must be a tuple")
        for name in ("count", "deterministic_count", "human_confirmed_count"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be int, got {type(value).__name__}")
        if not isinstance(self.confidence, ConfidenceLevel):
            raise TypeError(
                "confidence must be a ConfidenceLevel, got "
                f"{type(self.confidence).__name__}"
            )
        for name in ("low", "median", "high"):
            value = getattr(self, name)
            if not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal, got {type(value).__name__}")
        for name in ("market_range_low", "market_range_high"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal or None")
        if (self.market_range_low is None) != (self.market_range_high is None):
            raise ValueError("market_range_low and market_range_high must be paired")
        if len(self.entries) != len(self.assessments):
            raise ValueError(
                "entries and assessments must have the same length (one "
                "entry per assessment)"
            )
        if not self.assessments:
            raise ValueError(
                "a reviewed bucket must contain at least one assessment"
            )
        if self.count != self.deterministic_count + self.human_confirmed_count:
            raise ValueError(
                "count must equal deterministic_count + human_confirmed_count"
            )
        if self.count != len(self.assessments):
            raise ValueError(
                f"count ({self.count}) must equal len(assessments) "
                f"({len(self.assessments)})"
            )
        prices: list[Decimal] = []
        for i, (entry, assessment) in enumerate(zip(self.entries, self.assessments)):
            if not isinstance(entry, ReviewedPriceEntryV2):
                raise TypeError(
                    f"entries[{i}] must be ReviewedPriceEntryV2, got "
                    f"{type(entry).__name__}"
                )
            if not isinstance(assessment, ListingIdentityAssessment):
                raise TypeError(
                    f"assessments[{i}] must be ListingIdentityAssessment, got "
                    f"{type(assessment).__name__}"
                )
            if entry.assessment != assessment:
                raise ValueError(
                    f"entries[{i}].assessment does not correspond to "
                    f"assessments[{i}]"
                )
            norm = assessment.normalized_listing
            if norm.price_amount is None:
                raise ValueError(
                    f"assessments[{i}] has no price_amount; every reviewed "
                    "bucket member must have a numeric price"
                )
            if not isinstance(norm.price_amount, Decimal):
                raise TypeError(
                    f"assessments[{i}].price_amount is "
                    f"{type(norm.price_amount).__name__}; money is never a "
                    "float in a reviewed bucket"
                )
            if norm.currency_code != self.currency_code:
                raise ValueError(
                    f"assessments[{i}] has currency {norm.currency_code!r} "
                    f"but bucket currency is {self.currency_code!r}"
                )
            if norm.condition != self.condition:
                raise ValueError(
                    f"assessments[{i}] has condition {norm.condition.value} "
                    f"but bucket condition is {self.condition.value}"
                )
            if norm.condition is NormalizedCondition.UNKNOWN:
                raise ValueError(
                    f"assessments[{i}] has UNKNOWN condition; UNKNOWN "
                    "condition is excluded from reviewed aggregation"
                )
            prices.append(norm.price_amount)
        _refuse_duplicate_assessments(self.assessments)
        derived_det = sum(
            1 for e in self.entries if e.origin is ReviewedListingOrigin.DETERMINISTIC
        )
        derived_hc = sum(
            1 for e in self.entries if e.origin is ReviewedListingOrigin.HUMAN_CONFIRMED
        )
        if self.deterministic_count != derived_det:
            raise ValueError(
                "deterministic_count must match the entries' provenance"
            )
        if self.human_confirmed_count != derived_hc:
            raise ValueError(
                "human_confirmed_count must match the entries' provenance"
            )
        sorted_prices = tuple(sorted(prices))
        computed_low = sorted_prices[0]
        computed_median = _compute_median(sorted_prices)
        computed_high = sorted_prices[-1]
        if self.low != computed_low:
            raise ValueError(f"low mismatch: {self.low} != {computed_low}")
        if self.median != computed_median:
            raise ValueError(f"median mismatch: {self.median} != {computed_median}")
        if self.high != computed_high:
            raise ValueError(f"high mismatch: {self.high} != {computed_high}")
        if self.count >= 3:
            if (
                self.market_range_low != computed_low
                or self.market_range_high != computed_high
            ):
                raise ValueError(
                    "market_range must equal low/high when count >= 3"
                )
        else:
            if self.market_range_low is not None or self.market_range_high is not None:
                raise ValueError("market_range must be None when count < 3")
        expected_confidence = (
            ConfidenceLevel.MEDIUM if self.count >= 3 else ConfidenceLevel.LOW
        )
        if self.confidence != expected_confidence:
            raise ValueError(
                f"confidence must be {expected_confidence.value}, got "
                f"{self.confidence.value}"
            )


@dataclass(frozen=True)
class ReviewedPriceAggregationResultV2:
    """The complete v2 reviewed price aggregation (contract
    ``reviewed-price/2``).

    The version envelope (``contract_version`` + the embedded
    ``authorizations``) is the versioned metadata that legitimately
    differs from the historical v1 result and is EXCLUDED from the
    business-projection equivalence comparison. Everything else — the
    bucket contents (currency / condition keys, count, deterministic /
    human-confirmed split, low / median / high, market range,
    confidence, per-listing origin), the exclusions (assessment, reason,
    origin), and the verification status — is the frozen business
    projection over the authorized index set.
    """

    contract_version: str
    request: ResearchRequest
    assessments: tuple[ListingIdentityAssessment, ...]
    authorizations: tuple[ReviewedPriceIndexAuthorization, ...]
    buckets: tuple[ReviewedPriceAggregateBucketV2, ...]
    exclusions: tuple[ReviewedPriceAggregationExclusionV2, ...]
    verification_status: VerificationStatus

    def __post_init__(self) -> None:
        if self.contract_version != REVIEWED_PRICE_V2_CONTRACT:
            raise ValueError(
                "contract_version must be "
                f"{REVIEWED_PRICE_V2_CONTRACT!r}, got {self.contract_version!r}"
            )
        if not isinstance(self.request, ResearchRequest):
            raise TypeError(
                f"request must be ResearchRequest, got {type(self.request).__name__}"
            )
        if not isinstance(self.assessments, tuple):
            raise TypeError("assessments must be a tuple")
        if not isinstance(self.authorizations, tuple):
            raise TypeError("authorizations must be a tuple")
        if not isinstance(self.buckets, tuple):
            raise TypeError("buckets must be a tuple")
        if not isinstance(self.exclusions, tuple):
            raise TypeError("exclusions must be a tuple")
        if not isinstance(self.verification_status, VerificationStatus):
            raise TypeError(
                "verification_status must be a VerificationStatus, got "
                f"{type(self.verification_status).__name__}"
            )
        expected_mpn = self.request.manufacturer_part_number
        for i, a in enumerate(self.assessments):
            if not isinstance(a, ListingIdentityAssessment):
                raise TypeError(
                    f"assessments[{i}] must be ListingIdentityAssessment, got "
                    f"{type(a).__name__}"
                )
            if a.requested_part_number != expected_mpn:
                raise ValueError(
                    f"assessments[{i}] was produced for a different request"
                )
        _refuse_duplicate_assessments(self.assessments)

        # -- Authorization set invariants (the versioned identity
        #    authority, checked against the output slots) -------------
        authorized: dict[int, ReviewedPriceIndexAuthorization] = {}
        for i, artifact in enumerate(self.authorizations):
            if not isinstance(artifact, ReviewedPriceIndexAuthorization):
                raise TypeError(
                    f"authorizations[{i}] must be "
                    f"ReviewedPriceIndexAuthorization, got {type(artifact).__name__}"
                )
            idx = artifact.assessment_index
            if idx in authorized:
                raise ValueError(
                    f"duplicate authorization for assessment index {idx}; "
                    "one candidate row, one class, one partition"
                )
            if idx >= len(self.assessments):
                raise ValueError(
                    f"authorization for index {idx} is out of range for the "
                    f"assessments ({len(self.assessments)})"
                )
            observation = self.assessments[idx].normalized_listing.observation
            if (
                observation.source_url != artifact.source_url
                or (observation.product_title or "") != artifact.candidate_title
                or (observation.manufacturer_part_number_text or "")
                != artifact.candidate_mpn_field
                or (observation.sku_text or "") != artifact.candidate_sku
                or self.assessments[idx].candidate_evidence_source.value
                != artifact.evidence_source
                or artifact.target_mpn != expected_mpn
            ):
                raise ValueError(
                    f"the authorization for index {idx} does not bind the "
                    "assessment's observation (fabricated provenance — "
                    "fail closed)"
                )
            authorized[idx] = artifact

        # -- Every input assessment appears exactly once (bucket or
        #    exclusion) — no evidence is silently dropped ---------------
        all_in_output: list[ListingIdentityAssessment] = []
        for b in self.buckets:
            if not isinstance(b, ReviewedPriceAggregateBucketV2):
                raise TypeError(
                    f"buckets must be ReviewedPriceAggregateBucketV2, got "
                    f"{type(b).__name__}"
                )
            all_in_output.extend(b.assessments)
        for e in self.exclusions:
            if not isinstance(e, ReviewedPriceAggregationExclusionV2):
                raise TypeError(
                    f"exclusions must be ReviewedPriceAggregationExclusionV2, "
                    f"got {type(e).__name__}"
                )
            all_in_output.append(e.assessment)
        output_counter: dict = {}
        for a in all_in_output:
            output_counter[a] = output_counter.get(a, 0) + 1
        input_counter: dict = {}
        for a in self.assessments:
            input_counter[a] = input_counter.get(a, 0) + 1
        if output_counter != input_counter:
            raise ValueError(
                "every input assessment must appear in exactly one bucket "
                "or exclusion"
            )
        bucket_keys = [(b.currency_code, b.condition) for b in self.buckets]
        if len(bucket_keys) != len(set(bucket_keys)):
            raise ValueError("duplicate (currency_code, condition) bucket keys")

        # -- Origin/authorization correspondence (the versioned rule) ---
        for b in self.buckets:
            for i, (entry, assessment) in enumerate(zip(b.entries, b.assessments)):
                position = self.assessments.index(assessment)
                if entry.origin is ReviewedListingOrigin.HUMAN_CONFIRMED:
                    if position not in authorized:
                        raise ValueError(
                            "a HUMAN_CONFIRMED bucket entry at an "
                            "assessment with no embedded authorization is "
                            "a fabricated origin (fail closed)"
                        )
                else:
                    if assessment.decision is not EvidenceDecision.ACCEPTED:
                        raise ValueError(
                            "a DETERMINISTIC entry requires an ACCEPTED "
                            "assessment"
                        )
        for e in self.exclusions:
            if e.origin is ReviewedListingOrigin.HUMAN_CONFIRMED:
                position = self.assessments.index(e.assessment)
                if position not in authorized:
                    raise ValueError(
                        "a HUMAN_CONFIRMED price-level exclusion at an "
                        "assessment with no embedded authorization is a "
                        "fabricated origin (fail closed)"
                    )

        # -- Every authorization index is accounted for (bucket or
        #    price-level exclusion) — an authorized listing never
        #    disappears ----------------------------------------------
        accounted: set[int] = set()
        for b in self.buckets:
            for assessment in b.assessments:
                accounted.add(self.assessments.index(assessment))
        for e in self.exclusions:
            accounted.add(self.assessments.index(e.assessment))
        for idx in authorized:
            if idx not in accounted:
                raise ValueError(
                    f"the authorized index {idx} appears in no bucket or "
                    "exclusion (an authorized listing must not disappear)"
                )

        # -- Verification status consistent with buckets (frozen rule) --
        n = len(self.buckets)
        expected_vs = (
            VerificationStatus.UNKNOWN if n == 0
            else VerificationStatus.VERIFIED if n == 1
            else VerificationStatus.AMBIGUOUS
        )
        if self.verification_status != expected_vs:
            raise ValueError(
                f"verification_status must be {expected_vs.value}, got "
                f"{self.verification_status.value}"
            )


def aggregate_reviewed_listing_prices_v2(
    request: ResearchRequest,
    assessments: tuple[ListingIdentityAssessment, ...],
    authorizations: tuple[ReviewedPriceIndexAuthorization, ...],
) -> ReviewedPriceAggregationResultV2:
    """Compute reviewed price aggregates for a V2-primary run over the
    authorized same-product confirmations (contract ``reviewed-price/2``).

    The IDENTICAL frozen 4A bucket arithmetic runs over the authorized
    index set: same ``(currency, condition)`` keys, same Decimal price
    handling, same low / median / high, same market-range-at->=-3 rule,
    same exclusions, same verification status. Human confirmation
    overrides ONLY the identity-authority gate (the tier-2 overlay);
    every other 4A price rule remains authoritative — a confirmed
    listing without persisted price / currency, or with an UNKNOWN
    condition, is excluded with its truthful reason, never fabricated.

    This boundary accepts NO bare ``frozenset[int]`` and NO substitute
    for the typed artifacts (the v2 authority shape): each artifact is
    re-validated in memory (exact type, range, request binding incl.
    the target description, the complete B1/B2 evidence binding of the
    embedded ledger record over the supplied assessment, the
    re-derived SAME_PRODUCT classification, and the duplicate-index
    refusal) before any arithmetic. It performs no persisted-state
    verification of its own — the trusted minting boundary owns that.

    The historical V1 function (``aggregate_reviewed_listing_prices``) is
    untouched: its FU3B invariants remain, and it continues to reject
    every input it rejected before this boundary existed.
    """
    if not isinstance(request, ResearchRequest):
        raise TypeError(
            f"request must be a ResearchRequest, got {type(request).__name__}"
        )
    if not isinstance(assessments, tuple):
        raise TypeError(
            f"assessments must be a tuple, got {type(assessments).__name__}"
        )
    if not isinstance(authorizations, tuple):
        raise TypeError(
            "the reviewed-price/2 boundary requires the typed "
            "authorization artifact tuple (no bare index set, no UUIDs, "
            f"no substitute), got {type(authorizations).__name__}"
        )
    for artifact in authorizations:
        validate_reviewed_price_authorization(
            artifact, request=request, assessments=assessments
        )
    _refuse_duplicate_authorization_indices(authorizations)
    authorized_indices = frozenset(a.assessment_index for a in authorizations)

    expected_mpn = request.manufacturer_part_number
    for i, assessment in enumerate(assessments):
        if not isinstance(assessment, ListingIdentityAssessment):
            raise TypeError(
                f"assessments[{i}] must be ListingIdentityAssessment, got "
                f"{type(assessment).__name__}"
            )
        if assessment.requested_part_number != expected_mpn:
            raise ValueError(
                f"assessments[{i}] was produced for request MPN "
                f"{assessment.requested_part_number!r} but this request "
                f"has MPN {expected_mpn!r}"
            )
    _refuse_duplicate_assessments(assessments)

    exclusions: list[ReviewedPriceAggregationExclusionV2] = []
    bucket_groups: dict[
        tuple[str, NormalizedCondition], list[ReviewedPriceEntryV2]
    ] = {}

    for idx, assessment in enumerate(assessments):
        is_deterministic_accepted = assessment.decision is EvidenceDecision.ACCEPTED
        is_human_confirmed = idx in authorized_indices

        if not is_deterministic_accepted and not is_human_confirmed:
            exclusions.append(
                ReviewedPriceAggregationExclusionV2(
                    assessment=assessment,
                    reason=PriceAggregationExclusionReason.IDENTITY_NOT_ACCEPTED,
                    origin=None,
                )
            )
            continue

        price_reason = _determine_price_eligibility(assessment)
        if price_reason is not None:
            price_origin = (
                ReviewedListingOrigin.HUMAN_CONFIRMED
                if is_human_confirmed
                else ReviewedListingOrigin.DETERMINISTIC
            )
            exclusions.append(
                ReviewedPriceAggregationExclusionV2(
                    assessment=assessment,
                    reason=price_reason,
                    origin=price_origin,
                )
            )
            continue

        norm = assessment.normalized_listing
        assert norm.price_amount is not None
        assert norm.currency_code is not None
        assert norm.condition is not NormalizedCondition.UNKNOWN

        origin = (
            ReviewedListingOrigin.HUMAN_CONFIRMED
            if is_human_confirmed
            else ReviewedListingOrigin.DETERMINISTIC
        )
        key = (norm.currency_code, norm.condition)
        bucket_groups.setdefault(key, []).append(
            ReviewedPriceEntryV2(assessment=assessment, origin=origin)
        )

    buckets: list[ReviewedPriceAggregateBucketV2] = []
    for (currency_code, condition), entries in sorted(bucket_groups.items()):
        group_assessments = tuple(entry.assessment for entry in entries)
        deterministic_count = sum(
            1 for e in entries if e.origin is ReviewedListingOrigin.DETERMINISTIC
        )
        human_confirmed_count = sum(
            1 for e in entries if e.origin is ReviewedListingOrigin.HUMAN_CONFIRMED
        )
        prices = tuple(
            sorted(a.normalized_listing.price_amount for a in group_assessments)
        )
        count = len(prices)
        low = prices[0]
        median = _compute_median(prices)
        high = prices[-1]
        market_range_low = low if count >= 3 else None
        market_range_high = high if count >= 3 else None
        confidence = ConfidenceLevel.MEDIUM if count >= 3 else ConfidenceLevel.LOW

        buckets.append(
            ReviewedPriceAggregateBucketV2(
                currency_code=currency_code,
                condition=condition,
                assessments=group_assessments,
                entries=tuple(entries),
                count=count,
                deterministic_count=deterministic_count,
                human_confirmed_count=human_confirmed_count,
                low=low,
                median=median,
                high=high,
                market_range_low=market_range_low,
                market_range_high=market_range_high,
                confidence=confidence,
            )
        )

    n_buckets = len(buckets)
    if n_buckets == 0:
        verification_status = VerificationStatus.UNKNOWN
    elif n_buckets == 1:
        verification_status = VerificationStatus.VERIFIED
    else:
        verification_status = VerificationStatus.AMBIGUOUS

    return ReviewedPriceAggregationResultV2(
        contract_version=REVIEWED_PRICE_V2_CONTRACT,
        request=request,
        assessments=assessments,
        authorizations=tuple(authorizations),
        exclusions=tuple(exclusions),
        buckets=tuple(buckets),
        verification_status=verification_status,
    )


# ---------------------------------------------------------------------------
# compact-quote/2 — the versioned human-confirmed projection
# ---------------------------------------------------------------------------


def _refuse_duplicate_authorization_indices(
    authorizations: tuple[ReviewedPriceIndexAuthorization, ...],
) -> None:
    """One assessment, one authorization: duplicate authorization
    indices in the supplied set are refused fail-closed (the same
    confirmation may not be counted twice — a duplicate would project
    a second row / a second bucket member for one listing).

    Shared by the reviewed-price/2 aggregation and the compact-quote/2
    projection (the quote projection must not deduplicate silently:
    ``sorted()`` over the indices would otherwise project two rows for
    the same assessment).
    """
    seen: set[int] = set()
    for artifact in authorizations:
        if artifact.assessment_index in seen:
            raise ValueError(
                "duplicate authorization indices: the same assessment "
                f"index {artifact.assessment_index} carries more than "
                "one authorization (one candidate row, one class, one "
                "partition — fail closed)"
            )
        seen.add(artifact.assessment_index)


def project_human_confirmed_rows_v2(
    price_result: object,
    authorizations: tuple[ReviewedPriceIndexAuthorization, ...],
    fx_snapshot: FxObservationSnapshot | None = None,
) -> tuple[CompactQuoteRow, ...]:
    """The versioned human-confirmed Compact Quote projection (contract
    ``compact-quote/2``).

    The same "Human Confirmed" row shape as the frozen v1 projection
    (price / currency / condition / availability exactly as persisted,
    the persisted-FX-only USD equivalent, the explicit "Human Confirmed"
    provenance note) over the authorized index set. A confirmed listing
    without persisted price / currency produces NO row — confirmation
    cannot create evidence that did not exist.

    This helper does not mint authority: the artifacts carry the
    verified persisted content the trusted boundary minted, and each is
    re-validated in memory (exact type, range, request binding,
    provenance binding) before any row is projected. No bare index set,
    no bare UUID, no substitute is accepted.
    """
    if not isinstance(price_result, PriceAggregationResult):
        raise CompactQuoteProjectionError(
            "the compact-quote/2 projection requires a PriceAggregationResult "
            f"instance; got {type(price_result).__name__!r}. A duck-typed "
            "object cannot be the persisted snapshot authority source."
        )
    if not isinstance(authorizations, tuple):
        raise CompactQuoteProjectionError(
            "the compact-quote/2 projection requires the typed authorization "
            "artifact tuple (no bare index set, no UUIDs, no substitute)"
        )
    for artifact in authorizations:
        if not isinstance(artifact, ReviewedPriceIndexAuthorization):
            raise CompactQuoteProjectionError(
                "the compact-quote/2 projection requires "
                "ReviewedPriceIndexAuthorization artifacts, got "
                f"{type(artifact).__name__}"
            )
        try:
            validate_reviewed_price_authorization(
                artifact,
                request=price_result.request,
                assessments=price_result.assessments,
            )
        except (TypeError, ValueError) as exc:
            raise CompactQuoteProjectionError(
                f"the artifact failed the in-memory re-validation: {exc}"
            ) from None
    # Duplicate authorization indices are refused before ANY row is
    # projected: one assessment contributes at most one human-confirmed
    # quote row (a silent ``sorted()`` dedup would otherwise project
    # the same row twice).
    seen_indices: set[int] = set()
    for artifact in authorizations:
        if artifact.assessment_index in seen_indices:
            raise CompactQuoteProjectionError(
                "duplicate authorization indices in the compact-quote/2 "
                f"projection: assessment index {artifact.assessment_index} "
                "carries more than one authorization (one assessment, one "
                "row — fail closed)"
            )
        seen_indices.add(artifact.assessment_index)

    rows: list[CompactQuoteRow] = []
    for idx in sorted(a.assessment_index for a in authorizations):
        assessment = price_result.assessments[idx]
        norm = assessment.normalized_listing

        if norm.price_amount is None or norm.currency_code is None:
            continue

        observation = norm.observation
        source_url = observation.source_url if observation is not None else ""

        price_amount = norm.price_amount
        currency_code = norm.currency_code

        usd_result = compute_usd_equivalent(
            amount=price_amount,
            currency=currency_code,
            fx_snapshot=fx_snapshot,
        )
        if usd_result.conversion_available:
            usd_equiv_str = _format_price(usd_result.usd_equivalent, "USD")
            usd_equiv_amount = usd_result.usd_equivalent
        else:
            usd_equiv_str = "Unavailable"
            usd_equiv_amount = None

        inventory_label, inventory_note = _map_public_listing_inventory(
            norm.availability
        )
        brand_new_display = _map_public_listing_brand_new(norm.condition)

        rows.append(
            CompactQuoteRow(
                source=_public_source_label(source_url),
                source_type="HUMAN_CONFIRMED",
                price_original=_format_price(price_amount, currency_code),
                price_amount=price_amount,
                price_currency=currency_code.upper(),
                usd_equivalent=usd_equiv_str,
                usd_equivalent_amount=usd_equiv_amount,
                inventory=inventory_label,
                brand_new=brand_new_display,
                note=_combine_notes(inventory_note, "Human Confirmed"),
            )
        )
    return tuple(rows)


# ---------------------------------------------------------------------------
# The bounded suspected-variant offer (display evidence only)
# ---------------------------------------------------------------------------


def format_v2_sales_unit_evidence(
    channel: CandidateSalesUnitEvidenceV2,
) -> tuple[str, int | None]:
    """The bounded sales-unit display for one recorded channel (the
    explicit state, never a guess).

    * ``UNAVAILABLE`` — ``Sales unit unknown — not normalized`` (an
      unknown unit is never treated as a single unit and no per-unit
      price is derived — C7);
    * ``OBSERVED`` — the recorded bounded kind (+ the published quantity
      when it is recorded). No normalization of any price.
    """
    if not isinstance(channel, CandidateSalesUnitEvidenceV2):
        raise TypeError(
            "channel must be the recorded CandidateSalesUnitEvidenceV2, got "
            f"{type(channel).__name__}"
        )
    if channel.state is PackagingEvidenceStateV2.UNAVAILABLE:
        return (SALES_UNIT_UNKNOWN_DISPLAY, None)
    # OBSERVED — the bounded kind is always recorded (the channel
    # constructor requires it).
    kind = channel.kind.value if channel.kind is not None else "UNRECORDED"
    if channel.quantity is not None:
        return (
            f"Sales unit: {kind} (quantity {channel.quantity})",
            channel.quantity,
        )
    return (f"Sales unit: {kind}", None)


@dataclass(frozen=True)
class V2VariantOffer:
    """One confirmed suspected-variant offer (contract
    ``reviewed-price/2`` projection, the SV2-F bounded block).

    Display evidence ONLY. The published price / currency / availability
    / condition are exactly as persisted in the run's snapshot (never
    recomputed, never unit-normalized — an unknown sales unit is
    displayed as unknown, not as a single unit). The commercial evidence
    is preserved as INDEPENDENTLY recorded: the normalizer legitimately
    supports a price without a currency and a currency without a valid
    numeric price (each half-recorded channel is persisted evidence, not
    a defect), and this offer carries exactly what was persisted — the
    recorded amount (Decimal or explicit None) and the recorded currency
    (non-empty str or explicit None) — never a fabricated pair: a
    missing currency is not invented for a recorded amount, a missing
    amount is not invented for a recorded currency, and no normalized
    unit price is derived in any case.

    The offer carries no identity authority (the assessment stays
    REJECTED), never enters a 4A bucket, the Machine Price, the
    same-product Reviewed Price, the Human Confirmed quote rows, or the
    Working Quote price authority, and is never aggregated (no median /
    min / max over variants).

    Timestamps: ``reviewed_at`` is the persisted human-review decision
    time. ``snapshot_published_at`` is the run's price snapshot
    publication time — the observation-level page retrieval provenance
    is NOT persisted in the price snapshot, so this value must never be
    presented as the webpage retrieval time; it is labeled in the
    display as the snapshot's recorded instant.

    Human confirmation of a suspected variant means the reviewer
    considers the offer useful for comparison — it does NOT verify
    cosmetic equivalence or same-product identity (the label says so).
    """

    label: str
    advisory_class: V2AdvisoryClass
    run_id: str
    candidate_id: str
    assessment_index: int
    product_title: str | None
    source_url: str
    seller_name: str | None
    candidate_mpn_field: str
    candidate_sku: str
    evidence_source: str
    conflict_dimensions: tuple[str, ...]
    price_amount: Decimal | None
    price_currency: str | None
    availability: str | None
    condition: str | None
    sales_unit_display: str
    sales_unit_quantity: int | None
    review_state: str
    reviewed_at: datetime | None
    snapshot_published_at: datetime | None

    def __post_init__(self) -> None:
        if self.label != SUSPECTED_VARIANT_OFFER_LABEL:
            raise ValueError(
                "the variant offer of this phase carries the explicit "
                f"label {SUSPECTED_VARIANT_OFFER_LABEL!r} (the VERIFIED "
                "tier is unconstructible before SV2-C), got "
                f"{self.label!r}"
            )
        if self.advisory_class is not V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED:
            raise ValueError(
                "a variant offer of this phase carries "
                "V2_ADVISORY_VARIANT_SUSPECTED only (the VERIFIED tier is "
                f"deferred to SV2-C), got {self.advisory_class!r}"
            )
        _canonical_uuid_artifact(self.run_id, "run_id")
        _canonical_uuid_artifact(self.candidate_id, "candidate_id")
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
            raise ValueError("source_url must be the non-empty bound source URL")
        for name in (
            "product_title",
            "seller_name",
            "candidate_mpn_field",
            "candidate_sku",
            "evidence_source",
            "price_currency",
            "availability",
            "condition",
            "sales_unit_display",
            "review_state",
        ):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(
                    f"{name} must be str or None, got {type(value).__name__}"
                )
        if self.review_state != "CONFIRMED":
            raise ValueError(
                "a projected variant offer carries the persisted CONFIRMED "
                f"review state only, got {self.review_state!r}"
            )
        if not self.conflict_dimensions or not isinstance(
            self.conflict_dimensions, tuple
        ):
            raise ValueError(
                "conflict_dimensions must be the non-empty tuple of the "
                "recorded REVIEWABLE conflict dimension values (the "
                "suspected-variant discovery is from the recorded "
                "evaluation itself)"
            )
        for d in self.conflict_dimensions:
            if not isinstance(d, str) or not d:
                raise ValueError(
                    f"conflict_dimensions must contain non-empty str values, "
                    f"got {d!r}"
                )
        if self.price_amount is not None:
            if not isinstance(self.price_amount, Decimal):
                raise TypeError(
                    "price_amount must be the persisted Decimal or None "
                    "(a missing price is displayed as missing, never "
                    f"fabricated), got {type(self.price_amount).__name__}"
                )
        # The commercial evidence is INDEPENDENTLY recorded (the
        # normalizer legitimately supports a price without a currency
        # and a currency without a valid numeric price): each channel is
        # validated on its own, and no half-recorded channel is
        # completed by fabrication — the absent side stays explicit
        # None (the display labels it truthfully).
        if self.price_currency is not None:
            if not isinstance(self.price_currency, str) or not self.price_currency:
                raise ValueError(
                    "price_currency must be the persisted non-empty "
                    f"currency string or None (a missing currency is "
                    f"displayed as missing, never fabricated), got "
                    f"{self.price_currency!r}"
                )
        if self.sales_unit_quantity is not None:
            if (
                isinstance(self.sales_unit_quantity, bool)
                or not isinstance(self.sales_unit_quantity, int)
                or self.sales_unit_quantity < 1
            ):
                raise ValueError(
                    "sales_unit_quantity must be the bounded positive int "
                    f"or None, got {self.sales_unit_quantity!r}"
                )
        if (
            self.reviewed_at is not None
            and not isinstance(self.reviewed_at, datetime)
        ):
            raise TypeError(
                "reviewed_at must be the persisted datetime or None, got "
                f"{type(self.reviewed_at).__name__}"
            )
        if self.snapshot_published_at is not None and not isinstance(
            self.snapshot_published_at, datetime
        ):
            raise TypeError(
                "snapshot_published_at must be the persisted snapshot "
                "publication datetime or None (the observation-level "
                "retrieval provenance is not persisted in the snapshot "
                "and may never be labeled as webpage retrieval time), "
                f"got {type(self.snapshot_published_at).__name__}"
            )


# ---------------------------------------------------------------------------
# The partition container (one index in at most one partition)
# ---------------------------------------------------------------------------


class V2PartitionRefusalReason(str, Enum):
    """The bounded refusal vocabulary of the trusted V2 price partition
    (a confirmed candidate whose persisted evidence could not be
    re-verified — no authority, truthful display state)."""

    OUT_OF_CONTRACT_NULL_CLASS = "OUT_OF_CONTRACT_NULL_CLASS"
    MALFORMED_ADMISSION_METADATA = "MALFORMED_ADMISSION_METADATA"
    STALE_ASSESSMENT_MAPPING = "STALE_ASSESSMENT_MAPPING"
    FOREIGN_TARGET_DESCRIPTION = "FOREIGN_TARGET_DESCRIPTION"
    MISSING_LEDGER_RECORD = "MISSING_LEDGER_RECORD"
    LEDGER_ROW_IDENTITY_MISMATCH = "LEDGER_ROW_IDENTITY_MISMATCH"
    LEDGER_DIGEST_MISMATCH = "LEDGER_DIGEST_MISMATCH"
    LEDGER_RECORD_REFUSAL = "LEDGER_RECORD_REFUSAL"
    REVERIFICATION_FAILED = "REVERIFICATION_FAILED"
    HARD_IDENTITY_CONFLICT = "HARD_IDENTITY_CONFLICT"
    VERIFIED_TIER_UNAVAILABLE = "VERIFIED_TIER_UNAVAILABLE"


@dataclass(frozen=True)
class V2PartitionRefusal:
    """One confirmed candidate refused from price authority by the
    trusted partition (bounded reason + detail — the detail is bounded
    contract text, never raw untrusted display content)."""

    candidate_id: str
    assessment_index: int
    reason: V2PartitionRefusalReason
    detail: str

    def __post_init__(self) -> None:
        _canonical_uuid_artifact(self.candidate_id, "candidate_id")
        if (
            isinstance(self.assessment_index, bool)
            or not isinstance(self.assessment_index, int)
            or self.assessment_index < 0
        ):
            raise ValueError(
                "assessment_index must be a non-negative int, got "
                f"{self.assessment_index!r}"
            )
        if not isinstance(self.reason, V2PartitionRefusalReason):
            raise TypeError(
                "reason must be a V2PartitionRefusalReason, got "
                f"{type(self.reason).__name__}"
            )
        if not isinstance(self.detail, str) or not self.detail:
            raise ValueError("detail must be a non-empty bounded reason text")


@dataclass(frozen=True)
class V2ReviewPricePartitions:
    """The trusted partition of one V2_PRIMARY run's CONFIRMED candidates
    (contract ``reviewed-price/2``): the same-product authorization
    partition and the separate suspected-variant offer partition.

    The partition invariant: an assessment index is in AT MOST ONE
    partition (one candidate row, one class, one state — the constructor
    enforces it). A refused candidate is in NEITHER: it carries no price
    authority of any kind, and its bounded refusal is displayed
    truthfully.
    """

    contract_version: str
    run_id: str
    same_product_authorizations: tuple[ReviewedPriceIndexAuthorization, ...]
    variant_offers: tuple[V2VariantOffer, ...]
    refusals: tuple[V2PartitionRefusal, ...]
    #: The run's OWN freshly loaded and verified decoded price result
    #: (the trusted persisted-state boundary's load — request identity
    #: verified, decoded at the recorded schema version). This is the
    #: verified persisted snapshot input the pure v2 calculation /
    #: projection must run over: the same object the authorizations
    #: were verified against. Additive (default None) so pure
    #: test-constructed partitions remain possible; a partition
    #: returned by the trusted service always carries it, and the
    #: service has additionally established the COMPLETE EQUIVALENCE
    #: (row identity + payload + decoded result equality + request
    #: identity) of any consumer-supplied snapshot load with this one
    #: (the three production consumers hand in their own freshly
    #: loaded snapshot — the calculation inputs are the verified
    #: persisted snapshot inputs, never an unverified second decode).
    verified_price_result: "PriceAggregationResult | None" = None

    def __post_init__(self) -> None:
        if self.contract_version != REVIEWED_PRICE_V2_CONTRACT:
            raise ValueError(
                "contract_version must be "
                f"{REVIEWED_PRICE_V2_CONTRACT!r}, got {self.contract_version!r}"
            )
        _canonical_uuid_artifact(self.run_id, "run_id")
        if self.verified_price_result is not None and not isinstance(
            self.verified_price_result, PriceAggregationResult
        ):
            raise TypeError(
                "verified_price_result must be the verified persisted "
                "PriceAggregationResult (the trusted boundary's own "
                f"decoded load) or None, got "
                f"{type(self.verified_price_result).__name__}"
            )
        if not isinstance(self.same_product_authorizations, tuple):
            raise TypeError("same_product_authorizations must be a tuple")
        if not isinstance(self.variant_offers, tuple):
            raise TypeError("variant_offers must be a tuple")
        if not isinstance(self.refusals, tuple):
            raise TypeError("refusals must be a tuple")
        same_product_indices = set()
        for i, artifact in enumerate(self.same_product_authorizations):
            if not isinstance(artifact, ReviewedPriceIndexAuthorization):
                raise TypeError(
                    "same_product_authorizations must be "
                    "ReviewedPriceIndexAuthorization artifacts, got "
                    f"{type(artifact).__name__} at {i}"
                )
            if artifact.run_id != self.run_id:
                raise ValueError(
                    "a partition artifact is bound to a different run than "
                    "the partition (foreign authority — fail closed)"
                )
            if artifact.assessment_index in same_product_indices:
                raise ValueError(
                    f"duplicate same-product authorization for index "
                    f"{artifact.assessment_index} (one partition per index)"
                )
            same_product_indices.add(artifact.assessment_index)
        variant_indices = set()
        for i, offer in enumerate(self.variant_offers):
            if not isinstance(offer, V2VariantOffer):
                raise TypeError(
                    f"variant_offers[{i}] must be V2VariantOffer, got "
                    f"{type(offer).__name__}"
                )
            if offer.run_id != self.run_id:
                raise ValueError(
                    "a partition variant offer is bound to a different run "
                    "than the partition (foreign authority — fail closed)"
                )
            if offer.assessment_index in variant_indices:
                raise ValueError(
                    f"duplicate variant offer for index {offer.assessment_index} "
                    "(one partition per index)"
                )
            variant_indices.add(offer.assessment_index)
        # The partition invariant: the same assessment is NEVER in both
        # partitions.
        overlap = same_product_indices & variant_indices
        if overlap:
            raise ValueError(
                f"assessment indices {sorted(overlap)} appear in BOTH the "
                "same-product and the variant partition; one candidate "
                "row, one class, one partition"
            )
        refused_candidates = set()
        for i, refusal in enumerate(self.refusals):
            if not isinstance(refusal, V2PartitionRefusal):
                raise TypeError(
                    f"refusals[{i}] must be V2PartitionRefusal, got "
                    f"{type(refusal).__name__}"
                )
            if refusal.candidate_id in refused_candidates:
                raise ValueError(
                    f"duplicate refusal for candidate {refusal.candidate_id}"
                )
            refused_candidates.add(refusal.candidate_id)
            if refusal.assessment_index in same_product_indices:
                raise ValueError(
                    "a refused candidate's index is also authorized "
                    f"(index {refusal.assessment_index}) — one partition "
                    "per index"
                )
            if refusal.assessment_index in variant_indices:
                raise ValueError(
                    "a refused candidate's index is also in the variant "
                    f"partition (index {refusal.assessment_index}) — one "
                    "partition per index"
                )
