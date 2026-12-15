"""Compact quote summary browser presentation (PRODUCT-INTEL.4D-C).

Pure display-only module. Consumes a ``CompactQuoteProjection`` (already
produced server-side by either the frozen 4D-C-A authorized replay or the
public-only denied-branch replay) plus the provenance-validated
``PriceAggregationResult``, and produces display-only rows for the Django
template.

This module MUST NOT:
* establish research authority
* call providers
* read the database
* execute research
* import execution, runs, or providers

The security branch (authorized vs denied) has ALREADY happened in the
view before this module is called: a denied projection contains no vendor
rows at all, and this module never adds them back. It merely formats the
rows it is given.

Display rules:
* Vendor rows: append ``" (Vendor API)"`` to the frozen source label when
  it does not already end with it (never double-suffixed). Vendor rows
  NEVER receive a source URL.
* Public rows: display hostname with leading ``www.`` stripped; the full
  SAFE source URL — taken from the paired frozen 4A bucket-member
  assessment — remains the link target.
* Auto-included AI rows: public-listing display rules apply only after the
  replay has authorized them from persisted candidate state. This module
  associates safe links/actions but cannot create AI quote authority.
* Human-confirmed rows (PROD-FIX1): public-listing display rules apply
  (www.-stripped hostname; SAFE persisted-assessment URL as link target);
  the "Human Confirmed" provenance note passes through verbatim from the
  frozen row. They are identity-authority overlays on public evidence —
  never vendor data, never a re-derivation of price/condition.
* Public quote-only rows use the same safe public-link rules, but may
  reconcile only to frozen 4A UNKNOWN_CONDITION exclusions. They remain
  excluded from market arithmetic.
* Public row URL association is mechanically reconciled with the frozen
  4A bucket assessments in deterministic iteration order (bucket by
  bucket, assessment by assessment — the same order the frozen
  ``project_public_rows`` projects in). Any mapping mismatch fails closed
  by withholding the link; nothing is ever guessed.
* URL safety reuses ``presentation._is_safe_href_url`` (no duplication).
* Price / USD Equivalent / Inventory / Brand New are the strings
  already produced by the frozen ``CompactQuoteRow``; nothing is
  recomputed here and no price authority is re-derived in the template.
* The frozen row ``note`` passes through unchanged, with ONE bounded
  presentation-only addition (PRODUCT-INTEL.PILOT-VALUE-PRICE-QUALITY-B1):
  when the row's own source-published price (the frozen normalized
  ``price_amount`` Decimal) is exactly zero, a neutral verification
  note is appended: ``Source-published price: <the row's own published
  price string> — Verify price and purchasing availability with the
  supplier.`` A published zero is the source's own value
  (SOURCE_PUBLISHED_PRICE); the note does not classify it as a
  placeholder, an error, or a free product, claims no supplier
  availability, and changes no price, eligibility, bucket, snapshot,
  or API semantics. It only tells the purchasing user which published
  value to verify with the supplier (PROCUREMENT_ACTIONABILITY is the
  supplier's to confirm, never the report's to assert).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

if TYPE_CHECKING:
    from product_intelligence.research.compact_quote import (
        CompactQuoteProjection,
        CompactQuoteRow,
    )

# NOTE: this module deliberately does NOT import
# product_intelligence.research.aggregation (frozen boundary:
# tests/research/test_price_aggregation_boundaries.py permits only
# views/presentation/__init__ to do so). The provenance-validated
# PriceAggregationResult is consumed structurally (Any) — the module
# only reads its buckets/assessments for URL reconciliation.

# Reuse the authoritative URL safety helper from the existing presentation
# module — never duplicate it.
from .presentation import (
    SOURCE_LINK_STATE_SAFE,
    _is_safe_href_url,  # noqa: F401  (pinned reused helper; kept for the guard)
    source_link_state,
)


def _is_linkable_source_url(source_url: "str | None") -> bool:
    """SV2-F (F-UX-3): a source URL is a link target only when it passes
    the existing safe-URL rule AND is not a recorded placeholder.

    Reuses ``presentation.source_link_state`` (which wraps the pinned
    ``_is_safe_href_url`` — no new safety logic). A placeholder / unsafe /
    missing URL is deliberately not recorded, so the display row renders
    the source as plain text and the raw string never becomes an href.
    """
    return source_link_state(source_url) == SOURCE_LINK_STATE_SAFE


# ---------------------------------------------------------------------------
# Vendor source display
# ---------------------------------------------------------------------------

_VENDOR_API_SUFFIX = " (Vendor API)"


def _vendor_source_display(label: str) -> str:
    """Append " (Vendor API)" to a frozen vendor source label.

    The frozen 4D-C-A CompactQuoteRow source label may already carry the
    suffix (e.g. "Synnex EU (Vendor API)"). It is appended at most once —
    never duplicated.
    """
    if label.endswith(_VENDOR_API_SUFFIX):
        return label
    return label + _VENDOR_API_SUFFIX


# ---------------------------------------------------------------------------
# Public source display
# ---------------------------------------------------------------------------


def _public_source_display(label: str) -> str:
    """Display a public source hostname, stripping a leading ``www.``."""
    if label.startswith("www."):
        return label[len("www."):]
    return label


def _expected_public_source_from_url(url: "str | None") -> str:
    """Mirror the frozen 4D-C-A public-row source derivation.

    The frozen ``project_public_rows`` derives a public row's source from
    the paired assessment's observation URL hostname:
    ``urlparse(url).hostname or parsed.netloc or "Unknown Source"``,
    stripped, falling back to "Unknown Source" on blank or unparseable
    input. This helper re-derives the same value for mechanical
    reconciliation only — it establishes no authority.
    """
    if not url:
        return "Unknown Source"
    try:
        parsed = urlparse(url)
        source = parsed.hostname or parsed.netloc or "Unknown Source"
    except ValueError:
        return "Unknown Source"
    return source.strip() if source.strip() else "Unknown Source"


def _ordered_bucket_assessments(price_result: Any) -> list[Any]:
    """Deterministic frozen 4A bucket membership iteration order.

    Exactly the order the frozen ``project_public_rows`` projects in:
    bucket by bucket, assessment by assessment.
    """
    ordered: list[Any] = []
    for bucket in price_result.buckets:
        for assessment in bucket.assessments:
            ordered.append(assessment)
    return ordered


def _ordered_condition_unknown_assessments(price_result: Any) -> list[Any]:
    """Return frozen 4A UNKNOWN_CONDITION exclusions in persisted order."""
    ordered: list[Any] = []
    for exclusion in price_result.exclusions:
        reason = getattr(exclusion.reason, "value", exclusion.reason)
        if reason == "UNKNOWN_CONDITION":
            ordered.append(exclusion.assessment)
    return ordered


def _enum_value(value: Any) -> Any:
    """Return an enum's value without requiring an aggregation import."""
    return getattr(value, "value", value)


