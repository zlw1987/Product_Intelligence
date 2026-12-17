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
  unknown / future contracts fail closed), and — SV2-F-FU1 F1 — the
  EXISTING complete trusted evidence binding (single-sourced in
  ``research/semantic_v2_review_admission.py::verify_v2_record_evidence_
  binding`` — the same rule the B1 bound admission entry verifies with:
  the record-contract gate, the complete candidate evidence binding —
  the recorded product / commercial channels agree with the evidence
  reconstructed from the bound observation — and the source / target /
  assessment / run / index / request-description / deterministic-context
  binding). The run / index / source-URL binding alone was NOT
  sufficient: a stale or foreign semantic record can share all three
  while describing a different target or candidate product evidence. A
  row that fails any step is displayed as UNVERIFIED — never as a
  decision, never repaired, never reinterpreted, and it contributes no
  MATCH / NO_MATCH / UNCERTAIN count.
* The admission disposition over a persisted review candidate is the
  PERSISTED admission fact, verified at display time through the
  EXISTING trusted read-side verification (``runs/semantic_v2_price_
  authority.py::verify_v2_confirmation_persisted_state`` — the same
  shared rule the B2-B price partition applies at read time: the strict
  decode of the immutable metadata, the bound ledger row's identity /
  digest anchor, the strict codec decode, and the complete re-
  verification of the candidate's provenance + the record's binding +
  the classification's equality with the persisted one). SV2-F-FU1 F2:
  a V2 ADMITTED display state requires an ACTUAL verified V2 ledger
  record — missing, malformed, stale, foreign or unbound ledger
  evidence cannot support an admitted display claim (the explicit
  evidence-unavailable state). The caller-supplied admission facts are
  consumer evidence only: when supplied they are proven equivalent to
  the surface's own freshly loaded + verified persisted metadata before
  anything is displayed (B2-B-FU1 F1 consumer-equivalence pattern —
  any disagreement fails the whole invocation closed). The display
  NEVER re-derives the admission as a new authority: the B1 classifier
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

Completion semantics (SV2-F-FU1 F3 — the run-level state is a PERSISTED
fact, never an inference from the report's existence or the run's
lifecycle alone): IN_PROGRESS (the persisted lifecycle is CREATED /
RUNNING — never presented as a claim that semantic execution itself is
running for this run); NO_PRICE_RESULT (the price result cannot be
verified — the recorded evidence cannot be bound); NO_APPLICABLE_
CANDIDATES (zero V2-eligible candidates); EVIDENCE_UNAVAILABLE (eligible
candidates, zero verified ledger rows); PARTIAL_COVERAGE (verified
records for some, not all, eligible candidates); COMPLETED_WITH_
FAILURES (every eligible candidate fully accounted for, with at least
one recorded outcome that is a RUNTIME_FAILURE or a NOT_EVALUATED
record — a recorded failure or no-call is NEVER a successful model
decision); COMPLETED (every eligible candidate fully accounted for by a
recorded model decision).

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
from product_intelligence.research.semantic_v2_review_admission import (
    V2AdvisoryClass,
    verify_v2_record_evidence_binding,
)
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    SemanticDecisionRecord,
)
from product_intelligence.runs.semantic_v2_price_authority import (
    V2ConfirmationStateDefect,
    verify_v2_confirmation_persisted_state,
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
    "SURFACE_COMPLETED_WITH_FAILURES",
    "SURFACE_EVIDENCE_UNAVAILABLE",
    "SURFACE_IN_PROGRESS",
    "SURFACE_NO_APPLICABLE_CANDIDATES",
    "SURFACE_NO_PRICE_RESULT",
    "SURFACE_PARTIAL_COVERAGE",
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
not completed, so no recorded semantic evaluation exists yet. The
lifecycle state alone is NEVER presented as a claim that semantic
execution itself is currently running for this run."""
SURFACE_NO_PRICE_RESULT: Final = "NO_PRICE_RESULT"
"""The persisted run is past the in-progress states but its price
result cannot be loaded, decoded, or request-identity-verified: the
recorded semantic evidence cannot be bound and displayed for this run
(the explicit unavailable state — never a decision, never "no
evaluations")."""
SURFACE_NO_APPLICABLE_CANDIDATES: Final = "NO_APPLICABLE_CANDIDATES"
"""The verified price result contains zero V2-eligible (deterministic-
uncertain) candidates: there is no applicable population for V2
evaluation. Deterministic ineligibility establishes that semantic
evaluation was not required under the applicable rules — it does not
establish historical execution facts for this run (SV2-F-FU2 F4: the
state never claims the model was not invoked). An unexpected recorded
ledger row in this state is unverified by construction (a verified
row binds only a V2-eligible assessment) and is disclosed as such —
never as an evaluation."""
SURFACE_EVIDENCE_UNAVAILABLE: Final = "EVIDENCE_UNAVAILABLE"
"""There are V2-eligible candidates but zero verified ledger rows:
NO RECORDED semantic evaluation evidence (the frozen S2-B absence
semantics — not proof of non-execution, never NO_MATCH / UNCERTAIN)."""
SURFACE_COMPLETED: Final = "COMPLETED"
"""Every applicable (V2-eligible) candidate is fully accounted for by a
verified recorded model decision (the applicable population is complete
and every recorded outcome is a successful model decision)."""
SURFACE_PARTIAL_COVERAGE: Final = "PARTIAL_COVERAGE"
"""At least one applicable candidate has a verified recorded outcome,
but not all do: the recorded evaluation coverage is PARTIAL (the
candidates without verifiable recorded evidence are displayed as such —
never as a decision, and completeness is never claimed)."""
SURFACE_COMPLETED_WITH_FAILURES: Final = "COMPLETED_WITH_FAILURES"
"""Every applicable candidate is fully accounted for by a verified
recorded outcome, and at least one recorded outcome is a
RUNTIME_FAILURE or a NOT_EVALUATED record: processing is complete with
recorded failures — those outcomes are not successful model decisions
(they are counted separately, never as MATCH / NO_MATCH / UNCERTAIN)."""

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
"""The run's persisted policy is V1_FIRST (the verified display-only
wiring): the recorded V2 evidence is display-only. No admission or
refusal is claimed. SV2-F-FU2 F3: only V1_FIRST carries this verified
display-only meaning — an uninterpretable persisted policy never
receives this disposition (it fails closed to EVIDENCE_UNAVAILABLE),
and a V1_FIRST candidate with non-null V2 admission metadata (out of
contract, N2) fails closed the same way."""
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
    # as evaluations; the raw persisted rows — NOT automatically
    # verified V2 admissions).
    review_candidate_count: int
    review_pending_count: int
    review_confirmed_count: int
    review_rejected_count: int
    # The VERIFIED V2 admission count (SV2-F-FU1 F3): persisted review
    # candidates whose admission evidence verified at display time (the
    # trusted read-side verification held — the admitted disposition).
    # Invalid / unverifiable candidates and V1_FIRST candidates never
    # contribute.
    verified_admission_count: int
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
    request_description: "str | None",
) -> "tuple[str, object | None]":
    """Verify one ledger row against the verified assessment at the
    recorded index. Returns ``(record_state, record)`` where ``record``
    is the strictly decoded typed record (None unless verified).

    SV2-F-FU1 F1: the run / index / source-URL binding alone is NOT
    sufficient — a stale or foreign semantic record can share all three
    while describing a different target or candidate product evidence.
    For a V2-family record the verification is the EXISTING complete
    trusted evidence-binding rule (single-sourced in
    ``research/semantic_v2_review_admission.py::verify_v2_record_
    evidence_binding`` — the same rule the B1 bound admission entry
    verifies with): the record-contract gate (the V2-PERF row of
    record; the frozen V2 contract under its own binding), the
    COMPLETE candidate evidence binding (the recorded product /
    commercial channels agree with the evidence reconstructed from the
    bound observation), and the source / target / assessment / run /
    index / request-description / deterministic-context binding (the
    recorded S2-A context agrees with the re-derivation over the
    CURRENT assessment). No weaker display-only equivalence is
    invented. A row that fails any step is UNVERIFIED — no fact of it
    is displayed and it contributes no decision count."""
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
    # 4. The complete trusted evidence binding (the shared B1 rule —
    #    the recorded decision must belong to the CURRENT request and
    #    the COMPLETE CURRENT assessment evidence).
    try:
        verify_v2_record_evidence_binding(
            assessment,
            record,
            run_id=row.run_id,
            assessment_index=row.assessment_index,
            request_description=request_description,
        )
    except ValueError:
        # V2ReviewAdmissionError (a binding defect) or an out-of-
        # contract S2-A re-derivation (the frozen derivation raises
        # ValueError) — both fail the row closed, never a decision.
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


def _record_contract_binding(record) -> tuple:
    """The record's five-axis contract binding (the necessary contract
    binding fact the F2 equivalence check compares). A record without
    the contract fields (no such decoded V2-family shape exists) returns
    a sentinel that can never equal a valid binding — fail closed."""
    try:
        return (
            record.semantic_contract_version,
            record.prompt_version,
            record.input_schema_version,
            record.output_schema_version,
            record.authority_contract_version,
        )
    except AttributeError:
        return ()


def _admission_evidence_binds_display(
    *,
    record_state: str,
    record,
    ledger_row,
    verified_row,
    verified_record,
) -> bool:
    """SV2-F-FU2 F2: the trusted verifier's returned ledger evidence is
    the SAME evidence the surface row already verified for display
    (the admission claim binds to the displayed evidence — defense in
    depth over the shared verifier's own load path; the display never
    emits an ADMITTED disposition from evidence that is not the
    displayed evidence). Requires ALL of:

    * the current surface record state is VERIFIED_V2 (the surface's
      own complete verification held for THIS row);
    * the current surface ledger row and decoded record exist;
    * the verifier's returned row carries the same ledger identity,
      run / index binding, and payload digest as the surface's verified
      evidence;
    * the verifier's returned record carries the same contract binding
      as the surface's verified record (the separately loaded evidence
      used for the admission claim is equivalent to the displayed
      evidence).

    Any mismatch fails closed to the evidence-unavailable disposition
    (no ADMITTED claim, no candidate link, no human-review state
    association, no verified_admission_count contribution)."""
    if record_state != ROW_RECORD_VERIFIED_V2:
        return False
    if ledger_row is None or record is None:
        return False
    if verified_row is None or verified_record is None:
        return False
    if str(verified_row.id) != str(ledger_row.id):
        return False
    if verified_row.run_id != ledger_row.run_id:
        return False
    if verified_row.assessment_index != ledger_row.assessment_index:
        return False
    if verified_row.payload_digest != ledger_row.payload_digest:
        return False
    if _record_contract_binding(verified_record) != _record_contract_binding(
        record
    ):
        return False
    return True


def _admission_disposition(
    *,
    policy: str,
    persisted_run: ResearchRun,
    snapshot: PriceIntelligenceSnapshot,
    price_result: PriceAggregationResult,
    ledger_row,
    record_state: str,
    record,
    candidate,
    candidate_facts,
) -> "tuple[str, str | None, str | None, str | None]":
    """The bounded review-admission disposition for one row — the
    PERSISTED admission facts only (see the module docstring for the
    firewall constraints). Returns
    ``(disposition, refusal_basis, candidate_id, review_state)``.

    SV2-F-FU1 F2: a V2 ADMITTED display state requires an ACTUAL
    verified V2 ledger record. The persisted candidate's immutable
    admission metadata is verified at display time through the
    EXISTING trusted read-side verification (the same shared rule the
    B2-B price partition applies at read time — one verification
    rule; the display never re-runs the B1 admission classification
    as a new authority): the strict decode, the bound ledger row's
    identity + digest anchor, the strict codec decode, the candidate's
    provenance binding to the current assessment, and the
    classification's equality with the persisted one. Missing,
    malformed, stale, foreign or unbound ledger evidence fails closed
    to the explicit evidence-unavailable state — never an admitted
    display claim. The caller-supplied ``candidate_facts`` are
    consumer evidence only: when supplied for a candidate they are
    proven equivalent to the surface's own freshly loaded + verified
    persisted metadata before anything is displayed (any disagreement
    fails the whole invocation closed). Candidate identity, review
    state and the admitted class come from the verified persisted
    evidence — never from the caller.

    SV2-F-FU2 F2: BEFORE any V2 ADMITTED disposition is emitted, the
    trusted verifier's returned ledger evidence is proven to be the
    SAME evidence the surface row already verified for display (the
    current surface record state is VERIFIED_V2; the current surface
    ledger row and decoded record exist; the verifier's returned row
    carries the same ledger identity, run / index binding and payload
    digest; the verifier's returned record carries the same contract
    binding). The shared verifier is still the ONLY admission
    verification (no second admission verifier, no new classifier call
    site, no new transaction infrastructure); this is an equivalence
    pin between its returned evidence and the displayed evidence, not
    a re-verification. Any mismatch fails closed to the evidence-
    unavailable disposition.

    SV2-F-FU2 F3 (the mixed-policy isolation, preserved): the non-
    V2_PRIMARY policy branch distinguishes the legitimate case from
    the out-of-contract ones. A V1_FIRST run's LEGITIMATE persisted
    candidate (the V1 engine's review proposal — null V2 admission
    metadata) keeps its evidence-only association (never a V2
    admission). V1_FIRST + non-null V2 admission metadata (the
    out-of-band mixed-policy candidate of record — N2) and an
    uninterpretable persisted review engine policy FAIL CLOSED: no
    candidate association, no human-review state, no disposition of
    any kind. The raw persisted review-candidate count remains the
    separately labeled population (it is disposition-independent); an
    invalid candidate never contributes to verified V2 admissions.
    """
    if policy == REVIEW_SURFACE_POLICY_V1_FIRST:
        # SV2-F-FU2 F3: the V1_FIRST branch is the verified display-
        # only wiring — but only the LEGITIMATE case carries the
        # association. The out-of-contract combinations fail closed
        # (no unverified candidate association, no human-review
        # state).
        if candidate is None:
            return DISPOSITION_EVIDENCE_ONLY, None, None, None
        if candidate.v2_review_admission is not None:
            # V1_FIRST + non-null V2 admission metadata is out of
            # contract (N2 — the policy-first refusal of record): the
            # candidate is unverified / foreign at this binding. The
            # raw persisted candidate still counts in the separately
            # labeled review-candidate population; it never becomes a
            # verified V2 admission here.
            return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        # The legitimate V1_FIRST case (the V1 engine's persisted
        # review proposal, null V2 metadata): the evidence-only
        # association is preserved — never a V2 admission.
        return (
            DISPOSITION_EVIDENCE_ONLY,
            None,
            str(candidate.id),
            candidate.review_state,
        )
    # Uninterpretable persisted review engine policy (SV2-F-FU2 F3):
    # fail closed — the policy cannot be read as the verified display-
    # only wiring (only V1_FIRST carries that meaning), so no
    # disposition of any kind, no candidate association, and no
    # human-review state is claimed.
    if policy != REVIEW_SURFACE_POLICY_V2_PRIMARY:
        return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None

    # V2_PRIMARY: the persisted candidate fact (if any), verified over
    # the run's own freshly loaded persisted state. The display never
    # re-derives the admission (the B1 classifier firewall).
    if candidate is not None:
        # A V2_PRIMARY run's candidate carries the immutable persisted
        # admission metadata (minted by the runs-owned producer);
        # a null-class candidate is out of contract (N2) — fail
        # closed before any claim.
        if candidate.v2_review_admission is None:
            return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        # The EXISTING trusted read-side verification (the shared B2
        # rule — one verification rule, never separately evolving
        # display and pricing rules): the metadata's bound ledger row
        # must exist, carry a verifying digest anchor, decode
        # strictly, bind to the current assessment, and re-derive
        # equal to the persisted classification.
        try:
            verified_admission, _assessment, verified_record, verified_row = (
                verify_v2_confirmation_persisted_state(
                    persisted_run,
                    candidate,
                    policy,
                    price_result=price_result,
                    snapshot=snapshot,
                )
            )
        except V2ConfirmationStateDefect:
            return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        # SV2-F-FU2 F2: the admission claim binds to the SAME verified
        # ledger evidence this surface row displays (the verifier's
        # returned row / record are proven equivalent to the surface's
        # verified evidence — any mismatch fails closed: no ADMITTED
        # disposition, no candidate link, no human-review state
        # association, no verified_admission_count contribution).
        if not _admission_evidence_binds_display(
            record_state=record_state,
            record=record,
            ledger_row=ledger_row,
            verified_row=verified_row,
            verified_record=verified_record,
        ):
            return DISPOSITION_EVIDENCE_UNAVAILABLE, None, None, None
        # The caller's own display decode is consumer evidence only:
        # prove COMPLETE EQUIVALENCE with the surface's freshly loaded
        # + verified persisted metadata before anything is displayed
        # (B2-B-FU1 F1 pattern — any disagreement fails the whole
        # invocation closed; the persisted evidence, never the
        # caller's state, is the authority).
        supplied = candidate_facts.get(str(candidate.id))
        if supplied is not None and (
            supplied.get("advisory_class")
            != verified_admission.advisory_class.value
            or supplied.get("ledger_row_id") != verified_admission.ledger_row_id
            or supplied.get("ledger_payload_digest")
            != verified_admission.ledger_payload_digest
        ):
            raise SemanticEvaluationSurfaceError(
                f"the caller-supplied admission facts for candidate "
                f"{candidate.id} are not equivalent to the surface's "
                "own freshly loaded and verified persisted admission "
                "metadata; the display surface fails closed rather "
                "than trusting caller state"
            )
        # The admitted class comes from the VERIFIED persisted
        # evidence (the shared verification proved the re-derived
        # classification equal to the immutable persisted metadata).
        if verified_admission.advisory_class is V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT:
            return (
                DISPOSITION_ADMITTED_SAME_PRODUCT,
                None,
                str(candidate.id),
                candidate.review_state,
            )
        if verified_admission.advisory_class is V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED:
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
            verified_admission_count=0,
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
            record_state, record = _verify_ledger_row(
                row, assessment, request.description
            )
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
                persisted_run=persisted_run,
                snapshot=snapshot,
                price_result=price_result,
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

    # SV2-F-FU1 F3: the VERIFIED V2 admission count — the persisted
    # review candidates whose admission evidence verified at display
    # time (the admitted disposition). Invalid / unverifiable rows and
    # V1_FIRST candidates never contribute (a raw persisted candidate
    # row is NOT automatically a verified V2 admission).
    verified_admission_count = sum(
        1
        for r in row_surfaces
        if r.admission_disposition
        in (
            DISPOSITION_ADMITTED_SAME_PRODUCT,
            DISPOSITION_ADMITTED_VARIANT_SUSPECTED,
        )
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

    # SV2-F-FU1 F3: the run-level state is the persisted fact, never
    # an overclaim of completeness.
    if eligible_count == 0:
        overall_state = SURFACE_NO_APPLICABLE_CANDIDATES
    elif verified_v2_row_count == 0:
        overall_state = SURFACE_EVIDENCE_UNAVAILABLE
    elif assessments_without_evidence > 0:
        overall_state = SURFACE_PARTIAL_COVERAGE
    elif runtime_failure_count > 0 or not_evaluated_record_count > 0:
        overall_state = SURFACE_COMPLETED_WITH_FAILURES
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
        verified_admission_count=verified_admission_count,
        rows=tuple(row_surfaces),
    )
