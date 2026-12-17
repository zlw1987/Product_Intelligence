"""Presentation helpers for the price intelligence report (PRODUCT-INTEL.4B).

This module reads decoded ``PriceAggregationResult`` fields and prepares
display-only dictionaries for the Django template. It does not:

* decide identity
* decide price eligibility
* recompute low/median/high
* regroup buckets
* recalculate confidence
* remove outliers
* convert currencies
* choose a preferred bucket

It uses the 4A values exactly as supplied.

URL safety: external page URLs are validated before being made into
hyperlinks. Only absolute ``http``/``https`` URLs with a hostname are
hyperlinked. All other text is displayed escaped with no ``href``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from product_intelligence.research.aggregation import (
    PriceAggregationResult,
)
from product_intelligence.research.matching import ListingIdentityAssessment

# ---------------------------------------------------------------------------
# URL safety
# ---------------------------------------------------------------------------


def _is_safe_href_url(url: str) -> bool:
    """Return True if ``url`` is safe to use as an ``href`` value.

    Requires:
    * absolute URL with ``http`` or ``https`` scheme (case-insensitive)
    * hostname exists (non-empty after ``://``)
    * no HTML-breaking characters (double-quote, single-quote, angle brackets, newlines)
    * no embedded credentials (userinfo)

    Rejects ``javascript:``, ``data:``, ``file:``, relative URLs, and
    scheme-relative URLs. No network request is made.

    Parsing itself is fail-closed: malformed URLs (e.g. bracketed IPv6
    that trip ``urlsplit``) return False rather than raising.
    """
    if not url:
        return False
    # Reject HTML-breaking characters that could escape the href attribute
    for bad in ('"', "'", "<", ">", "\n", "\r", "\t"):
        if bad in url:
            return False
    # urlsplit can raise ValueError on malformed URLs (e.g. bad IPv6)
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if not parsed.hostname:
        return False
    # Reject embedded credentials — public evidence links need no userinfo
    if parsed.username is not None or parsed.password is not None:
        return False
    return True


# ---------------------------------------------------------------------------
# Source-link states — SV2-F (F-UX-3: placeholder / invalid / missing URLs
# are never rendered as trustworthy source links; the existing safe-URL
# rule is reused, extended only by the bounded recorded-placeholder
# recognition)
# ---------------------------------------------------------------------------

SOURCE_LINK_STATE_SAFE = "SAFE"
#: A well-formed absolute http(s) URL, hyperlinked as the source.
SOURCE_LINK_STATE_UNSAFE = "UNSAFE"
#: A recorded URL that fails the safe-URL rule: displayed as escaped text
#: with the explicit unavailable label — never hyperlinked.
SOURCE_LINK_STATE_PLACEHOLDER = "PLACEHOLDER"
#: A recorded project placeholder URL (the evidence's source is recorded
#: elsewhere in the repository, not at that URL): displayed with the
#: explicit unavailable label — never hyperlinked as a trustworthy
#: source, never replaced with any other URL.
SOURCE_LINK_STATE_MISSING = "MISSING"
#: No URL was recorded for the source identity.

#: The bounded, RECORDED placeholder source URLs (display recognition
#: only). `https://recorded-in-repo/see-provenance` is the recorded
#: sentinel of the REAL-PRODUCT-UAT corpus-derived constructions (the
#: frozen corpus records no source URL for those rows; the construction
#: of record — `tmp_rpuat_compare.py` — used exactly this value as the
#: no-URL default). A syntactically valid https URL, so the safe-URL rule
#: alone would hyperlink it as a trustworthy source (the recorded
#: F-UX-3 defect). Recognition is display-only: the recorded value is
#: still shown as data, and no replacement URL is ever invented.
PLACEHOLDER_SOURCE_URLS: frozenset[str] = frozenset({
    "https://recorded-in-repo/see-provenance",
})


def source_link_state(url: "str | None") -> str:
    """The bounded source-link display state of one persisted URL.

    Reuses the existing safe-URL rule verbatim (no new safety logic):
    ``SAFE`` requires the full existing ``_is_safe_href_url`` acceptance
    AND not being a recorded placeholder; the placeholder / unsafe /
    missing states render the explicit source-link-unavailable display
    (the recorded URL text, when present, stays visible as escaped data
    — the source identity and retrieval provenance are retained).
    """
    if not url:
        return SOURCE_LINK_STATE_MISSING
    if url in PLACEHOLDER_SOURCE_URLS:
        return SOURCE_LINK_STATE_PLACEHOLDER
    if _is_safe_href_url(url):
        return SOURCE_LINK_STATE_SAFE
    return SOURCE_LINK_STATE_UNSAFE


# ---------------------------------------------------------------------------
# Display data structures
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# Review candidate presentation — HUMAN-REVIEW
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReviewCandidatePresentation:
    """Presentation object for one AI-assisted review candidate.

    Combines the snapshot-backed listing evidence (authoritative) with
    the candidate's semantic/provenance metadata and review state.

    For invalid/stale/unbound candidates, binding_valid is False and
    listing evidence fields are None — the template shows neutral
    'Review evidence unavailable' and no Confirm/Reject/Undo actions.
    """
    candidate_id: str
    assessment_index: int
    binding_valid: bool
    review_state: str
    reviewed_at: "datetime | None"

    # Listing evidence from the snapshot assessment (authoritative)
    source_url: "str | None"
    source_url_safe: bool
    seller_name: "str | None"
    normalized_price: "str | None"
    currency_code: "str | None"
    condition: "str | None"
    product_title: "str | None"

    # MPN/SKU evidence
    candidate_mpn_field: str
    candidate_sku: str
    evidence_source: str

    # Working Quote workflow tier (display policy, not price authority)
    working_quote_disposition: str
    quote_price_available: bool

    # Semantic provenance
    semantic_confidence: str
    semantic_reason_code: str
    semantic_matched_attributes: "list[str]"
    semantic_conflicting_attributes: "list[str]"
    actual_provider: str
    actual_model: str
    prompt_version: str

    # Candidate binding fields (for validation display)
    source_url_candidate: str
    target_mpn: str
    candidate_title: str

    # SV2-B2-B (B2-B4): the policy-aware V2 review fields (None for
    # every V1_FIRST presentation — the historical rendering is
    # byte-identical). ``advisory_class`` is the persisted V2
    # classification value (display label only — never an authority
    # input); ``v2_price_note`` is the truthful bounded distinction
    # between the human review state and the actual
    # price-contributing eligibility (it never overclaims: a
    # confirmed candidate is not claimed to have contributed a usable
    # price when it did not); ``raw_description_evidence`` is the
    # persisted RAW published description of the bound assessment
    # (untrusted display content — escaped in the template).
    advisory_class: "str | None" = None
    v2_price_note: "str | None" = None
    raw_description_evidence: "str | None" = None

    # SV2-F: additive display fields (None / empty on every pre-SV2-F
    # construction — the historical rendering is unchanged where they
    # carry no fact). ``source_link_state`` is the bounded source-link
    # display state of the bound observation's recorded URL (the
    # F-UX-3 fix: placeholder / invalid / missing URLs are never
    # hyperlinked as trustworthy sources); ``deterministic_disposition_``
    # is the frozen S2-A / 3C deterministic identity disposition of the
    # bound assessment (the F-UX-2 clarity: the AI proposal and the
    # human review are separate from the deterministic identity
    # conclusion — the note never claims that one reverses the other).
    source_link_state: "str | None" = None
    deterministic_disposition_note: "str | None" = None


def _build_review_candidate_presentations(
    candidates,
    assessments,
    logger,
    working_quote_classifier,
    binding_checker=None,
):
    """Build ReviewCandidatePresentation objects for a list of candidates.

    Args:
        candidates: list of AiAssistedReviewCandidate instances
        assessments: tuple of ListingIdentityAssessment from decoded snapshot
        logger: logger instance
        working_quote_classifier: callable(candidate, assessment) -> disposition
            supplied by the web application boundary after research binding
            is validated. Presentation itself owns no workflow policy.
        binding_checker: callable(candidate, assessment, logger) -> bool.
            Defaults to the frozen V1 shared binding
            (``_check_candidate_binding`` — byte-identical historical
            behavior). SV2-B2-B: a V2_PRIMARY run supplies the policy-
            specific V2 structural binding (the frozen FU3B triple does
            not apply to the V2-admitted U4 / U5 shapes).

    Returns:
        list of ReviewCandidatePresentation objects
    """
    from datetime import datetime

    if binding_checker is None:
        binding_checker = _check_candidate_binding

    presentations = []
    for candidate in candidates:
        idx = candidate.assessment_index
        binding_valid = False
        assessment = None

        if 0 <= idx < len(assessments):
            assessment = assessments[idx]
            binding_valid = binding_checker(
                candidate, assessment, logger,
            )

        if binding_valid and assessment is not None:
            norm = assessment.normalized_listing
            obs = norm.observation
            source_url = obs.source_url
            disposition = working_quote_classifier(
                candidate,
                assessment,
            )
            presentations.append(ReviewCandidatePresentation(
                candidate_id=str(candidate.id),
                assessment_index=idx,
                binding_valid=True,
                review_state=candidate.review_state,
                reviewed_at=candidate.reviewed_at,
                source_url=source_url,
                source_url_safe=(
                    source_link_state(source_url) == SOURCE_LINK_STATE_SAFE
                ),
                seller_name=norm.seller_name,
                normalized_price=(
                    str(norm.price_amount)
                    if norm.price_amount is not None
                    else None
                ),
                currency_code=norm.currency_code,
                condition=(
                    norm.condition.value
                    if norm.condition is not None
                    else None
                ),
                product_title=obs.product_title,
                candidate_mpn_field=candidate.candidate_mpn_field,
                candidate_sku=candidate.candidate_sku,
                evidence_source=candidate.evidence_source,
                working_quote_disposition=disposition,
                quote_price_available=(
                    norm.price_amount is not None
                    and norm.currency_code is not None
                ),
                semantic_confidence=candidate.semantic_confidence,
                semantic_reason_code=candidate.semantic_reason_code,
                semantic_matched_attributes=list(candidate.semantic_matched_attributes),
                semantic_conflicting_attributes=list(candidate.semantic_conflicting_attributes),
                actual_provider=candidate.actual_provider,
                actual_model=candidate.actual_model,
                prompt_version=candidate.prompt_version,
                source_url_candidate=candidate.source_url,
                target_mpn=candidate.target_mpn,
                candidate_title=candidate.candidate_title,
                source_link_state=source_link_state(source_url),
                deterministic_disposition_note=_deterministic_disposition_note(
                    assessment
                ),
            ))
        else:
            # Unbound/stale candidate: neutral presentation, no listing evidence
            presentations.append(ReviewCandidatePresentation(
                candidate_id=str(candidate.id),
                assessment_index=idx,
                binding_valid=False,
                review_state=candidate.review_state,
                reviewed_at=candidate.reviewed_at,
                source_url=None,
                source_url_safe=False,
                seller_name=None,
                normalized_price=None,
                currency_code=None,
                condition=None,
                product_title=None,
                candidate_mpn_field=candidate.candidate_mpn_field,
                candidate_sku=candidate.candidate_sku,
                evidence_source=candidate.evidence_source,
                working_quote_disposition="UNAVAILABLE",
                quote_price_available=False,
                semantic_confidence=candidate.semantic_confidence,
                semantic_reason_code=candidate.semantic_reason_code,
                semantic_matched_attributes=list(candidate.semantic_matched_attributes),
                semantic_conflicting_attributes=list(candidate.semantic_conflicting_attributes),
                actual_provider=candidate.actual_provider,
                actual_model=candidate.actual_model,
                prompt_version=candidate.prompt_version,
                source_url_candidate=candidate.source_url,
                target_mpn=candidate.target_mpn,
                candidate_title=candidate.candidate_title,
                source_link_state=source_link_state(None),
            ))
    return presentations


def _deterministic_disposition_note(assessment) -> "str | None":
    """SV2-F (F-UX-2): the bounded deterministic-identity disposition
    note for one review-candidate card — built from the PERSISTED
    assessment fields only (the 3C decision + rejection reason;
    deterministic code owns identity, the display never re-derives).
    Returns None for a non-rejected assessment (no exclusion to
    clarify)."""
    if assessment.decision.value != "REJECTED":
        return None
    if assessment.rejection_reason is not None:
        reason = REJECTION_REASON_DISPLAY.get(
            assessment.rejection_reason.value,
            assessment.rejection_reason.value,
        )
    else:
        reason = "the published evidence does not establish a match"
    return (
        f"Deterministic identity: rejected — {reason}. The AI-assisted "
        "semantic proposal and the human review are a separate authority "
        "from this deterministic conclusion: confirming a proposal does "
        "not reverse the deterministic exclusion, and the excluded-"
        "listing evidence is preserved (see the cross-reference in the "
        "Excluded listings section)."
    )


def _check_candidate_binding(candidate, assessment, logger):
    """Check if a candidate's binding to one assessment is valid.

    Returns True if ALL binding checks pass against the assessment's
    normalized listing observation. Returns False for any failure.

    FU1: the binding RULES live in exactly one place — the pure
    lower-layer primitive ``research.matching.is_review_candidate_binding_valid``
    — which is shared by this web path, the 8-step review-POST validation,
    and the historical compact-quote replay boundary. This function is a
    thin logging wrapper: it adds no rules of its own and cannot diverge
    from the replay boundary.

    Uses the human-review eligibility predicate (inside the shared
    primitive) rather than checking assessment.decision ==
    AI_ASSISTED_MATCH, because the frozen FU3B execution path produces
    ORIGINAL deterministic REJECTED assessments (never AI_ASSISTED_MATCH
    in the snapshot).
    """
    from product_intelligence.research.matching import (
        is_review_candidate_binding_valid,
    )

    if is_review_candidate_binding_valid(candidate, assessment):
        return True

    logger.warning(
        "Candidate %s (assessment_index=%s) failed the shared "
        "candidate-to-assessment binding validation; binding invalid.",
        candidate.id, getattr(candidate, "assessment_index", None),
    )
    return False



@dataclass(frozen=True)
class _DisplayAssessment:
    """One contributing or excluded assessment for display."""
    source_url: str
    source_url_safe: bool
    product_title: str | None
    seller_name: str | None
    normalized_price: str | None
    currency_code: str | None
    condition: str | None
    candidate_evidence_source: str | None
    raw_candidate_mpn: str
    compared_candidate_mpn: str
    match_type: str | None
    decision: str | None
    rejection_reason: str | None
    raw_price_text: str | None
    raw_currency_text: str | None
    raw_condition_text: str | None
    # SV2-F: the assessment's stable position in the run's ordered
    # assessment tuple (the same binding the ledger / candidates use —
    # the cross-section association mechanism; None on pre-SV2-F
    # constructions) + the bounded source-link display state.
    assessment_index: "int | None" = None
    source_link_state: str = SOURCE_LINK_STATE_MISSING


@dataclass(frozen=True)
class _DisplayBucket:
    """One price bucket for display."""
    currency_code: str
    condition: str
    count: int
    low: str
    median: str
    high: str
    market_range_low: str | None
    market_range_high: str | None
    confidence: str
    has_market_range: bool
    assessments: tuple[_DisplayAssessment, ...]


@dataclass(frozen=True)
class _DisplayExclusion:
    """One excluded assessment for display."""
    assessment: _DisplayAssessment
    exclusion_reason: str
    # SV2-F (F-UX-2): the bounded cross-reference to the Semantic
    # evaluation row / review candidate at the same stable (run,
    # assessment_index) binding (None when the same source carries no
    # verified semantic record or review candidate).
    cross_reference: "ExclusionCrossReference | None" = None


@dataclass
class ReportPresentation:
    """Display-ready data for one ``PriceAggregationResult``."""
    verification_status: str = ""
    buckets: list[_DisplayBucket] = field(default_factory=list)
    exclusions: list[_DisplayExclusion] = field(default_factory=list)


def _make_display_assessment(
    assess: ListingIdentityAssessment,
    assessment_index: "int | None" = None,
) -> _DisplayAssessment:
    norm = assess.normalized_listing
    obs = norm.observation
    source_url = obs.source_url
    return _DisplayAssessment(
        source_url=source_url,
        # SV2-F (F-UX-3): "safe to hyperlink" now means the full source-
        # link display state is SAFE (the existing safe-URL rule AND not
        # a recorded placeholder) — a placeholder is never a trustworthy
        # source link.
        source_url_safe=(source_link_state(source_url) == SOURCE_LINK_STATE_SAFE),
        product_title=obs.product_title,
        seller_name=norm.seller_name,
        normalized_price=str(norm.price_amount) if norm.price_amount is not None else None,
        currency_code=norm.currency_code,
        condition=norm.condition.value,
        candidate_evidence_source=assess.candidate_evidence_source.value,
        raw_candidate_mpn=assess.candidate_part_number_raw,
        compared_candidate_mpn=assess.candidate_part_number_compared,
        match_type=assess.match_type.value,
        decision=assess.decision.value,
        rejection_reason=(
            assess.rejection_reason.value
            if assess.rejection_reason is not None
            else None
        ),
        raw_price_text=obs.price_text,
        raw_currency_text=obs.currency_text,
        raw_condition_text=obs.condition_text,
        assessment_index=assessment_index,
        source_link_state=source_link_state(source_url),
    )


def build_report_presentation(
    result: PriceAggregationResult,
) -> ReportPresentation:
    """Build display-only data from a decoded ``PriceAggregationResult``.

    This function reads values and prepares them for the template. It does
    not recompute, regroup, or reinterpret any 4A decision.
    """
    presentation = ReportPresentation()
    presentation.verification_status = result.verification_status.value

    # SV2-F: the stable assessment-index association (the exact object
    # identity of the verified decoded tuple — the same binding the
    # ledger / candidates use; never title / MPN text matching).
    index_by_identity = {
        id(assessment): index
        for index, assessment in enumerate(result.assessments)
    }

    # Buckets
    for bucket in result.buckets:
        bucket_assessments = tuple(
            _make_display_assessment(
                a, index_by_identity.get(id(a))
            )
            for a in bucket.assessments
        )
        presentation.buckets.append(
            _DisplayBucket(
                currency_code=bucket.currency_code,
                condition=bucket.condition.value,
                count=bucket.count,
                low=str(bucket.low),
                median=str(bucket.median),
                high=str(bucket.high),
                market_range_low=(
                    str(bucket.market_range_low)
                    if bucket.market_range_low is not None
                    else None
                ),
                market_range_high=(
                    str(bucket.market_range_high)
                    if bucket.market_range_high is not None
                    else None
                ),
                confidence=bucket.confidence.value,
                has_market_range=(
                    bucket.market_range_low is not None
                    and bucket.market_range_high is not None
                ),
                assessments=bucket_assessments,
            )
        )

    # Exclusions
    for excl in result.exclusions:
        display_assess = _make_display_assessment(
            excl.assessment, index_by_identity.get(id(excl.assessment))
        )
        presentation.exclusions.append(
            _DisplayExclusion(
                assessment=display_assess,
                exclusion_reason=excl.reason.value,
            )
        )

    return presentation


# ---------------------------------------------------------------------------
# Reviewed presentation — HUMAN-REVIEW
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _ReviewedDisplayEntry:
    """One contributing assessment in a reviewed bucket with origin."""
    assessment: _DisplayAssessment
    origin: str  # "DETERMINISTIC" or "HUMAN_CONFIRMED"


@dataclass(frozen=True)
class _ReviewedDisplayBucket:
    """One reviewed price bucket for display."""
    currency_code: str
    condition: str
    count: int
    deterministic_count: int
    human_confirmed_count: int
    low: str
    median: str
    high: str
    market_range_low: str | None
    market_range_high: str | None
    confidence: str
    has_market_range: bool
    assessments: tuple[_DisplayAssessment, ...]
    entries: tuple[_ReviewedDisplayEntry, ...]


@dataclass
class ReviewedReportPresentation:
    """Display-ready data for reviewed price aggregation."""
    verification_status: str = ""
    buckets: list[_ReviewedDisplayBucket] = None
    exclusions: list[_DisplayExclusion] = None

    def __post_init__(self):
        if self.buckets is None:
            self.buckets = []
        if self.exclusions is None:
            self.exclusions = []


def build_reviewed_report_presentation(
    reviewed_result,
) -> ReviewedReportPresentation:
    """Build display data from a ReviewedPriceAggregationResult.

    This is for the reviewed (human-confirmed) price section on the report.
    """
    presentation = ReviewedReportPresentation()
    presentation.verification_status = reviewed_result.verification_status.value

    for bucket in reviewed_result.buckets:
        bucket_assessments = tuple(
            _make_display_assessment(a) for a in bucket.assessments
        )
        display_entries = tuple(
            _ReviewedDisplayEntry(
                assessment=_make_display_assessment(e.assessment),
                origin=e.origin.value,
            )
            for e in bucket.entries
        )
        presentation.buckets.append(
            _ReviewedDisplayBucket(
                currency_code=bucket.currency_code,
                condition=bucket.condition.value,
                count=bucket.count,
                deterministic_count=bucket.deterministic_count,
                human_confirmed_count=bucket.human_confirmed_count,
                low=str(bucket.low),
                median=str(bucket.median),
                high=str(bucket.high),
                market_range_low=(
                    str(bucket.market_range_low)
                    if bucket.market_range_low is not None
                    else None
                ),
                market_range_high=(
                    str(bucket.market_range_high)
                    if bucket.market_range_high is not None
                    else None
                ),
                confidence=bucket.confidence.value,
                has_market_range=(
                    bucket.market_range_low is not None
                    and bucket.market_range_high is not None
                ),
                assessments=bucket_assessments,
                entries=display_entries,
            )
        )

    # Map reviewed exclusions to display format
    for excl in reviewed_result.exclusions:
        display_assess = _make_display_assessment(excl.assessment)
        presentation.exclusions.append(
            _DisplayExclusion(
                assessment=display_assess,
                exclusion_reason=excl.reason.value,
            )
        )

    return presentation

# ---------------------------------------------------------------------------
# Variant offer presentation — SV2-B2-B (B2-B3 / SV2-F)
# ---------------------------------------------------------------------------

_VARIANT_AVAILABILITY_DISPLAY = {
    "IN_STOCK": "In stock",
    "LIMITED": "In stock (limited)",
    "OUT_OF_STOCK": "Out of stock",
    "PREORDER": "Preorder",
    "BACKORDER": "Backorder",
    "DISCONTINUED": "Discontinued",
    "UNKNOWN": "Not stated",
}

_VARIANT_CONDITION_DISPLAY = {
    "NEW": "New",
    "USED": "Used",
    "REFURBISHED": "Refurbished",
    "DAMAGED": "Damaged",
    "UNKNOWN": "Not stated",
}


@dataclass(frozen=True)
class VariantOfferPresentation:
    """Display-ready bounded suspected-variant offer (B2-B3).

    Display evidence ONLY: the published values exactly as persisted
    (never recomputed, never unit-normalized), the explicit label, the
    recorded conflict dimensions, the sales-unit state, the source
    link (safe-URL rule), the recorded price-snapshot instant (NOT the
    webpage retrieval time — the observation-level retrieval provenance
    is not persisted in the snapshot), and the human review state. A
    variant offer never contributes to Machine Price, the same-product
    Reviewed Price, any price range or count, the Human Confirmed quote
    rows, or the Working Quote price authority — the template renders
    it in its own separate labeled section. Incomplete commercial
    evidence is shown truthfully: a half-recorded price channel carries
    the recorded side with the missing side explicitly labeled, never a
    fabricated pair.
    """

    candidate_id: str
    assessment_index: int
    label: str
    product_title: "str | None"
    source_url: str
    source_url_safe: bool
    seller_name: "str | None"
    candidate_mpn_field: str
    candidate_sku: str
    evidence_source: str
    conflict_dimensions: "list[str]"
    price: "str | None"
    currency: "str | None"
    availability: str
    condition: str
    sales_unit_display: str
    review_state: str
    reviewed_at: "str | None"
    snapshot_published_at: "str | None"
    # SV2-F: the bounded source-link display state (the F-UX-3 fix —
    # a placeholder / invalid / missing recorded URL is never
    # hyperlinked as a trustworthy source).
    source_link_state: str = SOURCE_LINK_STATE_MISSING


def _format_variant_timestamp(value) -> "str | None":
    """Bounded display formatting of one persisted timestamp (UTC)."""
    if value is None:
        return None
    from datetime import datetime as _dt
    from datetime import timezone as _tz

    if not isinstance(value, _dt):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=_tz.utc)
    return value.astimezone(_tz.utc).strftime("%Y-%m-%d %H:%M UTC")


#: The bounded truthful displays of INCOMPLETE variant commercial
#: evidence (B2-B-FU1 F2): each half-recorded channel is shown exactly
#: as persisted, with the missing side explicitly labeled — never a
#: fabricated pair, never a normalized unit price.
VARIANT_PRICE_NO_CURRENCY_SUFFIX = "(currency not recorded)"
VARIANT_CURRENCY_NO_AMOUNT_SUFFIX = "(amount not recorded)"


def build_variant_offer_presentations(
    offers,
) -> "list[VariantOfferPresentation]":
    """Build display-ready variant offers from the trusted partition's
    ``V2VariantOffer`` rows (B2-B3).

    The offers already carry the independently re-verified persisted
    content (the trusted partition service minted them); this builder
    only formats display values (the bounded availability / condition
    vocabulary, the persisted price string when one is recorded, the
    safe-URL rule, the bounded timestamps). It adds no authority and
    fabricates no value: an absent price is displayed as absent.
    """
    from decimal import Decimal as _Decimal

    presentations: list[VariantOfferPresentation] = []
    for offer in offers:
        # The published price evidence, truthfully: the full pair as
        # persisted; a half-recorded channel exactly as recorded with
        # the missing side explicitly labeled (the normalizer
        # legitimately supports a price without a currency and a
        # currency without a valid numeric price — the display never
        # fabricates the absent side and never derives a unit price);
        # no recorded commercial evidence is displayed as absent.
        if (
            offer.price_amount is not None
            and offer.price_currency is not None
            and isinstance(offer.price_amount, _Decimal)
        ):
            price = f"{offer.price_currency} {offer.price_amount}"
        elif offer.price_amount is not None and isinstance(
            offer.price_amount, _Decimal
        ):
            price = f"{offer.price_amount} {VARIANT_PRICE_NO_CURRENCY_SUFFIX}"
        elif offer.price_currency is not None:
            price = f"{offer.price_currency} {VARIANT_CURRENCY_NO_AMOUNT_SUFFIX}"
        else:
            price = None
        presentations.append(
            VariantOfferPresentation(
                candidate_id=offer.candidate_id,
                assessment_index=offer.assessment_index,
                label=offer.label,
                product_title=offer.product_title,
                source_url=offer.source_url,
                source_url_safe=(
                    source_link_state(offer.source_url)
                    == SOURCE_LINK_STATE_SAFE
                ),
                seller_name=offer.seller_name,
                candidate_mpn_field=offer.candidate_mpn_field,
                candidate_sku=offer.candidate_sku,
                evidence_source=offer.evidence_source,
                conflict_dimensions=list(offer.conflict_dimensions),
                price=price,
                currency=offer.price_currency,
                availability=_VARIANT_AVAILABILITY_DISPLAY.get(
                    offer.availability or "UNKNOWN", "Not stated"
                ),
                condition=_VARIANT_CONDITION_DISPLAY.get(
                    offer.condition or "UNKNOWN", "Not stated"
                ),
                sales_unit_display=offer.sales_unit_display,
                review_state=offer.review_state,
                reviewed_at=_format_variant_timestamp(offer.reviewed_at),
                # The snapshot's publication instant — the
                # observation-level page retrieval provenance is not
                # persisted in the price snapshot, so the display never
                # labels this as the webpage retrieval time.
                snapshot_published_at=_format_variant_timestamp(
                    offer.snapshot_published_at
                ),
                source_link_state=source_link_state(offer.source_url),
            )
        )
    return presentations


@dataclass(frozen=True)
class ExclusionCrossReference:
    """SV2-F (F-UX-2): the bounded cross-reference attached to one
    "Excluded listings" entry when the same underlying source evidence
    also carries verified semantic-evaluation records and/or a persisted
    review candidate at the same (run, assessment_index) binding (the
    existing stable binding — never title / MPN text matching). Display
    only: it links the two sections, it changes no exclusion and no
    quote arithmetic."""
    anchor_id: str
    candidate_anchor: "str | None"
    has_recorded_evaluation: bool


# ---------------------------------------------------------------------------
# Semantic evaluation display — SV2-F (Workstreams B + C)
#
# Pure display translation of the runs-owned trusted surface
# (``runs.semantic_v2_review_surface``). This layer owns the user-facing
# language only: it translates the persisted, verified vocabulary values
# into concise display text. It never re-derives a decision, never counts
# anything itself (the counts are the surface's persisted-population
# reconciliation), and every value it does not have an explicit label for
# falls back to the bounded machine label — never to invented text.
# ---------------------------------------------------------------------------

# The frozen reason-code vocabulary (16 members — exhaustiveness pinned
# in tests/web/test_semantic_v2_f_review_surface.py against
# research.semantic_v2.SemanticReasonCodeV2).
SEMANTIC_REASON_DISPLAY = {
    "MATCH_EXACT_PRODUCT_CONTEXT": (
        "The part identifiers and the recorded product context match."
    ),
    "MATCH_DESCRIPTION_AND_ATTRIBUTES": (
        "The description and key attributes (capacity, interface, form "
        "factor, role) match."
    ),
    "MATCH_AUTHORIZED_IDENTIFIER_RELATION": (
        "A recorded, reviewed manufacturer identifier relationship "
        "supports the match."
    ),
    "UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES": (
        "Key identity attributes are missing from the published evidence, "
        "so the model did not reach a decision."
    ),
    "UNCERTAIN_IDENTIFIER_RELATION": (
        "The part-number relationship (for example a similar but "
        "different suffix) could not be resolved from the published "
        "evidence."
    ),
    "NO_MATCH_MPN_IDENTITY": "The part numbers identify different products.",
    "NO_MATCH_PRODUCT_FAMILY": "The product family differs.",
    "NO_MATCH_GENERATION": "The product generation differs.",
    "NO_MATCH_CAPACITY": "The storage capacity differs.",
    "NO_MATCH_INTERFACE": "The interface differs.",
    "NO_MATCH_FORM_FACTOR": "The physical form factor differs.",
    "NO_MATCH_PRODUCT_ROLE": (
        "The product role differs (for example an accessory, not the "
        "product itself)."
    ),
    "NO_MATCH_ACCESSORY": "The offer is an accessory, not the product itself.",
    "NO_MATCH_PACKAGING": "The packaging or sales unit differs.",
    "NO_MATCH_BUNDLE": "The bundle composition differs.",
    "NO_MATCH_MULTIPLE_CONFLICTS": (
        "Multiple material differences identify a different product."
    ),
    "NO_MATCH_OTHER": (
        "A material difference identifies a different product."
    ),
}

# The frozen observation-dimension vocabulary (12 members — pinned).
SEMANTIC_DIMENSION_DISPLAY = {
    "PRODUCT_FAMILY": "Product family",
    "GENERATION": "Generation",
    "CAPACITY": "Capacity",
    "INTERFACE": "Interface",
    "FORM_FACTOR": "Form factor",
    "PRODUCT_ROLE": "Product role",
    "ACCESSORY_RELATION": "Accessory relation",
    "PACKAGING_QUANTITY": "Packaging / sales unit",
    "BUNDLE": "Bundle",
    "BRAND": "Brand",
    "REVISION_OR_SUFFIX": "Revision / suffix",
    "CONDITION": "Condition",
}

# The frozen conflict-class vocabulary (14 members — pinned).
CONFLICT_CLASS_DISPLAY = {
    "MPN_IDENTITY": "Part-number identity",
    "REVISION_OR_SUFFIX": "Revision / suffix",
    "BRAND": "Brand",
    "PRODUCT_FAMILY": "Product family",
    "GENERATION": "Generation",
    "CAPACITY": "Capacity",
    "INTERFACE": "Interface",
    "FORM_FACTOR": "Form factor",
    "PRODUCT_ROLE": "Product role",
    "ACCESSORY_RELATION": "Accessory relation",
    "PACKAGING_QUANTITY": "Packaging / sales unit",
    "BUNDLE": "Bundle",
    "CONDITION": "Condition",
    "OTHER_MATERIAL_CONFLICT": "Other material difference",
}

# The frozen deterministic substates (S2-A) — the bounded labels the
# summary and the rows use for the deterministic disposition (pinned).
DETERMINISTIC_STATE_DISPLAY = {
    "DETERMINISTIC_VERIFIED": "deterministic identity verified",
    "DETERMINISTIC_UNCERTAIN": (
        "deterministic identity not established (semantic-eligible)"
    ),
    "DETERMINISTIC_CONFLICT": (
        "deterministic identity conflict (no semantic evaluation "
        "required)"
    ),
    "DETERMINISTIC_UNEVALUABLE": "nothing evaluable for this source",
    "U1_TITLE_MPN": "the requested MPN appears in the listing title",
    "U2_SKU_ONLY": "only a SKU was published (no explicit MPN field)",
    "U3_PARTIAL_BOUNDARY": "partial part-number overlap",
    "U4_NO_MPN": "no usable MPN evidence; product title only",
    "U5_NEAR_MISS_MPN": "near-miss part number (bounded shape)",
    "V_EXACT": "exact part-number match",
    "V_NORMALIZED_EXACT": "normalized exact part-number match",
    "C1_INCOMPATIBLE_EXPLICIT_MPN": (
        "explicit part-number mismatch (outside the bounded near-miss "
        "shapes)"
    ),
    "E1_NO_TARGET_MPN": "the request carries no target MPN",
    "E2_NO_CANDIDATE_EVIDENCE": (
        "the listing publishes no candidate identifier or usable title"
    ),
}

# The frozen 3C rejection reasons (4 members — pinned).
REJECTION_REASON_DISPLAY = {
    "NO_REQUESTED_MPN": "the request carries no MPN to compare against",
    "NO_EXPLICIT_MPN_EVIDENCE": (
        "the listing publishes no explicit MPN evidence"
    ),
    "MPN_MISMATCH": (
        "the published MPN does not match the requested MPN"
    ),
    "PARTIAL_MPN_ONLY": "only a partial part-number overlap was published",
}

# The recorded evaluation states (3 members — pinned).
EVALUATION_STATE_DISPLAY = {
    "EVALUATED": "evaluated",
    "RUNTIME_FAILURE": (
        "evaluation failed at runtime (no semantic decision was recorded)"
    ),
    "NOT_EVALUATED": "recorded: no semantic call happened",
}

# The recorded model decisions (3 members — pinned).
DECISION_DISPLAY = {
    "MATCH": "possible same product (model proposal)",
    "NO_MATCH": "different product",
    "UNCERTAIN": "cannot be determined from the published evidence",
}

# The recorded confidence tiers (3 members — pinned).
CONFIDENCE_DISPLAY = {"HIGH": "high", "MEDIUM": "medium", "LOW": "low"}

# The ledger record verification outcomes (the surface's bounded states).
RECORD_STATE_DISPLAY = {
    "NONE": "no recorded evaluation evidence for this source",
    "VERIFIED_V2": "recorded and verified",
    "LEGACY_V1": (
        "recorded under the earlier semantic contract (shown without the "
        "current interpretation)"
    ),
    "UNSUPPORTED_CONTRACT": (
        "recorded under a semantic contract this report does not "
        "interpret"
    ),
    "UNVERIFIED": (
        "recorded evidence could not be verified (tampered, malformed, or "
        "not bound to this run) — shown without any decision"
    ),
}

# The review-admission dispositions (the surface's bounded states).
ADMISSION_DISPOSITION_DISPLAY = {
    "EVIDENCE_ONLY": (
        "recorded evidence only — this run's policy does not wire the "
        "semantic results to the review workflow"
    ),
    "NOT_ADMITTED": "not admitted to human review — {reason}",
    "ADMITTED_SAME_PRODUCT": (
        "admitted to human review as a same-product proposal"
    ),
    "ADMITTED_VARIANT_SUSPECTED": (
        "admitted to human review as a suspected-variant proposal"
    ),
    "EVIDENCE_UNAVAILABLE": (
        "admission evidence unavailable — could not be verified; no "
        "admission or refusal is claimed"
    ),
}

# The bounded refusal reasons of the frozen admission boundary (8
# members — pinned).
ADMISSION_REFUSAL_REASON_DISPLAY = {
    "NO_LEDGER_RECORD": (
        "no recorded semantic evaluation evidence at this binding"
    ),
    "LEDGER_PENDING": "the recorded evaluation is still pending",
    "RECORDED_NO_MATCH": "the recorded decision is a different product",
    "RECORDED_UNCERTAIN": (
        "the recorded decision could not determine the product"
    ),
    "RECORDED_RUNTIME_FAILURE": (
        "the recorded evaluation failed at runtime (no decision)"
    ),
    "GROUNDED_EVIDENCE_BAR_NOT_MET": (
        "the recorded match is not grounded in published product evidence"
    ),
    "AGREEMENT_NOT_GROUNDED_IN_PERSISTED_EVIDENCE": (
        "the recorded agreement is not traceable to a persisted evidence "
        "channel"
    ),
    "HARD_CONFLICT_POLICY": (
        "a hard identity conflict is recorded — a match can never be "
        "admitted on this evidence"
    ),
}

# The persisted human-review states (3 members — pinned).
REVIEW_STATE_DISPLAY = {
    "UNREVIEWED": "awaiting review",
    "CONFIRMED": "confirmed by the reviewer",
    "REJECTED": "rejected by the reviewer",
}

# The overall surface states (the bounded run-level claims — each is a
# persisted fact, never an inference).
SURFACE_STATE_DISPLAY = {
    "IN_PROGRESS": (
        "This run has not completed (persisted lifecycle state), so no "
        "recorded evaluation is displayed yet. A non-terminal research "
        "run does not by itself establish that semantic evaluation is "
        "currently running for it."
    ),
    "NO_PRICE_RESULT": (
        "The recorded semantic evaluation evidence could not be verified "
        "against this run's price result, so no evaluation is displayed. "
        "This is not a semantic decision of any kind."
    ),
    "NO_APPLICABLE_CANDIDATES": (
        "No candidate in this run required semantic evaluation: the "
        "deterministic identity rules resolved every source (verified "
        "match, explicit conflict, or unevaluable). Semantic evaluation "
        "applies only to candidates the deterministic rules leave "
        "unresolved; deterministic ineligibility establishes that "
        "evaluation was not required under the applicable rules — it "
        "does not establish that semantic execution never happened for "
        "this run."
    ),
    "EVIDENCE_UNAVAILABLE": (
        "Candidates were eligible for semantic evaluation, but no "
        "recorded evaluation evidence for them could be verified. "
        "Absence of evidence is displayed as such — it is not a semantic "
        "decision (never NO_MATCH or UNCERTAIN)."
    ),
    "COMPLETED": (
        "Semantic evaluation completed for the applicable candidates: "
        "every applicable candidate has a verified recorded model "
        "decision (the applicable population is fully accounted for)."
    ),
    "PARTIAL_COVERAGE": (
        "Recorded evaluation coverage is partial: at least one "
        "applicable candidate has a verified recorded outcome, but not "
        "all do. Candidates without verifiable recorded evidence are "
        "shown as such — absence of recorded evidence is not a semantic "
        "decision, and completeness is not claimed."
    ),
    "COMPLETED_WITH_FAILURES": (
        "Processing of the applicable candidates is complete: every "
        "applicable candidate has a verified recorded outcome, and at "
        "least one recorded outcome is a runtime failure or a recorded "
        "no-semantic-call. Those outcomes are not successful model "
        "decisions — they are counted separately below."
    ),
}

SURFACE_POLICY_DISPLAY = {
    "V1_FIRST": (
        "This run's persisted review policy is V1_FIRST: the recorded "
        "semantic V2 evidence below is display evidence only — it is not "
        "wired to the review workflow under this policy."
    ),
    "V2_PRIMARY": (
        "This run's persisted review policy is V2_PRIMARY: the recorded "
        "semantic evaluation below feeds the human-review proposals; a "
        "model MATCH is a proposal, never a verified identity."
    ),
    "UNVERIFIABLE": (
        "This run's persisted review policy is not interpretable by this "
        "report: no review authority of any kind is claimed."
    ),
}


def _dimension_label(dimension: str) -> str:
    return SEMANTIC_DIMENSION_DISPLAY.get(dimension, dimension)


def _format_attribute(dimension: str, detail: str) -> str:
    label = _dimension_label(dimension)
    if detail:
        return f"{label}: {detail}"
    return label


@dataclass(frozen=True)
class SemanticEvaluationRowDisplay:
    """One display-ready semantic evaluation row (the template's
    per-source entry). Carries only the surface's persisted, verified
    facts + the display labels — no authority, no actions beyond the
    existing review anchor."""
    assessment_index: int
    anchor_id: str
    product_title: "str | None"
    source_url: str
    source_link_state: str
    seller_name: "str | None"
    deterministic_label: str
    v2_eligible: bool
    record_state: str
    record_state_label: str
    record_verified: bool
    evaluation_state_label: "str | None"
    decision_label: "str | None"
    confidence_label: "str | None"
    reason_label: "str | None"
    reason_code: "str | None"
    matched_dimensions: "tuple[str, ...]"
    conflicting_dimensions: "tuple[str, ...]"
    missing_critical_attributes: "tuple[str, ...]"
    provider: "str | None"
    model: "str | None"
    prompt_version: "str | None"
    candidate_id: "str | None"
    review_state_label: "str | None"
    disposition_label: str


@dataclass(frozen=True)
class SemanticEvaluationSummaryDisplay:
    """The display-ready bounded Semantic Evaluation summary (Workstream
    B — F-UX-1). The counts are the surface's persisted-population
    reconciliation, verbatim: no counting happens here, and the separate
    review-candidate population is never counted as an evaluation."""
    overall_state: str
    overall_state_label: str
    policy: str
    policy_label: str
    eligible_candidate_count: int
    evaluated_count: int
    match_count: int
    no_match_count: int
    uncertain_count: int
    runtime_failure_count: int
    not_evaluated_record_count: int
    unverified_row_count: int
    legacy_v1_row_count: int
    unsupported_contract_row_count: int
    assessments_without_recorded_evidence: int
    review_candidate_count: int
    review_pending_count: int
    review_confirmed_count: int
    review_rejected_count: int
    verified_admission_count: int
    rows: "tuple[SemanticEvaluationRowDisplay, ...]"


def _deterministic_label(row) -> str:
    """The bounded deterministic-identity disposition label of one row.

    Sources (persisted facts only — the display re-derives nothing):
    * the verified record's RECORDED S2-A context (digest-verified),
      when one exists;
    * otherwise the persisted 3C assessment fields (decision /
      match type / rejection reason — the frozen V1 vocabulary).
    """
    state = row.deterministic_state
    substate = row.deterministic_substate
    substate_label = (
        DETERMINISTIC_STATE_DISPLAY.get(substate) if substate else None
    )
    if state == "DETERMINISTIC_VERIFIED":
        base = "deterministic identity verified"
        return f"{base} — {substate_label}" if substate_label else base
    if state == "DETERMINISTIC_UNCERTAIN":
        base = "deterministic identity not established (semantic-eligible)"
        return f"{base} — {substate_label}" if substate_label else base
    if state == "DETERMINISTIC_CONFLICT":
        base = "deterministic identity conflict — no semantic evaluation required"
        return f"{base}: {substate_label}" if substate_label else base
    if state == "DETERMINISTIC_UNEVALUABLE":
        base = "nothing evaluable for this source"
        return f"{base} — {substate_label}" if substate_label else base
    # No recorded S2-A context: the persisted 3C facts.
    if row.deterministic_rejection_reason is not None:
        reason = REJECTION_REASON_DISPLAY.get(
            row.deterministic_rejection_reason,
            row.deterministic_rejection_reason,
        )
        return f"deterministic identity rejected — {reason}"
    if row.deterministic_match_type is not None:
        return f"deterministic identity — match type {row.deterministic_match_type}"
    return "deterministic identity recorded (no further detail persisted)"


def _surface_state_label(surface) -> str:
    """The bounded run-level state label (the persisted fact, never an
    inference — SV2-F-FU2 F4: no historical execution claim without
    verified evidence).

    The NO_APPLICABLE_CANDIDATES state discloses, accurately, when
    unexpected or unverified ledger evidence exists for the run (the
    evidence could not be verified as applicable semantic evaluation
    evidence) — the base wording makes no execution claim at all:
    deterministic ineligibility establishes only that evaluation was
    not required under the applicable rules, and it does not establish
    that semantic execution never happened for this run."""
    label = SURFACE_STATE_DISPLAY.get(
        surface.overall_state, surface.overall_state
    )
    if surface.overall_state == "NO_APPLICABLE_CANDIDATES" and (
        surface.unverified_row_count
        + surface.legacy_v1_row_count
        + surface.unsupported_contract_row_count
    ) > 0:
        label += (
            " Recorded ledger evidence exists for this run, but it "
            "could not be verified as applicable semantic evaluation "
            "evidence; it is disclosed in the counts and rows below "
            "and carries no decision."
        )
    return label


def build_semantic_evaluation_presentation(surface) -> (
    SemanticEvaluationSummaryDisplay
):
    """Pure display translation of the trusted surface (no counting, no
    derivation, no I/O). Every vocabulary value is translated through the
    bounded maps above; an unknown value falls back to its own bounded
    machine label (never invented text, never hidden reasoning)."""
    row_displays = []
    for row in surface.rows:
        record_state = row.record_state
        verified = record_state == "VERIFIED_V2"
        if verified:
            disposition = row.admission_disposition
            refusal = row.admission_refusal_reason
            if disposition == "NOT_ADMITTED" and refusal is not None:
                # The refusal basis is the persisted-fact phrasing the
                # surface recorded (the display labels the persisted
                # record facts; the frozen boundary is the only
                # admission authority — never re-derived here).
                disposition_label = ADMISSION_DISPOSITION_DISPLAY[
                    "NOT_ADMITTED"
                ].format(reason=refusal)
            else:
                disposition_label = ADMISSION_DISPOSITION_DISPLAY.get(
                    disposition, disposition
                )
        elif record_state == "NONE":
            disposition_label = (
                "no recorded evaluation for this source — absence of "
                "recorded evidence is not a decision and carries no "
                "admission claim"
            )
        else:
            disposition_label = "recorded evidence unavailable — no " \
                                "admission or refusal is claimed"
        row_displays.append(
            SemanticEvaluationRowDisplay(
                assessment_index=row.assessment_index,
                anchor_id=f"semantic-row-{row.assessment_index}",
                product_title=row.product_title,
                source_url=row.source_url,
                source_link_state=source_link_state(row.source_url),
                seller_name=row.seller_name,
                deterministic_label=_deterministic_label(row),
                v2_eligible=row.v2_eligible,
                record_state=row.record_state,
                record_state_label=RECORD_STATE_DISPLAY.get(
                    record_state, record_state
                ),
                record_verified=verified,
                evaluation_state_label=(
                    EVALUATION_STATE_DISPLAY.get(
                        row.evaluation_state, row.evaluation_state
                    )
                    if row.evaluation_state is not None
                    else None
                ),
                decision_label=(
                    DECISION_DISPLAY.get(row.decision, row.decision)
                    if row.decision is not None
                    else None
                ),
                confidence_label=(
                    CONFIDENCE_DISPLAY.get(row.confidence, row.confidence)
                    if row.confidence is not None
                    else None
                ),
                reason_label=(
                    SEMANTIC_REASON_DISPLAY.get(
                        row.reason_code, row.reason_code
                    )
                    if row.reason_code is not None
                    else None
                ),
                reason_code=row.reason_code,
                matched_dimensions=tuple(
                    _format_attribute(d, detail)
                    for d, detail in row.matched_attributes
                ),
                conflicting_dimensions=tuple(
                    _format_attribute(d, detail)
                    for d, detail in row.conflicting_attributes
                ),
                missing_critical_attributes=tuple(
                    _dimension_label(d)
                    for d in row.missing_critical_attributes
                ),
                provider=row.actual_provider,
                model=row.actual_model,
                prompt_version=row.prompt_version,
                candidate_id=row.candidate_id,
                review_state_label=(
                    REVIEW_STATE_DISPLAY.get(
                        row.review_state, row.review_state
                    )
                    if row.review_state is not None
                    else None
                ),
                disposition_label=disposition_label,
            )
        )
    return SemanticEvaluationSummaryDisplay(
        overall_state=surface.overall_state,
        overall_state_label=_surface_state_label(surface),
        policy=surface.policy,
        policy_label=SURFACE_POLICY_DISPLAY.get(
            surface.policy, surface.policy
        ),
        eligible_candidate_count=surface.eligible_candidate_count,
        evaluated_count=surface.evaluated_count,
        match_count=surface.match_count,
        no_match_count=surface.no_match_count,
        uncertain_count=surface.uncertain_count,
        runtime_failure_count=surface.runtime_failure_count,
        not_evaluated_record_count=surface.not_evaluated_record_count,
        unverified_row_count=surface.unverified_row_count,
        legacy_v1_row_count=surface.legacy_v1_row_count,
        unsupported_contract_row_count=surface.unsupported_contract_row_count,
        assessments_without_recorded_evidence=(
            surface.assessments_without_recorded_evidence
        ),
        review_candidate_count=surface.review_candidate_count,
        review_pending_count=surface.review_pending_count,
        review_confirmed_count=surface.review_confirmed_count,
        review_rejected_count=surface.review_rejected_count,
        verified_admission_count=surface.verified_admission_count,
        rows=tuple(row_displays),
    )