def _condition_display(assessment: Any | None) -> str:
    """Business-facing condition label from persisted normalized evidence."""
    if assessment is None:
        return "Evidence unavailable"
    condition = _enum_value(assessment.normalized_listing.condition)
    return {
        "NEW": "New",
        "USED": "Used",
        "REFURBISHED": "Refurbished",
        "DAMAGED": "Damaged",
        "UNKNOWN": "Not stated",
    }.get(condition, "Not stated")


def _deterministic_match_display(assessment: Any | None) -> str:
    """Compact business label; detailed provenance remains in the audit."""
    if assessment is None:
        return "Evidence unavailable"
    match_type = _enum_value(assessment.match_type)
    if match_type in ("EXACT", "NORMALIZED_EXACT"):
        return "Exact MPN"
    return "Deterministic match"


def _format_currency_amount(amount: Decimal, currency: str) -> str:
    """Display one already-authoritative amount without changing its value."""
    symbols = {
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "JPY": "¥",
        "CAD": "C$",
        "AUD": "A$",
        "CNY": "¥",
    }
    code = currency.upper()
    symbol = symbols.get(code)
    rendered = f"{amount:,.2f}"
    if symbol is not None:
        return f"{symbol}{rendered} {code}"
    return f"{code} {rendered}"


def _format_usd_amount(amount: Decimal) -> str:
    return _format_currency_amount(amount, "USD")


# ---------------------------------------------------------------------------
# Source-published zero-price note (presentation only — B1)
# ---------------------------------------------------------------------------

