"""B2-A-FU2 F1 - exact bypass reproduction (standalone, not part of the
suite).

Runs against the ACTUAL installed Django over the project's isolated
in-memory test database (the same bootstrap tests/conftest.py uses).
Establishes the ACTUAL behavior of the two save-boundary bypasses:

  A. A newly constructed ResearchRun carrying an EXISTING run PK and a
     different review_engine_policy, saved with
     save(force_update=True, update_fields=["review_engine_policy"]).
  B. A newly constructed AiAssistedReviewCandidate carrying an EXISTING
     candidate PK and a different v2_review_admission, saved with
     save(force_update=True, update_fields=["v2_review_admission"]).
  C. The admission NULL-to-value and value-to-NULL variants of B.
  D. The phantom control: a new instance whose PK matches NO existing
     row (the behavior the correction must not change).
"""

from __future__ import annotations

import json
import os
import sys
import uuid

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

print(f"installed Django: {django.get_version()}")
print(f"python: {sys.version.split()[0]}")

from django.db import connections  # noqa: E402
from django.test.utils import (  # noqa: E402
    setup_test_environment,
    teardown_test_environment,
)

setup_test_environment()
creation = connections["default"].creation
old_config = creation.create_test_db(verbosity=0, serialize=False)

try:
    from product_intelligence.domain import ResearchRequest  # noqa: E402
    from product_intelligence.domain.enums import ResearchRunState  # noqa: E402
    from product_intelligence.runs.errors import (  # noqa: E402
        ReviewAdmissionMetadataChangeError,
        UnsupportedResearchRunReviewEnginePolicyChange,
    )
    from product_intelligence.runs.models import (  # noqa: E402
        AiAssistedReviewCandidate,
        PriceIntelligenceSnapshot,
        ResearchRun,
        REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )

    REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")

    # A persisted COMPLETED V1_FIRST run (the reviewable state) + an empty
    # snapshot, and one V2 candidate carrying persisted admission metadata.
    run = ResearchRun.objects.create_from_request(REQUEST)
    run.transition_to(ResearchRunState.RUNNING)
    run.transition_to(ResearchRunState.COMPLETED)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=1,
        payload={
            "request": {
                "manufacturer_part_number": REQUEST.manufacturer_part_number,
                "description": REQUEST.description,
            },
            "assessments": [],
            "exclusions": [],
            "buckets": [],
            "verification_status": "UNKNOWN",
        },
    )

    def _candidate_kwargs(index: int) -> dict:
        return dict(
            run=run,
            assessment_index=index,
            source_url="https://example.com/candidate",
            target_mpn=REQUEST.manufacturer_part_number,
            target_description=REQUEST.description,
            candidate_title="MZ-QL23T800 Enterprise NVMe SSD",
            candidate_mpn_field="",
            candidate_sku="",
            candidate_specs="",
            evidence_source="TITLE_TEXT",
            semantic_confidence="HIGH",
            semantic_reason_code="",
            semantic_matched_attributes=[],
            semantic_conflicting_attributes=[],
            actual_provider="amax",
            actual_model="qwen3.8-27b",
            prompt_version="1.0",
        )

    # The real codec write path: a valid typed record encoded by the
    # production encoder (exactly what the runs-owned producer persists).
    from product_intelligence.research import (  # noqa: E402
        CandidateSalesUnitEvidenceV2,
        PackagingEvidenceStateV2,
        SemanticEvaluationStateV2,
        UncertainSubstateV2,
        V2AdvisoryClass,
        V2Confidence,
        V2_REVIEW_ADMISSION_CONTRACT,
        V2_PERF_CONTRACT_BINDING,
        V2SemanticDecision,
        encode_v2_review_admission_record,
        decode_v2_review_admission_record,
    )
    from product_intelligence.research.semantic_v2_review_admission import (  # noqa: E402
        V2ReviewAdmissionRecord,
    )

    record = V2ReviewAdmissionRecord(
        contract_version=V2_REVIEW_ADMISSION_CONTRACT,
        advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
        admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
        ledger_row_id="00000000-0000-0000-0000-00000000000a",
        ledger_payload_digest="ab" * 32,
        ledger_contract_binding=V2_PERF_CONTRACT_BINDING,
        recorded_evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        recorded_decision=V2SemanticDecision.MATCH,
        recorded_confidence=V2Confidence.HIGH,
        recorded_conflict_classes=frozenset(),
        grounded_evidence_bar_met=None,
        agreement_grounded=None,
        recorded_sales_unit_channel=CandidateSalesUnitEvidenceV2(
            state=PackagingEvidenceStateV2.UNAVAILABLE,
            kind=None,
            quantity=None,
            raw_detail=None,
            source=None,
        ),
        attestation_row_id=None,
        attestation_provenance_class=None,
    )
    v2_payload = encode_v2_review_admission_record(record)
    decode_v2_review_admission_record(v2_payload)  # strict round-trip check

    candidate_v2 = AiAssistedReviewCandidate.objects.create(
        v2_review_admission=v2_payload, **_candidate_kwargs(0)
    )
    candidate_null = AiAssistedReviewCandidate.objects.create(
        **_candidate_kwargs(1)
    )  # persisted NULL admission (V1-shaped candidate)

    def attempt(label: str, save_fn, readback) -> None:
        try:
            save_fn()
            outcome = "SAVE ACCEPTED (no exception)"
        except Exception as exc:  # noqa: BLE001 - report the exact behavior
            outcome = f"save refused: {type(exc).__name__}: {exc}"
        print(f"{label}\n  {outcome}\n  persisted after: {readback()}\n")

    # ---- A. ResearchRun existing-identity policy flip -------------------
    persisted_policy_before = (
        ResearchRun.objects.filter(pk=run.pk).values_list(
            "review_engine_policy", flat=True
    ).first()
    )
    ghost_run = ResearchRun(
        id=run.pk,
        manufacturer_part_number=REQUEST.manufacturer_part_number,
        description=REQUEST.description,
        review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )
    print(
        f"ghost ResearchRun: pk={run.pk} adding={ghost_run._state.adding} "
        f"policy={ghost_run.review_engine_policy!r} (persisted: "
        f"{persisted_policy_before!r})"
    )
    attempt(
        "A. ghost.run.save(force_update=True, update_fields=['review_engine_policy'])",
        lambda: ghost_run.save(
            force_update=True, update_fields=["review_engine_policy"]
        ),
        lambda: ResearchRun.objects.filter(pk=run.pk).values_list(
            "review_engine_policy", flat=True
        ).first(),
    )
    print(f"  persisted BEFORE was {persisted_policy_before!r}\n")

    # ---- B. Candidate value-to-value admission replacement -------------
    forged = dict(v2_payload)
    forged["advisory_class"] = "V2_ADVISORY_VARIANT_SUSPECTED"
    persisted_adm_before = AiAssistedReviewCandidate.objects.filter(
        pk=candidate_v2.pk
    ).values_list("v2_review_admission", flat=True).first()
    ghost_cand = AiAssistedReviewCandidate(
        id=candidate_v2.pk,
        v2_review_admission=forged,
        **_candidate_kwargs(0),
    )
    print(
        f"ghost candidate: pk={candidate_v2.pk} "
        f"adding={ghost_cand._state.adding} forged class="
        f"{forged['advisory_class']!r} (persisted class="
        f"{persisted_adm_before['advisory_class']!r})"
    )
    attempt(
        "B. ghost.candidate.save(force_update=True, update_fields=['v2_review_admission'])",
        lambda: ghost_cand.save(
            force_update=True, update_fields=["v2_review_admission"]
        ),
        lambda: AiAssistedReviewCandidate.objects.filter(
            pk=candidate_v2.pk
        ).values_list("v2_review_admission", flat=True).first(),
    )

    # ---- C. NULL-to-value and value-to-NULL ----------------------------
    ghost_null_to_value = AiAssistedReviewCandidate(
        id=candidate_null.pk,
        v2_review_admission=v2_payload,
        **_candidate_kwargs(1),
    )
    attempt(
        "C1. NULL-to-value on existing V1 candidate",
        lambda: ghost_null_to_value.save(
            force_update=True, update_fields=["v2_review_admission"]
        ),
        lambda: AiAssistedReviewCandidate.objects.filter(
            pk=candidate_null.pk
        ).values_list("v2_review_admission", flat=True).first(),
    )
    ghost_value_to_null = AiAssistedReviewCandidate(
        id=candidate_v2.pk,
        v2_review_admission=None,
        **_candidate_kwargs(0),
    )
    attempt(
        "C2. value-to-NULL on existing V2 candidate",
        lambda: ghost_value_to_null.save(
            force_update=True, update_fields=["v2_review_admission"]
        ),
        lambda: AiAssistedReviewCandidate.objects.filter(
            pk=candidate_v2.pk
        ).values_list("v2_review_admission", flat=True).first(),
    )

    # ---- D. Phantom controls (no existing row) --------------------------
    ghost_phantom_run = ResearchRun(
        manufacturer_part_number=REQUEST.manufacturer_part_number,
        description=REQUEST.description,
        review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )
    attempt(
        "D1. phantom run (no such row) force_update save - expected Django "
        "zero-row refusal, unchanged",
        lambda: ghost_phantom_run.save(
            force_update=True, update_fields=["review_engine_policy"]
        ),
        lambda: "no row created: "
        f"{ResearchRun.objects.filter(pk=ghost_phantom_run.pk).exists()}",
    )
    ghost_phantom_cand = AiAssistedReviewCandidate(
        id=uuid.uuid4(),
        v2_review_admission=v2_payload,
        **_candidate_kwargs(2),
    )
    attempt(
        "D2. phantom candidate (no such row) force_update save - expected "
        "Django zero-row refusal, unchanged",
        lambda: ghost_phantom_cand.save(
            force_update=True, update_fields=["v2_review_admission"]
        ),
        lambda: "no row created: "
        f"{AiAssistedReviewCandidate.objects.filter(pk=ghost_phantom_cand.pk).exists()}",
    )

    # ---- E. Legitimate creation control ---------------------------------
    fresh = ResearchRun(
        manufacturer_part_number=REQUEST.manufacturer_part_number,
        description=REQUEST.description,
    )
    attempt(
        "E. legitimate first creation (plain save INSERT) - must remain "
        "accepted",
        fresh.save,
        lambda: ResearchRun.objects.filter(pk=fresh.pk).values_list(
            "review_engine_policy", flat=True
        ).first(),
    )
finally:
    creation.destroy_test_db(old_config, verbosity=0)
    teardown_test_environment()

print("repro complete")
