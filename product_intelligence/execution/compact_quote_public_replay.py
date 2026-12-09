"""Public-only historical compact quote replay (PRODUCT-INTEL.4D-C, FU2).

Bounded execution/read-side service for the DENIED branch of the 4D-C
compact quote summary browser rendering.

The 4D-C security decision occurs in the web view BEFORE any vendor
supplemental artifact is read, decoded, or projected. This module is the
denied branch: it produces a ``CompactQuoteProjection`` containing NO
vendor rows — only rows derived from persisted public evidence and FX,
including frozen-4A market rows, explicit UNKNOWN_CONDITION quote-only
rows, bounded run-scoped UNREVIEWED AI Working Quote rows, and
(PROD-FIX1) run-scoped human-CONFIRMED semantic rows.

FU2 authority ownership (PROD-FIX1 final review blocker): the public
replay now OWNS its price/currency/condition evidence authority exactly
like the authorized replay. It loads the run's own persisted
``PriceIntelligenceSnapshot`` and decodes it through the canonical
price-result codec. A caller-supplied price aggregation result is NO
LONGER part of this API: a same-request cross-run result (identical
source URL / title / MPN field / SKU / evidence source, different
persisted price) can never substitute for the persisted snapshot, and a
bare caller integer can never mint HUMAN_CONFIRMED authority.
Confirmation establishes identity authority only over the persisted
evidence belonging to THAT SAME run.

What this module does:
* verify ``run`` is a real ``ResearchRun`` (programming contract)
* load ``PriceIntelligenceSnapshot.objects.get(run=run)`` — the
  authority source for this replay (missing artifact fails closed)
* decode it through the canonical price-result codec (malformed
  artifact / unsupported schema version fails closed)
* verify the decoded request is bound to this run
  (``decoded.request == run.to_research_request()``; a
  request-provenance-corrupt snapshot fails closed)
* read the persisted ``ResearchFxSnapshot`` (optional) and decode it
  through the frozen V1 FX codec
* project public market rows through the frozen ``project_public_rows``
* project UNKNOWN_CONDITION exclusions through the bounded quote-only path
* derive bounded UNREVIEWED AI Working Quote rows from persisted state
  using the same run-scoped binding plus the pure confidence-tier policy
* derive the human-confirmed selection from persisted state via the
  shared ``derive_human_confirmed_assessment_indices`` and project it
  through ``project_human_confirmed_rows``
* perform ZERO live provider/network/semantic work

What this module does NOT do (binding):
* read ``ResearchSupplementSnapshot``
* import or call the commercial supplement codec
  (``decode_research_supplement_result``)
* call Vendor API providers, SearchProvider, PageFetcher, the semantic
  runtime, or the ECB live provider
* render HTML or any browser-visible format
* change Machine Price, Reviewed Price, or any authority

The authorized and denied replay paths share the same bounded
UNKNOWN_CONDITION quote-only policy. Neither path changes frozen 4A
aggregation or reads live evidence for this projection.
"""

from __future__ import annotations

from dataclasses import dataclass

from product_intelligence.research.compact_quote import (
    CompactQuoteProjection,
    CompactQuoteProjectionError,
    project_ai_assisted_unreviewed_rows,
    project_condition_unknown_quote_rows,
    project_human_confirmed_rows,
    project_public_rows,
)
from product_intelligence.research.fx_codec import (
    FxObservationSnapshot,
    decode_fx_observation,
)
from product_intelligence.research.price_result_codec import (
    decode_price_aggregation_result,
)
from product_intelligence.research.semantic_v2_price_authority import (
    V2VariantOffer,
    project_human_confirmed_rows_v2,
)
from product_intelligence.runs.models import (
    PriceIntelligenceSnapshot,
    ResearchFxSnapshot,
    ResearchRun,
)

# FU1: the human-confirmation authority derivation is shared with the
# authorized-path replay (ONE code path proves the persisted CONFIRMED
# candidates; the two DENIED/ALLOWED branches must not diverge).
# SV2-B2-B: the version-first dispatch helpers + the trusted V2
# partition service (the V2_PRIMARY path never reaches the shared
# legacy derivation — N3; the denied branch stays vendor-free: the
# partition reads the run's own public price snapshot and persisted
# review state only, and never the vendor supplement).
from product_intelligence.execution.compact_quote_replay import (
    REVIEW_ENGINE_POLICY_V1_FIRST,
    _persisted_policy_or_refuse,
    derive_ai_working_quote_unreviewed_indices,
    derive_human_confirmed_assessment_indices,
)
from product_intelligence.runs import (
    derive_v2_review_price_partitions,
)


