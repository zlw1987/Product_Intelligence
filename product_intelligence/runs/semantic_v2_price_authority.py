"""Runs-owned trusted V2 price-authority service (SEMANTIC-V2-B2-B).

This module is the TRUSTED PERSISTED-STATE half of the B2-B price
authority (reviewed product contract section 4.7, R3 as amended by
B2-B): the production authority entry that owns BOTH

1. the trusted persisted-state verification — the service freshly loads
   and verifies the run's OWN persisted state (the persisted
   ResearchRun and its immutable review policy, the run's own
   PriceIntelligenceSnapshot and canonical request, the actual
   persisted CONFIRMED candidate rows, the candidate assessment
   mapping, the bound semantic ledger row with its row-identity /
   digest-anchor / strict-codec / five-axis V2-PERF binding, the
   complete candidate product and commercial evidence, the canonical
   target request binding, and the immutable admission metadata with
   the re-derived advisory class); and

2. the invocation of the pure calculation / projection over that
   verified state (the versioned ``reviewed-price/2`` /
   ``compact-quote/2`` boundaries in
   ``research/semantic_v2_price_authority.py`` — the consumers call
   those over the partition this service returns).

A read-only verification operation must not invoke a state-changing
confirm action merely to obtain authorization: this service derives
price authority from the PERSISTED CONFIRMED state it verifies, never
by re-confirming. A historical CONFIRMED value alone is insufficient —
every check runs over freshly loaded persisted state at read time
(caller-supplied ResearchRun fields, snapshot objects, review-state
values, admission classifications, assessment-index sets, or ledger
references are never trusted; the caller instance contributes its
IDENTIFIER ONLY).

ONE verification rule (not separately evolving confirmation and
pricing rules): the shared
``verify_v2_confirmation_persisted_state`` below is the same runs-owned
verification the confirm guard
(``ai_assisted_review._verify_confirmation_admission``) applies — the
B2-A confirmation verification logic, reused. A read-time defect and a
confirm-time defect over the same persisted state fail closed with the
same bounded reason.

The partition invariant: a confirmed candidate lands in AT MOST ONE
partition — the same-product authorization partition (subject to the
existing applicable hard-conflict protection) or the separate
suspected-variant offer partition — never both; an invalid,
non-admitted, or unverifiable classification confers NO authority and
is recorded as a bounded refusal (truthful display, fail closed). A
malformed candidate never falls back to an alternative authority
engine (the legacy v1 derivation is a different policy path, not a
fallback; it is refused for this run's persisted policy by its own
guard).

No V2 variant is routed through the V1 reviewed-price or
human-confirmed quote derivation. A V2 UNREVIEWED candidate is
non-price-authorizing (no automatic Working Quote inclusion — that
remains qualification territory). RUNTIME_FAILURE / NO_MATCH /
UNCERTAIN / missing-ledger recorded evidence is never converted into a
confirmed price contribution (it creates no candidate, and a forged
candidate over it fails the re-verification).

No legacy v1 price-authority function is invoked from this V2_PRIMARY
authority path (the policy dispatch at the three consumers — live web
report, authorized / vendor replay, public / vendor-denied replay — is
version-first: V1_FIRST uses the frozen V1 behavior; V2_PRIMARY uses
this service; unknown policies fail closed).
"""

from __future__ import annotations

from typing import Final

from product_intelligence.research.compact_quote import CompactQuoteProjectionError
from product_intelligence.research.matching import ListingIdentityAssessment
from product_intelligence.research.price_result_codec import (
    PriceAggregationResult,
    PriceResultCodecError,
    decode_price_aggregation_result,
)
from product_intelligence.research.semantic_decision_codec import (
    SemanticDecisionCodecError,
    canonical_payload_digest,
    decode_semantic_decision_record,
)
from product_intelligence.research.semantic_v2_price_authority import (
    REVIEWED_PRICE_V2_CONTRACT,
    SUSPECTED_VARIANT_OFFER_LABEL,
    ReviewedPriceIndexAuthorization,
    V2PartitionRefusal,
    V2PartitionRefusalReason,
    V2ReviewPricePartitions,
    V2VariantOffer,
    format_v2_sales_unit_evidence,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2AdvisoryClass,
    V2ReviewAdmissionDecodeError,
    V2ReviewCandidateIdentity,
    decode_v2_review_admission_record,
    v2_candidate_provenance_fields_bind,
    verify_v2_review_confirmation,
)
from product_intelligence.research.working_quote_policy import (
    has_hard_identity_conflict,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    SemanticDecisionRecord,
)


