"""Persistent research-run lifecycle (PRODUCT-INTEL.1A).

This is the application/persistence layer for a research attempt. It is the
only place in the project that owns a durable `ResearchRun` record.

Why it is its own layer:

* `domain/` is stdlib-only contracts; a Django model there would break that
  boundary and the guard test that enforces it;
* `research/` is the caller-independent engine and must stay free of
  persistence concerns, so it can be reasoned about and tested without a
  database;
* `web/` is transport and presentation, and must not own the lifecycle — a run
  outlives the request that created it and is not tied to any caller.

The dependency direction runs one way: this package imports `domain`, never the
reverse.

Scope note: 1A persists the request and its lifecycle state. It performs no
research. There is no search, no LLM, no evidence store, no view, no URL, and
no background processing.
"""

from __future__ import annotations

from product_intelligence.runs.errors import (
    InvalidInitialResearchRunState,
    InvalidResearchRunTransition,
    ResearchRunLifecycleError,
    UnsupportedResearchRunStateChange,
)

__all__ = [
    "ALLOWED_TRANSITIONS",
    "ClaimExecutionFailed",
    "ComparableResearchClaimError",
    "ComparableResearchCompletionError",
    "ComparableResearchExecution",
    "ComparableResearchFailureError",
    "ComparableResearchFailureReason",
    "ComparableResearchState",
    "ComparableResearchTriggerError",
    "claim_comparable_research",
    "claim_execution",
    "complete_comparable_research",
    "complete_execution",
    "ExecutionDetailCode",
    "ExecutionEvidenceRecord",
    "ExecutionOutcome",
    "ExecutionStage",
    "InvalidInitialResearchRunState",
    "InvalidResearchRunTransition",
    "fail_comparable_research",
    "confirm_candidate",
    "reject_candidate",
    "remove_candidate_from_working_quote",
    "undo_review",
    "create_v2_review_candidates",
    "derive_v2_review_price_partitions",
    "derive_semantic_evaluation_surface",
    "SemanticEvaluationSurfaceError",
    "SemanticEvaluationRowSurface",
    "SemanticEvaluationSummarySurface",
    "v2_candidate_structurally_binds",
    "CrossRunReviewError",
    "CandidateNotFoundError",
    "RunNotReviewableError",
    "ReviewConflictError",
    "V2ReviewProducerError",
    "V2ReviewPriceAuthorityError",
    "retry_run",
    "ResearchRun",
    "ResearchRunLifecycleError",
    "TERMINAL_STATES",
    "trigger_comparable_research",
    "UnsupportedResearchRunStateChange",
    "VendorRefreshClaimError",
    "VendorRefreshCompletionError",
    "VendorRefreshError",
    "VendorRefreshExecution",
    "VendorRefreshFailureError",
    "VendorRefreshFailureReason",
    "VendorRefreshState",
    "VendorRefreshTriggerError",
    "VendorRefreshTriggerSource",
    "VendorRefreshTriggerDecision",
    "claim_vendor_refresh",
    "complete_vendor_refresh",
    "fail_vendor_refresh",
    "trigger_and_claim_vendor_refresh",
    "trigger_vendor_refresh",
]

_MODEL_EXPORTS = frozenset({"ALLOWED_TRANSITIONS", "ResearchRun", "TERMINAL_STATES", "PriceIntelligenceSnapshot", "ExecutionEvidenceRecord", "AiAssistedReviewCandidate", "ComparableResearchExecution", "ComparableResearchState", "ComparableResearchFailureReason", "ResearchSupplementSnapshot", "ResearchMicronAliasSnapshot", "FxObservationStore", "SemanticDecisionRecord", "VendorRefreshExecution", "VendorRefreshState", "VendorRefreshFailureReason", "VendorRefreshTriggerSource", "CURRENT_REVIEW_POLICY_VERSION", "REVIEW_ENGINE_POLICY_V1_FIRST", "REVIEW_ENGINE_POLICY_V2_PRIMARY"})

# Evidence enums and primitives are pure Python (no Django import), so they can
# be exposed directly from this package without lazy loading.
_REVIEW_EXPORTS = frozenset({
    "confirm_candidate",
    "reject_candidate",
    "remove_candidate_from_working_quote",
    "undo_review",
    "create_v2_review_candidates",
})
# SV2-B2-B: the trusted V2 price-authority service (the runs-owned
# partition derivation + the web supplementary binding pre-filter).
_V2_PRICE_AUTHORITY_EXPORTS = frozenset({
    "derive_v2_review_price_partitions",
    "v2_candidate_structurally_binds",
})
# SV2-F: the trusted read-only semantic-evaluation display surface
# (the runs-owned projection of the persisted ledger / candidate /
# snapshot state for the report presentation — display evidence only,
# never authority).
_REVIEW_SURFACE_EXPORTS = frozenset({
    "derive_semantic_evaluation_surface",
    "SemanticEvaluationSurfaceError",
    "SemanticEvaluationRowSurface",
    "SemanticEvaluationSummarySurface",
})
_REVIEW_ERROR_EXPORTS = frozenset({"CrossRunReviewError", "CandidateNotFoundError", "RunNotReviewableError", "ReviewError", "ReviewConflictError", "InvalidCandidateError", "V2ReviewProducerError", "V2ReviewPriceAuthorityError"})

