"""PRODUCT-INTEL.SEMANTIC-V2-B2-B — the versioned reviewed-price/2 +
compact-quote/2 pure boundary (research layer).
Covers ``product_intelligence/research/semantic_v2_price_authority.py``:
* the versioned contract constants (``reviewed-price/2`` /
  ``compact-quote/2``) and the bounded suspected-variant vocabulary
  (the explicit label, the sales-unit display — pinned);
* the typed authorization artifact (``ReviewedPriceIndexAuthorization``):
  the versioned origin semantics, the internal-consistency invariants
  (digest anchor, strict decode, five-axis constant, universal binding,
  provenance binding, SAME_PRODUCT class, CONFIRMED state) — and the
  R3-AS-AMENDED property pinned: an internally consistent fabricated
  artifact PASSES the pure in-memory checks. The pure layer validates
  internal consistency, provenance, and supported contract shape ONLY;
  it does NOT — and cannot — independently establish database
  authorization. Row existence, authenticity, and the actual human
  confirmation belong to the trusted persisted-state minting lineage
  (the runs-owned service), which the pure boundary neither performs
  nor claims;
* the bare-input refusal: a bare index set, a bare UUID, or any
  substitute is refused by the v2 boundaries (TypeError — the v2
  authority shape is the typed artifact tuple);
* the IDENTICAL frozen 4A bucket arithmetic over the authorized index
  set (Decimal prices, (currency, condition) keys, low / median / high,
  market range at count >= 3, confidence, verification status, the
  truthful exclusions with their origin provenance);
* the V1/V2 BUSINESS-PROJECTION EQUIVALENCE (acceptance 9): for the
  same assessments + the same authorized index set inside the V1
  eligibility shape (the frozen FU3B triple), ``reviewed-price/2`` /
  ``compact-quote/2`` produce the equivalent frozen business
  projection (bucket contents, arithmetic, exclusions, quote rows) —
  version-envelope metadata excluded;
* the bounded suspected-variant offer (display evidence only — the
  published values exactly as persisted, never unit-normalized; the
  VERIFIED tier unconstructible before SV2-C);
* the partition container invariant (one assessment index in at most
  one partition; a refusal in neither).
Pure: zero Django, zero model query, zero I/O, zero live work. The
records are built through the frozen research-layer 3C chain (the same
construction the B1 / B2-A rule-level tests use — no invented
interfaces).
"""
from __future__ import annotations
import uuid
from decimal import Decimal
import pytest
from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import (
    ConfidenceLevel,
    EvidenceDecision,
    VerificationStatus,
)
from product_intelligence.research import (
    AttemptOutcome,
    AttemptRole,
    ExtractionMethod,
    ListingObservation,
    PRIMARY_MODEL_V2_PERF,
    PRIMARY_PROVIDER_V2_PERF,
    SemanticDecisionAttemptPerf,
    SemanticEvaluationStateV2,
    SemanticEvaluationV2,
    V2Confidence,
    V2SemanticDecision,
    aggregate_listing_prices,
    assess_listing_identity,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    canonical_payload_digest,
    derive_authority_tier,
    derive_identity_state_v2,
    encode_semantic_decision_record,
    normalize_listing_observation,
    SemanticDecisionRecordV2Perf,
)
from product_intelligence.research.aggregation import (
    PriceAggregationExclusionReason,
    ReviewedListingOrigin,
    aggregate_reviewed_listing_prices,
)
from product_intelligence.research.compact_quote import (
    CompactQuoteProjectionError,
    project_human_confirmed_rows,
)
from product_intelligence.research.semantic_decision_codec import (
    SEMANTIC_DECISION_SCHEMA_VERSION,
    decode_semantic_decision_record,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    V2_PERF_CONTRACT_BINDING,
)
from product_intelligence.research.semantic_v2 import (
    CandidateSalesUnitEvidenceV2,
    PackagingEvidenceStateV2,
    SalesUnitKindV2,
)
from product_intelligence.research.semantic_v2_price_authority import (
    COMPACT_QUOTE_V2_CONTRACT,
    REVIEWED_PRICE_V2_CONTRACT,
    SALES_UNIT_UNKNOWN_DISPLAY,
    SUSPECTED_VARIANT_OFFER_LABEL,
    ReviewedPriceIndexAuthorization,
    V2AdvisoryClass,
    V2PartitionRefusal,
    V2PartitionRefusalReason,
    V2ReviewPricePartitions,
    V2VariantOffer,
    aggregate_reviewed_listing_prices_v2,
    format_v2_sales_unit_evidence,
    project_human_confirmed_rows_v2,
    validate_reviewed_price_authorization,
)
REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
RUN_ID = str(uuid.UUID("8c9f0d42-1a2b-4c3d-9e5f-0a1b2c3d4e5f"))
# ---------------------------------------------------------------------------
# Construction helpers (the frozen research-layer 3C chain — the same
# pattern the B1 / B2-A rule-level tests use; no DB, no execution import)
# ---------------------------------------------------------------------------

def _observation(source_url: str, **kw) -> ListingObservation:
    base = dict(
        source_url=source_url,
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Generic drive",
        price_text="1500",
        currency_text="USD",
        availability_text="In stock",
        condition_text="New",
    )
    base.update(kw)
    return ListingObservation(**base)
# The FU3B-triple shapes (inside the V1 eligibility shape — the
# equivalence population): U1 (title MPN), U2 (SKU exact), U3 (partial
# boundary), plus an ACCEPTED deterministic control and a U4 (outside
# the triple) non-authorized control.
OBS_ACCEPTED = _observation(
    "https://example.com/accepted",
    manufacturer_part_number_text=REQUEST.manufacturer_part_number,
    price_text="1000",
)
OBS_U1 = _observation(
    "https://example.com/u1",
    product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
    price_text="1500",
)
OBS_U2 = _observation(
    "https://example.com/u2",
    sku_text=REQUEST.manufacturer_part_number,
    price_text="1800",
)
OBS_U4 = _observation(
    "https://example.com/u4",
    product_title="Enterprise NVMe SSD 3.84TB U.2",
    price_text="2000",
)
ASSESSMENTS = tuple(
    assess_listing_identity(REQUEST, normalize_listing_observation(obs))
    for obs in (OBS_ACCEPTED, OBS_U1, OBS_U2, OBS_U4)
)
PRICE_RESULT = aggregate_listing_prices(REQUEST, ASSESSMENTS)