_ZERO_PRICE_NOTE_SUFFIX = (
    " — Verify price and purchasing availability with the supplier."
)


def _zero_price_note(price_original: str) -> str:
    """The bounded neutral note for one source-published zero price.

    ``price_original`` is the frozen row's own published-price string, so
    the exact published amount and currency are preserved in the note.
    The wording is deliberately non-authoritative: a published zero is not
    called a placeholder, an error, or a free product, and supplier
    availability is neither claimed nor denied.
    """
    return f"Source-published price: {price_original}{_ZERO_PRICE_NOTE_SUFFIX}"


def _append_zero_price_note(
    note: "str | None", row: "CompactQuoteRow"
) -> "str | None":
    """Append the zero-price verification note to one row's display note.

    Applies ONLY when the frozen row's own source-published price
    (``price_amount``, the exact normalized Decimal the row carries) is
    exactly zero. An existing bounded note is preserved verbatim; the
    zero note is appended with the same ``"; "`` join the frozen row
    builders use (e.g. ``"Limited; Source-published price: ..."``).
    Nothing about the row's price, currency, condition, availability,
    or authority is touched.
    """
    if row.price_amount != 0:
        return note
    zero_note = _zero_price_note(row.price_original)
    return f"{note}; {zero_note}" if note else zero_note


# ---------------------------------------------------------------------------
# Display data structures
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CompactQuoteRowDisplay:
    """One display-only row for the compact quote summary table.

    Attributes:
        source_display: Display source text (vendor label or public
            hostname without leading "www.").
        source_url: Full safe source URL link target for public rows.
            Always None for vendor rows and for public rows whose link
            failed closed.
        source_url_safe: True only when source_url passed the existing
            URL safety helper.
        price: Original price string from the frozen CompactQuoteRow.
        usd_equivalent: USD-equivalent string from the frozen row
            ("Unavailable" when no persisted FX conversion exists).
        inventory: Display inventory label from the frozen row.
        brand_new: Display brand-new label from the frozen row.
        note: Bounded display note; None renders blank. The frozen row
            note passes through unchanged; for a source-published zero
            price the bounded neutral verification note is appended
            (presentation only — no price authority is re-derived).
    """

    source_display: str
    source_url: "str | None"
    source_url_safe: bool
    source_type: str
    price: str
    usd_equivalent: str
    usd_equivalent_amount: "Decimal | None"
    inventory: str
    condition: str
    match_evidence: str
    market_use: str
    brand_new: str
    note: "str | None"
    review_candidate_id: "str | None"
    review_state: "str | None"
    working_quote_disposition: "str | None"


@dataclass(frozen=True)
class CompactQuotePresentation:
    """Complete display-only presentation of one CompactQuoteProjection.

    Rows are preserved in the exact order produced by the server-side
    replay. The denied path is vendor-free but may contain persisted
    public, quote-only, and bounded AI-assisted rows. No row is added,
    removed, reordered, or re-derived here.
    """

    rows: tuple[CompactQuoteRowDisplay, ...]
    quotes_found: int
    in_stock_count: int
    lowest_in_stock_price: "str | None"
    lowest_in_stock_source: "str | None"
    quote_span_low: "str | None"
    quote_span_high: "str | None"
    public_market_count: int
    public_market_currency: "str | None"
    public_market_low: "str | None"
    public_market_high: "str | None"
    public_market_median: "str | None"
    public_market_median_note: "str | None"


# ---------------------------------------------------------------------------
# Presentation builder
# ---------------------------------------------------------------------------