_EVIDENCE_EXPORTS = frozenset({
    "ClaimExecutionFailed",
    "claim_execution",
    "complete_execution",
    "ExecutionDetailCode",
    "ExecutionOutcome",
    "ExecutionStage",
    "retry_run",
})

# 7C-A comparable research lifecycle exports
_COMPARABLE_EXPORTS = frozenset({
    "ComparableResearchClaimError",
    "ComparableResearchCompletionError",
    "ComparableResearchFailureError",
    "ComparableResearchTriggerError",
    "claim_comparable_research",
    "complete_comparable_research",
    "fail_comparable_research",
    "trigger_comparable_research",
})

# VREF-R0 vendor-refresh lifecycle exports (exactly four primitives plus
# the bounded errors they raise); VENDOR-REFRESH-WEB adds the shared
# trigger + claim decision service and its bounded decision type
# (the single serialized decision of the command and the web trigger)
_VENDOR_REFRESH_EXPORTS = frozenset({
    "VendorRefreshError",
    "VendorRefreshTriggerError",
    "VendorRefreshClaimError",
    "VendorRefreshCompletionError",
    "VendorRefreshFailureError",
    "trigger_vendor_refresh",
    "claim_vendor_refresh",
    "complete_vendor_refresh",
    "fail_vendor_refresh",
})
_VENDOR_REFRESH_TRIGGER_SERVICE_EXPORTS = frozenset({
    "trigger_and_claim_vendor_refresh",
    "VendorRefreshTriggerDecision",
})


def __getattr__(name: str) -> object:
    """Expose the model, evidence enum, or execution primitive lazily.

    Importing this package must not require the Django app registry to be
    ready, so ``models`` is imported on first attribute access rather than at
    package import time. The error types and execution primitives have no such
    constraint and are imported directly. Evidence enums are also available
    from the runs.models package.
    """
    if name in _EVIDENCE_EXPORTS:
        # Check each name individually to find the right source
        if name == "ExecutionDetailCode":
            from product_intelligence.domain import ExecutionDetailCode
            return ExecutionDetailCode
        elif name == "ExecutionOutcome":
            from product_intelligence.domain import ExecutionOutcome
            return ExecutionOutcome
        elif name == "ExecutionStage":
            from product_intelligence.domain import ExecutionStage
            return ExecutionStage
        elif name == "ClaimExecutionFailed":
            from product_intelligence.runs import execution_claims
            return getattr(execution_claims, name)
        elif name == "complete_execution":
            from product_intelligence.runs import execution_claims
            return getattr(execution_claims, name)
        elif name == "retry_run":
            from product_intelligence.runs import execution_claims
            return getattr(execution_claims, name)
        elif name == "claim_execution":
            from product_intelligence.runs import execution_claims
            return getattr(execution_claims, name)
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    # Review service exports (HUMAN-REVIEW)
    if name in _REVIEW_EXPORTS:
        from product_intelligence.runs import ai_assisted_review
        return getattr(ai_assisted_review, name)

    # SV2-B2-B: the trusted V2 price-authority service exports
    if name in _V2_PRICE_AUTHORITY_EXPORTS:
        from product_intelligence.runs import semantic_v2_price_authority
        return getattr(semantic_v2_price_authority, name)

    # SV2-F: the trusted semantic-evaluation display surface exports
    if name in _REVIEW_SURFACE_EXPORTS:
        from product_intelligence.runs import semantic_v2_review_surface
        return getattr(semantic_v2_review_surface, name)

    # Review error exports (HUMAN-REVIEW)
    if name in _REVIEW_ERROR_EXPORTS:
        if name == "V2ReviewPriceAuthorityError":
            from product_intelligence.runs import semantic_v2_price_authority
            return getattr(semantic_v2_price_authority, name)
        from product_intelligence.runs import ai_assisted_review
        return getattr(ai_assisted_review, name)

    # Comparable research lifecycle exports (7C-A)
    if name in _COMPARABLE_EXPORTS:
        from product_intelligence.runs import comparable_execution_claims
        return getattr(comparable_execution_claims, name)

    # Vendor-refresh lifecycle exports (VREF-R0)
    if name in _VENDOR_REFRESH_EXPORTS:
        from product_intelligence.runs import vendor_refresh_claims
        return getattr(vendor_refresh_claims, name)

    # Shared vendor-refresh trigger + claim decision service
    # (VENDOR-REFRESH-WEB)
    if name in _VENDOR_REFRESH_TRIGGER_SERVICE_EXPORTS:
        from product_intelligence.runs import vendor_refresh_trigger
        return getattr(vendor_refresh_trigger, name)

    if name in _MODEL_EXPORTS:
        # Import from runs.models (the main models.py file)
        from product_intelligence.runs import models

        return getattr(models, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
