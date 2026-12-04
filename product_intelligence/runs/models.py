"""Persistent research-run records and price intelligence snapshots.

PRODUCT-INTEL.1A added `ResearchRun`: the durable lifecycle record for exactly
one canonical `ResearchRequest`.

PRODUCT-INTEL.4B added `PriceIntelligenceSnapshot`: the persisted price
aggregation result, stored as opaque versioned JSON. The codec that encodes
and decodes the payload lives in `research/price_result_codec.py`, not here —
`runs/` stores, it does not interpret.
"""

from __future__ import annotations

import copy
import uuid
from datetime import datetime
from typing import Mapping

from django.db import models
from django.utils import timezone

from product_intelligence.domain import ResearchRequest
from product_intelligence.domain.enums import ResearchRunState
from product_intelligence.runs.errors import (
    InvalidInitialResearchRunState,
    InvalidResearchRunTransition,
    ResearchRunLifecycleError,
    ReviewAdmissionMetadataChangeError,
    UnsupportedResearchRunReviewEnginePolicyChange,
    UnsupportedResearchRunStateChange,
)

# A thin adapter over the existing domain vocabulary. It is *generated* from
# `ResearchRunState` rather than restated, so a second, drifting list of states
# cannot come into existence: adding a value to the enum adds it here, and
# nothing here can name a state the domain does not define.
STATE_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (state.value, state.value) for state in ResearchRunState
)

TERMINAL_STATES: frozenset[ResearchRunState] = frozenset(
    {
        ResearchRunState.COMPLETED,
        ResearchRunState.PARTIALLY_COMPLETED,
        ResearchRunState.FAILED,
    }
)

# The approved first lifecycle. Terminal states map to an empty set: terminal
# means terminal. Retry, reopen, and resume semantics are not part of 1A — a
# re-run is a new run, and inventing reopen now would decide a question no
# phase has asked.
ALLOWED_TRANSITIONS: Mapping[ResearchRunState, frozenset[ResearchRunState]] = {
    ResearchRunState.CREATED: frozenset({ResearchRunState.RUNNING}),
    ResearchRunState.RUNNING: frozenset(TERMINAL_STATES),
    ResearchRunState.COMPLETED: frozenset(),
    ResearchRunState.PARTIALLY_COMPLETED: frozenset(),
    ResearchRunState.FAILED: frozenset(),
}

# The complete structural shape of a stored row: each state pairs with exactly
# one timestamp arrangement. Written as one expression rather than a family of
# overlapping rules, so there is a single place to read what a valid row is and
# no gap between rules to fall through (PRODUCT-INTEL.1A-FU1).
#
# Because every branch names a state, this also confines `state` to the five
# values in the vocabulary — `choices` is validation, not a stored constraint.
#
# It says nothing about *how* a row reached its shape. That is deliberate; see
# the responsibility split in `ResearchRun`.
LIFECYCLE_SHAPE = (
    models.Q(
        state=ResearchRunState.CREATED.value,
        started_at__isnull=True,
        finished_at__isnull=True,
    )
    | models.Q(
        state=ResearchRunState.RUNNING.value,
        started_at__isnull=False,
        finished_at__isnull=True,
    )
    | models.Q(
        state__in=sorted(state.value for state in TERMINAL_STATES),
        started_at__isnull=False,
        finished_at__isnull=False,
    )
)

# ---------------------------------------------------------------------------
# Versioned run-level review engine policy (PRODUCT-INTEL.SEMANTIC-V2-B2-A,
# contract section 4.9 — "representation early, activation late")
# ---------------------------------------------------------------------------
#
# The policy vocabulary is frozen: exactly two members. V1_FIRST is the
# default and the only value any historical row carries and any newly
# created ordinary run is stamped with in this phase; V2_PRIMARY is
# representable but NOT activatable — no general configuration, request
# parameter, web control, or runtime flag may establish a V2_PRIMARY run
# before the separately gated SV2-E cutover (G-CUT). An explicit isolated
# test construction path (a direct ORM create in the isolated test
# database) may exercise the V2_PRIMARY contract.
REVIEW_ENGINE_POLICY_V1_FIRST: str = "V1_FIRST"
REVIEW_ENGINE_POLICY_V2_PRIMARY: str = "V2_PRIMARY"

REVIEW_ENGINE_POLICY_CHOICES: tuple[tuple[str, str], ...] = (
    (REVIEW_ENGINE_POLICY_V1_FIRST, REVIEW_ENGINE_POLICY_V1_FIRST),
    (REVIEW_ENGINE_POLICY_V2_PRIMARY, REVIEW_ENGINE_POLICY_V2_PRIMARY),
)

#: The bounded policy vocabulary the supported write boundaries validate
#: (SEMANTIC-V2-B2-A-FU1 F1). `choices` is validation, not a stored
#: constraint — a raw value can only reach the database through a model
#: save, so the save guard refuses a value outside this two-member set
#: fail-closed (the same pattern as the frozen two-member review-state
#: vocabulary the conditional updates interpret).
REVIEW_ENGINE_POLICY_VALUES: frozenset[str] = frozenset(
    {
        REVIEW_ENGINE_POLICY_V1_FIRST,
        REVIEW_ENGINE_POLICY_V2_PRIMARY,
    }
)

#: The frozen code constant that stamps newly created ordinary runs with
#: their versioned review policy at creation time. Its value today is
#: V1_FIRST; its advancement to V2_PRIMARY is the separately gated SV2-E
#: cutover (G-CUT: SV2-D qualification closure + PAG-V2 real customer
#: variant coverage record + an explicit independent approval of record)
#: and is NOT performed by this phase.
CURRENT_REVIEW_POLICY_VERSION: str = REVIEW_ENGINE_POLICY_V1_FIRST


class ResearchRunManager(models.Manager):
    """The supported way to create a run."""

    def create_from_request(
        self,
        request: ResearchRequest,
        *,
        created_at: datetime | None = None,
    ) -> "ResearchRun":
        """Persist a new run for one canonical `ResearchRequest`.

        The request is the authority on what is valid input: it strips
        surrounding whitespace, refuses a pair that is empty on both sides, and
        never rewrites the interior of a value. That rule is *reused*, not
        reimplemented — requiring a `ResearchRequest` here is what makes a run
        from an empty request unconstructible through this API, and it keeps
        one validation rule in one place.

        `created_at` exists so tests can pin time. Production callers omit it.
        """
        if not isinstance(request, ResearchRequest):
            raise TypeError(
                "a research run is created from a canonical ResearchRequest, "
                f"got {type(request).__name__}"
            )

        return self.create(
            manufacturer_part_number=request.manufacturer_part_number,
            description=request.description,
            created_at=created_at if created_at is not None else timezone.now(),
        )


def _refresh_reloaded_field(
    args: tuple,
    kwargs: dict,
    attname: str,
) -> bool:
    """Whether a `refresh_from_db(*args, **kwargs)` call actually
    reloaded `attname` from the database (SEMANTIC-V2-B2-A-FU1 F1): a
    refresh with no `fields` argument reloads every non-deferred field, a
    refresh with `fields` reloads exactly those (positionally or by
    keyword). A field that was NOT reloaded must not have its tracking
    baseline re-established from the instance's (possibly mutated)
    in-memory value — that is the deferred / partial refresh bypass the
    immutability guards close."""
    fields = kwargs.get("fields")
    if len(args) >= 2 and fields is None and "fields" not in kwargs:
        fields = args[1]
    if fields is None:
        return True
    return attname in fields