def _build_record(
    obs: ListingObservation,
    *,
    assessment_index: int,
    decision: V2SemanticDecision | None = V2SemanticDecision.MATCH,
    conflict_classes: frozenset = frozenset(),
):
    """A typed V2-PERF record bound to (RUN_ID, assessment_index,
    source_url) over the observation (the frozen 3C chain)."""
    from product_intelligence.research import SemanticReasonCodeV2
    assessment = assess_listing_identity(
        REQUEST, normalize_listing_observation(obs)
    )
    context = derive_identity_state_v2(assessment)
    profile = build_v2_product_evidence_profile(
        observation=obs,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )
    case = build_semantic_match_case_v2(
        case_id=f"sv2b2b-{assessment_index}",
        request=REQUEST,
        assessment=assessment,
        context=context,
        product_evidence=profile,
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )
    evaluation = SemanticEvaluationV2.evaluated(
        decision, V2Confidence.HIGH, conflict_classes
    )
    tier = derive_authority_tier(
        context, evaluation, case.context_provenances, profile
    )
    attempts = (
        SemanticDecisionAttemptPerf(
            role=AttemptRole.PRIMARY,
            attempt_number=1,
            provider=PRIMARY_PROVIDER_V2_PERF,
            model=PRIMARY_MODEL_V2_PERF,
            outcome=AttemptOutcome.OK,
            latency_ms=84728,
            prompt_tokens=1234,
            completion_tokens=2475,
            finish_reason="stop",
        ),
    )
    if decision is V2SemanticDecision.NO_MATCH:
        reason_code = SemanticReasonCodeV2.NO_MATCH_PRODUCT_FAMILY
    elif decision is V2SemanticDecision.UNCERTAIN:
        reason_code = (
            SemanticReasonCodeV2.UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES
        )
    else:
        reason_code = SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES
    record = SemanticDecisionRecordV2Perf.build(
        run_id=RUN_ID,
        assessment_index=assessment_index,
        source_url=case.candidate_source_url,
        case=case,
        evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        decision=decision,
        confidence=V2Confidence.HIGH,
        reason_code=reason_code,
        conflict_classes=conflict_classes,
        matched_attributes=(),
        conflicting_attributes=(),
        missing_critical_attributes=(),
        attempts=attempts,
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
    return record

def _payload_and_digest(record) -> tuple[dict, str]:
    payload = encode_semantic_decision_record(record)
    return payload, canonical_payload_digest(payload)

def _artifact(
    assessment_index: int,
    record,
    *,
    ledger_row_id: str | None = None,
    advisory_class: V2AdvisoryClass = V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
) -> ReviewedPriceIndexAuthorization:
    """A consistent artifact over the bound assessment (the verified
    persisted content — for the pure boundary's own contract tests)."""
    observation = ASSESSMENTS[assessment_index].normalized_listing.observation
    payload, digest = _payload_and_digest(record)
    return ReviewedPriceIndexAuthorization(
        contract_version=REVIEWED_PRICE_V2_CONTRACT,
        run_id=RUN_ID,
        assessment_index=assessment_index,
        advisory_class=advisory_class,
        candidate_id=str(uuid.uuid4()),
        source_url=observation.source_url,
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=observation.product_title or "",
        candidate_mpn_field=observation.manufacturer_part_number_text or "",
        candidate_sku=observation.sku_text or "",
        evidence_source=ASSESSMENTS[assessment_index].candidate_evidence_source.value,
        review_state="CONFIRMED",
        ledger_row_id=ledger_row_id or str(uuid.uuid4()),
        ledger_row_schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        ledger_payload=payload,
        ledger_payload_digest=digest,
        ledger_record=record,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
    )
# The bound records for the two in-triple confirmations (U1 at index 1,
# U2 at index 2) — the equivalence population.
RECORD_U1 = _build_record(OBS_U1, assessment_index=1)
RECORD_U2 = _build_record(OBS_U2, assessment_index=2)
ART_U1 = _artifact(1, RECORD_U1)
ART_U2 = _artifact(2, RECORD_U2)
# ---------------------------------------------------------------------------
# The versioned contract constants
# ---------------------------------------------------------------------------

class TestContractConstants:
    def test_the_versioned_contract_strings_are_pinned(self) -> None:
        # Any future change is a new version, never an in-place edit.
        assert REVIEWED_PRICE_V2_CONTRACT == "reviewed-price/2"
        assert COMPACT_QUOTE_V2_CONTRACT == "compact-quote/2"

    def test_the_suspected_variant_label_and_sales_unit_display_are_pinned(
        self,
    ) -> None:
        assert SUSPECTED_VARIANT_OFFER_LABEL == (
            "Suspected variant — pending verification"
        )
        assert SALES_UNIT_UNKNOWN_DISPLAY == "Sales unit unknown — not normalized"
# ---------------------------------------------------------------------------
# The typed artifact invariants (R3 as amended by B2-B)
# ---------------------------------------------------------------------------

class TestArtifactInvariants:
    def test_a_consistent_artifact_passes_the_pure_boundary(self) -> None:
        # R3 AS AMENDED (pinned): an internally consistent artifact
        # (digest anchor verified over the embedded payload, strict
        # decode equal to the embedded record, five-axis constant,
        # universal binding, provenance binding, SAME_PRODUCT class,
        # CONFIRMED state) PASSES the pure in-memory checks — the pure
        # layer validates internal consistency, provenance, and
        # supported contract shape ONLY. It does NOT establish database
        # row existence, authenticity, or the actual human
        # confirmation: that is the trusted persisted-state minting
        # lineage, which no pure code can re-derive from the artifact
        # alone. This pin records the amended R3 truth — a future
        # change that claims pure-code detection of a coherent
        # fabrication contradicts the architecture.
        assessment = validate_reviewed_price_authorization(
            ART_U1, request=PRICE_RESULT.request, assessments=ASSESSMENTS
        )
        assert assessment is ASSESSMENTS[1]

    def test_a_fabricated_artifact_passes_the_pure_in_memory_checks(self) -> None:
        # The R3-AS-AMENDED property, demonstrated directly: the
        # artifact above was NOT minted by the trusted service — it was
        # constructed here in memory over encoded records. The v2
        # boundary accepts it for calculation (internal consistency
        # holds); the calculation result carries no price authority
        # because the minting lineage is absent. Pinned so the pure
        # layer never drifts into claiming to detect this.
        result = aggregate_reviewed_listing_prices_v2(
            PRICE_RESULT.request,
            ASSESSMENTS,
            (ART_U1,),
        )
        assert result.buckets[0].human_confirmed_count == 1

    def test_the_contract_version_is_exactly_reviewed_price_2(self) -> None:
        with pytest.raises(ValueError, match="reviewed-price/2"):
            _with(ART_U1, contract_version="reviewed-price/1")

    def test_a_variant_class_artifact_is_out_of_contract_here(self) -> None:
        with pytest.raises(ValueError, match="V2_ADVISORY_SAME_PRODUCT only"):
            _with(
                ART_U1,
                advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
            )

    def test_a_non_confirmed_review_state_is_refused(self) -> None:
        with pytest.raises(ValueError, match="CONFIRMED"):
            _with(ART_U1, review_state="UNREVIEWED")

    def test_a_negative_or_bool_assessment_index_is_refused(self) -> None:
        with pytest.raises(ValueError):
            _with(ART_U1, assessment_index=-1)
        with pytest.raises(ValueError):
            _with(ART_U1, assessment_index=True)

    def test_a_non_canonical_run_or_row_uuid_is_refused(self) -> None:
        with pytest.raises(ValueError):
            _with(ART_U1, run_id="not-a-uuid")
        with pytest.raises(ValueError):
            _with(ART_U1, ledger_row_id="not-a-uuid")

    def test_a_tampered_digest_anchor_is_refused(self) -> None:
        with pytest.raises(ValueError, match="digest anchor"):
            _with(ART_U1, ledger_payload_digest="0" * 64)

    def test_a_payload_that_decodes_to_a_different_record_is_refused(self) -> None:
        other = _build_record(OBS_U1, assessment_index=1)
        # Same encoding input shape; the digest of U1's payload with
        # U2's embedded record is internally inconsistent.
        with pytest.raises(ValueError, match="different typed"):
            _with(ART_U1, ledger_record=RECORD_U2)

    def test_a_wrong_five_axis_binding_is_refused(self) -> None:
        wrong = tuple(list(V2_PERF_CONTRACT_BINDING))
        wrong = wrong[:4] + (wrong[4] + "x",)
        with pytest.raises(ValueError, match="five-axis"):
            _with(ART_U1, ledger_contract_binding=wrong)

    def test_a_wrong_run_binding_in_the_embedded_record_is_refused(self) -> None:
        # Rebuild under a foreign run id: the universal binding of the
        # embedded record no longer agrees with the artifact's run.
        foreign = _build_record(OBS_U1, assessment_index=1)
        payload, digest = _payload_and_digest(foreign)
        with pytest.raises(ValueError, match="universal binding"):
            ReviewedPriceIndexAuthorization(
                contract_version=REVIEWED_PRICE_V2_CONTRACT,
                run_id=str(uuid.uuid4()),
                assessment_index=1,
                advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
                candidate_id=str(uuid.uuid4()),
                source_url=ASSESSMENTS[1].normalized_listing.observation.source_url,
                target_mpn=REQUEST.manufacturer_part_number,
                target_description=REQUEST.description,
                candidate_title=OBS_U1.product_title or "",
                candidate_mpn_field="",
                candidate_sku="",
                evidence_source=ASSESSMENTS[1].candidate_evidence_source.value,
                review_state="CONFIRMED",
                ledger_row_id=str(uuid.uuid4()),
                ledger_row_schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
                ledger_payload=payload,
                ledger_payload_digest=digest,
                ledger_record=foreign,
                ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
            )

def _with(artifact: ReviewedPriceIndexAuthorization, **overrides):
    fields = {
        "contract_version": artifact.contract_version,
        "run_id": artifact.run_id,
        "assessment_index": artifact.assessment_index,
        "advisory_class": artifact.advisory_class,
        "candidate_id": artifact.candidate_id,
        "source_url": artifact.source_url,
        "target_mpn": artifact.target_mpn,
        "target_description": artifact.target_description,
        "candidate_title": artifact.candidate_title,
        "candidate_mpn_field": artifact.candidate_mpn_field,
        "candidate_sku": artifact.candidate_sku,
        "evidence_source": artifact.evidence_source,
        "review_state": artifact.review_state,
        "ledger_row_id": artifact.ledger_row_id,
        "ledger_row_schema_version": artifact.ledger_row_schema_version,
        "ledger_payload": artifact.ledger_payload,
        "ledger_payload_digest": artifact.ledger_payload_digest,
        "ledger_record": artifact.ledger_record,
        "ledger_contract_binding": artifact.ledger_contract_binding,
    }
    fields.update(overrides)
    return ReviewedPriceIndexAuthorization(**fields)
# ---------------------------------------------------------------------------
# The bare-input refusal (the v2 authority shape)
# ---------------------------------------------------------------------------

class TestPureBoundaryRefusals:
    @pytest.mark.parametrize(
        "substitute",
        [
            frozenset({1, 2}),
            {1, 2},
            [1],
            (1,),
            1,
            "1",
            uuid.UUID(RUN_ID),
            None,
            object(),
        ],
    )
    def test_aggregate_v2_refuses_every_bare_or_substitute_index_shape(
        self, substitute
    ) -> None:
        with pytest.raises((TypeError, ValueError)):
            aggregate_reviewed_listing_prices_v2(
                PRICE_RESULT.request, ASSESSMENTS, substitute
            )

    def test_aggregate_v2_requires_the_request_and_assessments_types(self) -> None:
        with pytest.raises(TypeError):
            aggregate_reviewed_listing_prices_v2(
                "MZ-QL23T800", ASSESSMENTS, (ART_U1,)
            )
        with pytest.raises(TypeError):
            aggregate_reviewed_listing_prices_v2(
                PRICE_RESULT.request, list(ASSESSMENTS), (ART_U1,)
            )

    @pytest.mark.parametrize(
        "substitute",
        [frozenset({1}), [1], (1,), 1, None, {"candidate_id": RUN_ID}],
    )
    def test_project_v2_refuses_every_bare_or_substitute_index_shape(
        self, substitute
    ) -> None:
        with pytest.raises(CompactQuoteProjectionError):
            project_human_confirmed_rows_v2(PRICE_RESULT, substitute)

    def test_validate_refuses_a_non_artifact_and_a_stale_binding(self) -> None:
        with pytest.raises(TypeError):
            validate_reviewed_price_authorization(
                frozenset({1}),
                request=PRICE_RESULT.request,
                assessments=ASSESSMENTS,
            )
        # An internally consistent artifact whose bound index is out of
        # range for the supplied assessments (stale binding — the
        # record itself is rebuilt at the foreign index, so only the
        # index-range check can catch it; the provenance fields carry
        # the U1 observation's values, irrelevant at that point).
        stale_record = _build_record(OBS_U1, assessment_index=99)
        stale_payload, stale_digest = _payload_and_digest(stale_record)
        stale = ReviewedPriceIndexAuthorization(
            contract_version=REVIEWED_PRICE_V2_CONTRACT,
            run_id=RUN_ID,
            assessment_index=99,
            advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            candidate_id=str(uuid.uuid4()),
            source_url=OBS_U1.source_url,
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title=OBS_U1.product_title or "",
            candidate_mpn_field="",
            candidate_sku="",
            evidence_source="TITLE_TEXT",
            review_state="CONFIRMED",
            ledger_row_id=str(uuid.uuid4()),
            ledger_row_schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
            ledger_payload=stale_payload,
            ledger_payload_digest=stale_digest,
            ledger_record=stale_record,
            ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        )
        with pytest.raises(ValueError, match="out of range"):
            validate_reviewed_price_authorization(
                stale,
                request=PRICE_RESULT.request,
                assessments=ASSESSMENTS,
            )
        with pytest.raises(ValueError, match="provenance"):
            validate_reviewed_price_authorization(
                _with(ART_U1, candidate_title="tampered title"),
                request=PRICE_RESULT.request,
                assessments=ASSESSMENTS,
            )
# ---------------------------------------------------------------------------
# The authorization-to-calculation binding (B2-B-FU1 F1): the pure
# boundary reuses the existing B1/B2 complete evidence-binding and
# classification rules over the EMBEDDED ledger content and the ACTUAL
# calculation inputs — identical structural fields with a different
# description / price, an inconsistent request description, an
# incompatible ledger decision, and variant / non-admitted ledger
# content are all refused; duplicate authorization indices are refused
# in both the aggregation and the quote projection.
# ---------------------------------------------------------------------------


def _assessments_with(index: int, observation) -> tuple:
    """The module's assessments with one position swapped for a
    re-assessed observation (same structural fields, different content
    — the stale / foreign calculation input)."""
    swapped = assess_listing_identity(
        REQUEST, normalize_listing_observation(observation)
    )
    return ASSESSMENTS[:index] + (swapped,) + ASSESSMENTS[index + 1 :]


class TestAuthorizationCalculationBinding:
    def test_a_different_request_description_is_refused(self) -> None:
        # The artifact's persisted target description (and the ledger's
        # recorded target description) bind the ORIGINAL request; a
        # calculation request describing a different target is refused
        # even though every structural candidate field agrees.
        other_request = ResearchRequest(
            "MZ-QL23T800", "a completely different target product"
        )
        with pytest.raises(ValueError, match="target description"):
            validate_reviewed_price_authorization(
                ART_U1,
                request=other_request,
                assessments=ASSESSMENTS,
            )

    def test_an_absent_request_description_is_refused_when_recorded(
        self,
    ) -> None:
        # Joint absence is agreement; one-sided absence is not: a
        # request with no recorded description cannot be the target of
        # an artifact that carries a recorded one.
        no_description_request = ResearchRequest("MZ-QL23T800", "")
        with pytest.raises(ValueError, match="target description"):
            validate_reviewed_price_authorization(
                ART_U1,
                request=no_description_request,
                assessments=ASSESSMENTS,
            )

    def test_identical_structural_fields_with_a_different_price_is_refused(
        self,
    ) -> None:
        # The complete commercial evidence binding (the existing B1/
        # B2 rule, single-sourced): the embedded ledger recorded the
        # U1 observation's published price (1500 USD); a calculation
        # input with the IDENTICAL structural fields (source URL,
        # title, MPN field, SKU, evidence source) but a different
        # published price is a different observation and is refused.
        obs_different_price = _observation(
            "https://example.com/u1",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="1900",
        )
        swapped = _assessments_with(1, obs_different_price)
        with pytest.raises(ValueError, match="complete evidence binding"):
            validate_reviewed_price_authorization(
                ART_U1, request=PRICE_RESULT.request, assessments=swapped
            )

    def test_identical_structural_fields_with_a_different_candidate_description_is_refused(
        self,
    ) -> None:
        # The complete product evidence binding (the A1 raw
        # description channel): the embedded ledger recorded the U1
        # observation (no published description); a calculation input
        # with the identical structural fields but a different raw
        # description is refused.
        obs_different_description = _observation(
            "https://example.com/u1",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            description_text="a different raw product description",
        )
        swapped = _assessments_with(1, obs_different_description)
        with pytest.raises(ValueError, match="complete evidence binding"):
            validate_reviewed_price_authorization(
                ART_U1, request=PRICE_RESULT.request, assessments=swapped
            )

    def test_an_incompatible_ledger_decision_is_refused(self) -> None:
        # The embedded ledger's recorded decision is re-derived through
        # the existing B1 classification rules (the frozen decision
        # table): a NO_MATCH record carrying the ALWAYS_HARD
        # PRODUCT_FAMILY conflict re-derives to a bounded refusal —
        # non-admitted ledger content never reaches same-product
        # calculation.
        from product_intelligence.research import ConflictClass

        nomatch_record = _build_record(
            OBS_U1,
            assessment_index=1,
            decision=V2SemanticDecision.NO_MATCH,
            conflict_classes=frozenset({ConflictClass.PRODUCT_FAMILY}),
        )
        artifact = _artifact(1, nomatch_record)
        with pytest.raises(ValueError, match="re-derives to"):
            validate_reviewed_price_authorization(
                artifact, request=PRICE_RESULT.request, assessments=ASSESSMENTS
            )

    def test_a_variant_class_ledger_is_refused(self) -> None:
        # A MATCH record carrying the REVIEWABLE REVISION_OR_SUFFIX
        # conflict re-derives to the VARIANT_SUSPECTED class: variant
        # ledger content never reaches same-product calculation (the
        # artifact's class field cannot override the re-derivation).
        from product_intelligence.research import ConflictClass

        variant_record = _build_record(
            OBS_U1,
            assessment_index=1,
            conflict_classes=frozenset({ConflictClass.REVISION_OR_SUFFIX}),
        )
        artifact = _artifact(1, variant_record)
        with pytest.raises(
            ValueError, match="V2_ADVISORY_VARIANT_SUSPECTED"
        ):
            validate_reviewed_price_authorization(
                artifact, request=PRICE_RESULT.request, assessments=ASSESSMENTS
            )

    def test_duplicate_authorization_indices_are_refused_in_the_aggregation(
        self,
    ) -> None:
        # One assessment, one authorization: two artifacts at the same
        # index (each individually valid) are refused — the listing
        # must not count twice in the reviewed buckets.
        twin = _artifact(1, RECORD_U1)  # fresh candidate / row ids
        assert twin.candidate_id != ART_U1.candidate_id
        with pytest.raises(ValueError, match="duplicate authorization"):
            aggregate_reviewed_listing_prices_v2(
                PRICE_RESULT.request, ASSESSMENTS, (ART_U1, twin)
            )

    def test_duplicate_authorization_indices_are_refused_in_the_quote_projection(
        self,
    ) -> None:
        # The compact-quote/2 projection must not silently deduplicate:
        # two artifacts at the same index would otherwise project two
        # identical human-confirmed rows for one listing.
        twin = _artifact(1, RECORD_U1)
        with pytest.raises(CompactQuoteProjectionError, match="duplicate"):
            project_human_confirmed_rows_v2(PRICE_RESULT, (ART_U1, twin))

    def test_the_bound_artifact_still_passes_with_the_verified_inputs(
        self,
    ) -> None:
        # Positive control (the strengthened boundary): the consistent
        # artifact over its own recorded observation + the bound
        # request still passes — the R3-AS-AMENDED property is
        # preserved (internal consistency + input binding; database
        # authenticity remains the minting lineage's, never the pure
        # layer's).
        assessment = validate_reviewed_price_authorization(
            ART_U1, request=PRICE_RESULT.request, assessments=ASSESSMENTS
        )
        assert assessment is ASSESSMENTS[1]
        rows = project_human_confirmed_rows_v2(PRICE_RESULT, (ART_U1,))
        assert len(rows) == 1
        assert rows[0].price_amount == Decimal("1500")
# ---------------------------------------------------------------------------
# The IDENTICAL frozen 4A arithmetic over the authorized index set
# ---------------------------------------------------------------------------

class TestV2AggregationFrozenArithmetic:
    def test_a_single_confirmed_listing_produces_the_frozen_single_bucket(
        self,
    ) -> None:
        # One U1-shaped listing only: the confirmed index is the whole
        # population — the frozen single-listing bucket.
        obs = _observation(
            "https://example.com/single",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="1500",
        )
        assessments = (
            assess_listing_identity(REQUEST, normalize_listing_observation(obs)),
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        artifact = _artifact_for(
            0, _build_record(obs, assessment_index=0), price_result.request, assessments
        )
        result = aggregate_reviewed_listing_prices_v2(
            price_result.request, assessments, (artifact,)
        )
        assert len(result.buckets) == 1
        bucket = result.buckets[0]
        assert bucket.currency_code == "USD"
        assert bucket.count == 1
        assert bucket.deterministic_count == 0
        assert bucket.human_confirmed_count == 1
        assert bucket.low == bucket.median == bucket.high
        assert (
            bucket.low
            == price_result.assessments[0].normalized_listing.price_amount
        )
        # count < 3: no market range, LOW confidence.
        assert bucket.market_range_low is None
        assert bucket.market_range_high is None
        assert bucket.confidence is ConfidenceLevel.LOW
        assert result.verification_status is VerificationStatus.VERIFIED
        assert result.exclusions == ()

    def test_non_authorized_listings_are_excluded_with_the_truthful_reason(
        self,
    ) -> None:
        # Over the full population with only U1 confirmed: the U2 and
        # U4 listings (rejected, not authorized) are excluded at the
        # identity gate with origin=None — never silently dropped.
        result = aggregate_reviewed_listing_prices_v2(
            PRICE_RESULT.request, ASSESSMENTS, (ART_U1,)
        )
        excluded_by_index = {
            ASSESSMENTS.index(e.assessment): e for e in result.exclusions
        }
        assert set(excluded_by_index) == {2, 3}
        for exclusion in excluded_by_index.values():
            assert (
                exclusion.reason
                is PriceAggregationExclusionReason.IDENTITY_NOT_ACCEPTED
            )
            assert exclusion.origin is None

    def test_confirmed_and_deterministic_mix_into_one_bucket_with_the_frozen_split(
        self,
    ) -> None:
        # idx 0 (ACCEPTED, $1000) is deterministic; idx 1 (U1, $1500)
        # is human-confirmed: the frozen bucket arithmetic over both.
        result = aggregate_reviewed_listing_prices_v2(
            PRICE_RESULT.request, ASSESSMENTS, (ART_U1,)
        )
        bucket = result.buckets[0]
        assert bucket.deterministic_count == 1
        assert bucket.human_confirmed_count == 1
        assert bucket.count == 2
        assert bucket.low == PRICE_RESULT.assessments[0].normalized_listing.price_amount
        assert bucket.high == PRICE_RESULT.assessments[1].normalized_listing.price_amount

    def test_a_confirmed_listing_without_a_price_is_excluded_truthfully(self) -> None:
        obs = _observation(
            "https://example.com/noprice",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text=None,
            currency_text=None,
        )
        assessment = assess_listing_identity(REQUEST, normalize_listing_observation(obs))
        assessments = (assessment,)
        price_result = aggregate_listing_prices(REQUEST, assessments)
        record = _build_record(obs, assessment_index=0)
        artifact = _artifact_for(
            0, record, price_result.request, assessments
        )
        result = aggregate_reviewed_listing_prices_v2(
            price_result.request, assessments, (artifact,)
        )
        assert result.buckets == ()
        assert result.verification_status is VerificationStatus.UNKNOWN
        assert len(result.exclusions) == 1
        exclusion = result.exclusions[0]
        assert (
            exclusion.reason
            is PriceAggregationExclusionReason.NO_NUMERIC_PRICE
        )
        assert exclusion.origin is ReviewedListingOrigin.HUMAN_CONFIRMED
        # The authorization never disappears: the excluded assessment is
        # the authorized one (the truthful bounded reason, not a drop).
        assert exclusion.assessment is assessment

    def test_a_fabricated_human_confirmed_origin_without_authorization_is_refused(
        self,
    ) -> None:
        # A result-level invariant: a HUMAN_CONFIRMED entry at an
        # assessment with no embedded authorization cannot be
        # constructed (the versioned origin rule — the FU3B triple is
        # NOT the v2 identity authority).
        _raise_fabricated_origin(ASSESSMENTS[1])

def _raise_fabricated_origin(assessment) -> None:
    from product_intelligence.research.semantic_v2_price_authority import (
        ReviewedPriceAggregationResultV2,
        ReviewedPriceAggregateBucketV2,
        ReviewedPriceEntryV2,
    )
    entry = ReviewedPriceEntryV2(
        assessment=assessment, origin=ReviewedListingOrigin.HUMAN_CONFIRMED
    )
    norm = assessment.normalized_listing
    with pytest.raises(ValueError, match="fabricated origin"):
        ReviewedPriceAggregationResultV2(
            contract_version=REVIEWED_PRICE_V2_CONTRACT,
            request=REQUEST,
            assessments=(assessment,),
            authorizations=(),
            buckets=(
                ReviewedPriceAggregateBucketV2(
                    currency_code=norm.currency_code,
                    condition=norm.condition,
                    assessments=(assessment,),
                    entries=(entry,),
                    count=1,
                    deterministic_count=0,
                    human_confirmed_count=1,
                    low=norm.price_amount,
                    median=norm.price_amount,
                    high=norm.price_amount,
                    market_range_low=None,
                    market_range_high=None,
                    confidence=ConfidenceLevel.LOW,
                ),
            ),
            exclusions=(),
            verification_status=VerificationStatus.VERIFIED,
        )

def _artifact_for(
    assessment_index: int,
    record,
    request: ResearchRequest,
    assessments: tuple,
) -> ReviewedPriceIndexAuthorization:
    observation = assessments[assessment_index].normalized_listing.observation
    payload, digest = _payload_and_digest(record)
    return ReviewedPriceIndexAuthorization(
        contract_version=REVIEWED_PRICE_V2_CONTRACT,
        run_id=RUN_ID,
        assessment_index=assessment_index,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        candidate_id=str(uuid.uuid4()),
        source_url=observation.source_url,
        target_mpn=request.manufacturer_part_number,
        target_description=request.description,
        candidate_title=observation.product_title or "",
        candidate_mpn_field=observation.manufacturer_part_number_text or "",
        candidate_sku=observation.sku_text or "",
        evidence_source=assessments[assessment_index].candidate_evidence_source.value,
        review_state="CONFIRMED",
        ledger_row_id=str(uuid.uuid4()),
        ledger_row_schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
        ledger_payload=payload,
        ledger_payload_digest=digest,
        ledger_record=record,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
    )

class TestMarketRangeAndConfidence:
    def test_count_three_produces_the_market_range_and_medium_confidence(self) -> None:
        # Three confirmed U1-shaped listings at distinct prices in the
        # same (USD, NEW) bucket.
        obs_a = _observation(
            "https://example.com/ma",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="1000",
        )
        obs_b = _observation(
            "https://example.com/mb",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="1200",
        )
        obs_c = _observation(
            "https://example.com/mc",
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text="1600",
        )
        assessments = tuple(
            assess_listing_identity(REQUEST, normalize_listing_observation(o))
            for o in (obs_a, obs_b, obs_c)
        )
        price_result = aggregate_listing_prices(REQUEST, assessments)
        artifacts = tuple(
            _artifact_for(i, _build_record(obs, assessment_index=i), REQUEST, assessments)
            for i, obs in enumerate((obs_a, obs_b, obs_c))
        )
        result = aggregate_reviewed_listing_prices_v2(
            price_result.request, assessments, artifacts
        )
        bucket = result.buckets[0]
        assert bucket.count == 3
        assert bucket.low == assessments[0].normalized_listing.price_amount
        assert bucket.median == assessments[1].normalized_listing.price_amount
        assert bucket.high == assessments[2].normalized_listing.price_amount
        assert bucket.market_range_low == bucket.low
        assert bucket.market_range_high == bucket.high
        assert bucket.confidence is ConfidenceLevel.MEDIUM
# ---------------------------------------------------------------------------
# The V1 / V2 business-projection equivalence (acceptance 9)
# ---------------------------------------------------------------------------

class TestV1V2BusinessProjectionEquivalence:
    """For the same assessments + the same authorized index set inside
    the V1 eligibility shape (the frozen FU3B triple), the v2 business
    projection is EQUIVALENT to the frozen v1 business projection —
    bucket contents, arithmetic, exclusions, quote rows; the
    version-envelope metadata (contract framing, the embedded
    authorizations) is excluded from the comparison (FU3 F6 clarified)."""

    def test_the_reviewed_business_projection_is_equivalent(self) -> None:
        v1 = aggregate_reviewed_listing_prices(
            PRICE_RESULT.request, ASSESSMENTS, frozenset({1, 2})
        )
        v2 = aggregate_reviewed_listing_prices_v2(
            PRICE_RESULT.request, ASSESSMENTS, (ART_U1, ART_U2)
        )
        # The version envelope legitimately differs and is excluded.
        assert v2.contract_version == "reviewed-price/2"
        assert len(v2.authorizations) == 2
        assert len(v1.buckets) == len(v2.buckets) == 1
        b1, b2 = v1.buckets[0], v2.buckets[0]
        assert (
            b1.currency_code,
            b1.condition,
            b1.count,
            b1.deterministic_count,
            b1.human_confirmed_count,
            b1.low,
            b1.median,
            b1.high,
            b1.market_range_low,
            b1.market_range_high,
            b1.confidence,
        ) == (
            b2.currency_code,
            b2.condition,
            b2.count,
            b2.deterministic_count,
            b2.human_confirmed_count,
            b2.low,
            b2.median,
            b2.high,
            b2.market_range_low,
            b2.market_range_high,
            b2.confidence,
        )
        # Bucket membership + per-listing origin (the frozen business
        # projection, entry for entry).
        assert tuple(b1.assessments) == tuple(b2.assessments)
        assert tuple(
            (a, e.origin.value) for a, e in zip(b1.assessments, b1.entries)
        ) == tuple(
            (a, e.origin.value) for a, e in zip(b2.assessments, b2.entries)
        )
        # Exclusions: same assessments, same reasons, same origins.
        # (The U4 listing is the only non-bucketed member of the
        # population — the identity gate, origin None.)
        assert len(v1.exclusions) == len(v2.exclusions) == 1
        v1_excl = {
            ASSESSMENTS.index(e.assessment): (e.reason.value, e.origin.value if e.origin else None)
            for e in v1.exclusions
        }
        v2_excl = {
            ASSESSMENTS.index(e.assessment): (e.reason.value, e.origin.value if e.origin else None)
            for e in v2.exclusions
        }
        assert v1_excl == v2_excl
        # Verification status: the frozen rule, identical.
        assert v1.verification_status is v2.verification_status

    def test_the_human_confirmed_quote_rows_are_equivalent(self) -> None:
        v1_rows = project_human_confirmed_rows(
            PRICE_RESULT, frozenset({1, 2})
        )
        v2_rows = project_human_confirmed_rows_v2(
            PRICE_RESULT, (ART_U1, ART_U2)
        )
        assert len(v1_rows) == len(v2_rows) == 2
        for row1, row2 in zip(v1_rows, v2_rows):
            assert (
                row1.source,
                row1.source_type,
                row1.price_original,
                row1.price_amount,
                row1.price_currency,
                row1.usd_equivalent,
                row1.usd_equivalent_amount,
                row1.inventory,
                row1.brand_new,
                row1.note,
            ) == (
                row2.source,
                row2.source_type,
                row2.price_original,
                row2.price_amount,
                row2.price_currency,
                row2.usd_equivalent,
                row2.usd_equivalent_amount,
                row2.inventory,
                row2.brand_new,
                row2.note,
            )

    def test_the_v1_guard_still_refuses_the_out_of_triple_index(self) -> None:
        # The equivalence population is INSIDE the V1 eligibility
        # shape; the v1 FU3B guard is untouched and still fails closed
        # for the out-of-triple U4 index (a v2-authorized U4 index must
        # never be routed through the v1 function — the version-first
        # dispatch owns it).
        with pytest.raises(ValueError, match="human-review eligible"):
            aggregate_reviewed_listing_prices(
                PRICE_RESULT.request, ASSESSMENTS, frozenset({3})
            )
# ---------------------------------------------------------------------------
# The bounded suspected-variant offer (display evidence only)
# ---------------------------------------------------------------------------

class TestVariantOfferAndSalesUnit:
    def _offer(self, **overrides) -> V2VariantOffer:
        fields = dict(
            label=SUSPECTED_VARIANT_OFFER_LABEL,
            advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
            run_id=RUN_ID,
            candidate_id=str(uuid.uuid4()),
            assessment_index=2,
            product_title="MZ-QL23T800B Enterprise NVMe SSD 3.84TB",
            source_url="https://example.com/variant",
            seller_name=None,
            candidate_mpn_field="MZ-QL23T800B",
            candidate_sku="",
            evidence_source="EXPLICIT_MPN_FIELD",
            conflict_dimensions=("REVISION_OR_SUFFIX",),
            price_amount=None,
            price_currency=None,
            availability="IN_STOCK",
            condition="NEW",
            sales_unit_display=SALES_UNIT_UNKNOWN_DISPLAY,
            sales_unit_quantity=None,
            review_state="CONFIRMED",
            reviewed_at=None,
            snapshot_published_at=None,
        )
        fields.update(overrides)
        return V2VariantOffer(**fields)

    def test_the_label_is_the_explicit_suspected_variant_label(self) -> None:
        assert self._offer().label == SUSPECTED_VARIANT_OFFER_LABEL

    def test_the_verified_tier_is_unconstructible_before_sv2_c(self) -> None:
        with pytest.raises(ValueError, match="SV2-C"):
            self._offer(
                advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_VERIFIED
            )
        with pytest.raises(ValueError, match="label"):
            self._offer(label="Verified variant — CAPACITY")

    def test_a_same_product_class_is_out_of_contract_for_an_offer(self) -> None:
        with pytest.raises(ValueError, match="VARIANT_SUSPECTED"):
            self._offer(
                advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT
            )

    def test_only_the_persisted_confirmed_state_is_projected(self) -> None:
        with pytest.raises(ValueError, match="CONFIRMED"):
            self._offer(review_state="UNREVIEWED")

    def test_a_price_without_a_currency_is_preserved(self) -> None:
        # B2-B-FU1 F2 (corrected contract — replaces the half-recorded
        # refusal): the normalizer legitimately supports a price without
        # a currency; the offer preserves the recorded amount and the
        # explicit absence of the currency — no fabricated currency, no
        # normalized unit price.
        from decimal import Decimal
        offer = self._offer(price_amount=Decimal("1500"))
        assert offer.price_amount == Decimal("1500")
        assert offer.price_currency is None

    def test_a_currency_without_a_valid_price_is_preserved(self) -> None:
        # The independently missing amount: the recorded currency is
        # preserved with the explicit absence of the amount — no
        # fabricated amount, no normalized unit price.
        from decimal import Decimal
        offer = self._offer(price_amount=None, price_currency="USD")
        assert offer.price_amount is None
        assert offer.price_currency == "USD"

    def test_a_fabricated_currency_is_unrepresentable(self) -> None:
        # An empty / non-string currency is not a recorded value: the
        # display layer must never be handed a fabricated or
        # degenerate currency.
        from decimal import Decimal
        with pytest.raises(ValueError, match="currency"):
            self._offer(price_amount=Decimal("1500"), price_currency="")
        with pytest.raises(TypeError, match="price_currency"):
            self._offer(price_currency=3)

    def test_conflict_dimensions_must_be_the_recorded_non_empty_tuple(self) -> None:
        with pytest.raises(ValueError):
            self._offer(conflict_dimensions=())
        with pytest.raises(ValueError):
            self._offer(conflict_dimensions=("REVISION_OR_SUFFIX", ""))

    def test_the_sales_unit_unknown_display_is_never_normalized(self) -> None:
        channel = CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.UNAVAILABLE,
            kind=None,
            quantity=None,
            raw_detail=None,
            source=None,
        )
        display, quantity = format_v2_sales_unit_evidence(channel)
        assert display == SALES_UNIT_UNKNOWN_DISPLAY
        assert quantity is None
        # An unknown unit is never treated as a single unit (no
        # per-unit price is derivable from it).

    def test_an_observed_sales_unit_displays_the_recorded_kind_and_quantity(self) -> None:
        from product_intelligence.research.semantic_v2 import (
            CandidateEvidenceSourceV2,
        )
        channel = CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.OBSERVED,
            kind=SalesUnitKindV2.PACK_QUANTITY,
            quantity=12,
            raw_detail="12 pack",
            source=CandidateEvidenceSourceV2.PUBLISHED_STRUCTURED_FIELD,
        )
        display, quantity = format_v2_sales_unit_evidence(channel)
        assert quantity == 12
        assert "PACK_QUANTITY" in display
        assert "12" in display

    def test_a_single_unit_channel_carrying_a_quantity_is_refused(self) -> None:
        # quantity is bounded per kind: a SINGLE_UNIT channel forbids a
        # quantity (the frozen constructor rule — no invented state).
        with pytest.raises(ValueError):
            CandidateSalesUnitEvidenceV2(
                state=PackagingEvidenceStateV2.OBSERVED,
                kind=SalesUnitKindV2.SINGLE_UNIT,
                quantity=1,
                raw_detail="each",
                source=None,
            )

    def test_format_refuses_a_non_channel(self) -> None:
        with pytest.raises(TypeError):
            format_v2_sales_unit_evidence({"state": "UNAVAILABLE"})