def build_compact_quote_presentation(
    *,
    projection: Any,
    price_result: Any,
    confirmed_assessment_indices: "frozenset[int] | None" = None,
    review_candidate_presentations: "list[Any] | None" = None,
) -> CompactQuotePresentation:
    """Build display-only rows from a CompactQuoteProjection.

    Parameters
    ----------
    projection
        A ``CompactQuoteProjection`` produced by the server-side replay
        (authorized full replay or public-only denied-branch replay).
    price_result
        The provenance-validated ``PriceAggregationResult`` (typed as
        Any to respect the frozen web-aggregation import boundary)
        used to associate public projected rows with their exact frozen
        4A bucket-member assessments (and therefore their source URLs).
    confirmed_assessment_indices
        (PROD-FIX1) The run-scoped, binding-validated indices of
        human-CONFIRMED semantic candidates, in the same deterministic
        form the projection used. Used ONLY to mechanically reconcile
        HUMAN_CONFIRMED rows with their persisted assessments for source
        link targets. Any mismatch fails closed (link withheld; nothing
        is guessed).

    Returns
    -------
    CompactQuotePresentation
        Immutable display-only rows for the template.
    """
    candidate_presentations = review_candidate_presentations or []
    candidate_by_index = {
        c.assessment_index: c
        for c in candidate_presentations
        if c.binding_valid
    }

    # Reconcile public rows with the frozen 4A bucket membership in
    # deterministic iteration order. FAIL CLOSED on any mismatch: a
    # public row that cannot be mechanically reconciled simply loses its
    # source link — a URL is never guessed.
    public_rows = [
        row for row in projection.rows if row.source_type == "PUBLIC_LISTING"
    ]
    bucket_assessments = _ordered_bucket_assessments(price_result)

    links: dict[int, tuple["str | None", bool]] = {}
    public_assessment_by_row: dict[int, Any] = {}
    if len(public_rows) == len(bucket_assessments):
        for row, assessment in zip(public_rows, bucket_assessments):
            normalized_listing = assessment.normalized_listing
            observation = normalized_listing.observation
            source_url = (
                observation.source_url if observation is not None else None
            )
            if _expected_public_source_from_url(source_url) != row.source:
                # Mapping mismatch — withhold the link, do not guess.
                continue
            public_assessment_by_row[id(row)] = assessment
            if _is_linkable_source_url(source_url):
                links[id(row)] = (source_url, True)
            # Unsafe/missing URLs are deliberately NOT recorded: the
            # display row then renders the source as plain text and the
            # raw unsafe string never enters the template context.

    # Quote-only public rows may receive a source link only when they
    # mechanically reconcile with the exact persisted UNKNOWN_CONDITION
    # exclusions that authorized those rows.
    quote_only_rows = [
        row for row in projection.rows if row.source_type == "PUBLIC_QUOTE_ONLY"
    ]
    quote_only_assessments = _ordered_condition_unknown_assessments(price_result)
    quote_only_links: dict[int, tuple["str | None", bool]] = {}
    quote_only_assessment_by_row: dict[int, Any] = {}
    if len(quote_only_rows) == len(quote_only_assessments):
        for row, assessment in zip(quote_only_rows, quote_only_assessments):
            normalized_listing = assessment.normalized_listing
            observation = normalized_listing.observation
            source_url = (
                observation.source_url if observation is not None else None
            )
            if _expected_public_source_from_url(source_url) != row.source:
                continue
            quote_only_assessment_by_row[id(row)] = assessment
            if _is_linkable_source_url(source_url):
                quote_only_links[id(row)] = (source_url, True)

    # Reconcile human-confirmed rows with persisted assessments and the
    # corresponding binding-valid candidate presentation.
    human_rows = [
        row for row in projection.rows if row.source_type == "HUMAN_CONFIRMED"
    ]
    human_links: dict[int, tuple["str | None", bool]] = {}
    human_assessment_by_row: dict[int, Any] = {}
    human_candidate_by_row: dict[int, Any] = {}
    expected_human_pairs: list[tuple[int, Any]] = []
    if confirmed_assessment_indices:
        assessments = price_result.assessments
        for idx in sorted(confirmed_assessment_indices):
            if 0 <= idx < len(assessments):
                norm = assessments[idx].normalized_listing
                if norm.price_amount is not None and norm.currency_code is not None:
                    expected_human_pairs.append((idx, assessments[idx]))
    if len(expected_human_pairs) == len(human_rows):
        for row, (idx, assessment) in zip(human_rows, expected_human_pairs):
            observation = assessment.normalized_listing.observation
            source_url = observation.source_url if observation is not None else None
            if _expected_public_source_from_url(source_url) != row.source:
                continue
            human_assessment_by_row[id(row)] = assessment
            candidate = candidate_by_index.get(idx)
            if candidate is not None and candidate.working_quote_disposition == "CONFIRMED":
                human_candidate_by_row[id(row)] = candidate
            if _is_linkable_source_url(source_url):
                human_links[id(row)] = (source_url, True)

    # Reconcile auto-included unreviewed AI rows. Replay already established
    # their run-scoped authority; this layer only attaches display actions.
    ai_unreviewed_rows = [
        row for row in projection.rows
        if row.source_type == "AI_ASSISTED_UNVERIFIED"
    ]
    expected_ai_candidates = sorted(
        (
            c for c in candidate_presentations
            if c.binding_valid
            and c.working_quote_disposition == "AUTO_INCLUDE_UNVERIFIED"
            and c.normalized_price is not None
            and c.currency_code is not None
        ),
        key=lambda c: c.assessment_index,
    )
    ai_links: dict[int, tuple["str | None", bool]] = {}
    ai_assessment_by_row: dict[int, Any] = {}
    ai_candidate_by_row: dict[int, Any] = {}
    if len(expected_ai_candidates) == len(ai_unreviewed_rows):
        for row, candidate in zip(ai_unreviewed_rows, expected_ai_candidates):
            idx = candidate.assessment_index
            if not (0 <= idx < len(price_result.assessments)):
                continue
            assessment = price_result.assessments[idx]
            observation = assessment.normalized_listing.observation
            source_url = observation.source_url if observation is not None else None
            if _expected_public_source_from_url(source_url) != row.source:
                continue
            ai_assessment_by_row[id(row)] = assessment
            ai_candidate_by_row[id(row)] = candidate
            if _is_linkable_source_url(source_url):
                ai_links[id(row)] = (source_url, True)

    rows: list[CompactQuoteRowDisplay] = []
    for row in projection.rows:
        review_candidate_id: "str | None" = None
        review_state: "str | None" = None
        working_quote_disposition: "str | None" = None

        if row.source_type == "VENDOR_API":
            # Vendor rows never receive a public source URL.
            source_display = _vendor_source_display(row.source)
            source_url: "str | None" = None
            source_url_safe = False
            condition = "New"
            match_evidence = "Vendor API"
            market_use = "Quote only — Vendor supplemental"
        elif row.source_type == "PUBLIC_QUOTE_ONLY":
            source_display = _public_source_display(row.source)
            link = quote_only_links.get(id(row))
            if link is not None:
                source_url, source_url_safe = link
            else:
                source_url, source_url_safe = None, False
            assessment = quote_only_assessment_by_row.get(id(row))
            condition = "Not stated"
            match_evidence = _deterministic_match_display(assessment)
            market_use = "Quote only — condition not stated"
        elif row.source_type == "AI_ASSISTED_UNVERIFIED":
            source_display = _public_source_display(row.source)
            link = ai_links.get(id(row))
            if link is not None:
                source_url, source_url_safe = link
            else:
                source_url, source_url_safe = None, False
            assessment = ai_assessment_by_row.get(id(row))
            candidate = ai_candidate_by_row.get(id(row))
            condition = _condition_display(assessment)
            match_evidence = "AI High — Not human verified"
            market_use = "Quote only — AI-assisted"
            if candidate is not None:
                review_candidate_id = candidate.candidate_id
                review_state = candidate.review_state
                working_quote_disposition = candidate.working_quote_disposition
        elif row.source_type == "HUMAN_CONFIRMED":
            # Human-confirmed rows are public-listing evidence: the
            # www.-stripped hostname display applies, and the link target
            # (when mechanically reconciled and safe) is the persisted
            # assessment's source URL.
            source_display = _public_source_display(row.source)
            link = human_links.get(id(row))
            if link is not None:
                source_url, source_url_safe = link
            else:
                source_url, source_url_safe = None, False
            assessment = human_assessment_by_row.get(id(row))
            condition = _condition_display(assessment)
            candidate = human_candidate_by_row.get(id(row))
            if candidate is not None:
                confidence = (candidate.semantic_confidence or "").title()
                match_evidence = (
                    f"AI {confidence} — Human confirmed"
                    if confidence
                    else "AI-assisted — Human confirmed"
                )
                review_candidate_id = candidate.candidate_id
                review_state = candidate.review_state
                working_quote_disposition = candidate.working_quote_disposition
            else:
                match_evidence = "AI-assisted — Human confirmed"
            market_use = "Quote only — AI-assisted"
        else:
            source_display = _public_source_display(row.source)
            link = links.get(id(row))
            if link is not None:
                source_url, source_url_safe = link
            else:
                source_url, source_url_safe = None, False
            assessment = public_assessment_by_row.get(id(row))
            condition = _condition_display(assessment)
            match_evidence = _deterministic_match_display(assessment)
            market_use = "Included in public market"

        rows.append(
            CompactQuoteRowDisplay(
                source_display=source_display,
                source_url=source_url,
                source_url_safe=source_url_safe,
                source_type=row.source_type,
                price=row.price_original,
                usd_equivalent=row.usd_equivalent,
                usd_equivalent_amount=row.usd_equivalent_amount,
                inventory=row.inventory,
                condition=condition,
                match_evidence=match_evidence,
                market_use=market_use,
                brand_new=row.brand_new,
                note=_append_zero_price_note(row.note, row),
                review_candidate_id=review_candidate_id,
                review_state=review_state,
                working_quote_disposition=working_quote_disposition,
            )
        )

    # Business summary over the rows already authorized by replay. Quote
    # span/lowest-in-stock use persisted USD equivalents only; they are
    # explicitly quote metrics, not canonical market statistics.
    quote_pairs = list(zip(projection.rows, rows))
    in_stock_pairs = [
        (raw, display)
        for raw, display in quote_pairs
        if raw.inventory == "In Stock"
    ]
    in_stock_count = len(in_stock_pairs)
    priced_in_stock = [
        (raw, display)
        for raw, display in in_stock_pairs
        if raw.usd_equivalent_amount is not None
    ]
    if priced_in_stock:
        lowest_raw, lowest_display = min(
            priced_in_stock,
            key=lambda pair: pair[0].usd_equivalent_amount,
        )
        lowest_in_stock_price = _format_usd_amount(
            lowest_raw.usd_equivalent_amount
        )
        lowest_in_stock_source = lowest_display.source_display
    else:
        lowest_in_stock_price = None
        lowest_in_stock_source = None

    usd_amounts = [
        raw.usd_equivalent_amount
        for raw in projection.rows
        if raw.usd_equivalent_amount is not None
    ]
    if usd_amounts:
        quote_span_low = _format_usd_amount(min(usd_amounts))
        quote_span_high = _format_usd_amount(max(usd_amounts))
    else:
        quote_span_low = None
        quote_span_high = None

    # Primary market summary stays on frozen 4A authority. Only NEW
    # bucket(s) are candidates. We never merge non-comparable currencies.
    new_buckets = [
        bucket
        for bucket in price_result.buckets
        if _enum_value(bucket.condition) == "NEW"
    ]
    public_market_count = sum(bucket.count for bucket in new_buckets)
    public_market_currency = None
    public_market_low = None
    public_market_high = None
    public_market_median = None
    public_market_median_note = None

    if len(new_buckets) == 1:
        bucket = new_buckets[0]
        public_market_currency = bucket.currency_code
        public_market_low = _format_currency_amount(
            bucket.low, bucket.currency_code
        )
        public_market_high = _format_currency_amount(
            bucket.high, bucket.currency_code
        )
        if bucket.count >= 3:
            public_market_median = _format_currency_amount(
                bucket.median, bucket.currency_code
            )
        else:
            public_market_median_note = (
                "Not shown — fewer than 3 comparable NEW listings."
            )
    elif len(new_buckets) > 1:
        public_market_median_note = (
            "Not combined — multiple non-comparable currency groups. "
            "See Advanced Evidence & Audit."
        )
    else:
        # No strict comparable market exists. Do not render a "Median"
        # label at all: UNKNOWN / zero-bucket results have no aggregate
        # median authority. The zero comparable-listing count already
        # communicates the absence of a strict public market group.
        public_market_median_note = None

    return CompactQuotePresentation(
        rows=tuple(rows),
        quotes_found=len(rows),
        in_stock_count=in_stock_count,
        lowest_in_stock_price=lowest_in_stock_price,
        lowest_in_stock_source=lowest_in_stock_source,
        quote_span_low=quote_span_low,
        quote_span_high=quote_span_high,
        public_market_count=public_market_count,
        public_market_currency=public_market_currency,
        public_market_low=public_market_low,
        public_market_high=public_market_high,
        public_market_median=public_market_median,
        public_market_median_note=public_market_median_note,
    )