class ResearchRun(models.Model):
    """One durable research attempt.

    Identity
    --------

    The primary key is a random (version 4) UUID, generated by the application
    rather than the database. One identifier serves both roles — there is no
    separate public id — because a sequential surrogate key would have no use
    that the UUID does not already cover, and carrying two identifiers means
    keeping two things consistent for no gain. The UUID is assigned at
    construction, stored, and never rewritten, so a report URL of the planned
    shape `/research/<id>` stays valid for the life of the record.

    **UUID opacity is not access control.** An unguessable identifier hides a
    run from casual enumeration; it does not authenticate anyone, does not
    authorize anything, and does not stop a leaked or shared URL from being
    used by whoever holds it. Whether reports require authentication and what
    visibility they have remains an open security decision for a later phase
    (see §19 of the canonical plan). Nothing in 1A may be read as having
    settled it.

    Who guarantees what
    -------------------

    The database and the application answer two different questions, and
    neither is asked to answer the other's (PRODUCT-INTEL.1A-FU1):

    * **The database guarantees a stored row is structurally self-consistent.**
      `research_run_state_matches_timestamps` admits exactly three shapes:
      `CREATED` with neither timestamp, `RUNNING` with a start and no finish,
      and a terminal state with both. This holds for every write that reaches
      the table, including ones that never touched this class.
    * **`transition_to` guarantees an allowed path was followed**, and `save`
      guarantees a run is first stored in `CREATED`. Provenance is an
      application property: a check constraint sees one row, not the sequence
      of rows that preceded it, so no constraint can prove a `COMPLETED` row
      was ever `RUNNING`. Asking it to would need triggers or a history table,
      and both are out of scope.

    The consequence is worth stating plainly rather than discovering later:
    `QuerySet.update()` and raw SQL bypass this class entirely, so a run can be
    moved along a path the transition table forbids. What such a write **cannot**
    do is leave a structurally impossible row behind — the constraint rejects
    that regardless of who wrote it. Closing the provenance gap fully is not 1A
    work; knowing exactly where it sits is.

    Concurrency
    -----------

    Transitions are **not** atomic across processes. `transition_to` reads the
    state on the in-memory instance, checks the move against the table above,
    and writes the result. Two processes holding the same run could both see
    `RUNNING`, both consider a terminal move legal, and both write — last write
    wins, with no error raised.

    This is stated rather than papered over. It is also not a live risk today:
    nothing executes a run, there is no background processing, no queue, and no
    worker, so no second writer exists. The honest fix (a conditional update,
    row locking, or both) belongs to the phase that first introduces a
    concurrent writer, which can then test it. Adding locking now would be
    machinery guarding against a scenario the system cannot yet produce.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Opaque durable identifier. Not an access-control mechanism.",
    )

    # Both fields are stored exactly as the canonical ResearchRequest produced
    # them: surrounding whitespace already stripped, interior untouched.
    #
    # Neither carries a length limit, because the canonical contract does not
    # impose one and persistence must not invent a rule the contract has not
    # agreed to. A truncation policy is a real open question, but it belongs to
    # the intake boundary where URL length limits actually bite, not here.
    manufacturer_part_number = models.TextField(
        blank=True,
        help_text="Canonical MPN from the request. May be empty if a "
        "description was supplied.",
    )
    description = models.TextField(
        blank=True,
        help_text="Canonical description from the request. May be empty if an "
        "MPN was supplied.",
    )

    state = models.CharField(
        max_length=32,
        choices=STATE_CHOICES,
        default=ResearchRunState.CREATED.value,
        editable=False,
    )

    # The versioned run-level review engine policy (contract section 4.9).
    # Established exactly once at run creation from the frozen code constant
    # CURRENT_REVIEW_POLICY_VERSION (V1_FIRST for every historical row and
    # every newly created ordinary run) and immutable afterwards (the save
    # guard below refuses a change made behind the API). It decides which
    # candidate producer may create review candidates for the run and which
    # partition the confirmed-index derivation sites use. The default-safe
    # column grants no authority by itself: no general configuration, request
    # parameter, web control, or runtime flag may activate V2_PRIMARY in this
    # phase (activation is the separately gated SV2-E cutover).
    review_engine_policy = models.CharField(
        max_length=16,
        choices=REVIEW_ENGINE_POLICY_CHOICES,
        default=CURRENT_REVIEW_POLICY_VERSION,
        editable=False,
        help_text="Versioned run-level review engine policy (V1_FIRST / "
        "V2_PRIMARY). Set at creation from CURRENT_REVIEW_POLICY_VERSION; "
        "immutable after establishment.",
    )

    created_at = models.DateTimeField(default=timezone.now, editable=False)
    started_at = models.DateTimeField(null=True, blank=True, editable=False)
    finished_at = models.DateTimeField(null=True, blank=True, editable=False)

    objects = ResearchRunManager()

    class Meta:
        constraints = [
            # A persistence-level backstop, not a second copy of the request's
            # validation. ResearchRequest decides what a valid pair is; this
            # only guarantees the database can never hold a run that asked
            # nothing at all, including via a raw ORM write that bypassed the
            # manager.
            models.CheckConstraint(
                condition=models.Q(manufacturer_part_number__gt="")
                | models.Q(description__gt=""),
                name="research_run_has_mpn_or_description",
            ),
            # The complete state/timestamp shape of a stored row. It replaces
            # the narrower "finished implies started" rule from 1A, which let
            # most invalid shapes through — a RUNNING row with no start time, a
            # COMPLETED row that never finished, a CREATED row bearing both
            # timestamps. One rule covers all five states with nothing between
            # them to fall through, so the two are not kept side by side.
            models.CheckConstraint(
                condition=LIFECYCLE_SHAPE,
                name="research_run_state_matches_timestamps",
            ),
        ]

    def __str__(self) -> str:
        return f"ResearchRun {self.id} [{self.state}]"

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        # What the database currently holds for `state`, as far as this
        # instance knows. None means "never loaded from, or written to, the
        # database", which is the only situation in which `state` may be set
        # freely. See `save`.
        self._persisted_state: str | None = None
        self._transition_in_progress = False
        # What the database currently holds for `review_engine_policy`
        # (the same tracking contract as `_persisted_state`, with the
        # B2-A-FU1 F1 correction). The policy is established at creation
        # and may never change afterwards: the save guard below refuses a
        # change made behind the API. `tracked` records whether the
        # baseline below was actually established from a persisted row
        # (a first load, a tracked refresh, or a first save) — an
        # untracked baseline on a persisted instance means the field was
        # never loaded into this instance (deferred / partial load) and
        # is established from the row itself before any comparison, so a
        # deferred load can never bypass the guard.
        self._persisted_review_engine_policy: str | None = None
        self._persisted_review_engine_policy_tracked = False

    # -- lifecycle ----------------------------------------------------------

    @property
    def current_state(self) -> ResearchRunState:
        """The state as the domain vocabulary, not as a bare string."""
        return ResearchRunState(self.state)

    @property
    def is_terminal(self) -> bool:
        return self.current_state in TERMINAL_STATES

    def allowed_transitions(self) -> frozenset[ResearchRunState]:
        """The states this run may legally move to right now (possibly none)."""
        return ALLOWED_TRANSITIONS[self.current_state]

    def transition_to(
        self,
        target_state: ResearchRunState | str,
        *,
        at: datetime | None = None,
    ) -> "ResearchRun":
        """Move the run to `target_state`, or refuse.

        This is the single supported way to change lifecycle state. It is one
        method rather than a family of `mark_*` helpers so that there is
        exactly one place where the rules live and exactly one thing to call.

        The move is checked against `ALLOWED_TRANSITIONS` first. An illegal
        move raises `InvalidResearchRunTransition` and changes nothing — not
        the state, not a timestamp, not the database row. Nothing is coerced to
        a "closest legal" state.

        `at` is the moment the transition happened; it defaults to
        `django.utils.timezone.now()`. Time enters here, at the application
        layer, and never inside the domain — and passing it explicitly is what
        keeps tests deterministic without freezing the clock globally.

        A run that has never been stored cannot transition: every run begins
        life in `CREATED` in the database, so there is nothing to move yet.
        """
        if self._state.adding:
            raise ResearchRunLifecycleError(
                "a research run must be saved before it can transition; a run "
                "begins life in CREATED"
            )

        target = (
            target_state
            if isinstance(target_state, ResearchRunState)
            else ResearchRunState(target_state)
        )
        current = self.current_state

        if target not in ALLOWED_TRANSITIONS[current]:
            raise InvalidResearchRunTransition(current, target)

        moment = at if at is not None else timezone.now()

        updated_fields = ["state"]
        self.state = target.value

        if target is ResearchRunState.RUNNING:
            # Reachable only from CREATED, and CREATED is reachable from
            # nowhere, so this assignment happens at most once per run. The
            # "set exactly once" guarantee comes from the transition table
            # rather than from a guard here.
            self.started_at = moment
            updated_fields.append("started_at")
        elif target in TERMINAL_STATES:
            self.finished_at = moment
            updated_fields.append("finished_at")

        self._transition_in_progress = True
        try:
            self.save(update_fields=updated_fields)
        finally:
            self._transition_in_progress = False

        return self

    # -- domain interoperability -------------------------------------------

    def to_research_request(self) -> ResearchRequest:
        """Rebuild the canonical request this run was created from.

        Later phases consume a `ResearchRequest`, not a database row, so the
        engine keeps working on the contract and never on the ORM object.
        """
        return ResearchRequest(
            manufacturer_part_number=self.manufacturer_part_number,
            description=self.description,
        )

    # -- persistence guards -------------------------------------------------

    @classmethod
    def from_db(cls, db, field_names, values):  # type: ignore[no-untyped-def]
        instance = super().from_db(db, field_names, values)
        if "state" in field_names:
            instance._persisted_state = instance.state
        if "review_engine_policy" in field_names:
            instance._persisted_review_engine_policy = (
                instance.review_engine_policy
            )
            instance._persisted_review_engine_policy_tracked = True
        return instance

    def refresh_from_db(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        super().refresh_from_db(*args, **kwargs)
        self._persisted_state = self.state
        if _refresh_reloaded_field(
            tuple(args), kwargs, "review_engine_policy"
        ) and "review_engine_policy" not in self.get_deferred_fields():
            self._persisted_review_engine_policy = self.review_engine_policy
            self._persisted_review_engine_policy_tracked = True

    def _establish_persisted_review_engine_policy_baseline(
        self,
    ) -> None:
        """Establish the persisted-value baseline for a persisted
        instance that never loaded the field (B2-A-FU1 F1). A still-
        deferred field is loaded through Django's own deferred-load
        path (which routes through `refresh_from_db` and tracks the
        freshly loaded value); a value already present in the instance
        dict but untracked is read from the row by identifier, so an
        in-memory mutation can never be mistaken for the persisted
        value or bless itself into the baseline."""
        if "review_engine_policy" in self.get_deferred_fields():
            self.review_engine_policy  # deferred load (now tracked)
        if not self._persisted_review_engine_policy_tracked:
            self._persisted_review_engine_policy = (
                type(self)
                .objects.using(self._state.db)
                .filter(pk=self.pk)
                .values_list("review_engine_policy", flat=True)
                .first()
            )
            self._persisted_review_engine_policy_tracked = True

    def _adopt_persisted_baselines_for_existing_identity(self) -> bool:
        """B2-A-FU2 F1: a newly constructed instance can carry the
        primary key of an EXISTING database row while `_state.adding`
        is still True, and a save that Django routes to an UPDATE
        (`force_update=True` or a non-empty `update_fields` — its
        `_save_table` takes the UPDATE path for any pk-set,
        non-force-insert save with either) would then rewrite the
        existing row. That is an existing-identity write, never an
        authorized first creation: establish the persisted-value
        baselines (state + review engine policy) from the row itself
        so the existing save guards apply exactly as for any loaded
        instance. Returns False — and adopts nothing — when no row
        exists for the claimed identity: Django's own zero-row UPDATE
        refusal applies and the pre-existing behavior is unchanged.
        An in-memory value can never bless itself: the baselines come
        from the row, not the instance."""
        row = (
            type(self)
            .objects.using(self._state.db)
            .filter(pk=self.pk)
            .values("state", "review_engine_policy")
            .first()
        )
        if row is None:
            return False
        self._persisted_state = row["state"]
        self._persisted_review_engine_policy = row["review_engine_policy"]
        self._persisted_review_engine_policy_tracked = True
        return True

    def save(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        """Persist the run, refusing a lifecycle change made behind the API.

        Two rules, both of which exist because the alternative is a convention
        that holds until the first hurried caller:

        * **A run enters the database in `CREATED`.** Otherwise
          ``ResearchRun.objects.create(state="COMPLETED", started_at=…,
          finished_at=…)`` would record a run that finished without ever having
          run — a row the structural constraint is happy with and that is
          nonetheless a fiction.
        * **A stored run's state changes only inside `transition_to`.**
          ``run.state = …; run.save()`` would otherwise skip the transition
          table and the timestamps that go with it.

        `_state.adding` is Django's own "this row is not in the database yet"
        flag, so a deferred or partially loaded instance is not mistaken for a
        new one. B2-A-FU2 F1 — the flag is NOT the existing-identity
        boundary: a newly constructed instance can carry the primary key of
        an existing database row while still marked adding, and a save that
        routes to an UPDATE (pk set, not force-insert, and
        `force_update=True` or a non-empty `update_fields`) would then
        rewrite the existing row. Such a save adopts the persisted baselines
        (state + review engine policy) from the row itself BEFORE the rules
        above, so an existing identity is never treated as an authorized new
        record (a claim on a non-existent identity keeps Django's own
        zero-row UPDATE refusal; a plain INSERT claim on an existing
        identity is refused by the primary-key constraint).
        """
        update_fields = kwargs.get("update_fields")
        policy_written = (
            update_fields is None or "review_engine_policy" in update_fields
        )

        # B2-A-FU2 F1: an instance still marked adding can claim an
        # EXISTING database identity (its pk matches a persisted row),
        # and the claim is not an authorization: when the save routes to
        # an UPDATE (`force_update=True` or a non-empty `update_fields`),
        # the persisted baselines are adopted from the row itself so the
        # state / policy guards below apply exactly as for any loaded
        # instance.
        existing_identity = (
            self._state.adding
            and self.pk is not None
            and not kwargs.get("force_insert", False)
            and (kwargs.get("force_update", False) or update_fields)
        )
        if existing_identity:
            existing_identity = (
                self._adopt_persisted_baselines_for_existing_identity()
            )

        if self._state.adding and not existing_identity:
            if self.state != ResearchRunState.CREATED.value:
                raise InvalidInitialResearchRunState(self.state)
        elif (
            self._persisted_state is not None
            and not self._transition_in_progress
            and self.state != self._persisted_state
        ):
            raise UnsupportedResearchRunStateChange(self._persisted_state, self.state)

        # The versioned review engine policy (contract section 4.9) is
        # validated at every supported write boundary and immutable after
        # establishment: a run's review authority cannot switch engines
        # mid-lifecycle. The policy takes its value at creation (the default
        # CURRENT_REVIEW_POLICY_VERSION, or an explicit isolated test
        # construction of V2_PRIMARY) and may never be written again —
        # `run.review_engine_policy = ...; run.save()` is refused the same
        # way a state change made behind the API is refused. `choices` is
        # validation, not a stored constraint, so the bounded vocabulary is
        # enforced here (a value outside the two-member set is refused at
        # every save — the database never stores an unknown policy); the
        # independent persisted-value baseline covers the immutability
        # (B2-A-FU1 F1: the baseline is tracked from the first load / save,
        # established from the row itself for deferred / partial loads, and
        # never advanced for a save that does not write the field).
        if self.review_engine_policy not in REVIEW_ENGINE_POLICY_VALUES:
            raise UnsupportedResearchRunReviewEnginePolicyChange(
                None,
                self.review_engine_policy,
            )
        if not self._state.adding or existing_identity:
            if self._persisted_review_engine_policy_tracked:
                if (
                    self.review_engine_policy
                    != self._persisted_review_engine_policy
                ):
                    raise UnsupportedResearchRunReviewEnginePolicyChange(
                        self._persisted_review_engine_policy,
                        self.review_engine_policy,
                    )
            elif policy_written:
                self._establish_persisted_review_engine_policy_baseline()
                if (
                    self.review_engine_policy
                    != self._persisted_review_engine_policy
                ):
                    raise UnsupportedResearchRunReviewEnginePolicyChange(
                        self._persisted_review_engine_policy,
                        self.review_engine_policy,
                    )

        super().save(*args, **kwargs)  # type: ignore[arg-type]
        self._persisted_state = self.state
        if policy_written:
            self._persisted_review_engine_policy = self.review_engine_policy
            self._persisted_review_engine_policy_tracked = True


# ---------------------------------------------------------------------------
# PriceIntelligenceSnapshot — 4B
# ---------------------------------------------------------------------------


class PriceIntelligenceSnapshot(models.Model):
    """A persisted, versioned price-aggregation result for one ResearchRun.

    PRODUCT-INTEL.4B.

    The snapshot is **storage, not interpretation**. It holds opaque JSON
    (``schema_version`` + ``payload``) plus a creation timestamp. Encoding
    and decoding happen in the research-layer codec
    (``research/price_result_codec.py``), not here.

    Identity
    --------

    The primary key is the ``ResearchRun`` UUID via a ``OneToOneField``.
    There is no separate snapshot UUID — a run has at most one snapshot, and
    its identity is the run's identity. This avoids a second identifier to
    keep consistent and means the snapshot is always found through the run.

    ``schema_version``
        The codec version that produced ``payload``. Supported versions
        are 1 and 2 (SEMANTIC-V2-A1: schema 1 is the frozen V1 payload —
        the fixed 13-key observation; schema 2 is the V1 payload plus the
        additive per-observation ``description_text`` key). An
        unsupported version causes the report to fail closed rather than
        attempt best-effort migration. Historical rows keep their own
        recorded version and are decoded through the version dispatcher;
        snapshots are never re-encoded or rewritten.

    ``payload``
        A ``JSONField`` holding the codec-encoded ``PriceAggregationResult``.
        The schema is owned by the codec, not the model.

    ``created_at``
        When the snapshot row was persisted. This is **not** source retrieval
        time or market-price freshness. A safe label is
        "Price result snapshot stored at" or it may be omitted.

    What this model deliberately does **not** carry
    ------------------------------------------------

    * Seller columns, price columns, status columns.
    * Duplicate request fields.
    * Report HTML.
    * Error diagnostics.
    * Provider fields.
    * Execution fields.

    The model is a versioned JSON box. Reading the box is the codec's job.
    """

    run = models.OneToOneField(
        ResearchRun,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="price_intelligence_snapshot",
        help_text="The research run this snapshot belongs to.",
    )

    schema_version = models.PositiveSmallIntegerField(
        help_text="Codec version that produced the payload. Initial supported "
        "value is 1.",
    )

    payload = models.JSONField(
        help_text="Versioned codec-encoded PriceAggregationResult.",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When this snapshot record was persisted. Not source "
        "retrieval time or market-price freshness.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(schema_version__gte=1),
                name="price_intelligence_snapshot_schema_version_gte_1",
            ),
        ]

    def __str__(self) -> str:
        return f"PriceIntelligenceSnapshot {self.run_id} (v{self.schema_version})"


# ---------------------------------------------------------------------------
# ExecutionEvidenceRecord — 4C-A
# ---------------------------------------------------------------------------


class ExecutionEvidenceRecord(models.Model):
    """One execution attempt as part of a ResearchRun.

    PRODUCT-INTEL.4C-A.

    Each record represents one call to a research primitive (search, fetch,
    extract, normalize, match, aggregate) and records the outcome.

    Identity
    --------

    The primary key is an autoincrement integer, not the ResearchRun UUID.
    One run may have many evidence records, and they are ordered by
    `attempt_number`.

    ordering
    --------

    Records are ordered by `attempt_number`, which is assigned by the
    orchestration layer. The attempt number is monotonically increasing
    within one run.

    run
        The ResearchRun this evidence belongs to. Cascade delete: deleting
        a run deletes all its evidence records.

    attempt_number
        The ordered position of this attempt within the run. The orchestrator
        assigns this; it must be unique per run and monotonically increasing.
        Must be >= 1 (attempt 0 is rejected).

    stage
        The research primitive that was called (SEARCH, FETCH, EXTRACT, etc.).

    outcome
        The result of the primitive call (SUCCESS, FAILED, SKIPPED, BLOCKED, EMPTY).

    candidate_url
        The URL that was operated on, if applicable. For SEARCH, this is
        empty string (no single URL). For FETCH, EXTRACT, NORMALIZE, MATCH,
        this is the URL being processed. Stored exactly as observed, never
        normalized.

    detail_code
        A stable machine-readable code explaining the outcome. Never raw
        exception text or provider-specific values. For SUCCESS, detail_code
        is often "OK". For other outcomes, it explains the failure mode.
        Empty string means "no detail".

    created_at
        When the evidence record was persisted. This is the persistence time,
        not the time the primitive was called. The orchestrator decides
        whether to record before or after the call.
    """

    from product_intelligence.domain import ExecutionDetailCode, ExecutionOutcome, ExecutionStage

    run = models.ForeignKey(
        "ResearchRun",
        on_delete=models.CASCADE,
        related_name="execution_evidence",
        help_text="The research run this evidence belongs to.",
    )

    attempt_number = models.PositiveIntegerField(
        help_text="Ordered position of this attempt within the run. "
        "Must be unique per run and >= 1.",
    )

    stage = models.CharField(
        max_length=16,
        choices=[(stage.value, stage.value) for stage in ExecutionStage],
        help_text="The research primitive that was called.",
    )

    outcome = models.CharField(
        max_length=16,
        choices=[(outcome.value, outcome.value) for outcome in ExecutionOutcome],
        help_text="The result of the primitive call.",
    )

    candidate_url = models.TextField(
        blank=True,
        help_text="The URL operated on, if applicable. Empty if not a URL-based "
        "primitive (e.g., SEARCH).",
    )

    detail_code = models.CharField(
        max_length=64,
        blank=True,
        help_text="Stable machine-readable code explaining the outcome. "
        "Never raw exception text.",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When this evidence record was persisted.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["run", "attempt_number"],
                name="execution_evidence_unique_attempt_per_run",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=1),
                name="execution_evidence_attempt_number_ge_1",
            ),
            models.CheckConstraint(
                condition=models.Q(candidate_url="") | models.Q(candidate_url__regex=r"^https?://"),
                name="execution_evidence_url_or_empty",
            ),
        ]
        ordering = ["run", "attempt_number"]
        indexes = [
            models.Index(fields=["run", "attempt_number"]),
            models.Index(fields=["run", "stage"]),
            models.Index(fields=["run", "outcome"]),
        ]

    def __str__(self) -> str:
        return (
            f"ExecutionEvidence {self.run_id}:{self.attempt_number} "
            f"[{self.stage}/{self.outcome}]"
        )


# ---------------------------------------------------------------------------
# AiAssistedReviewCandidate — HUMAN-REVIEW
# ---------------------------------------------------------------------------


class AiAssistedReviewCandidate(models.Model):
    """One AI-assisted semantic match candidate for human review.

    PRODUCT-INTEL.HUMAN-REVIEW.

    Each record represents one AI-assisted semantic MATCH that was produced
    during a ResearchRun. The candidate is visible for human review on the
    run detail page. The human can CONFIRM, REJECT, or UNDO the review
    decision.

    Authority model:
    - UNREVIEWED: visible for human review; does not contribute to reviewed price.
    - CONFIRMED: human-confirmed; may contribute to Reviewed Price.
    - REJECTED: human-rejected; excluded from Reviewed Price.

    Key invariants:
    - One candidate per (run, assessment_index).
    - The candidate UUID is the browser action identifier.
    - Review decisions are RUN-SCOPED only. No global learning.
    - Confirming a candidate NEVER changes EvidenceDecision to ACCEPTED.
    - The semantic provenance is immutable after creation.
    - The PriceIntelligenceSnapshot is never mutated by review actions.

    Identity
    --------

    The primary key is a random (version 4) UUID. One identifier serves as
    both the database pk and the browser POST action identifier.

    assessment_index
        The integer position of the corresponding ListingIdentityAssessment
        in the ordered assessments tuple stored in PriceIntelligenceSnapshot.
        This maps the review candidate back to the exact assessment in the
        run's snapshot.

    review_state
        UNREVIEWED, CONFIRMED, or REJECTED. Transitions:
        - UNREVIEWED -> CONFIRMED (confirm)
        - UNREVIEWED -> REJECTED (reject)
        - CONFIRMED -> UNREVIEWED (undo)
        - REJECTED -> UNREVIEWED (undo)
        - Same-state transitions are idempotent no-ops.

    Semantic provenance fields
    --------------------------

    These fields are copied from the frozen AiAssistedMatchResult /
    SemanticRuntimeResult contracts at creation time. They are immutable
    after creation (editable=False on the DB, enforced in the service).
    """

    REVIEW_STATE_UNREVIEWED = 'UNREVIEWED'
    REVIEW_STATE_CONFIRMED = 'CONFIRMED'
    REVIEW_STATE_REJECTED = 'REJECTED'

    REVIEW_STATE_CHOICES = (
        (REVIEW_STATE_UNREVIEWED, 'UNREVIEWED'),
        (REVIEW_STATE_CONFIRMED, 'CONFIRMED'),
        (REVIEW_STATE_REJECTED, 'REJECTED'),
    )

    TERMINAL_REVIEW_STATES = frozenset({REVIEW_STATE_CONFIRMED, REVIEW_STATE_REJECTED})

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text='Candidate UUID. Used as the browser POST action identifier.',
    )

    run = models.ForeignKey(
        ResearchRun,
        on_delete=models.CASCADE,
        related_name='ai_assisted_review_candidates',
        help_text='The research run this candidate belongs to.',
    )

    assessment_index = models.PositiveSmallIntegerField(
        help_text='Position of the corresponding ListingIdentityAssessment '
        'in the ordered assessments tuple of PriceIntelligenceSnapshot.',
    )

    # --- Immutable semantic provenance (set at creation, never modified) ---

    source_url = models.TextField(
        help_text='The listing source URL. Stored exactly as observed.',
    )

    target_mpn = models.TextField(
        editable=False,
        help_text='The request MPN, from the semantic result.',
    )

    target_description = models.TextField(
        editable=False,
        blank=True,
        help_text='The request description, from the semantic result.',
    )

    candidate_title = models.TextField(
        editable=False,
        help_text='The listing product title, from the semantic result.',
    )

    candidate_mpn_field = models.TextField(
        editable=False,
        blank=True,
        help_text='The raw MPN field from the listing.',
    )

    candidate_sku = models.TextField(
        editable=False,
        blank=True,
        help_text='The SKU field from the listing, if available.',
    )

    candidate_specs = models.TextField(
        editable=False,
        blank=True,
        help_text='Concatenated listing specs (brand/MPN/SKU/condition).',
    )

    evidence_source = models.CharField(
        max_length=32,
        editable=False,
        help_text='Evidence source vocabulary (TITLE_TEXT, SKU_FIELD, etc.).',
    )

    semantic_confidence = models.CharField(
        max_length=16,
        editable=False,
        blank=True,
        help_text='Semantic confidence level (LOW, MEDIUM, etc.).',
    )

    semantic_reason_code = models.TextField(
        editable=False,
        blank=True,
        help_text='Semantic reason code explaining the MATCH.',
    )

    semantic_matched_attributes = models.JSONField(
        editable=False,
        default=list,
        help_text='JSON array of matched attribute names.',
    )

    semantic_conflicting_attributes = models.JSONField(
        editable=False,
        default=list,
        help_text='JSON array of conflicting attribute names.',
    )

    actual_provider = models.CharField(
        max_length=64,
        editable=False,
        help_text='Provider that produced the semantic response.',
    )

    actual_model = models.CharField(
        max_length=128,
        editable=False,
        help_text='Model that produced the semantic response.',
    )

    prompt_version = models.CharField(
        max_length=16,
        editable=False,
        help_text='Semantic prompt version used.',
    )

    # --- Immutable V2 review admission metadata (SV2-B2-A, contract
    #     v2-review-admission/1 — written exactly once at creation, never
    #     modified afterwards) ---
    #
    # The persisted, versioned V2 admission classification for V2-produced
    # candidates; NULL for every V1 candidate and every historical row.
    # The shape is owned by the research-layer admission-record codec
    # (the versioned encode / decode of contract v2-review-admission/1):
    # contract version; admission provenance
    # (the S2-A substate); advisory class; the ledger reference (row UUID +
    # the recorded five-axis binding + the verified payload digest);
    # the recorded decision / confidence / conflict classes; the grounded-bar
    # result; the recorded sales-unit channel state; and the explicit
    # attestation absence of this phase. It is an identity-claim-free
    # PROPOSAL record: it references the persisted, verified ledger evidence;
    # it asserts no deterministic identity and no price fact. Confirming a
    # candidate re-verifies it against the persisted state (the field is a
    # cache of a verifiable derivation, never an independent authority), and
    # no V2 CONFIRMED row reaches any legacy price-authority path before
    # B2-B (the policy-isolation guards of the confirmed-index derivation
    # sites). A database constraint alone is not the boundary: the service
    # validation (strict decode at confirm, verified derivation at creation)
    # is — this column only stores what the service validated.
    v2_review_admission = models.JSONField(
        null=True,
        blank=True,
        default=None,
        editable=False,
        help_text='Immutable persisted V2 review-admission classification '
        '(contract v2-review-admission/1). NULL for V1 candidates and for '
        'every historical row; set exactly once at creation by the '
        'runs-owned admission producer and never modified by confirm, '
        'reject, undo, or report rendering.',
    )

    # --- Mutable review state ---

    review_state = models.CharField(
        max_length=16,
        choices=REVIEW_STATE_CHOICES,
        default=REVIEW_STATE_UNREVIEWED,
        help_text='Current review state: UNREVIEWED, CONFIRMED, or REJECTED.',
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text='When this candidate record was persisted.',
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        help_text='When the review state was last changed. Null for UNREVIEWED.',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['run', 'assessment_index'],
                name='ai_assisted_review_unique_candidate_per_run_assessment',
            ),
            models.CheckConstraint(
                check=models.Q(reviewed_at__isnull=True, review_state='UNREVIEWED')
                | models.Q(reviewed_at__isnull=False, review_state__in=['CONFIRMED', 'REJECTED']),
                name='ai_assisted_review_state_timestamp_consistency',
                violation_error_message='UNREVIEWED requires reviewed_at NULL; CONFIRMED/REJECTED requires reviewed_at NOT NULL.',
            ),
        ]
        indexes = [
            models.Index(fields=['run', 'review_state']),
        ]
        ordering = ['run', 'assessment_index']

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        # What the database currently holds for `v2_review_admission`, as
        # far as this instance knows (SEMANTIC-V2-B2-A-FU1 F1 — the ACTUAL
        # immutability guard). The baseline is an INDEPENDENT deep copy of
        # the persisted value: in-place top-level or nested dictionary / list
        # mutation of the live field value cannot mutate the baseline, so
        # the save-time comparison detects it. `tracked` records whether the
        # baseline was actually established from a persisted row — and it
        # is established for persisted NULL immediately after the initial
        # creation (a NULL row is tracked, so a later NULL-to-value or
        # value-to-NULL change is refused), from the first load, or from a
        # tracked refresh. An untracked baseline on a persisted instance
        # means the field was never loaded into this instance (deferred /
        # partial load); it is established from the row itself before any
        # comparison, so deferred loading can never bypass the guard. A
        # save that does not write the field never advances the baseline.
        self._persisted_v2_review_admission: dict | None = None
        self._persisted_v2_review_admission_tracked = False

    @classmethod
    def from_db(cls, db, field_names, values):  # type: ignore[no-untyped-def]
        instance = super().from_db(db, field_names, values)
        if "v2_review_admission" in field_names:
            instance._persisted_v2_review_admission = copy.deepcopy(
                instance.v2_review_admission
            )
            instance._persisted_v2_review_admission_tracked = True
        return instance

    def refresh_from_db(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        super().refresh_from_db(*args, **kwargs)
        if _refresh_reloaded_field(
            tuple(args), kwargs, "v2_review_admission"
        ) and "v2_review_admission" not in self.get_deferred_fields():
            self._persisted_v2_review_admission = copy.deepcopy(
                self.v2_review_admission
            )
            self._persisted_v2_review_admission_tracked = True

    def _establish_persisted_v2_review_admission_baseline(self) -> None:
        """Establish the independent persisted-value baseline for a
        persisted instance that never loaded the field (B2-A-FU1 F1).
        A still-deferred field is loaded through Django's own
        deferred-load path (which routes through `refresh_from_db` and
        tracks the freshly loaded value); a value already present in the
        instance dict but untracked is read from the row by identifier,
        so an in-memory mutation can never be mistaken for the persisted
        value or bless itself into the baseline."""
        if "v2_review_admission" in self.get_deferred_fields():
            self.v2_review_admission  # deferred load (now tracked)
        if not self._persisted_v2_review_admission_tracked:
            self._persisted_v2_review_admission = copy.deepcopy(
                type(self)
                .objects.using(self._state.db)
                .filter(pk=self.pk)
                .values_list("v2_review_admission", flat=True)
                .first()
            )
            self._persisted_v2_review_admission_tracked = True

    def _adopt_persisted_v2_review_admission_baseline_for_existing_identity(
        self,
    ) -> bool:
        """B2-A-FU2 F1: a newly constructed instance can carry the
        primary key of an EXISTING database row while `_state.adding`
        is still True, and a save that Django routes to an UPDATE
        (`force_update=True` or a non-empty `update_fields` — its
        `_save_table` takes the UPDATE path for any pk-set,
        non-force-insert save with either) would then replace the
        existing row's admission metadata (value-to-value,
        NULL-to-value, or value-to-NULL). That is an
        existing-identity write, never an authorized first creation:
        establish the independent deep-copied persisted-value baseline
        from the row itself (a persisted NULL is tracked as NULL) so
        the existing save guard applies exactly as for any loaded
        instance. Returns False — and adopts nothing — when no row
        exists for the claimed identity: Django's own zero-row UPDATE
        refusal applies and the pre-existing behavior is unchanged.
        An in-memory value can never bless itself: the baseline comes
        from the row, not the instance."""
        row = (
            type(self)
            .objects.using(self._state.db)
            .filter(pk=self.pk)
            .values("v2_review_admission")
            .first()
        )
        if row is None:
            return False
        self._persisted_v2_review_admission = copy.deepcopy(
            row["v2_review_admission"]
        )
        self._persisted_v2_review_admission_tracked = True
        return True

    def save(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        """Persist the candidate, refusing a change to the immutable V2
        review-admission metadata made behind the API.

        The admission metadata is written exactly once at creation and is
        never modified afterwards: the review-state transitions
        (confirm / reject / undo) update `review_state` / `reviewed_at`
        through a conditional `QuerySet.update()` (which bypasses this
        method by design) and report rendering is read-only.

        The guard (B2-A-FU1 F1 — the ACTUAL immutability contract):

        * the persisted-value baseline is an independent deep copy, so
          top-level assignment AND in-place nested dictionary / list
          mutation are both detected at save time;
        * a persisted NULL is tracked immediately after the initial
          creation — an unauthorized NULL-to-value or value-to-NULL
          change on an existing row is refused;
        * a deferred / partial load (the field never reached this
          instance) establishes the baseline from the row itself before
          comparing — saving an existing identity can never bypass the
          guard;
        * a save that does not write the field (an `update_fields`
          subset) does not advance the baseline;
        * an existing-identity claim (B2-A-FU2 F1) — a newly
          constructed instance carrying the primary key of an existing
          row, whose save routes to an UPDATE (`force_update=True` or
          a non-empty `update_fields`), adopts the persisted baseline
          (including a persisted NULL) from the row itself BEFORE
          comparing, so the identity cannot be treated as an authorized
          new record (a claim on a non-existent identity keeps Django's
          own zero-row UPDATE refusal; a plain INSERT claim on an
          existing identity is refused by the primary-key constraint).

        A change attempted by assigning to the field on a persisted
        instance and saving is refused — the immutable admission
        provenance may not be changed by confirm, reject, undo, or any
        other path. Direct out-of-band database tampering does not pass
        through this method; it remains a negative-test mechanism, and
        the read-side verifiers (strict decode + re-derivation) refuse
        the tampered data wherever it is consumed.
        """
        update_fields = kwargs.get("update_fields")
        field_written = (
            update_fields is None or "v2_review_admission" in update_fields
        )
        # B2-A-FU2 F1: an instance still marked adding can claim an
        # EXISTING database identity (its pk matches a persisted row),
        # and the claim is not an authorization: when the save routes
        # to an UPDATE (`force_update=True` or a non-empty
        # `update_fields`), the persisted baseline is adopted from the
        # row itself so the guard below applies exactly as for any
        # loaded instance.
        existing_identity = (
            self._state.adding
            and self.pk is not None
            and not kwargs.get("force_insert", False)
            and (kwargs.get("force_update", False) or update_fields)
        )
        if existing_identity:
            existing_identity = (
                self._adopt_persisted_v2_review_admission_baseline_for_existing_identity()
            )
        if not self._state.adding or existing_identity:
            if self._persisted_v2_review_admission_tracked:
                if self.v2_review_admission != self._persisted_v2_review_admission:
                    raise ReviewAdmissionMetadataChangeError(
                        "the candidate's persisted V2 review-admission "
                        "metadata was changed outside creation; the "
                        "immutable admission provenance may not be "
                        "modified by confirm, reject, undo, or report "
                        "rendering"
                    )
            elif field_written:
                self._establish_persisted_v2_review_admission_baseline()
                if self.v2_review_admission != self._persisted_v2_review_admission:
                    raise ReviewAdmissionMetadataChangeError(
                        "the candidate's persisted V2 review-admission "
                        "metadata was changed outside creation; the "
                        "immutable admission provenance may not be "
                        "modified by confirm, reject, undo, or report "
                        "rendering"
                    )
        super().save(*args, **kwargs)  # type: ignore[arg-type]
        if field_written:
            self._persisted_v2_review_admission = copy.deepcopy(
                self.v2_review_admission
            )
            self._persisted_v2_review_admission_tracked = True

    def __str__(self) -> str:
        return (
            f'AiAssistedReviewCandidate {self.id} '
            f'[{self.run_id} idx={self.assessment_index} {self.review_state}]'
        )


# ---------------------------------------------------------------------------
# SemanticDecisionRecord — S2-B persisted semantic-decision artifact
# ---------------------------------------------------------------------------


class SemanticDecisionRecord(models.Model):
    """One persisted semantic decision / provenance record for one
    assessed candidate of one ResearchRun.

    PRODUCT-INTEL.SEMANTIC-AUTHORITY-V2-S2-B (amended by S2-B-FU1).

    The record is **storage, not interpretation**. It holds an opaque
    versioned JSON payload — the semantic-decision ENVELOPE — plus a
    separate canonical digest of that payload. The envelope explicitly
    identifies its semantic contract version (the payload's ``contract``
    section) and carries the version-owned artifact of that contract
    (currently the Semantic V1 record ``SemanticDecisionRecordV1`` of
    ``research/semantic_decision_v1.py`` — registered as the first
    version-specific contract adapter — and the Semantic V2 record
    ``SemanticDecisionRecordV2`` of ``research/semantic_decision_v2.py``,
    registered as the second in S2-C) together with the universal binding and the
    integrity sections. The payload's version axes are INDEPENDENT: the
    ``schema_version`` column (the envelope format version, gated by
    ``research/semantic_decision_codec.py``) is NOT the semantic contract
    version recorded inside the payload, and neither is any prompt version
    nor any provider/model route pin. All semantic authority fields — the
    deterministic V2 context, the product-evidence profile, the recorded
    prompt input, the recorded semantic output (MATCH / NO_MATCH /
    UNCERTAIN / runtime failure / not evaluated), the bounded runtime
    provenance, and the derived audit snapshots — live INSIDE the payload,
    whose version-owned schema is owned by the registered contract adapter
    (via the codec), not by this model. There are deliberately no ad hoc
    semantic columns: the artifact is a versioned contract, and scattering
    its fields across columns would turn every contract version into a
    migration and give this layer interpretation rights it does not have.
    A future semantic contract (e.g. the final S2-C contract) reuses this
    row by registering a new contract adapter; no model change, no new
    migration, no data rewrite is required by the mere existence of a new
    semantic contract version. Unknown or future semantic contracts stored
    here are durably identifiable but fail closed on interpretation (no
    registered adapter — never best-effort decoded, never reinterpreted
    under a different contract).

    This is the semantic EXECUTION / PROVENANCE LEDGER. It is NOT the human-
    review workflow: ``AiAssistedReviewCandidate`` remains the review
    artifact (MATCH outcomes only, mutable review state, forged-confirmation
    protections, HARD_CONFLICT supersession, Reviewed Price behavior). The
    two share the narrow explicit (run, assessment_index) stable binding —
    the same binding the review candidate uses — and reference neither
    other's rows. Every semantic outcome is ledgered here (NO_MATCH /
    UNCERTAIN / runtime failure have no review candidate and are not
    reviewable); a review state never mutates a ledger record.

    Absence semantics (backward compatibility): a run created before S2-B
    (or any run whose semantic evaluation predates the live wiring of S2-C)
    simply has NO record. Absence means "legacy semantic provenance
    unavailable under V2" — it is NOT NO_MATCH, NOT NOT_EVALUATED, and NOT
    an AI failure. No record is ever fabricated for a legacy run.

    Identity
    --------

    The primary key is a random (version 4) UUID. One record per
    (run, assessment_index) — the stable binding to the position of the
    assessed candidate in the run's ordered assessment tuple
    (``PriceIntelligenceSnapshot``), exactly as the review candidate binds.

    ``schema_version``
        The payload ENVELOPE format version that produced ``payload``
        (``SEMANTIC_DECISION_SCHEMA_VERSION`` in
        ``research/semantic_decision_codec.py``; the only registered value
        is 1). This is the version of the persisted JSON envelope format —
        INDEPENDENT of the semantic contract version recorded inside the
        payload's ``contract`` section (an unregistered envelope version
        causes the codec to fail closed rather than attempt best-effort
        migration; an unregistered semantic contract version likewise
        fails closed at the codec's explicit adapter dispatch).

    ``payload``
        An opaque ``JSONField`` holding the framed envelope payload: the
        declared envelope version, the universal binding, the contract
        identity (the recorded semantic contract version and its
        version-specific fields), the version-owned artifact sections of
        that contract, and the integrity sections. The version-owned
        schema is owned by the registered contract adapter (via the
        universal envelope codec), not the model.

    ``payload_digest``
        The canonical SHA-256 digest of ``payload``
        (``canonical_payload_digest``), computed by the persistence service
        at write time and stored in a SEPARATE column: the whole-artifact
        tamper anchor. A tampered payload (even with its internal section
        digests recomputed) is detected on every read because the column
        cannot be regenerated from inside the payload.

        Note on immutability: ``editable=False`` on the artifact columns is
        NOT database immutability enforcement — it only keeps the fields
        out of Django auto-generated forms; the database will happily apply
        an out-of-band ``QuerySet.update()`` or raw SQL. The ledger's
        immutability is the APPLICATION contract: the single service-owned
        append-only write path (``execution/semantic_decision_
        persistence.py``) that never overwrites, the (run,
        assessment_index) uniqueness constraint, and this digest anchor
        verified on every read. Out-of-band mutation that bypasses the
        service is detected where the digest anchor differs, and every
        read of the mutated row then fails closed (the row is never
        "repaired" by the application).

    ``created_at``
        When the record row was persisted. NOT the evaluation instants
        (those are inside the payload, at the evaluation time).

    What this model deliberately does NOT carry
    -------------------------------------------

    * Semantic authority columns (decision, confidence, tier, provider,
      model, prompt version, ...): all of it is versioned payload schema.
    * Review state: human review is the ``AiAssistedReviewCandidate``
      workflow, a separate row with separate mutability rules.
    * Any reference to a review candidate: the shared (run,
      assessment_index) binding is the relationship; adding an FK would
      couple the immutable ledger to a mutable workflow row.

    Cascade behavior: deleting the ResearchRun cascades to its records.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Opaque durable record identity (application-generated UUID4).",
    )

    run = models.ForeignKey(
        ResearchRun,
        on_delete=models.CASCADE,
        related_name="semantic_decision_records",
        help_text=(
            "The research run this semantic decision record belongs to. "
            "One record per (run, assessment_index)."
        ),
    )

    assessment_index = models.PositiveSmallIntegerField(
        editable=False,
        help_text=(
            "Stable binding: the position of the assessed candidate in the "
            "ordered assessments tuple of this run's "
            "PriceIntelligenceSnapshot (the same binding semantics as "
            "AiAssistedReviewCandidate.assessment_index)."
        ),
    )

    schema_version = models.PositiveSmallIntegerField(
        editable=False,
        help_text=(
            "Codec version that produced the payload. The only supported "
            "value is 1 (research.semantic_decision_codec). An unsupported "
            "version fails closed on decode."
        ),
    )

    payload = models.JSONField(
        editable=False,
        help_text=(
            "Opaque versioned codec-encoded SemanticDecisionRecord artifact "
            "(research/semantic_decision_codec.py). Storage, not "
            "interpretation: the schema is owned by the codec."
        ),
    )

    payload_digest = models.CharField(
        max_length=64,
        editable=False,
        help_text=(
            "Canonical SHA-256 digest of the payload, computed at write "
            "time by the persistence service and stored separately as the "
            "whole-artifact tamper anchor. Verified on every read; a "
            "mismatch fails closed."
        ),
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text=(
            "When this record row was persisted (not the evaluation "
            "instants, which are inside the payload)."
        ),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["run", "assessment_index"],
                name="semantic_decision_record_unique_per_run_assessment",
            ),
            models.CheckConstraint(
                condition=models.Q(schema_version__gte=1),
                name="semantic_decision_record_schema_version_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(payload_digest__regex=r"^[0-9a-f]{64}$"),
                name="semantic_decision_record_payload_digest_sha256_hex",
            ),
        ]
        indexes = [
            models.Index(
                fields=["run", "assessment_index"],
                name="sdr_run_assessment_idx",
            ),
        ]
        ordering = ["run", "assessment_index"]

    def __str__(self) -> str:
        return (
            f"SemanticDecisionRecord {self.id} "
            f"[{self.run_id} idx={self.assessment_index} v{self.schema_version}]"
        )


