"""Runs-layer review service for AI-assisted semantic match candidates.

PRODUCT-INTEL.HUMAN-REVIEW, extended by PRODUCT-INTEL.SEMANTIC-V2-B2-A
(contract ``v2-review-admission/1``, sections 4.2 / 4.3 / 4.9):

* the POLICY-FIRST confirmation boundary (the four-way (policy, class)
  matrix, service-owned for every caller — the runs service is the
  authority-owning site; the web pre-validation is supplementary and
  never a substitute), and
* the runs-owned V2 review-candidate PRODUCER (the synchronous boundary
  of the final publication transaction: V2 candidates over the just-
  persisted, verified V2-PERF ledger rows; V1_FIRST runs create no V2
  candidates; V2_PRIMARY runs suppress V1 candidate creation).

This module owns the write path for human review decisions: confirm, reject,
and undo. It uses transaction.atomic and row-level F for safe concurrent
updates to the review_state field.

Design rules:
* Same-state confirm/reject is an idempotent no-op.
* Undo on an UNREVIEWED candidate is a safe no-op.
* A candidate from another run fails closed.
* An invalid candidate UUID fails closed.
* A non-reviewable/non-terminal run fails closed.
* Concurrent updates use F expressions — no JSON read-modify-write.
* The PriceIntelligenceSnapshot is never mutated.
* Confirming a candidate NEVER changes EvidenceDecision to ACCEPTED.
* SV2-B2-A: the confirm transition verifies the run's PERSISTED review
  engine policy BEFORE any class branch and BEFORE the idempotent
  CONFIRMED early return; a V2 confirmation re-verifies the persisted
  snapshot / assessment mapping, the bound ledger row and its digest
  anchor, and the complete candidate provenance, and re-derives the
  admission classification (equality with the candidate's immutable
  persisted metadata is mandatory — drift / tamper fail closed). Reject,
  undo, and the other review-state transitions do not mutate the
  immutable admission metadata and create no pricing authority. A
  suspected-variant confirmation is a human review decision only — it
  never implies same-product identity.
* SV2-B2-A: the narrow runs/ → pure-research/ import set (re-pinned by
  the boundary tests) is the version-dispatching snapshot decode, the
  ledger digest + strict codec helpers, and the v2-review-admission/1
  pure rules (record codec / verified evidence / confirmation verifier
  / admission predicate). NO runs/ → execution/ import is introduced:
  the site owns its loads, the pure research layer owns the verification
  rules (one rule, site-specific loading wrappers).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.research.price_result_codec import (
    PriceResultCodecError,
    decode_price_aggregation_result,
)
from product_intelligence.research.semantic_decision_codec import (
    SemanticDecisionCodecError,
    canonical_payload_digest,
    decode_semantic_decision_record,
)
from product_intelligence.research.semantic_v2_review_admission import (
    V2_REVIEW_ADMISSION_CONTRACT,
    V2AdvisoryClass,
    V2ReviewAdmissionDecodeError,
    V2ReviewAdmissionRecord,
    V2ReviewCandidateIdentity,
    decode_v2_review_admission_record,
    encode_v2_review_admission_record,
    is_v2_review_admissible,
    verify_v2_admission_evidence,
    verify_v2_review_confirmation,
)
from product_intelligence.runs.errors import ResearchRunLifecycleError
from product_intelligence.runs.models import (
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    SemanticDecisionRecord,
    TERMINAL_STATES,
)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class ReviewError(Exception):
    """Base error for review operations."""

    pass


class CandidateNotFoundError(ReviewError):
    """The candidate UUID does not exist."""

    pass


class InvalidCandidateError(ReviewError):
    """The candidate is invalid (e.g., stale assessment mapping)."""

    pass


class RunNotReviewableError(ReviewError):
    """The run is not in a reviewable state."""

    pass


class InvalidReviewActionError(ReviewError):
    """The requested action is invalid for the current review state."""

    pass


class ReviewConflictError(ReviewError):
    """A concurrent or prior operation put the candidate in a conflicting state.

    Raised when the candidate's current state contradicts the requested action
    after a conditional-update race. For example:
    - CONFIRMED + reject -> conflict
    - REJECTED + confirm -> conflict
    - Concurrent confirm/reject loser
    """

    pass


class CrossRunReviewError(ReviewError):
    """The candidate belongs to a different run than the one in the request."""

    pass


class V2ReviewProducerError(ReviewError):
    """SV2-B2-A: a bounded defect of the runs-owned V2 review-candidate
    producer — the persisted review engine policy is not V2_PRIMARY,
    the run's persisted snapshot or ledger state is missing / corrupt /
    tampered, or a duplicate producer attempt found an existing
    candidate at the (run, assessment_index). Each failure raises
    INSIDE the publication transaction (atomic rollback — never a
    partial ledger-without-candidate state, never a silent skip)."""

    pass


# ---------------------------------------------------------------------------
# Run validation
# ---------------------------------------------------------------------------


def _validate_run_reviewable(run: ResearchRun) -> None:
    """Validate that the run is in a state where review is allowed.

    Review is only allowed for terminal runs (COMPLETED, PARTIALLY_COMPLETED).
    FAILED runs are not reviewable because they may not have a snapshot.
    RUNNING/CREATED runs are not reviewable because execution is not done.
    """
    if run.current_state is ResearchRunState.FAILED:
        raise RunNotReviewableError(
            f"Run {run.id} is in FAILED state and cannot be reviewed."
        )
    if run.current_state not in TERMINAL_STATES:
        raise RunNotReviewableError(
            f"Run {run.id} is in {run.current_state.value} state; "
            "review is only available for completed runs."
        )


# ---------------------------------------------------------------------------
# Public review operations
# ---------------------------------------------------------------------------


def confirm_candidate(
    candidate_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
) -> AiAssistedReviewCandidate:
    """Confirm an AI-assisted review candidate.

    Sets the review_state to CONFIRMED. Idempotent: if already CONFIRMED,
    returns the candidate without error.

    Args:
        candidate_id: The UUID of the candidate to confirm.
        run_id: If provided, the candidate must belong to this run.

    Returns:
        The updated AiAssistedReviewCandidate.

    Raises:
        CandidateNotFoundError: If the candidate does not exist.
        RunNotReviewableError: If the run is not in a reviewable state.
        InvalidCandidateError: If the run has no snapshot.
        CrossRunReviewError: If the candidate belongs to a different run.
    """
    return _update_review_state(
        candidate_id=candidate_id,
        target_state=AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED,
        action='confirm',
        expected_run_id=run_id,
    )


def reject_candidate(
    candidate_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
) -> AiAssistedReviewCandidate:
    """Reject an AI-assisted review candidate.

    Sets the review_state to REJECTED. Idempotent: if already REJECTED,
    returns the candidate without error.

    Args:
        candidate_id: The UUID of the candidate to reject.
        run_id: If provided, the candidate must belong to this run.

    Returns:
        The updated AiAssistedReviewCandidate.

    Raises:
        CandidateNotFoundError: If the candidate does not exist.
        RunNotReviewableError: If the run is not in a reviewable state.
        InvalidCandidateError: If the run has no snapshot.
        CrossRunReviewError: If the candidate belongs to a different run.
    """
    return _update_review_state(
        candidate_id=candidate_id,
        target_state=AiAssistedReviewCandidate.REVIEW_STATE_REJECTED,
        action='reject',
        expected_run_id=run_id,
    )


def remove_candidate_from_working_quote(
    candidate_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
) -> AiAssistedReviewCandidate:
    """Remove an AI-origin row from Working Quote using the same review state.

    This UX action may transition either UNREVIEWED or CONFIRMED to REJECTED.
    It introduces no second exclusion flag. Deterministic/public/vendor rows
    are outside this service and cannot be removed through this path.
    """
    return _update_review_state(
        candidate_id=candidate_id,
        target_state=AiAssistedReviewCandidate.REVIEW_STATE_REJECTED,
        action="remove",
        expected_run_id=run_id,
        allow_confirmed_reject=True,
    )


def undo_review(
    candidate_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
) -> AiAssistedReviewCandidate:
    """Undo a review decision, restoring UNREVIEWED state.

    Sets the review_state back to UNREVIEWED. Idempotent: if already
    UNREVIEWED, returns the candidate without error.

    Args:
        candidate_id: The UUID of the candidate to undo.
        run_id: If provided, the candidate must belong to this run.

    Returns:
        The updated AiAssistedReviewCandidate.

    Raises:
        CandidateNotFoundError: If the candidate does not exist.
        RunNotReviewableError: If the run is not in a reviewable state.
        InvalidCandidateError: If the run has no snapshot.
        CrossRunReviewError: If the candidate belongs to a different run.
    """
    return _update_review_state(
        candidate_id=candidate_id,
        target_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
        action='undo',
        expected_run_id=run_id,
    )


# ---------------------------------------------------------------------------
# Internal implementation
# ---------------------------------------------------------------------------


def _update_review_state(
    candidate_id: uuid.UUID,
    target_state: str,
    action: str,
    expected_run_id: uuid.UUID | None = None,
    *,
    allow_confirmed_reject: bool = False,
) -> AiAssistedReviewCandidate:
    """Update the review state of one candidate.

    Uses a conditional database update with F expressions to prevent lost
    updates on concurrent access. All validation and the state transition
    occur inside a single transaction.atomic() block for cross-run safety.

    Concurrency semantics:
    - The entire operation (fetch + validate + update) is wrapped in
      transaction.atomic().
    - The state transition uses a conditional update that checks the current
      review_state before changing it, preventing lost updates when two
      concurrent requests target the same candidate.
    - On SQLite, select_for_update() is a no-op (no row locking), so the
      conditional update is the primary concurrency protection.
    - Idempotency: a same-state operation returns immediately without touching
      the database row. A concurrent-winner race returns the current state
      rather than raising an error.

    Args:
        candidate_id: The UUID of the candidate.
        target_state: The target review state string.
        action: The action name ('confirm', 'reject', 'remove', 'undo').
        expected_run_id: If provided, the candidate must belong to this run.
        allow_confirmed_reject: Internal switch used only by the Working
            Quote remove action so CONFIRMED may transition to REJECTED.

    Returns:
        The refreshed AiAssistedReviewCandidate after the update.

    Raises:
        CandidateNotFoundError: If the candidate does not exist.
        RunNotReviewableError: If the run is not in a reviewable state.
        InvalidCandidateError: If the run has no snapshot.
        CrossRunReviewError: If the candidate belongs to a different run.
    """
    if candidate_id is None:
        raise CandidateNotFoundError("Candidate ID is required.")

    with transaction.atomic():
        # Fetch the candidate inside the transaction
        try:
            candidate = AiAssistedReviewCandidate.objects.get(
                id=candidate_id
            )
        except AiAssistedReviewCandidate.DoesNotExist:
            raise CandidateNotFoundError(
                f"Review candidate {candidate_id} does not exist."
            )

        # Cross-run validation: candidate must belong to the expected run
        if expected_run_id is not None and candidate.run_id != expected_run_id:
            raise CrossRunReviewError(
                f"Candidate {candidate_id} belongs to run {candidate.run_id}, "
                f"not the expected run {expected_run_id}."
            )

        # Validate the run state
        _validate_run_reviewable(candidate.run)

        # Validate the assessment index maps to an actual assessment
        _validate_assessment_mapping(candidate)

        # SV2-B2-A4 (contract section 4.2 — the POLICY-FIRST confirmation
        # boundary, final gate R1): for the CONFIRM transition the
        # service loads and verifies the run's PERSISTED review engine
        # policy and branches on the (policy, persisted class) pair —
        # for EVERY caller (web or non-web) — BEFORE any class branch,
        # BEFORE the idempotent CONFIRMED early return, and BEFORE the
        # conditional state update. V1_FIRST + null class is the frozen
        # V1 path (no ledger load, no verifier); the mixed pairs are
        # refused; V2_PRIMARY + non-null class is the mandatory V2
        # re-verification. A refusal mutates nothing (the conditional
        # update never runs). Reject / undo / remove keep the frozen
        # state machine (no new transitions) and never touch the
        # immutable admission metadata.
        if target_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED:
            _verify_confirmation_admission(candidate)

        # Idempotency: if already in the target state, return as-is
        if candidate.review_state == target_state:
            return candidate

        # Build the conditional update: only update if the current state is
        # the expected prior state for this transition. This prevents lost
        # updates when two concurrent requests target the same candidate.
        now = timezone.now()
        reviewed_at = now if target_state != AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED else None

        if target_state == AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED:
            rows = AiAssistedReviewCandidate.objects.filter(
                pk=candidate.id,
                review_state=AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
            ).update(
                review_state=target_state,
                reviewed_at=reviewed_at,
            )
        elif target_state == AiAssistedReviewCandidate.REVIEW_STATE_REJECTED:
            permitted_prior_states = [
                AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED,
            ]
            if allow_confirmed_reject:
                permitted_prior_states.append(
                    AiAssistedReviewCandidate.REVIEW_STATE_CONFIRMED
                )
            rows = AiAssistedReviewCandidate.objects.filter(
                pk=candidate.id,
                review_state__in=permitted_prior_states,
            ).update(
                review_state=target_state,
                reviewed_at=reviewed_at,
            )
        elif target_state == AiAssistedReviewCandidate.REVIEW_STATE_UNREVIEWED:
            rows = AiAssistedReviewCandidate.objects.filter(
                pk=candidate.id,
                review_state__in=AiAssistedReviewCandidate.TERMINAL_REVIEW_STATES,
            ).update(
                review_state=target_state,
                reviewed_at=reviewed_at,
            )
        else:
            raise InvalidReviewActionError(
                f"Unknown target state: {target_state!r}"
            )

        if rows == 0:
            # Another concurrent operation already changed the state, or the
            # transition was invalid for the current state.
            candidate.refresh_from_db()
            if candidate.review_state == target_state:
                # Idempotent: the current state matches what was requested.
                return candidate
            # The current state contradicts the requested action.
            raise ReviewConflictError(
                f"Candidate {candidate_id} is in {candidate.review_state} state; "
                f"cannot {action} (expected target: {target_state})."
            )

        candidate.refresh_from_db()

    return candidate



def _validate_assessment_mapping(candidate: AiAssistedReviewCandidate) -> None:
    """Validate that the candidate's assessment index references a valid run snapshot.

    This is the runs-layer portion of fail-closed binding validation.
    It only checks runs-owned data (snapshot existence). Full provenance binding
    (URL, title, MPN, SKU matching) is performed at the web consumption layer,
    where research imports are allowed.

    Uses narrow exception handling: ObjectDoesNotExist is expected when
    the snapshot has not been created yet.
    """
    from django.core.exceptions import ObjectDoesNotExist

    try:
        snapshot = candidate.run.price_intelligence_snapshot
    except ObjectDoesNotExist:
        raise InvalidCandidateError(
            f"Run {candidate.run.id} has no PriceIntelligenceSnapshot; "
            "review cannot be performed."
        )
# ---------------------------------------------------------------------------
# SV2-B2-A4 — the policy-first confirmation boundary (the runs service is
# the authority-owning site; contract section 4.2, final gate R1)
# ---------------------------------------------------------------------------


def _verify_confirmation_admission(candidate: AiAssistedReviewCandidate) -> None:
    """The POLICY-FIRST confirm guard (contract section 4.2).

    Runs INSIDE the review-state transaction, after the candidate was
    freshly fetched and the run-state / assessment-mapping validation
    held, and BEFORE the idempotent CONFIRMED early return and the
    conditional state update — for EVERY caller (web or non-web; a
    direct service invocation without web pre-validation enforces the
    identical guard, mandatory negative check N1).

    The service loads and verifies the run's PERSISTED
    ``review_engine_policy`` (the runs-owned policy load — the persisted
    column freshly read by identifier, never a caller-supplied value and
    never the caller's related-object cache) and applies the four-way
    (policy, persisted class) matrix:

    * ``V1_FIRST`` + null V2 admission (a V1 candidate): the FROZEN V1
      path — byte-identical behavior (no ledger load, no verifier); the
      guard returns and the confirm proceeds exactly as today.
    * ``V1_FIRST`` + non-null V2 admission: REFUSED — out of contract
      (the V1 producer created no V2 candidates; N2).
    * ``V2_PRIMARY`` + null V2 admission: REFUSED — out of contract (a
      V1 candidate cannot exist on a V2_PRIMARY run — the V1 producer
      is suppressed there; §4.9 coexistence invariant (d); N2).
    * ``V2_PRIMARY`` + non-null V2 admission: the MANDATORY V2
      re-verification (``_verify_v2_confirmation_admission`` below) —
      the persisted snapshot / assessment mapping, the bound ledger row
      and its digest anchor, the complete candidate provenance, and the
      re-derived admission classification, which must equal the
      candidate's immutable persisted classification.

    A failure — including any mixed policy/class pair — raises the
    bounded ``InvalidCandidateError`` and mutates nothing.
    """
    # Runs-owned policy load: the PERSISTED column, freshly read by
    # identifier inside the transaction.
    try:
        persisted_run = ResearchRun.objects.get(pk=candidate.run_id)
    except ResearchRun.DoesNotExist:
        # Unreachable through the candidate FK (the candidate was
        # freshly fetched); fail closed regardless.
        raise InvalidCandidateError(
            f"Run {candidate.run_id} has no persisted ResearchRun row; "
            "the confirm guard cannot load the run's persisted review "
            "engine policy (fail closed)."
        ) from None
    policy = persisted_run.review_engine_policy

    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        if candidate.v2_review_admission is not None:
            raise InvalidCandidateError(
                "Out of contract: a V1_FIRST run's candidates carry no V2 "
                "admission metadata (the V1 producer creates no V2 "
                "candidates); the confirmation is refused policy-first "
                "and nothing is loaded or mutated (N2)."
            )
        # The frozen V1 path — byte-identical: no ledger load, no
        # verifier. The confirm proceeds exactly as today.
        return

    if policy != REVIEW_ENGINE_POLICY_V2_PRIMARY:
        raise InvalidCandidateError(
            f"Unknown persisted review engine policy {policy!r}; the "
            "confirm guard interprets the frozen two-member vocabulary "
            "(V1_FIRST / V2_PRIMARY) only (fail closed)."
        )

    # V2_PRIMARY + null class: out of contract — refused policy-first,
    # before any V2 load (N2).
    if candidate.v2_review_admission is None:
        raise InvalidCandidateError(
            "Out of contract: a V2_PRIMARY run's candidates carry the "
            "persisted V2 admission metadata (the V1 producer is "
            "suppressed there); a null-class candidate is refused "
            "policy-first and nothing is loaded or mutated (N2)."
        )

    _verify_v2_confirmation_admission(persisted_run, candidate, policy)


def _verify_v2_confirmation_admission(
    persisted_run: ResearchRun,
    candidate: AiAssistedReviewCandidate,
    policy: str,
) -> None:
    """The MANDATORY V2 re-verification (runs-owned loads + the pure
    verifier; contract section 4.2).

    All loads are runs-owned and happen INSIDE the review-state
    transaction, over the run's OWN persisted state (never the
    caller's related-object cache): the snapshot assessment (the
    version-dispatching decode at the candidate's index), the ledger
    row (digest-verified + strictly decoded), and the candidate's
    strictly decoded admission metadata. The pure verifier
    (``verify_v2_review_confirmation`` — the frozen classification /
    verification rules, single-sourced in the research layer) then
    re-derives the classification over the persisted, verified inputs
    and requires equality with the candidate's immutable persisted
    classification. No caller-supplied classification can bypass the
    verification: the persisted field is a cache of a verifiable
    derivation, never an independent authority.
    """
    # Strict decode of the persisted admission metadata — a malformed
    # field fails closed at the service, never at the web.
    try:
        admission = decode_v2_review_admission_record(
            candidate.v2_review_admission
        )
    except V2ReviewAdmissionDecodeError as exc:
        raise InvalidCandidateError(
            "The candidate's persisted V2 admission metadata does not "
            f"decode under the versioned contract (fail closed): {exc}"
        ) from None

    # The run's OWN persisted snapshot, freshly loaded through an
    # explicit run-bound query (the snapshot existence is already
    # validated by _validate_assessment_mapping; this is the runs-
    # owned assessment load).
    try:
        snapshot = PriceIntelligenceSnapshot.objects.get(
            run_id=persisted_run.id
        )
    except PriceIntelligenceSnapshot.DoesNotExist:
        raise InvalidCandidateError(
            f"Run {persisted_run.id} has no persisted "
            "PriceIntelligenceSnapshot; the V2 re-verification cannot "
            "load the assessment (fail closed)."
        ) from None
    try:
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
    except PriceResultCodecError as exc:
        raise InvalidCandidateError(
            "The run's persisted snapshot does not decode; the V2 "
            f"re-verification cannot load the assessment (fail closed): {exc}"
        ) from None
    if price_result.request != persisted_run.to_research_request():
        raise InvalidCandidateError(
            "The persisted snapshot's request identity disagrees with "
            "the run's canonical request; the V2 re-verification cannot "
            "bridge them (fail closed)."
        )
    # SV2-B2-A-FU1 F3 — the freshly loaded canonical ResearchRequest
    # (the run's persisted identity) is the FINAL target binding: BOTH
    # the candidate's persisted target description and the ledger's
    # recorded target description are verified against IT, never
    # against each other alone — an internally consistent
    # candidate/ledger pair carrying a foreign description is refused.
    # (The ledger-side check runs through the pure verifier's
    # request-description binding below, over this same verified value;
    # the empty-description behavior is preserved — an absent request
    # description binds the candidate's empty field.)
    if candidate.target_description != (
        persisted_run.to_research_request().description or ""
    ):
        raise InvalidCandidateError(
            "The candidate's persisted target description does not bind "
            "the run's canonical (freshly loaded) request description; "
            "the confirmation's final target binding is the persisted "
            "request, never the candidate's or the ledger's own value "
            "(fail closed)."
        )
    if candidate.assessment_index >= len(price_result.assessments):
        raise InvalidCandidateError(
            f"The candidate's assessment index {candidate.assessment_index} "
            "is out of range for the run's persisted assessments (stale "
            "mapping — fail closed)."
        )
    assessment = price_result.assessments[candidate.assessment_index]

    # Runs-owned ledger load: the row at the candidate's persisted
    # (run, assessment_index) — the address the admission metadata
    # binds. No row => explicit failure (a V2 candidate with no
    # persisted, verified ledger row is never confirmable).
    row = SemanticDecisionRecord.objects.filter(
        run_id=persisted_run.id,
        assessment_index=candidate.assessment_index,
    ).first()
    if row is None:
        raise InvalidCandidateError(
            f"No persisted ledger row at (run, {candidate.assessment_index}): "
            "a V2 candidate with no persisted, verified ledger record is "
            "never confirmable (fail closed — the recorded evidence is "
            "unavailable, not proof of anything)."
        )

    # The row identity the metadata names is THIS row (a foreign or
    # stale admission metadata is refused) ...
    if str(row.id) != admission.ledger_row_id:
        raise InvalidCandidateError(
            "The candidate's persisted V2 admission metadata names a "
            "different ledger row than the bound row at (run, "
            f"assessment_index) (stale or foreign metadata — fail "
            "closed)."
        )
    # ... and the whole-artifact digest anchor verifies (the payload
    # is unaltered) and equals the metadata's recorded digest.
    if row.payload_digest != canonical_payload_digest(row.payload):
        raise InvalidCandidateError(
            "The bound ledger row's payload does not match its canonical "
            "digest; the artifact was altered outside the persistence "
            "service (fail closed — the row is never repaired)."
        )
    if row.payload_digest != admission.ledger_payload_digest:
        raise InvalidCandidateError(
            "The candidate's persisted V2 admission metadata records a "
            "different ledger payload digest than the bound row's "
            "verified digest (stale or foreign metadata — fail "
            "closed)."
        )
    try:
        record = decode_semantic_decision_record(
            row.payload, schema_version=row.schema_version
        )
    except SemanticDecisionCodecError as exc:
        raise InvalidCandidateError(
            "The bound ledger row does not decode strictly through the "
            f"universal codec (fail closed): {exc}"
        ) from None

    # The pure verifier (contract section 4.2 — the complete input
    # contract): the (policy, class) contract re-affirmed, the ledger
    # binding, the provenance binding, the S2-A re-derivation, the
    # complete evidence binding, and the re-derived classification's
    # equality with the persisted one. The attestation input is
    # explicit None in this phase (no attestation may be fabricated).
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
        raise InvalidCandidateError(
            "The V2 confirmation re-verification failed closed: "
            f"{result.reason}"
        )


# ---------------------------------------------------------------------------
# SV2-B2-A3 — the runs-owned V2 review-candidate producer (the
# synchronous publication-transaction boundary; contract sections 4.2 /
# 4.3 / 4.9)
# ---------------------------------------------------------------------------


def _build_v2_candidate_specs(observation: object) -> str | None:
    """The candidate specs display field for a V2-produced candidate:
    the same deterministic published-field concatenation the V1
    producer records (brand / MPN / SKU / condition) — a display
    string, never an authority input (the runs layer owns the write;
    no execution import)."""
    parts: list[str] = []
    if observation.brand_text:
        parts.append(f"Brand: {observation.brand_text}")
    if observation.manufacturer_part_number_text:
        parts.append(f"MPN: {observation.manufacturer_part_number_text}")
    if observation.sku_text:
        parts.append(f"SKU: {observation.sku_text}")
    if observation.condition_text:
        parts.append(f"Condition: {observation.condition_text}")
    if not parts:
        return None
    return " | ".join(parts)


def create_v2_review_candidates(run: ResearchRun) -> list[AiAssistedReviewCandidate]:
    """The runs-owned V2 review-candidate producer (contract section 4.2
    — candidate creation; section 4.9 — the V2_PRIMARY producer
    dispatch).

    Called INSIDE the final publication transaction, AFTER the V2
    ledger rows have been persisted for the run (the ordering
    contract: snapshot -> V2 ledger rows -> V2 candidates over the
    just-persisted, in-transaction rows -> supplement / FX ->
    complete_execution). All-or-nothing: a deterministic admission
    defect raises and the WHOLE publication rolls back (the run is
    re-terminalized FAILED per the existing error handling) — never a
    partial ledger-without-candidate state, never a silent skip. The
    run reaches COMPLETED only after admission has run.

    TRUSTED PERSISTED-STATE OWNERSHIP: the caller instance contributes
    its IDENTIFIER ONLY. The service freshly loads (1) the persisted
    ResearchRun (and its PERSISTED review engine policy — the dispatch
    decision is the persisted column, never a caller-supplied value),
    (2) the run's OWN PriceIntelligenceSnapshot through an explicit
    run-bound query, decoded at the recorded schema version, and (3)
    each ledger row at (run, assessment_index) with its digest anchor
    verified and its payload strictly decoded. The pure verification
    rules (v2-review-admission/1 — the V2-PERF record gate, the
    complete candidate evidence binding, the derivation, the admission
    predicate) are single-sourced in the research layer.

    Rules (fail closed):

    * the persisted review engine policy must be V2_PRIMARY — a
      producer invocation over any other policy is a caller defect
      (the publication dispatch is the single authorized entry);
    * a candidate is created ONLY from a successfully persisted and
      verified V2-PERF ledger record, and ONLY when the admission
      predicate returns True over the verified inputs; the admitted
      classes of this phase are SAME_PRODUCT and SUSPECTED_VARIANT —
      the VERIFIED tier is never derived here (before SV2-C the
      attestation is explicitly absent);
    * a MISSING ledger row is the bounded NO_LEDGER_RECORD
      non-admission (the recorded evidence is UNAVAILABLE at the
      applicable binding — not proof of non-execution in either
      direction): no candidate, no error — the distinction between a
      missing ledger and a recorded outcome is preserved;
    * a recorded non-admission (NO_MATCH / UNCERTAIN /
      RUNTIME_FAILURE / grounded-bar failure / hard-conflict policy)
      creates no candidate; the ledger evidence is preserved and the
      reason stays re-derivable;
    * an existing candidate at (run, assessment_index) is a caller
      defect: a duplicate attempt neither overwrites the immutable
      evidence, nor creates a second candidate, nor silently reuses a
      foreign candidate (the unique constraint is the backstop);
    * the candidate's immutable ``v2_review_admission`` metadata is
      encoded from the verified evidence — the ledger row identity +
      the verified payload digest + the recorded five-axis binding +
      the recorded decision / confidence / conflict classes + the
      grounded-bar audit + the recorded sales-unit channel + the
      explicit attestation absence — and written exactly once at
      creation; it binds the canonical target request and the
      complete candidate product and commercial evidence through the
      re-derived classification.

    The recorded conflicting dimensions of the persisted V2 response
    are written to the existing ``semantic_conflicting_attributes``
    field (contract section 4.7 producer discipline — the frozen
    working-quote policy layer continues to apply to V2 candidates; it
    is a secondary defense-in-depth layer, never the boundary).

    No asynchronous worker (Option B is NOT YET APPROVED — the
    synchronous boundary is the only one in this phase). Production
    V2_PRIMARY execution remains disabled: no general configuration,
    request parameter, web control, or runtime flag activates the
    policy — the producer is demonstrable using isolated test
    fixtures and the actual publication transaction only.

    ATOMICITY AND LIFECYCLE CONTRACT (SV2-B2-A-FU1 F5):

    * the candidate creation is ALL-OR-NOTHING even when this service
      is invoked DIRECTLY (exported and callable outside the
      orchestration): the two-phase contract (the read phase verifies
      every ledger row and applies the duplicate refusal BEFORE any
      write; the write unit is the producer's own
      ``transaction.atomic()`` block over the prepared creations) — an
      invalid later ledger can never leave earlier newly created
      candidates behind; inside the orchestration publication the write
      unit composes with the outer snapshot + ledger + candidate +
      completion transaction (a nested savepoint — a producer failure
      still fails the WHOLE outer publication, the existing rollback
      contract is preserved);
    * the production lifecycle entry is authorized over a persisted
      run in state RUNNING (the in-progress publication, the
      orchestration path) or COMPLETED (the committed publication, the
      direct-service / test-construction path); every other entry
      state is refused fail-closed (CREATED / PARTIALLY_COMPLETED /
      FAILED — see the entry-state check below);
    * the duplicate / foreign-candidate refusal and the unique
      (run, assessment_index) constraint are preserved unchanged.
    """
    if not isinstance(run, ResearchRun):
        raise TypeError(
            "run must be a ResearchRun (the producer's run identity), "
            f"got {type(run).__name__}"
        )
    run_id = run.id
    if run_id is None:
        raise V2ReviewProducerError(
            "the caller-provided run carries no identifier; the V2 "
            "producer requires the expected run identity and refuses "
            "to create candidates over an unsaved run (fail closed)"
        )
    try:
        persisted_run = ResearchRun.objects.get(pk=run_id)
    except ResearchRun.DoesNotExist:
        raise V2ReviewProducerError(
            f"run {run_id} has no persisted ResearchRun row; the V2 "
            "producer refuses to create candidates over caller-supplied "
            "unsaved state (fail closed)"
        ) from None

    # SV2-B2-A-FU1 F5 — the production lifecycle entry contract: the
    # producer runs at the candidate-production step of ONE run's
    # publication — while that publication is in progress (RUNNING, the
    # orchestration path) or over the committed publication state
    # (COMPLETED, the direct-service / test-construction path, where a
    # first creation is idempotently safe: an admitted index already
    # carries its candidate — the duplicate refusal below — and a
    # recorded non-admission creates nothing again). Every other entry
    # state is refused fail-closed before any candidate is read or
    # created: CREATED (no publication started — there is nothing to
    # produce over) and PARTIALLY_COMPLETED / FAILED (no authorized
    # production entry exists over them — the publication either did
    # not commit or rolled back).
    if persisted_run.current_state not in (
        ResearchRunState.RUNNING,
        ResearchRunState.COMPLETED,
    ):
        raise V2ReviewProducerError(
            f"the V2 review-candidate producer was invoked over a run in "
            f"state {persisted_run.current_state.value}; production "
            "entry is authorized at the publication's candidate step "
            "(RUNNING) or over the committed publication (COMPLETED) "
            "only (fail closed — no candidate read or created)"
        )

    # The dispatch decision is the PERSISTED column (immutable after
    # establishment — the model save guard): a producer invocation
    # over any other policy is a caller defect.
    policy = persisted_run.review_engine_policy
    if policy != REVIEW_ENGINE_POLICY_V2_PRIMARY:
        raise V2ReviewProducerError(
            f"the V2 review-candidate producer requires the persisted "
            f"review engine policy V2_PRIMARY, got {policy!r}; the "
            "publication dispatch over the persisted policy is the "
            "single authorized entry (fail closed)"
        )

    # The run's OWN persisted snapshot, freshly loaded through an
    # explicit run-bound query (published in-transaction before the
    # producer call) and decoded at the recorded schema version.
    try:
        snapshot = PriceIntelligenceSnapshot.objects.get(
            run_id=persisted_run.id
        )
    except PriceIntelligenceSnapshot.DoesNotExist:
        raise V2ReviewProducerError(
            f"run {persisted_run.id} has no persisted "
            "PriceIntelligenceSnapshot; the V2 producer cannot load "
            "the assessments (the snapshot is published in-transaction "
            "before the producer — fail closed)"
        ) from None
    try:
        price_result = decode_price_aggregation_result(
            snapshot.payload, schema_version=snapshot.schema_version
        )
    except PriceResultCodecError as exc:
        raise V2ReviewProducerError(
            f"the run's persisted snapshot does not decode (fail "
            f"closed): {exc}"
        ) from None

    request = persisted_run.to_research_request()
    if price_result.request != request:
        raise V2ReviewProducerError(
            "the persisted snapshot's request identity disagrees with "
            "the run's canonical request; the V2 producer cannot bridge "
            "them (fail closed)"
        )

    # SV2-B2-A-FU1 F5 — the producer's OWN atomicity and lifecycle
    # contract (direct invocation): the producer is two-phase. The READ
    # phase verifies every persisted ledger row, applies the duplicate /
    # foreign-candidate refusal, and prepares the admitted candidate
    # writes (a binding / digest / codec / class / duplicate defect
    # raises BEFORE any write — an invalid later ledger can never leave
    # earlier newly created candidates behind). The WRITE phase is ONE
    # atomic unit over the prepared creations only: the direct call is
    # all-or-nothing (no outer transaction). Inside the orchestration
    # publication this composes with the outer snapshot + ledger +
    # candidate + completion transaction (the nested block is a savepoint
    # — a producer failure still fails the WHOLE publication; the
    # existing rollback contract is preserved). The two-phase split keeps
    # the read phase lock-light on the direct-call path (autocommit
    # reads): the write unit carries no read-then-write on the candidate
    # table (the duplicate check ran in the read phase), so concurrent
    # direct calls keep the documented winner / loser semantics on the
    # in-memory shared-cache suite database (exactly one candidate, ever
    # — the unique (run, assessment_index) constraint is the backstop for
    # the narrow race between the read-phase check and the write).
    prepared: list[tuple[int, dict]] = []
    for assessment_index, assessment in enumerate(price_result.assessments):
        # Runs-owned ledger load at the SAME (run, assessment_index):
        # the row the candidate (if admitted) will bind.
        row = SemanticDecisionRecord.objects.filter(
            run_id=persisted_run.id,
            assessment_index=assessment_index,
        ).first()
        if row is None:
            # NO_LEDGER_RECORD — the recorded evidence is UNAVAILABLE
            # at the applicable binding (an absent row is not proof
            # that the candidate was never V2-executed, in either
            # direction): no candidate, no error, never a silent pass
            # or a fabricated record.
            continue

        # The whole-artifact digest anchor verifies (the row is
        # unaltered since the service write path persisted it
        # in-transaction) ...
        if row.payload_digest != canonical_payload_digest(row.payload):
            raise V2ReviewProducerError(
                f"the ledger row at (run, {assessment_index}) does not "
                "verify its own digest anchor; the artifact was altered "
                "outside the persistence service (fail closed — the "
                "publication rolls back)"
            )
        # ... and its payload decodes strictly through the universal
        # codec (the recorded contract/version dispatch).
        try:
            record = decode_semantic_decision_record(
                row.payload, schema_version=row.schema_version
            )
        except SemanticDecisionCodecError as exc:
            raise V2ReviewProducerError(
                f"the ledger row at (run, {assessment_index}) does not "
                f"decode strictly (fail closed — the publication rolls "
                f"back): {exc}"
            ) from None

        # The shared pure verification (the V2-PERF record gate + the
        # complete candidate evidence binding + the derivation) over
        # the site-verified row identity facts — a binding defect is a
        # caller / tamper error that fails the WHOLE publication
        # (atomic rollback), never a silent skip.
        evidence = verify_v2_admission_evidence(
            assessment,
            record,
            ledger_row_id=str(row.id),
            ledger_payload_digest=row.payload_digest,
            run_id=persisted_run.id,
            assessment_index=assessment_index,
            request_description=request.description,
        )

        # The admission decision: the contract predicate over the
        # persisted, verified inputs. A bounded non-admission (NO_MATCH
        # / UNCERTAIN / RUNTIME_FAILURE / grounded-bar failure / hard-
        # conflict policy) creates no candidate; the ledger evidence
        # is preserved and the reason stays re-derivable.
        if not is_v2_review_admissible(
            assessment,
            record,
            None,
            run_id=persisted_run.id,
            assessment_index=assessment_index,
            request_description=request.description,
        ):
            continue

        # The admitted classes of this phase (the VERIFIED tier is
        # unconstructible — an admitted class outside the two
        # permitted values is a contract defect: fail closed).
        classification = evidence.classification
        if classification.advisory_class not in (
            V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            V2AdvisoryClass.V2_ADVISORY_VARIANT_SUSPECTED,
        ):
            raise V2ReviewProducerError(
                f"the admitted classification {classification.advisory_class!r} "
                "is outside the permitted admitted classes of this phase "
                "(SAME_PRODUCT / SUSPECTED_VARIANT only — the VERIFIED "
                "tier is never derived here; fail closed — the "
                "publication rolls back)"
            )

        # Duplicate / foreign-candidate safety — the READ phase
        # (autocommit, outside the write unit): an existing candidate at
        # (run, assessment_index) is a caller defect — a duplicate
        # attempt neither overwrites the immutable evidence nor silently
        # reuses the existing candidate. The check runs BEFORE the
        # atomic write unit deliberately: a read-then-write on the same
        # table inside one transaction deadlocks concurrent direct calls
        # on the in-memory shared-cache suite database (the documented
        # suite limitation), while the unique (run, assessment_index)
        # constraint is the backstop for the narrow race between this
        # check and the write (the loser fails closed with the
        # constraint violation — exactly one candidate, ever).
        if AiAssistedReviewCandidate.objects.filter(
            run_id=persisted_run.id,
            assessment_index=assessment_index,
        ).exists():
            raise V2ReviewProducerError(
                f"a review candidate already exists at (run, "
                f"{assessment_index}); a duplicate producer attempt "
                "neither overwrites the immutable evidence nor silently "
                "reuses the existing candidate (fail closed — the "
                "publication rolls back)"
            )

        observation = assessment.normalized_listing.observation
        # The recorded conflicting / matched DIMENSIONS of the persisted
        # V2 response (contract section 4.7 producer discipline: the
        # frozen working-quote policy layer matches on these terms and
        # continues to apply to V2 candidates).
        conflicting_dimension_names = [
            attribute.dimension.value
            for attribute in record.conflicting_attributes
        ]
        matched_dimension_names = [
            attribute.dimension.value
            for attribute in record.matched_attributes
        ]
        # The immutable admission metadata, encoded from the verified
        # evidence (written exactly once at creation — the model save
        # guard refuses any later mutation).
        admission_record = V2ReviewAdmissionRecord(
            contract_version=V2_REVIEW_ADMISSION_CONTRACT,
            advisory_class=classification.advisory_class,
            admission_provenance=classification.admission_provenance,
            ledger_row_id=str(row.id),
            ledger_payload_digest=row.payload_digest,
            ledger_contract_binding=evidence.ledger_contract_binding,
            recorded_evaluation_state=classification.recorded_evaluation_state,
            recorded_decision=classification.recorded_decision,
            recorded_confidence=classification.recorded_confidence,
            recorded_conflict_classes=classification.recorded_conflict_classes,
            grounded_evidence_bar_met=classification.grounded_evidence_bar_met,
            agreement_grounded=classification.agreement_grounded,
            recorded_sales_unit_channel=(
                classification.recorded_sales_unit_channel
            ),
            attestation_row_id=None,
            attestation_provenance_class=None,
        )
        prepared.append(
            (
                assessment_index,
                {
                    "run": persisted_run,
                    "assessment_index": assessment_index,
                    "source_url": observation.source_url,
                    # The canonical target request (the binding
                    # verification already proved the recorded target
                    # MPN is the requested part number; the description
                    # is the run's persisted request description).
                    "target_mpn": record.case.target.mpn,
                    "target_description": request.description or "",
                    "candidate_title": observation.product_title or "",
                    "candidate_mpn_field": (
                        observation.manufacturer_part_number_text or ""
                    ),
                    "candidate_sku": observation.sku_text or "",
                    "candidate_specs": (
                        _build_v2_candidate_specs(observation) or ""
                    ),
                    "evidence_source": (
                        assessment.candidate_evidence_source.value
                    ),
                    "semantic_confidence": (
                        classification.recorded_confidence.value
                    ),
                    "semantic_reason_code": (
                        record.reason_code.value
                        if record.reason_code is not None
                        else ""
                    ),
                    "semantic_matched_attributes": matched_dimension_names,
                    "semantic_conflicting_attributes": (
                        conflicting_dimension_names
                    ),
                    "actual_provider": record.actual_provider or "",
                    "actual_model": record.actual_model or "",
                    "prompt_version": record.prompt_version,
                    "v2_review_admission": (
                        encode_v2_review_admission_record(admission_record)
                    ),
                },
            )
        )

    created: list[AiAssistedReviewCandidate] = []
    with transaction.atomic():
        # The WRITE unit: the prepared creations only (no reads — the
        # duplicate refusal ran in the read phase; the unique constraint
        # is the backstop for the documented shared-cache race).
        for assessment_index, candidate_fields in prepared:
            candidate = AiAssistedReviewCandidate.objects.create(
                **candidate_fields
            )
            created.append(candidate)
    return created