@dataclass(frozen=True)
class PublicCompactQuoteReplayResult:
    """The result of a public-only compact quote replay.

    Attributes:
        projection: CompactQuoteProjection containing public market rows,
            UNKNOWN_CONDITION quote-only rows, and (PROD-FIX1)
            human-confirmed rows — zero vendor rows.
        fx_snapshot: Decoded persisted FX observation snapshot, or None
            when no FX evidence is persisted for this run.
        run: The ResearchRun this replay is for.
    """

    projection: CompactQuoteProjection
    fx_snapshot: FxObservationSnapshot | None
    run: ResearchRun
    # SV2-B2-B: the separate bounded suspected-variant offers of a
    # V2_PRIMARY run (display evidence only — public listing facts of
    # this run's own persisted snapshot; never vendor data, never a
    # quote row, never same-product arithmetic; empty for V1_FIRST
    # runs). Additive field — the frozen fields above are unchanged.
    variant_offers: tuple[V2VariantOffer, ...] = ()


def replay_public_compact_quote_projection(
    *,
    run: ResearchRun,
) -> PublicCompactQuoteReplayResult:
    """Build a vendor-free compact quote projection from persisted artifacts.

    This is the approved server-side replay entry point for the DENIED
    branch of the 4D-C compact quote summary. It does NOT render HTML.

    Authority rules:
    * Price authority source (FU2): ONLY this run's own persisted
      ``PriceIntelligenceSnapshot``, loaded here and decoded through the
      canonical price-result codec. No parameter of this function accepts
      a price aggregation result — a caller-supplied same-request result
      (even one whose identity/provenance fields match exactly) can never
      substitute for the persisted snapshot, so historical reports stay
      immutable and run-scoped.
    * Request provenance: the decoded persisted result must satisfy
      ``decoded.request == run.to_research_request()`` or the replay
      fails closed (``CompactQuoteProjectionError``).
    * Public market rows: only from frozen 4A bucket membership of the
      decoded persisted result, via the frozen ``project_public_rows``.
    * Public quote-only rows: only from exact frozen 4A
      ``UNKNOWN_CONDITION`` exclusions; display evidence, not market-price
      authority.
    * Unreviewed AI Working Quote rows: only run-scoped, binding-valid
      UNREVIEWED candidates passing the bounded HIGH/exact-SKU/no-conflict
      policy. They never become strict public market authority.
    * Human-confirmed rows (PROD-FIX1, FU1 authority ownership): derived
      EXCLUSIVELY from persisted state by the shared
      ``derive_human_confirmed_assessment_indices`` — a CONFIRMED run-scoped
      candidate whose full candidate-to-assessment binding is still valid
      against the persisted assessments of THIS run. Human confirmation is
      identity authority only; the frozen Machine Price snapshot is never
      altered. These rows are public-listing evidence — never vendor data.
    * FX: from persisted ``ResearchFxSnapshot`` only (never live).
    * Vendor supplemental data: NEVER read in this path. Authorization
      happens before sensitive commercial artifact access; this service is
      unreachable from any code path that reads vendor artifacts.

    Parameters
    ----------
    run : ResearchRun
        The persisted research run (already loaded by the caller). The
        run's own persisted price snapshot is the authority source.

    Returns
    -------
    PublicCompactQuoteReplayResult
        Public-only projection plus the decoded persisted FX evidence.

    Raises
    ------
    TypeError
        If ``run`` is not a ResearchRun (programming error; propagates).
    PriceIntelligenceSnapshot.DoesNotExist
        If the run has no persisted price snapshot (fail closed — the
        existing persisted-artifact behavior of the authorized replay;
        the web view maps this to "summary unavailable", never to a
        partial or borrowed summary).
    PriceResultCodecError
        If the persisted price artifact is malformed or its schema
        version is unsupported (fail closed — no partial summary).
    CompactQuoteProjectionError
        If the decoded persisted price result is not bound to this run
        (request-provenance mismatch), or the frozen public projection
        fails (fail closed — no partial summary).
    FxCodecError
        If the persisted FX artifact is malformed (fail closed — mirrors
        the frozen authorized replay; no partial summary).
    """
    # Programming-contract check: the run must be the real ORM object.
    # A wrong type is a programming defect and must propagate, not be
    # converted into an "unavailable" summary.
    if not isinstance(run, ResearchRun):
        raise TypeError(
            f"run must be a ResearchRun, got {type(run).__name__!r}"
        )

    # FU2 authority ownership: the price/currency/condition evidence must
    # be the persisted PriceIntelligenceSnapshot belonging to THIS run.
    # The snapshot is loaded and decoded HERE — no caller can supply a
    # same-request result from another run in its place. A missing
    # artifact fails closed (DoesNotExist propagates, mirroring the
    # authorized replay's persisted-artifact behavior).
    price_snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    price_result = decode_price_aggregation_result(
        price_snapshot.payload,
        schema_version=price_snapshot.schema_version,
    )

    # Verify the decoded persisted result is bound to this run's request.
    # The authorized web path performs the same check before rendering;
    # this check makes the denied replay boundary safe against
    # independent misuse and fails closed on any mismatch.
    if price_result.request != run.to_research_request():
        raise CompactQuoteProjectionError(
            "Public compact quote replay requires the persisted "
            "PriceIntelligenceSnapshot to be bound to this run's request; "
            "request provenance mismatch."
        )

    # Persisted FX evidence only — zero live FX calls.
    fx_snapshot: FxObservationSnapshot | None = None
    try:
        fx_row = ResearchFxSnapshot.objects.get(run=run)
        fx_snapshot = decode_fx_observation(fx_row.payload)
    except ResearchFxSnapshot.DoesNotExist:
        pass  # No FX evidence — USD-equivalent display unavailable

    # Frozen authority-safe public projection over THIS run's persisted
    # result. FAIL-CLOSED: any projection failure propagates (no partial
    # summary).
    public_rows = project_public_rows(price_result, fx_snapshot=fx_snapshot)

    # Public UNKNOWN_CONDITION evidence is useful as a quote, but remains
    # excluded from frozen 4A market arithmetic.
    quote_only_rows = project_condition_unknown_quote_rows(
        price_result,
        fx_snapshot=fx_snapshot,
    )

    # Human-confirmed rows (FU1 authority ownership) + the bounded
    # UNREVIEWED AI Working Quote rows: SV2-B2-B VERSION-FIRST
    # DISPATCH — the run's FRESHLY ESTABLISHED PERSISTED review engine
    # policy selects the price-authority path (the same dispatch the
    # authorized replay applies — the two DENIED/ALLOWED branches must
    # not diverge):
    #
    # * V1_FIRST: the frozen legacy behavior, byte-identical (the
    #   shared derivations over the persisted candidates with the
    #   NULL-metadata eligibility).
    # * V2_PRIMARY: the trusted versioned ``compact-quote/2`` boundary
    #   over the runs-owned partition (the run's own freshly verified
    #   persisted state). The frozen legacy v1 derivations are NOT
    #   invoked on this path (N3). No automatic V2 Working Quote
    #   inclusion. Vendor supplemental data is NEVER read in this path
    #   (the partition reads the public price snapshot only — the
    #   zero-knowledge contract is preserved).
    human_confirmed_rows: tuple = ()
    ai_unreviewed_rows: tuple = ()
    variant_offers: tuple[V2VariantOffer, ...] = ()
    persisted_policy = _persisted_policy_or_refuse(run)
    if persisted_policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        # The effective human-confirmed selection is derived from
        # PERSISTED state via the shared derivation helper (CONFIRMED
        # run-scoped candidates with still-valid full bindings against
        # THIS run's persisted assessments). A caller cannot inject
        # indices: this entry point does not accept them. Zero vendor
        # data.
        human_confirmed_indices = derive_human_confirmed_assessment_indices(
            run, price_result.assessments
        )
        if human_confirmed_indices:
            human_confirmed_rows = project_human_confirmed_rows(
                price_result,
                human_confirmed_indices,
                fx_snapshot=fx_snapshot,
            )

        ai_unreviewed_indices = derive_ai_working_quote_unreviewed_indices(
            run, price_result.assessments
        )
        if ai_unreviewed_indices:
            ai_unreviewed_rows = project_ai_assisted_unreviewed_rows(
                price_result,
                ai_unreviewed_indices,
                fx_snapshot=fx_snapshot,
            )
    else:
        # V2_PRIMARY — the trusted versioned boundary (B2-B).
        # B2-B-FU1 F1: the consumer hands its own freshly loaded
        # snapshot in; the trusted service establishes the COMPLETE
        # EQUIVALENCE of this load with its own verified load (row
        # identity, raw payload, decoded result equality, request
        # identity) and the v2 calculation runs over the verified
        # persisted snapshot input (partitions.verified_price_result),
        # never over an unverified second decode. The zero-knowledge
        # contract is preserved: the denied branch still never reads
        # the vendor supplement.
        partitions = derive_v2_review_price_partitions(
            run,
            consumer_snapshot=price_snapshot,
            consumer_price_result=price_result,
        )
        variant_offers = partitions.variant_offers
        verified_price = partitions.verified_price_result
        if verified_price is None:
            raise CompactQuoteProjectionError(
                "the trusted V2 partition did not carry the verified "
                "persisted snapshot input (the calculation must run "
                "over the verified load — fail closed)"
            )
        if partitions.same_product_authorizations:
            human_confirmed_rows = project_human_confirmed_rows_v2(
                verified_price,
                partitions.same_product_authorizations,
                fx_snapshot=fx_snapshot,
            )

    projection = CompactQuoteProjection(
        rows=(
            tuple(human_confirmed_rows)
            + tuple(ai_unreviewed_rows)
            + tuple(public_rows)
            + tuple(quote_only_rows)
        )
    )

    return PublicCompactQuoteReplayResult(
        projection=projection,
        fx_snapshot=fx_snapshot,
        run=run,
        variant_offers=variant_offers,
    )