# ---------------------------------------------------------------------------
# ComparableResearchState — 7C-A lifecycle vocabulary
# ---------------------------------------------------------------------------


class ComparableResearchState:
    """Lifecycle vocabulary for a comparable-research execution attempt.

    This is a runs-layer enum, not a domain enum. The domain owns
    ResearchRunState; ComparableResearchExecution is a runs-layer
    persistence concept with its own bounded vocabulary.

    PENDING — created but not yet claimed by a worker.
    RUNNING — claimed; a worker is executing the comparable research.
    COMPLETED — finished successfully; result_payload is populated.
    FAILED — finished with error; failure_reason explains why.
    """

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

    CHOICES: tuple[tuple[str, str], ...] = (
        (PENDING, "PENDING"),
        (RUNNING, "RUNNING"),
        (COMPLETED, "COMPLETED"),
        (FAILED, "FAILED"),
    )

    TERMINAL_STATES: frozenset[str] = frozenset({COMPLETED, FAILED})


# ---------------------------------------------------------------------------
# ComparableResearchFailureReason — 7C-A bounded vocabulary
# ---------------------------------------------------------------------------


class ComparableResearchFailureReason:
    """Bounded failure-reason vocabulary for ComparableResearchExecution.

    These are the only reasons a whole comparable-research child attempt
    can FAIL. They represent propagated execution/invariant errors, not
    bounded 6D outcomes (which remain in the COMPLETED semantic result).

    AUTHORITY_FETCH_FAILED — could not reach the authority support page.
    AUTHORITY_SOURCE_REFUSED — authority server refused the connection.
    AUTHORITY_HOST_ESCAPED — authority resolution escaped to non-authoritative host.
    AUTHORITY_NO_STRUCTURAL_OBSERVATIONS — authority page had no extractable product data.
    SPECIFICATION_EXTRACTION_FAILED — specification evidence extraction failed.
    DISCOVERY_FAILED — comparable candidate discovery failed.
    COMPOSITION_FAILED — specification composition (6C+6D) failed.
    SCORING_FAILED — similarity scoring failed.
    RESULT_ENCODING_FAILED — final result could not be encoded for persistence.
    INTERNAL_ERROR — unclassifiable internal error.
    """

    AUTHORITY_FETCH_FAILED = "AUTHORITY_FETCH_FAILED"
    AUTHORITY_SOURCE_REFUSED = "AUTHORITY_SOURCE_REFUSED"
    AUTHORITY_HOST_ESCAPED = "AUTHORITY_HOST_ESCAPED"
    AUTHORITY_NO_STRUCTURAL_OBSERVATIONS = "AUTHORITY_NO_STRUCTURAL_OBSERVATIONS"
    SPECIFICATION_EXTRACTION_FAILED = "SPECIFICATION_EXTRACTION_FAILED"
    DISCOVERY_FAILED = "DISCOVERY_FAILED"
    COMPOSITION_FAILED = "COMPOSITION_FAILED"
    SCORING_FAILED = "SCORING_FAILED"
    RESULT_ENCODING_FAILED = "RESULT_ENCODING_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"

    ALL: frozenset[str] = frozenset({
        AUTHORITY_FETCH_FAILED,
        AUTHORITY_SOURCE_REFUSED,
        AUTHORITY_HOST_ESCAPED,
        AUTHORITY_NO_STRUCTURAL_OBSERVATIONS,
        SPECIFICATION_EXTRACTION_FAILED,
        DISCOVERY_FAILED,
        COMPOSITION_FAILED,
        SCORING_FAILED,
        RESULT_ENCODING_FAILED,
        INTERNAL_ERROR,
    })