class V2ReviewPriceAuthorityError(CompactQuoteProjectionError):
    """A bounded defect of the trusted V2 price-authority service: the
    run's persisted state is missing / unreadable / unbound (a run-
    level failure — the whole partition is unavailable, fail closed),
    or the service was invoked over a persisted policy that is not
    exactly V2_PRIMARY (a caller defect — the version-first dispatch
    is the single authorized entry).

    Subclasses the bounded compact-quote projection error so the three
    consumers (live report, authorized replay, public replay) map it to
    their existing fail-closed "unavailable" presentation — never a
    500, never a partial projection, never a fall-through into the
    legacy v1 derivation.
    """


class V2ConfirmationStateDefect(Exception):
    """The bounded internal defect of the SHARED V2 persisted-state
    verification (the confirm guard and the price partition both map
    it to their own public error — one verification rule, two bounded
    surfaces).

    ``reason`` is the partition refusal vocabulary member; ``detail``
    is the bounded human-facing text (the same text the confirm guard
    surfaces as its InvalidCandidateError message).
    """

    def __init__(self, reason: V2PartitionRefusalReason, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


#: Run-level defects (the whole partition is unavailable — not a
#: per-candidate refusal).
_RUN_SNAPSHOT_MISSING: Final = "RUN_SNAPSHOT_MISSING"
_RUN_SNAPSHOT_UNREADABLE: Final = "RUN_SNAPSHOT_UNREADABLE"
_RUN_SNAPSHOT_UNBOUND: Final = "RUN_SNAPSHOT_UNBOUND"


def _defect(
    reason: V2PartitionRefusalReason,
    detail: str,
) -> V2ConfirmationStateDefect:
    return V2ConfirmationStateDefect(reason=reason, detail=detail)


def _load_run_price_result(
    persisted_run: ResearchRun,
) -> tuple[PriceIntelligenceSnapshot, "PriceAggregationResult"]:
    """The run's OWN persisted snapshot, freshly loaded through an
    explicit run-bound query, decoded at the recorded schema version,
    and request-identity-verified (the runs-owned assessment load).

    Raises ``V2ConfirmationStateDefect`` with a run-level reason (not a
    partition refusal-vocabulary member — the caller maps run-level
    defects to its service error).
    """
    try:
        snapshot = PriceIntelligenceSnapshot.objects.get(
            run_id=persisted_run.id
        )
    except PriceIntelligenceSnapshot.DoesNotExist:
        raise V2ConfirmationStateDefect(
            reason=V2PartitionRefusalReason.STALE_ASSESSMENT_MAPPING,
            detail=(
                f"Run {persisted_run.id} has no persisted "
                "PriceIntelligenceSnapshot; the V2 verification cannot "
                "load the assessment (fail closed)."
            ),
        ) from None
    try:
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
    except PriceResultCodecError as exc:
        raise V2ConfirmationStateDefect(
            reason=V2PartitionRefusalReason.STALE_ASSESSMENT_MAPPING,
            detail=(
                "The run's persisted snapshot does not decode; the V2 "
                f"verification cannot load the assessment (fail closed): {exc}"
            ),
        ) from None
    if price_result.request != persisted_run.to_research_request():
        raise V2ConfirmationStateDefect(
            reason=V2PartitionRefusalReason.STALE_ASSESSMENT_MAPPING,
            detail=(
                "The persisted snapshot's request identity disagrees with "
                "the run's canonical request; the V2 verification cannot "
                "bridge them (fail closed)."
            ),
        )
    return snapshot, price_result


def verify_v2_confirmation_persisted_state(
    persisted_run: ResearchRun,
    candidate: AiAssistedReviewCandidate,
    policy: str,
    *,
    price_result: "PriceAggregationResult | None" = None,
    snapshot: PriceIntelligenceSnapshot | None = None,
) -> tuple:
    """The SHARED V2 persisted-state verification (ONE verification
    rule — the confirm guard and the price partition both run this).

    Returns ``(admission, assessment, record, row)`` where ``admission``
    is the strictly decoded immutable candidate metadata,
    ``assessment`` the bound persisted assessment, ``record`` the
    strictly decoded ledger record, and ``row`` the persisted ledger
    row. Raises ``V2ConfirmationStateDefect`` (bounded reason + detail)
    on any defect — nothing is mutated.

    ``policy`` must be the run's PERSISTED review engine policy
    (the caller loaded it; the four-way (policy, class) matrix is the
    caller's — this function is the V2_PRIMARY + non-null class
    verification body).

    ``price_result`` / ``snapshot`` may be supplied by a caller that
    already freshly loaded the run's own snapshot in the same request
    (the partition service — one load, many candidates); the confirm
    guard supplies nothing (the per-candidate fresh load, the frozen
    B2-A behavior).
    """
    # 1. Strict decode of the persisted admission metadata — a
    #    malformed field fails closed at the service, never at the web.
    try:
        admission = decode_v2_review_admission_record(
            candidate.v2_review_admission
        )
    except V2ReviewAdmissionDecodeError as exc:
        raise _defect(
            V2PartitionRefusalReason.MALFORMED_ADMISSION_METADATA,
            "The candidate's persisted V2 admission metadata does not "
            f"decode under the versioned contract (fail closed): {exc}",
        ) from None

    # 2. The run's OWN persisted snapshot (the runs-owned assessment
    #    load) — freshly loaded unless the caller already loaded it in
    #    this request.
    if price_result is None or snapshot is None:
        snapshot, price_result = _load_run_price_result(persisted_run)

    # 3. The candidate's assessment index maps to an actual persisted
    #    assessment (a stale mapping fails closed).
    if candidate.assessment_index >= len(price_result.assessments):
        raise _defect(
            V2PartitionRefusalReason.STALE_ASSESSMENT_MAPPING,
            f"The candidate's assessment index {candidate.assessment_index} "
            "is out of range for the run's persisted assessments (stale "
            "mapping — fail closed).",
        )
    assessment: ListingIdentityAssessment = price_result.assessments[
        candidate.assessment_index
    ]

    # 4. The freshly loaded canonical ResearchRequest (the run's
    #    persisted identity) is the FINAL target binding (B2-A-FU1 F3):
    #    the candidate's persisted target description must bind it —
    #    never the ledger's own value alone.
    if candidate.target_description != (
        persisted_run.to_research_request().description or ""
    ):
        raise _defect(
            V2PartitionRefusalReason.FOREIGN_TARGET_DESCRIPTION,
            "The candidate's persisted target description does not bind "
            "the run's canonical (freshly loaded) request description; "
            "the verification's final target binding is the persisted "
            "request, never the candidate's or the ledger's own value "
            "(fail closed).",
        )

    # 5. The ledger row at the candidate's persisted (run,
    #    assessment_index) — the address the admission metadata binds.
    row = SemanticDecisionRecord.objects.filter(
        run_id=persisted_run.id,
        assessment_index=candidate.assessment_index,
    ).first()
    if row is None:
        raise _defect(
            V2PartitionRefusalReason.MISSING_LEDGER_RECORD,
            f"No persisted ledger row at (run, {candidate.assessment_index}): "
            "a V2 candidate with no persisted, verified ledger record is "
            "never confirmable (fail closed — the recorded evidence is "
            "unavailable, not proof of anything).",
        )

    # 6. The row identity the metadata names is THIS row (a foreign or
    #    stale admission metadata is refused) ...
    if str(row.id) != admission.ledger_row_id:
        raise _defect(
            V2PartitionRefusalReason.LEDGER_ROW_IDENTITY_MISMATCH,
            "The candidate's persisted V2 admission metadata names a "
            "different ledger row than the bound row at (run, "
            f"assessment_index) (stale or foreign metadata — fail "
            "closed).",
        )
    # ... and the whole-artifact digest anchor verifies (the payload is
    #    unaltered) and equals the metadata's recorded digest.
    if row.payload_digest != canonical_payload_digest(row.payload):
        raise _defect(
            V2PartitionRefusalReason.LEDGER_DIGEST_MISMATCH,
            "The bound ledger row's payload does not match its canonical "
            "digest; the artifact was altered outside the persistence "
            "service (fail closed — the row is never repaired).",
        )
    if row.payload_digest != admission.ledger_payload_digest:
        raise _defect(
            V2PartitionRefusalReason.LEDGER_DIGEST_MISMATCH,
            "The candidate's persisted V2 admission metadata records a "
            "different ledger payload digest than the bound row's "
            "verified digest (stale or foreign metadata — fail "
            "closed).",
        )
    # 7. The payload decodes strictly through the universal codec (the
    #    recorded contract/version dispatch).
    try:
        record = decode_semantic_decision_record(
            row.payload, schema_version=row.schema_version
        )
    except SemanticDecisionCodecError as exc:
        raise _defect(
            V2PartitionRefusalReason.LEDGER_RECORD_REFUSAL,
            "The bound ledger row does not decode strictly through the "
            f"universal codec (fail closed): {exc}",
        ) from None

    # 8. The pure verifier (the frozen classification / verification
    #    rules, single-sourced in the research layer): the (policy,
    #    class) contract re-affirmed, the V2-PERF record gate, the
    #    ledger universal / five-axis binding, the provenance binding,
    #    the S2-A re-derivation, the complete evidence binding, and
    #    the re-derived classification's equality with the persisted
    #    one. The attestation input is explicit None in this phase
    #    (no attestation may be fabricated).
    identity = V2ReviewCandidateIdentity(
        run_id=str(persisted_run.id),
        assessment_index=candidate.assessment_index,
        source_url=candidate.source_url,
        target_mpn=candidate.target_mpn,
        target_description=candidate.target_description,
        candidate_title=candidate.candidate_title,
        candidate_mpn_field=candidate.candidate_mpn_field,
        candidate_sku=candidate.candidate_sku,
        evidence_source=candidate.evidence_source,
        review_state=candidate.review_state,
        v2_review_admission=admission,
    )
    result = verify_v2_review_confirmation(
        identity, assessment, record, None, policy
    )
    if not result.ok:
        raise _defect(
            V2PartitionRefusalReason.REVERIFICATION_FAILED,
            "The V2 confirmation re-verification failed closed: "
            f"{result.reason}",
        )
    return admission, assessment, record, row


def _build_variant_offer(
    persisted_run: ResearchRun,
    snapshot: PriceIntelligenceSnapshot,
    candidate: AiAssistedReviewCandidate,
    admission,
    assessment: ListingIdentityAssessment,
) -> V2VariantOffer:
    """The bounded suspected-variant offer over the VERIFIED persisted
    content (display evidence only — the published values exactly as
    persisted, never recomputed, never unit-normalized)."""
    norm = assessment.normalized_listing
    observation = norm.observation
    sales_unit_display, sales_unit_quantity = format_v2_sales_unit_evidence(
        admission.recorded_sales_unit_channel
    )
    return V2VariantOffer(
        label=SUSPECTED_VARIANT_OFFER_LABEL,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
        run_id=str(persisted_run.id),
        candidate_id=str(candidate.id),
        assessment_index=candidate.assessment_index,
        product_title=observation.product_title,
        source_url=observation.source_url,
        seller_name=norm.seller_name,
        candidate_mpn_field=observation.manufacturer_part_number_text or "",
        candidate_sku=observation.sku_text or "",
        evidence_source=assessment.candidate_evidence_source.value,
        conflict_dimensions=tuple(
            sorted(d.value for d in admission.recorded_conflict_classes)
        ),
        price_amount=norm.price_amount,
        price_currency=norm.currency_code,
        availability=norm.availability.value,
        condition=norm.condition.value,
        sales_unit_display=sales_unit_display,
        sales_unit_quantity=sales_unit_quantity,
        review_state=candidate.review_state,
        reviewed_at=candidate.reviewed_at,
        # The snapshot's PUBLICATION instant — the observation-level
        # page retrieval provenance is not persisted in the price
        # snapshot, so this is never presented as the webpage retrieval
        # time (the display labels it as the snapshot's recorded
        # instant).
        snapshot_published_at=snapshot.created_at,
    )


def _establish_consumer_snapshot_equivalence(
    persisted_run: ResearchRun,
    verified_snapshot: PriceIntelligenceSnapshot,
    verified_price_result: "PriceAggregationResult",
    consumer_snapshot: object,
    consumer_price_result: object,
) -> None:
    """The COMPLETE EQUIVALENCE of one consumer's own freshly loaded
    snapshot with the trusted boundary's verified load (B2-B-FU1 F1).

    The three production consumers (live web report, authorized /
    vendor replay, public / vendor-denied replay) each load the run's
    price snapshot for their own display before the trusted partition
    service loads it for the verification. The pure v2 calculation /
    projection must run over the VERIFIED PERSISTED SNAPSHOT INPUTS —
    so the consumer hands its own load in, and the service proves it
    is the same verified persisted content, fail-closed, on every axis:

    * the consumer's snapshot row is THIS run's row (run binding +
      row identity — the same persisted row, not a foreign / stale
      one);
    * the row content is byte-identical (schema version, raw payload,
      publication instant);
    * the consumer's decoded result equals the verified decoded result
      (decoded equality — not just the same request);
    * the consumer's decoded result is bound to the run's canonical
      request (request identity, the same check the verified load
      passed).

    Any disagreement is a stale / foreign / tampered consumer load:
    the invocation fails closed (``V2ReviewPriceAuthorityError``) —
    the partition is unavailable, never a mixed calculation over two
    different decodes. When the equivalence holds, the consumer's load
    IS the verified persisted snapshot input (the same content the
    authorizations were minted against), and the partition carries the
    verified result for the v2 calculation.
    """
    if not isinstance(consumer_snapshot, PriceIntelligenceSnapshot):
        raise V2ReviewPriceAuthorityError(
            "the consumer's snapshot load must be the persisted "
            "PriceIntelligenceSnapshot row it freshly loaded; the "
            f"supplied object is {type(consumer_snapshot).__name__} "
            "(fail closed)"
        )
    if not isinstance(consumer_price_result, PriceAggregationResult):
        raise V2ReviewPriceAuthorityError(
            "the consumer's decoded result must be the PriceAggregationResult "
            f"decoded from the persisted snapshot; the supplied object is "
            f"{type(consumer_price_result).__name__} (fail closed)"
        )
    if consumer_snapshot.run_id != persisted_run.id:
        raise V2ReviewPriceAuthorityError(
            "the consumer's snapshot row is bound to a different run than "
            "the partition's run (foreign consumer load — fail closed)"
        )
    if consumer_snapshot.pk != verified_snapshot.pk:
        raise V2ReviewPriceAuthorityError(
            "the consumer's snapshot row is not the run's verified "
            "persisted snapshot row (stale or foreign consumer load — "
            "fail closed)"
        )
    if (
        consumer_snapshot.schema_version,
        consumer_snapshot.payload,
        consumer_snapshot.created_at,
    ) != (
        verified_snapshot.schema_version,
        verified_snapshot.payload,
        verified_snapshot.created_at,
    ):
        raise V2ReviewPriceAuthorityError(
            "the consumer's snapshot row content differs from the "
            "verified persisted row (schema version / payload / "
            "publication instant — a concurrent change or a foreign row; "
            "fail closed)"
        )
    if consumer_price_result != verified_price_result:
        raise V2ReviewPriceAuthorityError(
            "the consumer's decoded result is not equal to the verified "
            "decoded result of the run's persisted snapshot (the "
            "calculation inputs must be the verified persisted snapshot "
            "inputs — fail closed)"
        )
    if consumer_price_result.request != persisted_run.to_research_request():
        raise V2ReviewPriceAuthorityError(
            "the consumer's decoded result is not bound to the run's "
            "canonical request (request identity — fail closed)"
        )


def derive_v2_review_price_partitions(
    run: ResearchRun,
    *,
    consumer_snapshot: "PriceIntelligenceSnapshot | None" = None,
    consumer_price_result: "PriceAggregationResult | None" = None,
) -> V2ReviewPricePartitions:
    """The trusted partition of one run's CONFIRMED V2 candidates into
    the same-product authorization partition and the separate
    suspected-variant offer partition (the B2-B production authority
    entry over the run's own persisted state).

    The caller instance contributes its IDENTIFIER ONLY: the service
    freshly loads the persisted ResearchRun (and its PERSISTED review
    engine policy — must be exactly V2_PRIMARY or the invocation fails
    closed as a caller defect), the run's OWN persisted snapshot
    (decoded at the recorded schema version, request identity
    verified), and each CONFIRMED candidate row (never a caller's
    in-memory state). Every confirmed candidate is re-verified through
    the shared ``verify_v2_confirmation_persisted_state`` (the same
    rule the confirm guard applies — a historical CONFIRMED value alone
    is insufficient).

    B2-B-FU1 F1 (the calculation inputs are the verified persisted
    snapshot inputs): the three production consumers each load the
    run's price snapshot for their own display BEFORE invoking this
    service. They hand that own load in as ``consumer_snapshot`` /
    ``consumer_price_result`` (the pair — one without the other fails
    closed), and the service establishes the COMPLETE EQUIVALENCE of
    the consumer load with its own verified load (row identity, raw
    payload, schema version, publication instant, decoded result
    equality, request identity) — any disagreement fails the whole
    invocation closed. The returned partition carries the service's
    verified decoded result (``verified_price_result``): the pure v2
    calculation / projection runs over the verified persisted snapshot
    inputs, never over an unverified second decode.

    Dispatch (the persisted classification, re-derived — never the
    caller's or the candidate's self-claim):

    * ``V2_ADVISORY_SAME_PRODUCT`` — the same-product partition,
      subject to the existing applicable hard-conflict protection
      (the frozen term-based identity-conflict check over the
      candidate's persisted conflicting dimensions — a matched hard
      term refuses the price authority; defense in depth, never the
      boundary);
    * ``V2_ADVISORY_VARIANT_SUSPECTED`` — the separate variant
      partition (the bounded labeled offer — never same-product
      arithmetic, never a quote row, never a Working Quote
      contribution);
    * ``V2_ADVISORY_VARIANT_VERIFIED`` — unavailable before SV2-C:
      refused (no authority of either kind);
    * invalid / non-admitted / unverifiable — the bounded refusal
      (no authority; the truth stays displayable).

    The same assessment index is NEVER in both partitions (the
    container enforces it). The operation is READ-ONLY: it mutates no
    candidate, no ledger row, no snapshot — and it never invokes the
    state-changing confirm action to obtain authorization.
    """
    if not isinstance(run, ResearchRun):
        raise TypeError(
            "run must be a ResearchRun (the service's run identity), got "
            f"{type(run).__name__}"
        )
    if (consumer_snapshot is None) != (consumer_price_result is None):
        raise V2ReviewPriceAuthorityError(
            "the consumer's own snapshot load must be supplied as the "
            "pair (the persisted snapshot row + its decoded result) or "
            "not at all; partial consumer evidence is not interpretable "
            "(fail closed)"
        )
    if run.pk is None:
        raise V2ReviewPriceAuthorityError(
            "the trusted V2 price partition requires a persisted run "
            "identity; an unsaved run instance carries no persisted "
            "state (fail closed)"
        )
    try:
        persisted_run = ResearchRun.objects.get(pk=run.pk)
    except ResearchRun.DoesNotExist:
        raise V2ReviewPriceAuthorityError(
            f"run {run.pk} has no persisted ResearchRun row; the trusted "
            "V2 price partition refuses to read caller-supplied state "
            "(fail closed)"
        ) from None

    # The dispatch decision is the PERSISTED column (the immutable
    # review policy) — never a caller's in-memory value.
    policy = persisted_run.review_engine_policy
    if policy != REVIEW_ENGINE_POLICY_V2_PRIMARY:
        raise V2ReviewPriceAuthorityError(
            "the trusted V2 price partition requires the persisted review "
            f"engine policy V2_PRIMARY, got {policy!r}; the version-first "
            "dispatch (V1_FIRST: the frozen V1 behavior; V2_PRIMARY: this "
            "service; unknown: fail closed) is the single authorized "
            "entry — no V2_PRIMARY authority path invokes the legacy v1 "
            "price-authority functions (fail closed)"
        )

    # The run's OWN persisted snapshot (one fresh load for the whole
    # partition).
    try:
        snapshot, price_result = _load_run_price_result(persisted_run)
    except V2ConfirmationStateDefect as defect:
        raise V2ReviewPriceAuthorityError(
            f"the trusted V2 price partition cannot load the run's "
            f"persisted snapshot (fail closed): {defect.detail}"
        ) from None

    # B2-B-FU1 F1: the consumer's own freshly loaded snapshot (the
    # three production consumers load it for their display before this
    # service) is proven COMPLETELY EQUIVALENT to the verified load —
    # row identity, raw payload, schema version, publication instant,
    # decoded result equality, request identity. Any disagreement
    # fails the whole invocation closed (never a mixed calculation
    # over two different decodes).
    if consumer_snapshot is not None and consumer_price_result is not None:
        _establish_consumer_snapshot_equivalence(
            persisted_run,
            snapshot,
            price_result,
            consumer_snapshot,
            consumer_price_result,
        )

    authorizations: list[ReviewedPriceIndexAuthorization] = []
    variant_offers: list[V2VariantOffer] = []
    refusals: list[V2PartitionRefusal] = []

    # The run's OWN persisted CONFIRMED candidates (the review state is
    # read from the database — a caller's cached / unsaved state change
    # is invisible to this service).
    confirmed_candidates = AiAssistedReviewCandidate.objects.filter(
        run=persisted_run,
        review_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
    ).order_by("assessment_index")

    for candidate in confirmed_candidates:
        # A null-class candidate on a V2_PRIMARY run is out of contract
        # (the V1 producer is suppressed there) — no authority (N2).
        if candidate.v2_review_admission is None:
            refusals.append(
                V2PartitionRefusal(
                    candidate_id=str(candidate.id),
                    assessment_index=candidate.assessment_index,
                    reason=V2PartitionRefusalReason.OUT_OF_CONTRACT_NULL_CLASS,
                    detail=(
                        "a V2_PRIMARY run's confirmed candidate carries no "
                        "persisted V2 admission metadata (out of contract — "
                        "the V1 producer is suppressed under this policy); "
                        "no price authority of any kind"
                    ),
                )
            )
            continue

        # The shared V2 persisted-state verification (ONE rule — the
        # confirm guard's logic, reused).
        try:
            admission, assessment, record, row = (
                verify_v2_confirmation_persisted_state(
                    persisted_run,
                    candidate,
                    policy,
                    price_result=price_result,
                    snapshot=snapshot,
                )
            )
        except V2ConfirmationStateDefect as defect:
            refusals.append(
                V2PartitionRefusal(
                    candidate_id=str(candidate.id),
                    assessment_index=candidate.assessment_index,
                    reason=defect.reason,
                    detail=defect.detail,
                )
            )
            continue

        # The dispatch on the RE-DERIVED (verified) classification.
        if (
            admission.advisory_class
            is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
        ):
            # The existing applicable hard-conflict protection (the
            # frozen term-based identity-conflict check over the
            # candidate's persisted conflicting dimensions — the V2
            # record contract makes an ALWAYS_HARD class unadmissible,
            # this is the defense-in-depth layer over the persisted
            # field): a matched hard term refuses the price authority.
            if has_hard_identity_conflict(
                candidate.semantic_conflicting_attributes
            ):
                refusals.append(
                    V2PartitionRefusal(
                        candidate_id=str(candidate.id),
                        assessment_index=candidate.assessment_index,
                        reason=V2PartitionRefusalReason.HARD_IDENTITY_CONFLICT,
                        detail=(
                            "the candidate's persisted conflicting "
                            "dimensions match the frozen hard-identity "
                            "conflict terms; the existing applicable "
                            "hard-conflict protection refuses the "
                            "same-product price authority (the "
                            "confirmation is a review-state fact only — "
                            "it does not override the exclusion)"
                        ),
                    )
                )
                continue
            authorizations.append(
                ReviewedPriceIndexAuthorization(
                    contract_version=REVIEWED_PRICE_V2_CONTRACT,
                    run_id=str(persisted_run.id),
                    assessment_index=candidate.assessment_index,
                    advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
                    candidate_id=str(candidate.id),
                    source_url=candidate.source_url,
                    target_mpn=candidate.target_mpn,
                    target_description=candidate.target_description,
                    candidate_title=candidate.candidate_title,
                    candidate_mpn_field=candidate.candidate_mpn_field,
                    candidate_sku=candidate.candidate_sku,
                    evidence_source=candidate.evidence_source,
                    review_state=candidate.review_state,
                    ledger_row_id=str(row.id),
                    ledger_row_schema_version=row.schema_version,
                    ledger_payload=row.payload,
                    ledger_payload_digest=row.payload_digest,
                    ledger_record=record,
                    ledger_contract_binding=admission.ledger_contract_binding,
                )
            )
        elif (
            admission.advisory_class
            is V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED
        ):
            # The separate variant partition — display evidence only:
            # never same-product arithmetic, never a human-confirmed
            # quote row, never a Working Quote contribution, never a
            # unit-normalized price.
            variant_offers.append(
                _build_variant_offer(
                    persisted_run, snapshot, candidate, admission, assessment
                )
            )
        else:
            # The VERIFIED tier is unavailable before SV2-C (and the
            # persisted record contract makes it unconstructible — an
            # out-of-band VERIFIED value is refused): no authority.
            refusals.append(
                V2PartitionRefusal(
                    candidate_id=str(candidate.id),
                    assessment_index=candidate.assessment_index,
                    reason=V2PartitionRefusalReason.VERIFIED_TIER_UNAVAILABLE,
                    detail=(
                        "the persisted classification carries the VERIFIED "
                        "variant tier, which is unavailable before SV2-C "
                        "(no attestation registry exists); the candidate "
                        "is refused from every partition (no price "
                        "authority of any kind)"
                    ),
                )
            )
            continue

    return V2ReviewPricePartitions(
        contract_version=REVIEWED_PRICE_V2_CONTRACT,
        run_id=str(persisted_run.id),
        same_product_authorizations=tuple(authorizations),
        variant_offers=tuple(variant_offers),
        refusals=tuple(refusals),
        # The verified persisted snapshot input (this service's own
        # freshly loaded + verified decoded result — the same content
        # the consumer's load was proven equivalent to, when supplied):
        # the pure v2 calculation / projection runs over it.
        verified_price_result=price_result,
    )


def v2_candidate_structurally_binds(
    candidate: AiAssistedReviewCandidate,
    assessment: ListingIdentityAssessment,
) -> bool:
    """The web supplementary pre-filter binding for ONE V2 candidate
    (B2-B4): the structural six provenance fields bind the assessment's
    observation — WITHOUT the frozen FU3B triple re-check (the V2-
    admitted assessments are precisely the ones it excludes; the
    single-sourced structural check is the pure research rule).

    This is a SUPPLEMENTARY fail-closed pre-filter only: it mints no
    authority and does not replace the service-owned verification —
    the confirm guard and the trusted price partition both re-verify
    the complete persisted state (ledger binding + re-derivation +
    hard-conflict protection) for every caller.
    """
    return v2_candidate_provenance_fields_bind(
        source_url=candidate.source_url,
        target_mpn=candidate.target_mpn,
        candidate_title=candidate.candidate_title,
        candidate_mpn_field=candidate.candidate_mpn_field,
        candidate_sku=candidate.candidate_sku,
        evidence_source=candidate.evidence_source,
        assessment=assessment,
    )