# ---------------------------------------------------------------------------
# The partition container invariant
# ---------------------------------------------------------------------------

class TestPartitionInvariants:
    def _refusal(self, index: int, candidate_id: str | None = None) -> V2PartitionRefusal:
        return V2PartitionRefusal(
            candidate_id=candidate_id or str(uuid.uuid4()),
            assessment_index=index,
            reason=V2PartitionRefusalReason.REVERIFICATION_FAILED,
            detail="bounded refusal",
        )

    def test_one_index_in_at_most_one_partition(self) -> None:
        with pytest.raises(ValueError, match="BOTH"):
            V2ReviewPricePartitions(
                contract_version=REVIEWED_PRICE_V2_CONTRACT,
                run_id=RUN_ID,
                same_product_authorizations=(ART_U1,),
                variant_offers=(
                    V2VariantOffer(
                        label=SUSPECTED_VARIANT_OFFER_LABEL,
                        advisory_class=V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
                        run_id=RUN_ID,
                        candidate_id=str(uuid.uuid4()),
                        assessment_index=1,
                        product_title=None,
                        source_url="https://example.com/x",
                        seller_name=None,
                        candidate_mpn_field="",
                        candidate_sku="",
                        evidence_source="TITLE_TEXT",
                        conflict_dimensions=("CAPACITY",),
                        price_amount=None,
                        price_currency=None,
                        availability="IN_STOCK",
                        condition="NEW",
                        sales_unit_display=SALES_UNIT_UNKNOWN_DISPLAY,
                        sales_unit_quantity=None,
                        review_state="CONFIRMED",
                        reviewed_at=None,
                        snapshot_published_at=None,
                    ),
                ),
                refusals=(),
            )

    def test_a_duplicate_authorization_index_is_refused(self) -> None:
        with pytest.raises(ValueError, match="duplicate"):
            V2ReviewPricePartitions(
                contract_version=REVIEWED_PRICE_V2_CONTRACT,
                run_id=RUN_ID,
                same_product_authorizations=(ART_U1, _with(ART_U1)),
                variant_offers=(),
                refusals=(),
            )

    def test_a_foreign_run_binding_is_refused(self) -> None:
        with pytest.raises(ValueError, match="different run"):
            V2ReviewPricePartitions(
                contract_version=REVIEWED_PRICE_V2_CONTRACT,
                run_id=str(uuid.uuid4()),
                same_product_authorizations=(ART_U1,),
                variant_offers=(),
                refusals=(),
            )

    def test_a_refused_index_is_in_neither_partition(self) -> None:
        with pytest.raises(ValueError, match="also authorized"):
            V2ReviewPricePartitions(
                contract_version=REVIEWED_PRICE_V2_CONTRACT,
                run_id=RUN_ID,
                same_product_authorizations=(ART_U1,),
                variant_offers=(),
                refusals=(self._refusal(1),),
            )

    def test_the_contract_version_is_pinned(self) -> None:
        with pytest.raises(ValueError, match="reviewed-price/2"):
            V2ReviewPricePartitions(
                contract_version="reviewed-price/1",
                run_id=RUN_ID,
                same_product_authorizations=(),
                variant_offers=(),
                refusals=(),
            )