# ---------------------------------------------------------------------------
# ComparableResearchExecution — 7C-A
# ---------------------------------------------------------------------------


class ComparableResearchExecution(models.Model):
    """One comparable-research execution attempt for a ResearchRun.

    PRODUCT-INTEL.7C-A.

    This is a runs-layer lifecycle record. One parent ResearchRun can have
    multiple ComparableResearchExecution children (retry after failure).
    At most one child may be active (PENDING or RUNNING) at a time.

    The active-child invariant uses a UNIQUE constraint on
    (parent_run, active_slot) where active_slot is 1 for PENDING/RUNNING
    and NULL for terminal states. The CHECK constraint guarantees
    active_slot is only 1 or NULL.

    Fields
    ------

    id
        UUID primary key.

    parent_run
        ForeignKey to ResearchRun, CASCADE delete, no reverse accessor.

    state
        PENDING / RUNNING / COMPLETED / FAILED.

    active_slot
        PositiveSmallIntegerField, nullable. 1 when active (PENDING/RUNNING),
        NULL when terminal (COMPLETED/FAILED). This is the lifecycle sentinel.

    created_at / started_at / finished_at
        Lifecycle timestamps.

    result_schema_version
        Nullable until COMPLETED. The codec version of result_payload.

    result_payload
        Nullable until COMPLETED. Versioned JSON of ComparableResearchResult.

    failure_reason
        Nullable except when FAILED. One of ComparableResearchFailureReason.

    Lifecycle shapes
    ----------------

    PENDING:   active_slot=1, started_at=NULL, finished_at=NULL,
               result_schema_version=NULL, result_payload=NULL, failure_reason=NULL

    RUNNING:   active_slot=1, started_at!=NULL, finished_at=NULL,
               result_schema_version=NULL, result_payload=NULL, failure_reason=NULL

    COMPLETED: active_slot=NULL, started_at!=NULL, finished_at!=NULL,
               result_schema_version>=1, result_payload!=NULL, failure_reason=NULL

    FAILED:    active_slot=NULL, started_at!=NULL, finished_at!=NULL,
               result_schema_version=NULL, result_payload=NULL, failure_reason!=NULL
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    parent_run = models.ForeignKey(
        "ResearchRun",
        on_delete=models.CASCADE,
        related_name="+",  # No reverse accessor on ResearchRun
    )

    state = models.CharField(
        max_length=16,
        choices=ComparableResearchState.CHOICES,
        default=ComparableResearchState.PENDING,
        editable=False,
    )

    active_slot = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        editable=False,
        help_text="Lifecycle sentinel. 1 when PENDING/RUNNING, NULL when terminal.",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    # Result fields — populated only in COMPLETED state.
    result_schema_version = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        editable=False,
        help_text="Codec version of result_payload. NULL until COMPLETED.",
    )
    result_payload = models.JSONField(
        null=True,
        blank=True,
        editable=False,
        help_text="Versioned codec-encoded ComparableResearchResult. NULL until COMPLETED.",
    )

    # Failure reason — populated only in FAILED state.
    failure_reason = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        editable=False,
        help_text="Failure reason when state is FAILED. NULL otherwise.",
    )

    class Meta:
        constraints = [
            # Active-slot value restriction: only 1 or NULL.
            models.CheckConstraint(
                condition=models.Q(active_slot=1) | models.Q(active_slot__isnull=True),
                name="comparable_research_active_slot_is_one_or_null",
            ),
            # One active child per parent: UNIQUE(parent_run, active_slot).
            # active_slot=1 -> only one row per parent can have it.
            # active_slot=NULL -> many rows per parent are allowed.
            models.UniqueConstraint(
                fields=["parent_run", "active_slot"],
                name="comparable_research_one_active_per_parent",
            ),
            # Lifecycle shape: state + active_slot + timestamps must match.
            models.CheckConstraint(
                condition=models.Q(
                    state=ComparableResearchState.PENDING,
                    active_slot=1,
                    started_at__isnull=True,
                    finished_at__isnull=True,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=ComparableResearchState.RUNNING,
                    active_slot=1,
                    started_at__isnull=False,
                    finished_at__isnull=True,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=ComparableResearchState.COMPLETED,
                    active_slot__isnull=True,
                    started_at__isnull=False,
                    finished_at__isnull=False,
                    result_schema_version__isnull=False,
                    result_schema_version__gte=1,
                    result_payload__isnull=False,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=ComparableResearchState.FAILED,
                    active_slot__isnull=True,
                    started_at__isnull=False,
                    finished_at__isnull=False,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=False,
                ),
                name="comparable_research_lifecycle_shape",
            ),
            # failure_reason must be a known vocabulary value when set.
            models.CheckConstraint(
                condition=models.Q(failure_reason__isnull=True)
                | models.Q(failure_reason__in=sorted(list(ComparableResearchFailureReason.ALL))),
                name="comparable_research_valid_failure_reason",
            ),
        ]
        indexes = [
            models.Index(fields=["parent_run", "state"],
                         name="runs_compar_parent__64567d_idx"),
        ]

    def __str__(self) -> str:
        return (
            f"ComparableResearchExecution {self.id} "
            f"[{self.parent_run_id} {self.state}]"
        )

    @property
    def current_state(self) -> str:
        """The state as a string constant."""
        return self.state


# ---------------------------------------------------------------------------
# ResearchSupplementSnapshot — 4D-B
# ---------------------------------------------------------------------------


class ResearchSupplementSnapshot(models.Model):
    """A persisted, versioned supplemental snapshot for one ResearchRun.

    PRODUCT-INTEL.4D-B.

    The snapshot is **storage, not interpretation**. It holds opaque JSON
    (``schema_version`` + ``payload``) plus a creation timestamp. Encoding
    and decoding happen in the research-layer codec
    (``research/commercial_supplement_codec.py``), not here.

    This model stores supplemental commercial evidence from the internal
    Vendor API. It does NOT modify PriceIntelligenceSnapshot, nor does
    its data enter Machine Price, Reviewed Price, or deterministic identity
    authority.

    Identity
    --------

    The primary key is the ``ResearchRun`` UUID via a ``OneToOneField``.
    There is at most one supplemental snapshot per run. If the Vendor API
    lookup was not attempted (no MPN or no config), this row is absent.

    ``schema_version``
        The codec version that produced ``payload``. The only supported
        version is 1.

    ``payload``
        A ``JSONField`` holding the codec-encoded supplemental result.
        The schema is owned by the codec, not the model.

    ``created_at``
        When the snapshot row was persisted.

    Cascade behavior:
        Deleting the ResearchRun cascades to this snapshot.
    """

    run = models.OneToOneField(
        ResearchRun,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="research_supplement_snapshot",
        help_text="The research run this supplemental snapshot belongs to.",
    )

    schema_version = models.PositiveSmallIntegerField(
        help_text="Codec version that produced the payload. Initial supported "
        "value is 1.",
    )

    payload = models.JSONField(
        help_text="Versioned codec-encoded supplemental result.",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When this snapshot record was persisted.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(schema_version__gte=1),
                name="research_supplement_snapshot_schema_version_gte_1",
            ),
        ]

    def __str__(self) -> str:
        return f"ResearchSupplementSnapshot {self.run_id} (v{self.schema_version})"


# ---------------------------------------------------------------------------
# ResearchFxSnapshot — 4D-C-A
# ---------------------------------------------------------------------------


class ResearchFxSnapshot(models.Model):
    """A persisted, versioned FX-evidence snapshot for one ResearchRun.

    PRODUCT-INTEL.4D-C-A.

    The snapshot is **storage, not interpretation**. It holds opaque JSON
    (``schema_version`` + ``payload``) plus a creation timestamp. Encoding
    and decoding happen in the research-layer codec
    (``research/fx_codec.py``), not here.

    This model stores official FX reference-rate evidence (e.g. ECB daily
    rates) used to compute USD-equivalent display values for a run.
    It does NOT modify PriceIntelligenceSnapshot, nor does its data enter
    Machine Price, Reviewed Price, or deterministic identity authority.

    FX evidence is DISPLAY-SUPPLEMENTAL only. The original source price
    amount and currency remain authoritative.

    Identity
    --------

    The primary key is the ``ResearchRun`` UUID via a ``OneToOneField``.
    There is at most one FX snapshot per run. If FX evidence was not
    obtained (provider failure, network error), this row is absent.

    ``schema_version``
        The codec version that produced ``payload``. The only supported
        version is 1.

    ``payload``
        A ``JSONField`` holding the codec-encoded FX observation.
        The schema is owned by the codec, not the model.

    ``acquisition``
        8A-FX-A1 additive provenance: how THIS run obtained its FX
        evidence — ``LIVE`` (a provider fetch during this run) or
        ``CACHE_HIT`` (served from the canonical cross-run observation
        store under the approved freshness contract). ``REPLAY`` is a
        read behavior (a later GET of a persisted run), never a stored
        value, and a replay never mutates this field. The column is
        display-provenance only: it does not change the payload, the
        codec contract, or the DISPLAY-SUPPLEMENTAL authority of the
        evidence. Default ``LIVE`` is backward-compatible: every row
        persisted before 8A-FX-A1 was acquired live.

    ``created_at``
        When the snapshot row was persisted.

    Cascade behavior:
        Deleting the ResearchRun cascades to this snapshot.
    """

    # 8A-FX-A1 approved acquisition provenance vocabulary.
    ACQUISITION_LIVE = "LIVE"
    ACQUISITION_CACHE_HIT = "CACHE_HIT"
    ACQUISITION_CHOICES = (
        (ACQUISITION_LIVE, "LIVE"),
        (ACQUISITION_CACHE_HIT, "CACHE_HIT"),
    )

    run = models.OneToOneField(
        ResearchRun,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="research_fx_snapshot",
        help_text="The research run this FX snapshot belongs to.",
    )

    schema_version = models.PositiveSmallIntegerField(
        help_text="Codec version that produced the payload. Initial supported "
        "value is 1.",
    )

    payload = models.JSONField(
        help_text="Versioned codec-encoded FX observation.",
    )

    acquisition = models.CharField(
        max_length=16,
        choices=ACQUISITION_CHOICES,
        default=ACQUISITION_LIVE,
        editable=False,
        help_text=(
            "How THIS run obtained its FX evidence: LIVE (provider fetch "
            "during this run) or CACHE_HIT (served from the canonical "
            "cross-run ECB observation store under the approved freshness "
            "contract). Display-provenance only; never changes the FX "
            "payload or its DISPLAY-SUPPLEMENTAL authority. REPLAY is a "
            "read behavior, never a stored value."
        ),
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When this snapshot record was persisted.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(schema_version__gte=1),
                name="research_fx_snapshot_schema_version_gte_1",
            ),
        ]

    def __str__(self) -> str:
        return f"ResearchFxSnapshot {self.run_id} (v{self.schema_version})"


# ---------------------------------------------------------------------------
# ResearchMicronAliasSnapshot — 4D-D
# ---------------------------------------------------------------------------


class ResearchMicronAliasSnapshot(models.Model):
    """A persisted, versioned Micron packaging-alias audit for one ResearchRun.

    PRODUCT-INTEL.4D-D.

    The snapshot is **storage, not interpretation**. It holds opaque JSON
    (``schema_version`` + ``payload``) plus a creation timestamp. Encoding
    and decoding happen in the research-layer codec
    (``research/micron_alias_codec.py``), not here.

    This model stores the bounded provenance audit of ONE 4D-D v1
    alias-authority acquisition for the run (the reviewed Micron 7500 SSD
    family catalog). It persists ESTABLISHED results and bounded
    non-established results alike, whenever authority acquisition was
    performed for a non-empty-MPN run whose direct evidence was
    insufficient. It carries the body SHA-256, never the catalog body.

    The persisted data is retrieval provenance only. It does NOT modify
    PriceIntelligenceSnapshot, and its alias relation does NOT enter
    Machine Price, Reviewed Price, deterministic/semantic identity
    authority, or comparable scoring. Alias rows are customer-defined
    retrieval references, not manufacturer-published packaging identity.

    Identity
    --------

    The primary key is the ``ResearchRun`` UUID via a ``OneToOneField``.
    There is at most one alias snapshot per run. If authority acquisition
    was not performed (description-only run, or direct-sufficient run),
    this row is absent.

    ``schema_version``
        The codec version that produced ``payload``. The only supported
        version is 1.

    ``payload``
        A ``JSONField`` holding the codec-encoded bounded eligibility
        audit. The schema is owned by the codec, not the model.

    ``created_at``
        When the snapshot row was persisted. For an ESTABLISHED result
        this is BEFORE the alias-expanded paid search was issued — the
        persisted audit is the evidence that the retrieval decision was
        made on held authority, not after the fact.

    Cascade behavior:
        Deleting the ResearchRun cascades to this snapshot.
    """

    run = models.OneToOneField(
        ResearchRun,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="research_micron_alias_snapshot",
        help_text="The research run this alias snapshot belongs to.",
    )

    schema_version = models.PositiveSmallIntegerField(
        help_text="Codec version that produced the payload. Initial supported "
        "value is 1.",
    )

    payload = models.JSONField(
        help_text="Versioned codec-encoded bounded alias-authority audit.",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When this snapshot record was persisted.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(schema_version__gte=1),
                name="research_micron_alias_snapshot_schema_version_gte_1",
            ),
        ]

    def __str__(self) -> str:
        return f"ResearchMicronAliasSnapshot {self.run_id} (v{self.schema_version})"


# ---------------------------------------------------------------------------
# FxObservationStore — 8A-FX-A1
# ---------------------------------------------------------------------------


class FxObservationStore(models.Model):
    """Cross-run content store for canonical ECB FX observations.

    PRODUCT-INTEL.8A-FX-A1.

    This model is ACQUISITION CONTENT, not run evidence. One row holds
    the FULL parsed daily rate set of the canonical ECB feed for one
    (feed, observation_date, content) identity, exactly as a successful
    canonical live acquisition proved it.

    Ownership / lifetime
    ---------------------

    * Written ONLY by a successful canonical live acquisition
      (``execution.fx_observation_cache.record_live_observation``), in
      its OWN transaction — independent of, and prior to, the run's
      atomic final publication. If a later current-run publication
      fails, the row remains: it is legitimate, live-proven external
      evidence, and it must not falsely imply the ResearchRun completed.
    * Read ONLY during execution of a claimed run, and only when the
      pure freshness contract approves reuse. It is NEVER read on the
      historical report GET / replay path (zero-live-I/O invariant).
    * NOT related to any ``ResearchRun`` (no cascade, no run authority):
      deleting runs leaves the store intact; the store carries no
      run/request/MPN/URL data and nothing in it can carry cross-run
      authority.

    Identity
    --------

    * ``feed_id`` — the stable canonical feed identity
      (``providers.fx.FX_FEED_ID_ECB_DAILY``); the pre-fetch lookup key.
    * ``observation_date`` — the document's own date (the XML ``time``
      attribute), never "today".
    * ``content_sha256`` — the deterministic canonical digest of the
      FULL parsed rate observation
      (``research.fx_cache_contract.fx_document_content_sha256``).
      Together with ``feed_id`` and ``observation_date`` this is the
      content identity: a correction/republication for the same
      ``observation_date`` with changed rates yields a DIFFERENT digest
      and therefore a DIFFERENT row. A correction never overwrites or
      destroys the superseded revision (VALID_HISTORICAL).
    * ``payload`` — the FULL document encoded with the reused, fail-
      closed FX codec V1 (``research/fx_codec.py``); the payload's
      ``schema_version`` is the codec version of record (no second
      schema column is kept in step with it).
    * ``provider_id`` / ``base_currency`` — the feed invariants ("ECB" /
      "EUR"), stored explicitly and re-validated on every read.

    Proof instants
    --------------

    * ``original_retrieved_at`` — the original PROVIDER retrieval instant
      of the first live fetch of this exact content. IMMUTABLE: a
      re-proof never touches it, and a cache hit serves THIS instant
      (never the serving time). It is a timezone-aware instant, never
      truncated to a date.
    * ``last_proven_at`` — the timezone-aware instant of the LAST
      successful canonical live acquisition that proved the feed was
      serving this exact content (PROVEN_LATEST_AS_OF_T). Mutable only
      via the convergent conditional re-proof update. Consumers never
      reduce it to a UTC date or a local date before evaluating
      eligibility.
    * ``created_at`` — the row insertion instant (the cache service pins
      it to the initial proof instant, so ``created_at <= last_proven_at``
      always holds for an honest row).

    The uniqueness constraint ``(feed_id, observation_date,
    content_sha256)`` makes concurrent identical live acquisitions
    converge on one canonical content identity; the bounded
    reconciliation is owned by the execution cache service.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Row identity (referential stability for re-proof updates).",
    )

    feed_id = models.CharField(
        max_length=64,
        editable=False,
        help_text=(
            "Stable canonical feed identity (pre-fetch lookup key); the "
            "semantic external feed, not a provider class name."
        ),
    )

    provider_id = models.CharField(
        max_length=16,
        editable=False,
        help_text="Feed invariant; must be 'ECB' for the canonical feed.",
    )

    base_currency = models.CharField(
        max_length=3,
        editable=False,
        help_text="Feed invariant; must be 'EUR' for the canonical feed.",
    )

    observation_date = models.DateField(
        editable=False,
        help_text="The document's own observation date (never 'today').",
    )

    content_sha256 = models.CharField(
        max_length=64,
        editable=False,
        help_text=(
            "Canonical digest of the FULL parsed rate observation "
            "(research.fx_cache_contract.fx_document_content_sha256)."
        ),
    )

    payload = models.JSONField(
        editable=False,
        help_text=(
            "The FULL daily document encoded with the reused fail-closed "
            "FX codec V1 (research/fx_codec.py), including the original "
            "provider retrieved_at. The raw provider body is never "
            "persisted."
        ),
    )

    original_retrieved_at = models.DateTimeField(
        editable=False,
        help_text=(
            "Original PROVIDER retrieval instant of the first live fetch "
            "of this exact content. IMMUTABLE; a re-proof never updates "
            "it and a cache hit serves it."
        ),
    )

    last_proven_at = models.DateTimeField(
        editable=False,
        help_text=(
            "Timezone-aware instant of the last successful canonical live "
            "acquisition that proved the feed was serving this exact "
            "content (PROVEN_LATEST_AS_OF_T). An instant, never a date; "
            "updated only by the convergent conditional re-proof."
        ),
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="Row insertion instant.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["feed_id", "observation_date", "content_sha256"],
                name="fx_observation_store_unique_feed_date_content",
            ),
            models.CheckConstraint(
                condition=models.Q(feed_id__gt=""),
                name="fx_observation_store_feed_id_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(provider_id__gt=""),
                name="fx_observation_store_provider_id_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(base_currency__gt=""),
                name="fx_observation_store_base_currency_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(content_sha256__gt=""),
                name="fx_observation_store_content_sha256_not_empty",
            ),
        ]
        indexes = [
            models.Index(
                fields=["feed_id", "-observation_date", "-last_proven_at"],
                name="fx_obs_latest_lookup",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"FxObservationStore {self.feed_id} {self.observation_date} "
            f"({self.content_sha256[:12]}…)"
        )


# ---------------------------------------------------------------------------
# VendorRefreshState / VendorRefreshFailureReason / VendorRefreshTriggerSource
# — VREF-R0 bounded vocabularies
# ---------------------------------------------------------------------------


class VendorRefreshState:
    """Lifecycle vocabulary for a vendor-refresh execution attempt.

    This is a runs-layer vocabulary, not a domain enum. The domain owns
    ResearchRunState; VendorRefreshExecution is a runs-layer persistence
    concept with its own bounded vocabulary (VREF-R0, DESIGN2 §3.1).

    PENDING — created by an explicit operator trigger; not yet claimed.
    RUNNING — claimed; one execution is in progress (the R1 surface).
    COMPLETED — finished normally; the result payload is populated.
    FAILED — finished with a bounded failure reason.

    In R0 the complete and fail CAS primitives are the ONLY legal
    RUNNING→terminal transitions. R0 contains no recovery-based
    terminalization: no stale reclaim, no threshold-triggered forced
    failure, no RUNNING→PENDING reset, no automatic retry, no
    operator-forced interruption, and no reassignment of an existing
    RUNNING attempt (DESIGN2 §3.3 state-transition table).
    """

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

    CHOICES: tuple[tuple[str, str], ...] = (
        (PENDING, "PENDING"),
        (RUNNING, "RUNNING"),
        (COMPLETED, "COMPLETED"),
        (FAILED, "FAILED"),
    )

    TERMINAL_STATES: frozenset[str] = frozenset({COMPLETED, FAILED})
    ACTIVE_STATES: frozenset[str] = frozenset({PENDING, RUNNING})


# ---------------------------------------------------------------------------
# VendorRefreshFailureReason — VREF-R0 bounded vocabulary
# ---------------------------------------------------------------------------


class VendorRefreshFailureReason:
    """Bounded failure-reason vocabulary for VendorRefreshExecution.

    These are the only reasons a vendor-refresh child attempt can be
    FAILED. They represent refresh-machinery defects and pre-flight
    binding failures, NOT bounded vendor lookup outcomes: an executed
    lookup with a FAILED result is persisted as a COMPLETED payload with
    ``lookup_status=FAILED`` (exactly the 4D-B semantics).

    VENDOR_LOOKUP_CONFIG_MISSING — the deployment vendor-lookup base URL
        is absent/blank; the attempt fails before any network call.
    MPN_BINDING_VIOLATION — the execution-time re-check found
        ``child.requested_mpn != parent.manufacturer_part_number``.
    MPN_QUERY_NORMALIZATION_MISMATCH — the frozen query type would
        transmit an MPN different from the immutable captured binding;
        the attempt fails closed before any network call.
    RESULT_ENCODING_FAILED — the result could not be encoded with the
        frozen supplement codec.
    EXECUTION_INTERRUPTED — reserved EXCLUSIVELY for the separately
        approved R1 operational recovery transition (DESIGN2 §3.6). The
        R0 ``fail_vendor_refresh`` service REJECTS this value with zero
        row mutation (DESIGN2-FU3 F1); the storage constraints still
        admit it so the R1 transition needs no schema change.
    INTERNAL_ERROR — unclassifiable internal error.
    """

    VENDOR_LOOKUP_CONFIG_MISSING = "VENDOR_LOOKUP_CONFIG_MISSING"
    MPN_BINDING_VIOLATION = "MPN_BINDING_VIOLATION"
    MPN_QUERY_NORMALIZATION_MISMATCH = "MPN_QUERY_NORMALIZATION_MISMATCH"
    RESULT_ENCODING_FAILED = "RESULT_ENCODING_FAILED"
    EXECUTION_INTERRUPTED = "EXECUTION_INTERRUPTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"

    ALL: frozenset[str] = frozenset({
        VENDOR_LOOKUP_CONFIG_MISSING,
        MPN_BINDING_VIOLATION,
        MPN_QUERY_NORMALIZATION_MISMATCH,
        RESULT_ENCODING_FAILED,
        EXECUTION_INTERRUPTED,
        INTERNAL_ERROR,
    })

    # The R0 fail primitive accepts exactly this set: the full bounded
    # vocabulary MINUS the R1-reserved value (DESIGN2-FU3 F1).
    R0_LEGAL: frozenset[str] = ALL - frozenset({EXECUTION_INTERRUPTED})


# ---------------------------------------------------------------------------
# VendorRefreshTriggerSource — VREF-R0 bounded vocabulary
# ---------------------------------------------------------------------------


class VendorRefreshTriggerSource:
    """Bounded trigger-source vocabulary for VendorRefreshExecution.

    ``MANAGEMENT_COMMAND`` is the only V1 member. The vocabulary is
    extensible by a later approved phase; R0 records exactly what
    triggered the refresh, as self-reported provenance.

    ``WEB_UI`` (VENDOR-REFRESH-WEB, additive V2 member): a browser
    POST trigger from the research detail page, authorized by the
    existing frozen 4D-C-SEC corporate Vendor Price access gate
    (``REMOTE_ADDR`` / ``PI_VENDOR_PRICE_ALLOWED_CIDRS`` —
    presentation visibility policy repurposed for THIS bounded
    mutation surface by explicit product decision; 8C application
    authentication remains deferred and is NOT introduced). A web
    trigger MUST record ``WEB_UI``; it is never mislabeled as
    ``MANAGEMENT_COMMAND`` (the database CHECK constraint admits
    exactly the bounded vocabulary).
    """

    MANAGEMENT_COMMAND = "MANAGEMENT_COMMAND"
    WEB_UI = "WEB_UI"

    ALL: frozenset[str] = frozenset({MANAGEMENT_COMMAND, WEB_UI})


# ---------------------------------------------------------------------------
# VendorRefreshExecution — VREF-R0
# ---------------------------------------------------------------------------


class VendorRefreshExecution(models.Model):
    """One vendor-refresh execution attempt for a COMPLETED ResearchRun.

    VREF-R0 (DESIGN2 §3.1).

    This is a runs-layer lifecycle record. One parent ResearchRun can
    have multiple VendorRefreshExecution children (a new explicit refresh
    attempt after terminal history). At most one child may be active
    (PENDING or RUNNING) at a time: the hard concurrency invariant is
    UNIQUE(parent_run, active_slot) with active_slot = 1 for active rows
    and NULL for terminal rows.

    The model is storage, not interpretation: ``result_payload`` is the
    frozen research-layer supplement codec V1 payload
    (``research/commercial_supplement_codec.py``); the refresh-specific
    provenance (parent run, MPN binding, operator, trigger source,
    lifecycle timestamps) lives in the model columns.

    Fields
    ------

    id
        UUID primary key, app-generated.

    parent_run
        ForeignKey to ResearchRun, CASCADE delete, no reverse accessor.

    requested_mpn
        Immutable requested canonical MPN binding. Set at trigger time to
        ``parent_run.manufacturer_part_number`` verbatim. Re-verified at
        execution time (application-level check); a mismatch is
        MPN_BINDING_VIOLATION, never a silent rewrite.

    state
        PENDING / RUNNING / COMPLETED / FAILED.

    active_slot
        Nullable PositiveSmallIntegerField. 1 when active
        (PENDING/RUNNING), NULL when terminal. The lifecycle sentinel.

    trigger_source
        Bounded provenance of what class of actor triggered the refresh.

    operator
        Self-reported identity string of the actor who TRIGGERED the
        refresh (the INSERT of the PENDING row). Set once at trigger
        time; never modified by claim, complete, or fail. It is
        self-reported provenance, NOT authentication, and NOT necessarily
        an attestation of who eventually claims and executes the PENDING
        child (trigger and claim are distinct primitives; the R1
        provenance requirement is owned by the R1 gate).

    created_at / started_at / finished_at
        Lifecycle timestamps: trigger/creation, claim, terminal.

    result_schema_version
        NULL until COMPLETED. Codec version of result_payload; frozen
        V1 = 1.

    result_payload
        NULL until COMPLETED. Codec-validated vendor supplemental
        payload (frozen supplement codec V1).

    failure_reason
        NULL except when FAILED. One of VendorRefreshFailureReason.

    Lifecycle shapes (enforced by CHECK on the stored row, for any
    writer that goes through the database):

    PENDING:   active_slot=1, started_at=NULL, finished_at=NULL,
               result_schema_version=NULL, result_payload=NULL,
               failure_reason=NULL

    RUNNING:   active_slot=1, started_at!=NULL, finished_at=NULL,
               result_schema_version=NULL, result_payload=NULL,
               failure_reason=NULL

    COMPLETED: active_slot=NULL, started_at!=NULL, finished_at!=NULL,
               result_schema_version>=1, result_payload!=NULL,
               failure_reason=NULL

    FAILED:    active_slot=NULL, started_at!=NULL, finished_at!=NULL,
               result_schema_version=NULL, result_payload=NULL,
               failure_reason in the bounded vocabulary

    Immutability — what the constraints do and do not guarantee
    (DESIGN2-FU1 C6):

    - ``editable=False`` is Django model/ORM metadata (form and admin
      behavior), NOT a write barrier. ``QuerySet.update()`` and raw SQL
      bypass the four CAS lifecycle primitives and the field flags.
    - The DB CHECK/UNIQUE constraints enforce valid stored shapes and at
      most one active child per parent run — for any writer.
    - The CAS services in ``runs/vendor_refresh_claims.py`` enforce the
      permitted application state transitions (single conditional
      UPDATE; a mismatched precondition affects zero rows and raises a
      bounded error).
    - Neither the constraints nor the field flags prove a row was never
      modified after commit. Rows are durable application history, not
      tamper-proof records.

    No application write path exists other than the four CAS primitives
    (trigger insert / claim / complete / fail), and none of them touches
    the parent ResearchRun or any original snapshot/evidence artifact of
    the parent.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    parent_run = models.ForeignKey(
        "ResearchRun",
        on_delete=models.CASCADE,
        related_name="+",  # No reverse accessor on ResearchRun
    )

    requested_mpn = models.TextField(
        editable=False,
        help_text=(
            "Immutable requested canonical MPN binding, captured verbatim "
            "from parent_run.manufacturer_part_number at trigger time. "
            "Re-verified at execution time; a mismatch fails closed "
            "(MPN_BINDING_VIOLATION), never a silent rewrite."
        ),
    )

    state = models.CharField(
        max_length=16,
        choices=VendorRefreshState.CHOICES,
        default=VendorRefreshState.PENDING,
        editable=False,
    )

    active_slot = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        editable=False,
        help_text="Lifecycle sentinel. 1 when PENDING/RUNNING, NULL when terminal.",
    )

    trigger_source = models.CharField(
        max_length=32,
        editable=False,
        help_text=(
            "Bounded provenance of what class of actor triggered the "
            "refresh (VendorRefreshTriggerSource)."
        ),
    )

    operator = models.CharField(
        max_length=128,
        editable=False,
        help_text=(
            "Self-reported identity of the actor who TRIGGERED the refresh "
            "(the PENDING-row INSERT). Set once at trigger time; never "
            "modified by claim, complete, or fail. Provenance, not "
            "authentication; not necessarily the eventual executor."
        ),
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    # Result fields — populated only in COMPLETED state.
    result_schema_version = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        editable=False,
        help_text="Codec version of result_payload (frozen V1 = 1). NULL until COMPLETED.",
    )
    result_payload = models.JSONField(
        null=True,
        blank=True,
        editable=False,
        help_text=(
            "Codec-validated vendor supplemental payload (frozen "
            "research/commercial_supplement_codec.py V1). NULL until COMPLETED."
        ),
    )

    # Failure reason — populated only in FAILED state.
    failure_reason = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        editable=False,
        help_text="Failure reason when state is FAILED. NULL otherwise.",
    )

    class Meta:
        constraints = [
            # Active-slot value restriction: only 1 or NULL.
            models.CheckConstraint(
                condition=models.Q(active_slot=1)
                | models.Q(active_slot__isnull=True),
                name="vendor_refresh_active_slot_is_one_or_null",
            ),
            # One active child per parent: UNIQUE(parent_run, active_slot).
            # active_slot=1 -> only one row per parent can have it.
            # active_slot=NULL -> many terminal rows per parent are allowed.
            models.UniqueConstraint(
                fields=["parent_run", "active_slot"],
                name="vendor_refresh_one_active_per_parent",
            ),
            # Lifecycle shape: state + active_slot + timestamps + result
            # fields must match exactly one of the four stored shapes.
            models.CheckConstraint(
                condition=models.Q(
                    state=VendorRefreshState.PENDING,
                    active_slot=1,
                    started_at__isnull=True,
                    finished_at__isnull=True,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=VendorRefreshState.RUNNING,
                    active_slot=1,
                    started_at__isnull=False,
                    finished_at__isnull=True,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=VendorRefreshState.COMPLETED,
                    active_slot__isnull=True,
                    started_at__isnull=False,
                    finished_at__isnull=False,
                    result_schema_version__isnull=False,
                    result_schema_version__gte=1,
                    result_payload__isnull=False,
                    failure_reason__isnull=True,
                )
                | models.Q(
                    state=VendorRefreshState.FAILED,
                    active_slot__isnull=True,
                    started_at__isnull=False,
                    finished_at__isnull=False,
                    result_schema_version__isnull=True,
                    result_payload__isnull=True,
                    failure_reason__isnull=False,
                ),
                name="vendor_refresh_lifecycle_shape",
            ),
            # requested_mpn must be non-empty (the captured binding).
            models.CheckConstraint(
                condition=models.Q(requested_mpn__gt=""),
                name="vendor_refresh_requested_mpn_non_empty",
            ),
            # operator must be non-empty (self-reported trigger provenance).
            models.CheckConstraint(
                condition=models.Q(operator__gt=""),
                name="vendor_refresh_operator_non_empty",
            ),
            # trigger_source must be a bounded vocabulary value.
            models.CheckConstraint(
                condition=models.Q(
                    trigger_source__in=sorted(list(VendorRefreshTriggerSource.ALL))
                ),
                name="vendor_refresh_valid_trigger_source",
            ),
            # failure_reason must be a known vocabulary value when set.
            models.CheckConstraint(
                condition=models.Q(failure_reason__isnull=True)
                | models.Q(
                    failure_reason__in=sorted(list(VendorRefreshFailureReason.ALL))
                ),
                name="vendor_refresh_valid_failure_reason",
            ),
        ]
        indexes = [
            # Deterministic history reads: ordering by created_at with an
            # identical-timestamp tie-breaker on id (DESIGN2 §3.1/§8.3).
            models.Index(
                fields=["parent_run", "created_at", "id"],
                name="vendor_refresh_history_idx",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"VendorRefreshExecution {self.id} "
            f"[{self.parent_run_id} {self.state}]"
        )

    @property
    def current_state(self) -> str:
        """The state as a string constant."""
        return self.state