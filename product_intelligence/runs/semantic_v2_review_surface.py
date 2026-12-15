"""The trusted semantic-evaluation display surface (SV2-F).

A runs-owned, READ-ONLY, fail-closed projection of one run's PERSISTED
semantic-execution evidence for the report's bounded "Semantic evaluation"
presentation (the amendment's SV2-F spec: "not admitted — <reason>" /
recorded-decision review-surface states with ledger references; candidate
absence is never rendered as "no semantic evidence").

Trust model (the existing trusted read-side mechanisms, reused — not
duplicated):

* The caller instance contributes its IDENTIFIER ONLY. The service freshly
  loads the persisted ``ResearchRun`` (and its PERSISTED review engine
  policy column — the dispatch fact), the run's OWN
  ``PriceIntelligenceSnapshot`` (decoded at the recorded schema version,
  request identity verified), the run's ``SemanticDecisionRecord`` ledger
  rows, and the run's ``AiAssistedReviewCandidate`` rows.
* Every ledger row is verified before any fact of it is displayed:
  the whole-artifact digest anchor (``canonical_payload_digest`` vs the
  separate column), the strict universal codec decode (adapter dispatch —
  unknown / future contracts fail closed), and the binding to the verified
  assessment at the recorded index (the recorded source URL equals the
  assessment's source URL; the index is in range). A row that fails any
  step is displayed as UNVERIFIED — never as a decision, never repaired,
  never reinterpreted.
* The admission disposition over a persisted review candidate is the
  PERSISTED admission fact (the candidate's immutable
  ``v2_review_admission`` metadata — minted by the runs-owned producer
  under the frozen boundary) cross-checked against the verified ledger
  row by field equality (the metadata's ledger-row identity + payload
  digest). The display NEVER re-derives the admission: the B1 classifier
  firewall ("exactly one production call site of the pure derivation —
  inside the bound admission entry") is preserved, and the S2-A contract
  module remains contract-only (no production layer imports or even
  names it).
* B2-B-FU1 F1 consumer equivalence: when the caller (the report view)
  hands in its OWN freshly loaded snapshot + decoded result pair, the
  service proves COMPLETE EQUIVALENCE with its verified load (row
  identity, raw payload, schema version, publication instant, decoded
  result equality, request identity) — any disagreement fails the whole
  invocation closed. The presentation never mixes two different decodes.

Deterministic context (display facts only): for a verified V2 record the
recorded S2-A context (``case.identity_state`` / ``case.substate`` —
persisted, digest-verified) is displayed; for every other row the
persisted 3C assessment fields (decision / match type / rejection reason)
are displayed. The display never re-runs the S2-A derivation and never
claims a substate it does not have.

What this surface is NOT:

* not a new ledger, status framework, or background-job mechanism (it
  reads the persisted rows that already exist);
* not an authority: it grants no identity, no price, no review state —
  it displays the persisted, verified facts with bounded labels;
* not a V2_PRIMARY activation path: the policy column is read, never
  written, and ordinary runs are created V1_FIRST by the frozen intake;
* not a semantic re-evaluation: zero model calls, zero provider calls,
  zero live work of any kind.

Absence semantics (frozen S2-B contract, carried to the display): a
V2-eligible candidate with NO verified ledger row is displayed as
"no recorded semantic evaluation evidence" — absence is NOT proof that
the candidate was never evaluated, and it is NEVER displayed as
NO_MATCH, UNCERTAIN, or "not invoked".

Bounded display limitation (recorded): a persisted MATCH with no
candidate that the frozen boundary refused on the U4 no-MPN grounded bar
displays the generic bounded refusal ("the recorded match did not meet
the review-admission evidence bar for this shape") — the specific
grounded-bar sub-reason is re-derivable ONLY through the B1 classifier,
which this display must not invoke (the firewall above). Every other
refusal cell is displayed with its exact persisted-fact basis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final, Mapping

from product_intelligence.domain.enums import ResearchRunState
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
from product_intelligence.research.semantic_decision_v1 import (
    SemanticDecisionRecordV1,
)
from product_intelligence.research.semantic_decision_v2 import (
    SemanticDecisionRecordV2,
)
from product_intelligence.research.semantic_decision_v2_perf import (
    SemanticDecisionRecordV2Perf,
)
from product_intelligence.research.semantic_v2 import (
    is_v2_semantic_eligible,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    SemanticDecisionRecord,
)

__all__ = [
    "REVIEW_SURFACE_POLICY_V1_FIRST",
    "REVIEW_SURFACE_POLICY_V2_PRIMARY",
    "REVIEW_SURFACE_POLICY_UNVERIFIABLE",
    "ROW_RECORD_LEGACY_V1",
    "ROW_RECORD_NONE",
    "ROW_RECORD_UNVERIFIED",
    "ROW_RECORD_UNSUPPORTED_CONTRACT",
    "ROW_RECORD_VERIFIED_V2",
    "SURFACE_COMPLETED",
    "SURFACE_EVIDENCE_UNAVAILABLE",
    "SURFACE_IN_PROGRESS",
    "SURFACE_NO_APPLICABLE_CANDIDATES",
    "SURFACE_NO_PRICE_RESULT",
    "DISPOSITION_ADMITTED_SAME_PRODUCT",
    "DISPOSITION_ADMITTED_VARIANT_SUSPECTED",
    "DISPOSITION_EVIDENCE_ONLY",
    "DISPOSITION_EVIDENCE_UNAVAILABLE",
    "DISPOSITION_NOT_ADMITTED",
    "SemanticEvaluationRowSurface",
    "SemanticEvaluationSurfaceError",
    "SemanticEvaluationSummarySurface",
    "derive_semantic_evaluation_surface",
]

#: The persisted-policy facts the surface renders (the dispatch decision is
#: the PERSISTED column — never a caller's in-memory value).
REVIEW_SURFACE_POLICY_V1_FIRST: Final = REVIEW_ENGINE_POLICY_V1_FIRST
REVIEW_SURFACE_POLICY_V2_PRIMARY: Final = REVIEW_ENGINE_POLICY_V2_PRIMARY
#: The persisted policy is not one the surface interprets (fail closed —
#: no review-admission claim of any kind).
REVIEW_SURFACE_POLICY_UNVERIFIABLE: Final = "UNVERIFIABLE"

#: Run-level states (each is a persisted fact, never an inference).
SURFACE_IN_PROGRESS: Final = "IN_PROGRESS"
"""The persisted run lifecycle state is CREATED / RUNNING: research has
not completed, so no recorded semantic evaluation exists yet."""
SURFACE_NO_PRICE_RESULT: Final = "NO_PRICE_RESULT"
"""The persisted run is past the in-progress states but its price
result cannot be loaded, decoded, or request-identity-verified: the
recorded semantic evidence cannot be bound and displayed for this run
(the explicit unavailable state — never a decision, never "no
evaluations")."""
SURFACE_NO_APPLICABLE_CANDIDATES: Final = "NO_APPLICABLE_CANDIDATES"
"""The verified price result contains zero V2-eligible (deterministic-
uncertain) candidates: the V2 evaluation had no applicable population
(the frozen S2-C runtime is constructed lazily and makes zero calls in
this case)."""
SURFACE_EVIDENCE_UNAVAILABLE: Final = "EVIDENCE_UNAVAILABLE"
"""There are V2-eligible candidates but zero verified ledger rows:
NO RECORDED semantic evaluation evidence (the frozen S2-B absence
semantics — not proof of non-execution, never NO_MATCH / UNCERTAIN)."""
SURFACE_COMPLETED: Final = "COMPLETED"
"""At least one ledger row verified against the persisted evidence."""

#: Row-level record states (the verification outcome of one ledger row).
ROW_RECORD_NONE: Final = "NONE"
"""No ledger row at this (run, assessment_index)."""
ROW_RECORD_VERIFIED_V2: Final = "VERIFIED_V2"
"""The row's digest anchor verifies, the payload decodes strictly under
the recorded contract, and the record binds to the verified assessment."""
ROW_RECORD_LEGACY_V1: Final = "LEGACY_V1"
"""The row verifies and decodes under the V1 semantic contract — a
different version-owned schema. Displayed without V2 interpretation
(never reinterpreted)."""
ROW_RECORD_UNSUPPORTED_CONTRACT: Final = "UNSUPPORTED_CONTRACT"
"""The row verifies and decodes under a semantic contract this display
does not interpret (unknown or future)."""
ROW_RECORD_UNVERIFIED: Final = "UNVERIFIED"
"""The row's digest anchor fails, the payload does not decode strictly,
or the record does not bind to the verified assessment at the recorded
index (tampered / malformed / foreign / stale). No fact of the row is
displayed."""

#: Review-admission dispositions (bounded display facts — never authority).
DISPOSITION_EVIDENCE_ONLY: Final = "EVIDENCE_ONLY"
"""The run's persisted policy does not wire the V2 ledger to the review
workflow (V1_FIRST / uninterpretable policy): the recorded V2 evidence
is display-only. No admission or refusal is claimed."""
DISPOSITION_NOT_ADMITTED: Final = "NOT_ADMITTED"
"""No persisted review candidate at this index, over a verified record
whose persisted facts establish the bounded refusal (the display
labels the persisted-fact basis; the frozen boundary is the only
admission authority — the display never re-derives it)."""
DISPOSITION_ADMITTED_SAME_PRODUCT: Final = "ADMITTED_SAME_PRODUCT"
DISPOSITION_ADMITTED_VARIANT_SUSPECTED: Final = "ADMITTED_VARIANT_SUSPECTED"
"""The persisted review candidate (its immutable admission metadata —
minted by the runs-owned producer under the frozen boundary) admits
this index, and the metadata cross-checks the verified ledger row
(field equality: the named ledger-row identity + payload digest)."""
DISPOSITION_EVIDENCE_UNAVAILABLE: Final = "EVIDENCE_UNAVAILABLE"
"""The admission disposition cannot be verified from the persisted
state (no verified record; malformed / stale / foreign candidate
metadata; a persisted-state inconsistency the display must not
interpret). No disposition of any kind is claimed."""


class SemanticEvaluationSurfaceError(ValueError):
    """The trusted display surface encountered a bounded defect (the
    caller's snapshot load disagrees with the verified load, or the
    run's persisted state cannot be loaded at all). The caller renders
    the neutral unavailable state; the error NEVER propagates as a 500."""


@dataclass(frozen=True)
class SemanticEvaluationRowSurface:
    """One verified-assessment row of the semantic evaluation surface."""

    assessment_index: int
    # Persisted source identity (the verified assessment's observation).
    source_url: str
    product_title: "str | None"
    seller_name: "str | None"
    # Deterministic identity disposition facts (persisted — the 3C
    # decision / match type / rejection reason, or the RECORD's
    # recorded S2-A context when one verifies; deterministic code owns
    # identity, the model never does, and the display re-derives
    # nothing).
    deterministic_state: "str | None"
    deterministic_substate: "str | None"
    deterministic_match_type: "str | None"
    deterministic_rejection_reason: "str | None"
    v2_eligible: bool
    # Ledger record verification outcome (see the ROW_RECORD_* facts).
    record_state: str
    # Recorded V2 facts (None unless record_state is VERIFIED_V2).
    evaluation_state: "str | None"
    decision: "str | None"
    confidence: "str | None"
    reason_code: "str | None"
    conflict_classes: "tuple[str, ...]"
    matched_attributes: "tuple[tuple[str, str], ...]"
    conflicting_attributes: "tuple[tuple[str, str], ...]"
    missing_critical_attributes: "tuple[str, ...]"
    # Recorded provenance (the ledger's execution / contract sections).
    actual_provider: "str | None"
    actual_model: "str | None"
    prompt_version: "str | None"
    # Review candidate association (the persisted (run, index) binding).
    candidate_id: "str | None"
    review_state: "str | None"
    # Review-admission disposition (see the DISPOSITION_* facts) + the
    # bounded refusal basis (a persisted-fact label, when
    # disposition is NOT_ADMITTED).
    admission_disposition: str
    admission_refusal_reason: "str | None"


@dataclass(frozen=True)
class SemanticEvaluationSummarySurface:
    """The run-level semantic evaluation summary (the persisted facts +
    the reconciliation counts — each population counted exactly once)."""

    overall_state: str
    policy: str
    run_state: str
    # Reconciliation counts (persisted populations).
    assessment_count: int
    eligible_candidate_count: int
    recorded_row_count: int
    verified_v2_row_count: int
    unverified_row_count: int
    legacy_v1_row_count: int
    unsupported_contract_row_count: int
    evaluated_count: int
    match_count: int
    no_match_count: int
    uncertain_count: int
    runtime_failure_count: int
    not_evaluated_record_count: int
    assessments_without_recorded_evidence: int
    # The SEPARATE persisted review-candidate population (never counted
    # as evaluations).
    review_candidate_count: int
    review_pending_count: int
    review_confirmed_count: int
    review_rejected_count: int
    rows: "tuple[SemanticEvaluationRowSurface, ...]" = field(default=())


def _load_run_price_result(persisted_run: ResearchRun) -> tuple:
    """The run's OWN persisted snapshot, freshly loaded through an
    explicit run-bound query, decoded at the recorded schema version, and
    request-identity-verified (the same runs-owned load the B2-B
    partition service uses). Returns ``(snapshot, price_result)``; raises
    ``SemanticEvaluationSurfaceError`` on any bounded defect."""
    try:
        snapshot = PriceIntelligenceSnapshot.objects.get(
            run_id=persisted_run.id
        )
    except PriceIntelligenceSnapshot.DoesNotExist:
        raise SemanticEvaluationSurfaceError(
            f"run {persisted_run.id} has no persisted "
            "PriceIntelligenceSnapshot; the recorded semantic evaluation "
            "evidence cannot be bound for display (fail closed)"
        ) from None
    try:
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
    except PriceResultCodecError as exc:
        raise SemanticEvaluationSurfaceError(
            f"run {persisted_run.id} persisted snapshot does not decode; "
            "the recorded semantic evaluation evidence cannot be bound for "
            f"display (fail closed): {exc}"
        ) from None
    if price_result.request != persisted_run.to_research_request():
        raise SemanticEvaluationSurfaceError(
            f"run {persisted_run.id} persisted snapshot's request identity "
            "disagrees with the run's canonical request; the recorded "
            "semantic evaluation evidence cannot be bound for display "
            "(fail closed)"
        )
    return snapshot, price_result


def _establish_consumer_equivalence(
    persisted_run: ResearchRun,
    verified_snapshot: PriceIntelligenceSnapshot,
    verified_price_result: PriceAggregationResult,
    consumer_snapshot: object,
    consumer_price_result: object,
) -> None:
    """B2-B-FU1 F1 pattern: the consumer's OWN freshly loaded pair must be
    COMPLETELY EQUIVALENT to the service's verified load — row identity,
    raw payload, schema version, publication instant, decoded result
    equality, request identity. Any disagreement fails closed."""
    if (
        not isinstance(consumer_snapshot, PriceIntelligenceSnapshot)
        or not isinstance(consumer_price_result, PriceAggregationResult)
    ):
        raise SemanticEvaluationSurfaceError(
            "the consumer's own snapshot load must be the persisted "
            "snapshot row + its decoded result pair (or not supplied at "
            "all); partial consumer evidence is not interpretable "
            "(fail closed)"
        )
    checks = (
        (consumer_snapshot.pk == verified_snapshot.pk, "row identity"),
        (
            consumer_snapshot.payload == verified_snapshot.payload,
            "raw payload",
        ),
        (
            consumer_snapshot.schema_version
            == verified_snapshot.schema_version,
            "schema version",
        ),
        (
            consumer_snapshot.created_at == verified_snapshot.created_at,
            "publication instant",
        ),
        (
            consumer_price_result == verified_price_result,
            "decoded result equality",
        ),
        (
            consumer_price_result.request == persisted_run.to_research_request(),
            "request identity",
        ),
    )
    for ok, name in checks:
        if not ok:
            raise SemanticEvaluationSurfaceError(
                f"the consumer's own snapshot load is not completely "
                f"equivalent to the verified load ({name} differs); the "
                "display surface fails closed rather than mixing two "
                "different decodes"
            )


def _verify_ledger_row(
    row: SemanticDecisionRecord,
    assessment,
) -> "tuple[str, object | None]":
    """Verify one ledger row against the verified assessment at the
    recorded index. Returns ``(record_state, record)`` where ``record``
    is the strictly decoded typed record (None unless verified)."""
    # 1. The whole-artifact digest anchor (the tamper backstop).
    if row.payload_digest != canonical_payload_digest(row.payload):
        return ROW_RECORD_UNVERIFIED, None
    # 2. Strict universal decode (adapter dispatch; unknown / future
    #    contracts fail closed).
    try:
        record = decode_semantic_decision_record(
            row.payload, schema_version=row.schema_version
        )
    except SemanticDecisionCodecError:
        return ROW_RECORD_UNVERIFIED, None
    # 3. The contract family the display interprets.
    if isinstance(record, SemanticDecisionRecordV1):
        return ROW_RECORD_LEGACY_V1, record
    if not isinstance(record, (SemanticDecisionRecordV2, SemanticDecisionRecordV2Perf)):
        return ROW_RECORD_UNSUPPORTED_CONTRACT, record
    # 4. The binding to the verified assessment at the recorded index
    #    (the recorded source URL is the run-bound identity).
    if (
        record.assessment_index != row.assessment_index
        or str(record.run_id) != str(row.run_id)
        or record.source_url != assessment.normalized_listing.observation.source_url
    ):
        return ROW_RECORD_UNVERIFIED, None
    return ROW_RECORD_VERIFIED_V2, record


def _three_c_deterministic_facts(assessment) -> "tuple[str | None, str | None, str | None, str | None]":
    """The PERSISTED 3C deterministic disposition of one assessment
    (decision / substate-or-None / match type / rejection reason — the
    frozen V1 vocabulary; no S2-A derivation)."""
    match_type = assessment.match_type.value
    rejection_reason = (
        assessment.rejection_reason.value
        if assessment.rejection_reason is not None
        else None
    )
    if assessment.decision.value == "ACCEPTED":
        # 3C accepts only on exact / normalized-exact identity.
        state = "DETERMINISTIC_VERIFIED"
        substate = (
            "V_EXACT"
            if assessment.match_type.value == "EXACT"
            else "V_NORMALIZED_EXACT"
        )
    elif assessment.decision.value == "REJECTED":
        state = None  # C1 vs U* is S2-A vocabulary — not claimed here
        substate = None
    else:
        state = None
        substate = None
    return state, substate, match_type, rejection_reason


def _recorded_context_facts(record) -> "tuple[str | None, str | None]":
    """The RECORD's recorded S2-A deterministic context (persisted,
    digest-verified) — displayed as a recorded fact, never re-derived."""
    case = record.case
    state = getattr(case, "identity_state", None)
    substate = getattr(case, "substate", None)
    return (
        state.value if state is not None else None,
        substate.value if substate is not None else None,
    )


def _admission_disposition(
    *,
    policy: str,
    ledger_row,
    record_state: str,
    record,
    candidate,
    candidate_facts,
) -> "tuple[str, str | None, str | None, str | None]":
    """The bounded review-admission disposition for one row — the
    PERSISTED admission facts only (see the module docstring for the
    firewall constraints). Returns
    ``(disposition, refusal_basis, candidate_id, review_state)``."""
    if policy != REVIEW_SURFACE_POLICY_V2_PRIMARY:
        # V1_FIRST / uninterpretable policy: the V2 ledger is recorded
        # evidence only — no admission or refusal is claimed. A persisted
        # candidate at this index (the V1 engine's review proposal) is
        # referenced for the cross-section association — never as a V2
        # admission.
        candidate_id = str(candidate.id) if candidate is not None else None
        review_state = candidate.review_state if candidate is not None else None
        return DISPOSITION_EVIDENCE_ONLY, None, candidate_id, review_state

    # V2_PRIMARY: the persisted candidate fact (if any) + the verified
    # record's persisted facts. The display never re-derives the
    # admission (the B1 classifier firewall).
    if candidate is not None:
        facts = candidate_facts.get(str(candidate.id))
        if facts is None:
            # No strictly decoded admission metadata (malformed field —
            # the view's recorded decode failed closed).
            return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        advisory_class = facts.get("advisory_class")
        if ledger_row is not None:
            if (
                facts.get("ledger_row_id") != str(ledger_row.id)
                or facts.get("ledger_payload_digest") != ledger_row.payload_digest
            ):
                # The metadata names a different ledger row (stale /
                # foreign metadata — fail closed).
                return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        if advisory_class == "V2_ADVISORY_SAME_PRODUCT":
            return (
                DISPOSITION_ADMITTED_SAME_PRODUCT,
                None,
                str(candidate.id),
                candidate.review_state,
            )
        if advisory_class == "V2_ADVISORY_VARIANT_SUSPECTED":
            return (
                DISPOSITION_ADMITTED_VARIANT_SUSPECTED,
                None,
                str(candidate.id),
                candidate.review_state,
            )
        # V2_ADVISORY_VARIANT_VERIFIED (unmintable before SV2-C) or any
        # other value: a persisted-state inconsistency — fail closed.
        return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None

    # No persisted candidate: the verified record's persisted facts
    # establish the bounded refusal cells (or the explicit unavailable
    # state).
    if record_state != ROW_RECORD_VERIFIED_V2 or record is None:
        return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
    state = record.evaluation_state.value
    if state == "NOT_EVALUATED":
        return (
            DISPOSITION_NOT_ADMITTED,
            "the persisted record states that no semantic call happened",
            None,
            None,
        )
    if state == "RUNTIME_FAILURE":
        return (
            DISPOSITION_NOT_ADMITTED,
            "the recorded evaluation failed at runtime (no decision was recorded)",
            None,
            None,
        )
    # state == "EVALUATED"
    decision = record.decision.value if record.decision is not None else None
    if decision == "NO_MATCH":
        return (
            DISPOSITION_NOT_ADMITTED,
            "the recorded decision is a different product",
            None,
            None,
        )
    if decision == "UNCERTAIN":
        return (
            DISPOSITION_NOT_ADMITTED,
            "the recorded decision could not determine the product",
            None,
            None,
        )
    if decision != "MATCH":
        return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
    # Recorded MATCH with no persisted candidate.
    if len(record.conflict_classes) > 0:
        # A persisted MATCH carrying recorded conflict classes has no
        # candidate: either the suspected-variant admission (a
        # reviewable conflict — the producer admits those) or the
        # hard-conflict policy (an ALWAYS_HARD class — unconstructible
        # at the frozen response constructors; a persisted record of
        # that shape is a tamper defense cell). The display cannot
        # distinguish the two severity sets without the S2-A contract
        # module (contract-only) — both persisted states are anomalies
        # at this binding: fail closed, no admission or clean refusal
        # claim.
        return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
    substate = None
    case = record.case
    recorded_substate = getattr(case, "substate", None)
    if recorded_substate is not None:
        substate = recorded_substate.value
    if substate == "U4_NO_MPN":
        # The frozen boundary admits a U4 same-product MATCH only over
        # the grounded evidence bar; a persisted refusal here is that
        # bar (the exact sub-reason is classifier-only — recorded
        # display limitation of the module docstring).
        return (
            DISPOSITION_NOT_ADMITTED,
            "the recorded match did not meet the review-admission "
            "evidence bar for this no-MPN shape",
            None,
            None,
        )
    # U1 / U2 / U3 / U5 (or no recorded substate): the frozen boundary
    # admits a MATCH without conflict classes at every one of those
    # shapes — a missing candidate here is a persisted-state
    # inconsistency (the producer is all-or-nothing inside the
    # publication transaction): fail closed.
    return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None


def derive_semantic_evaluation_surface(
    run: ResearchRun,
    *,
    consumer_snapshot: "PriceIntelligenceSnapshot | None" = None,
    consumer_price_result: "PriceAggregationResult | None" = None,
    candidate_admission_facts: "Mapping[str, Mapping[str, str]] | None" = None,
) -> SemanticEvaluationSummarySurface:
    """The trusted read-side semantic-evaluation surface for one run
    (READ-ONLY; fail closed; zero live work).

    See the module docstring for the full trust model. The caller
    instance contributes its identifier only. The optional consumer pair
    is the B2-B-FU1 F1 equivalence check (the report view's own freshly
    loaded snapshot + decoded result — supplied as the pair or not at
    all). ``candidate_admission_facts`` are the persisted review
    candidates' strictly decoded admission-metadata display fields
    (``candidate_id -> {"advisory_class", "ledger_row_id",
    "ledger_payload_digest"}``) supplied by the view's recorded display
    decode (the web firewall's display-only exception) — the display
    service itself imports no admission-module symbol.

    Raises ``TypeError`` for a non-``ResearchRun`` caller and
    ``SemanticEvaluationSurfaceError`` for bounded persisted-state
    defects (the caller renders the neutral unavailable state).
    """
    if not isinstance(run, ResearchRun):
        raise TypeError(
            "run must be a ResearchRun (the service's run identity), got "
            f"{type(run).__name__}"
        )
    if (consumer_snapshot is None) != (consumer_price_result is None):
        raise SemanticEvaluationSurfaceError(
            "the consumer's own snapshot load must be supplied as the "
            "pair (the persisted snapshot row + its decoded result) or "
            "not at all; partial consumer evidence is not interpretable "
            "(fail closed)"
        )
    if run.pk is None:
        raise SemanticEvaluationSurfaceError(
            "the semantic evaluation surface requires a persisted run "
            "identity; an unsaved run instance carries no persisted "
            "state (fail closed)"
        )
    try:
        persisted_run = ResearchRun.objects.get(pk=run.pk)
    except ResearchRun.DoesNotExist:
        raise SemanticEvaluationSurfaceError(
            f"run {run.pk} has no persisted ResearchRun row; the surface "
            "refuses to read caller-supplied state (fail closed)"
        ) from None

    run_state = persisted_run.current_state
    policy = persisted_run.review_engine_policy
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        policy_fact = REVIEW_SURFACE_POLICY_V1_FIRST
    elif policy == REVIEW_ENGINE_POLICY_V2_PRIMARY:
        policy_fact = REVIEW_SURFACE_POLICY_V2_PRIMARY
    else:
        policy_fact = REVIEW_SURFACE_POLICY_UNVERIFIABLE

    # The persisted lifecycle supports the in-progress claim for exactly
    # CREATED / RUNNING (no snapshot is published before completion).
    if run_state in (ResearchRunState.CREATED, ResearchRunState.RUNNING):
        return SemanticEvaluationSummarySurface(
            overall_state=SURFACE_IN_PROGRESS,
            policy=policy_fact,
            run_state=run_state.value,
            assessment_count=0,
            eligible_candidate_count=0,
            recorded_row_count=0,
            verified_v2_row_count=0,
            unverified_row_count=0,
            legacy_v1_row_count=0,
            unsupported_contract_row_count=0,
            evaluated_count=0,
            match_count=0,
            no_match_count=0,
            uncertain_count=0,
            runtime_failure_count=0,
            not_evaluated_record_count=0,
            assessments_without_recorded_evidence=0,
            review_candidate_count=0,
            review_pending_count=0,
            review_confirmed_count=0,
            review_rejected_count=0,
            rows=(),
        )

    snapshot, price_result = _load_run_price_result(persisted_run)
    if consumer_snapshot is not None and consumer_price_result is not None:
        _establish_consumer_equivalence(
            persisted_run,
            snapshot,
            price_result,
            consumer_snapshot,
            consumer_price_result,
        )

    request = persisted_run.to_research_request()
    assessments = price_result.assessments

    # The persisted ledger rows (all indices; the verification is per
    # row below). Deterministic ordering: assessment_index.
    rows = list(
        SemanticDecisionRecord.objects.filter(
            run_id=persisted_run.id
        ).order_by("assessment_index")
    )
    rows_by_index = {row.assessment_index: row for row in rows}

    # The persisted review candidates (the SEPARATE population).
    candidates = list(
        AiAssistedReviewCandidate.objects.filter(
            run_id=persisted_run.id
        ).order_by("assessment_index")
    )
    candidates_by_index = {c.assessment_index: c for c in candidates}
    if candidate_admission_facts is None:
        candidate_admission_facts = {}

    row_surfaces: list[SemanticEvaluationRowSurface] = []
    eligible_count = 0
    evaluated_count = 0
    match_count = 0
    no_match_count = 0
    uncertain_count = 0
    runtime_failure_count = 0
    not_evaluated_record_count = 0
    verified_v2_row_count = 0
    unverified_row_count = 0
    legacy_v1_row_count = 0
    unsupported_contract_row_count = 0
    verified_eligible_index_count = 0

    for index, assessment in enumerate(assessments):
        observation = assessment.normalized_listing.observation
        norm = assessment.normalized_listing
        # The frozen V2 eligibility predicate (the S2-C entry point —
        # production-sanctioned; the S2-A contract module itself is
        # never imported by this layer).
        try:
            eligible = is_v2_semantic_eligible(assessment)
        except ValueError:
            # An assessment combination outside the frozen 3C contract:
            # fail closed (not eligible, no context claim).
            eligible = False
        if eligible:
            eligible_count += 1

        row = rows_by_index.get(index)
        record_state = ROW_RECORD_NONE
        record = None
        state_from_3c, substate_from_3c, match_type, rejection_reason = (
            _three_c_deterministic_facts(assessment)
        )
        deterministic_state = state_from_3c
        deterministic_substate = substate_from_3c
        evaluation_state = None
        decision = None
        confidence = None
        reason_code = None
        conflict_classes: tuple[str, ...] = ()
        matched_attributes: tuple[tuple[str, str], ...] = ()
        conflicting_attributes: tuple[tuple[str, str], ...] = ()
        missing_critical_attributes: tuple[str, ...] = ()
        actual_provider = None
        actual_model = None
        prompt_version = None

        if row is not None:
            record_state, record = _verify_ledger_row(row, assessment)
            if record_state == ROW_RECORD_UNVERIFIED:
                unverified_row_count += 1
            elif record_state == ROW_RECORD_LEGACY_V1:
                legacy_v1_row_count += 1
            elif record_state == ROW_RECORD_UNSUPPORTED_CONTRACT:
                unsupported_contract_row_count += 1
            elif record_state == ROW_RECORD_VERIFIED_V2:
                verified_v2_row_count += 1
                if eligible:
                    verified_eligible_index_count += 1
                # The record's RECORDED deterministic context (the
                # digest-verified persisted fact) is the display's
                # context source when present.
                recorded_state, recorded_substate = (
                    _recorded_context_facts(record)
                )
                if recorded_state is not None:
                    deterministic_state = recorded_state
                if recorded_substate is not None:
                    deterministic_substate = recorded_substate
                evaluation_state = record.evaluation_state.value
                actual_provider = record.actual_provider
                actual_model = record.actual_model
                prompt_version = record.prompt_version
                if record.decision is not None:
                    decision = record.decision.value
                if record.confidence is not None:
                    confidence = record.confidence.value
                if record.reason_code is not None:
                    reason_code = record.reason_code.value
                conflict_classes = tuple(
                    sorted(c.value for c in record.conflict_classes)
                )
                matched_attributes = tuple(
                    (a.dimension.value, a.detail)
                    for a in record.matched_attributes
                )
                conflicting_attributes = tuple(
                    (a.dimension.value, a.detail)
                    for a in record.conflicting_attributes
                )
                missing_critical_attributes = tuple(
                    d.value for d in record.missing_critical_attributes
                )
                if evaluation_state == "EVALUATED":
                    evaluated_count += 1
                    if decision == "MATCH":
                        match_count += 1
                    elif decision == "NO_MATCH":
                        no_match_count += 1
                    elif decision == "UNCERTAIN":
                        uncertain_count += 1
                elif evaluation_state == "RUNTIME_FAILURE":
                    runtime_failure_count += 1
                elif evaluation_state == "NOT_EVALUATED":
                    not_evaluated_record_count += 1

        candidate = candidates_by_index.get(index)
        disposition, refusal, candidate_id, review_state = (
            _admission_disposition(
                policy=policy_fact,
                ledger_row=row,
                record_state=record_state,
                record=record,
                candidate=candidate,
                candidate_facts=candidate_admission_facts,
            )
        )

        row_surfaces.append(
            SemanticEvaluationRowSurface(
                assessment_index=index,
                source_url=observation.source_url,
                product_title=observation.product_title,
                seller_name=norm.seller_name,
                deterministic_state=deterministic_state,
                deterministic_substate=deterministic_substate,
                deterministic_match_type=match_type,
                deterministic_rejection_reason=rejection_reason,
                v2_eligible=eligible,
                record_state=record_state,
                evaluation_state=evaluation_state,
                decision=decision,
                confidence=confidence,
                reason_code=reason_code,
                conflict_classes=conflict_classes,
                matched_attributes=matched_attributes,
                conflicting_attributes=conflicting_attributes,
                missing_critical_attributes=missing_critical_attributes,
                actual_provider=actual_provider,
                actual_model=actual_model,
                prompt_version=prompt_version,
                candidate_id=candidate_id,
                review_state=review_state,
                admission_disposition=disposition,
                admission_refusal_reason=refusal,
            )
        )

    # Ledger rows at indices outside the verified assessment tuple are
    # binding defects by construction (the row's index must address a
    # persisted assessment) — they are counted unverified, not ignored.
    for row in rows:
        if row.assessment_index >= len(assessments):
            unverified_row_count += 1

    assessments_without_evidence = max(
        0, eligible_count - verified_eligible_index_count
    )

    review_pending_count = sum(
        1 for c in candidates
        if c.review_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED
    )
    review_confirmed_count = sum(
        1 for c in candidates
        if c.review_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
    )
    review_rejected_count = sum(
        1 for c in candidates
        if c.review_state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED
    )

    if eligible_count == 0:
        overall_state = SURFACE_NO_APPLICABLE_CANDIDATES
    elif verified_v2_row_count == 0:
        overall_state = SURFACE_EVIDENCE_UNAVAILABLE
    else:
        overall_state = SURFACE_COMPLETED

    return SemanticEvaluationSummarySurface(
        overall_state=overall_state,
        policy=policy_fact,
        run_state=run_state.value,
        assessment_count=len(assessments),
        eligible_candidate_count=eligible_count,
        recorded_row_count=len(rows),
        verified_v2_row_count=verified_v2_row_count,
        unverified_row_count=unverified_row_count,
        legacy_v1_row_count=legacy_v1_row_count,
        unsupported_contract_row_count=unsupported_contract_row_count,
        evaluated_count=evaluated_count,
        match_count=match_count,
        no_match_count=no_match_count,
        uncertain_count=uncertain_count,
        runtime_failure_count=runtime_failure_count,
        not_evaluated_record_count=not_evaluated_record_count,
        assessments_without_recorded_evidence=assessments_without_evidence,
        review_candidate_count=len(candidates),
        review_pending_count=review_pending_count,
        review_confirmed_count=review_confirmed_count,
        review_rejected_count=review_rejected_count,
        rows=tuple(row_surfaces),
    )
