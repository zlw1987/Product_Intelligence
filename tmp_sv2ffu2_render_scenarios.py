"""PRODUCT-INTEL.SEMANTIC-V2-F-FU2 — corrective rendered evidence.

Renders the AFFECTED F1 / F2 / F3 / F4 scenarios (the SV2-F-FU1
independent-review findings of record) through the ACTUAL report view +
templates, under the same recorded guarded mechanism as the SV2-F /
FU1 render evidence of record (tmp_sv2f_render_scenarios.py /
tmp_sv2ffu1_render_scenarios.py):

* a FRESH disposable evaluation database (explicit owner token +
  ownership marker; the recorded UAT-owned prefix; OS temp directory);
* the ambient vendor environment removed before any Django import;
* Django's live connection binding verified against the guarded file;
* the isolated loopback runserver (127.0.0.1 only);
* the repository's untracked development db.sqlite3 is digested before
  and after and proven byte-invariant (never opened by this script).

The EXISTING rendered evidence (tmp_sv2f_rendered/ +
tmp_sv2ffu1_rendered/) is NOT touched — the corrective evidence is
published under the NEW path tmp_sv2ffu2_rendered/ with its own
digest-bound manifest.

Evidence labeling: every semantic response in the constructed runs is
a RECORDED_RESPONSE_CONSTRUCTED value through the existing
FakeSemanticModelTransport — ZERO live model calls, ZERO production
vendor calls. Legacy V2 rows are written through the trusted service
write path (the registered V2 adapter); the foreign rows are
internally consistent re-addressings (both digests recomputed), the
recorded unexpected-evidence mechanism.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "tmp_sv2ffu2_rendered"
if OUT.exists():
    shutil.rmtree(OUT)
SHOTS = OUT / "screenshots"
SHOTS.mkdir(parents=True)

# The recorded guarded fresh-disposable-DB mechanism.
from tmp_sv2rr_db_guard import (  # noqa: E402
    install_guarded_environment,
    verify_django_db_binding,
    fresh_evaluation_db,
)

OWNER_TOKEN = secrets.token_hex(8)
_db_path = fresh_evaluation_db(OWNER_TOKEN, prefix="tmp_sv2rr_evaldb_")
_ambient = install_guarded_environment(_db_path)
print(
    f"[isolation] fresh disposable evaluation db established under the "
    f"guarded ownership marker (ambient removed before import: "
    f"vendor_lookup={_ambient['PI_VENDOR_LOOKUP_BASE_URL']} "
    f"vendor_cidrs={_ambient['PI_VENDOR_PRICE_ALLOWED_CIDRS']} "
    f"PI_SQLITE_PATH={_ambient['PI_SQLITE_PATH']})"
)

DEV_DB = ROOT / "db.sqlite3"
dev_before = hashlib.sha256(DEV_DB.read_bytes()).hexdigest() if DEV_DB.exists() else None

import django  # noqa: E402

django.setup()
verify_django_db_binding(_db_path)
print("[isolation] Django binding verified (backend + configured NAME + "
      "opened-connection NAME + PRAGMA database_list)")

from django.core.management import call_command  # noqa: E402

call_command("migrate", verbosity=0, interactive=False)

from django.urls import reverse  # noqa: E402
from product_intelligence.domain import ResearchRequest  # noqa: E402
from product_intelligence.domain.enums import ResearchRunState  # noqa: E402
from product_intelligence.execution.semantic_decision_v2_execution import (  # noqa: E402
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research import (  # noqa: E402
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    AttemptOutcome,
    AttemptRole,
    CandidateSalesUnitEvidenceV2,
    ExtractionMethod,
    ListingObservation,
    PackagingEvidenceStateV2,
    SemanticDecisionAttempt,
    SemanticDecisionRecordV2,
    SemanticEvaluationStateV2,
    SemanticEvaluationV2,
    SemanticReasonCodeV2,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2Confidence,
    V2SemanticDecision,
    V2_PERF_CONTRACT_BINDING,
    V2_REVIEW_ADMISSION_CONTRACT,
    aggregate_listing_prices,
    assess_listing_identity,
    build_semantic_match_case_v2,
    build_v2_product_evidence_profile,
    derive_authority_tier,
    derive_identity_state_v2,
    derive_product_evidence_quality,
    derive_relationship_authority,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
)
from product_intelligence.research.semantic_decision_codec import (  # noqa: E402
    SEMANTIC_DECISION_SCHEMA_VERSION,
    canonical_payload_digest,
    decode_semantic_decision_record,
    encode_semantic_decision_record,
)
from product_intelligence.research.semantic_decision_record import (  # noqa: E402
    canonical_sha256,
)
from product_intelligence.research.semantic_v2_review_admission import (  # noqa: E402
    V2ReviewAdmissionRecord,
    encode_v2_review_admission_record,
)
from product_intelligence.runs import (  # noqa: E402
    create_v2_review_candidates,
)
from product_intelligence.runs.models import (  # noqa: E402
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    REVIEW_ENGINE_POLICY_V1_FIRST,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
    ResearchRun,
    SemanticDecisionRecord as SemanticDecisionRecordRow,
)
from product_intelligence.semantic.runtime_v2 import (  # noqa: E402
    PRIMARY_MODEL_V2,
    SemanticRuntimeV2,
)
from product_intelligence.semantic.transport import (  # noqa: E402
    FakeSemanticModelTransport,
)

REQUEST = ResearchRequest("MZ-QL23T800", "enterprise NVMe SSD for datacenters")
URL = "https://example.com/candidate"

scenarios: list[dict] = []


def record(tag: str, run: ResearchRun, note: str = "") -> None:
    scenarios.append({"tag": tag, "run_id": str(run.id), "note": note})
    json.dump(
        scenarios,
        open(OUT / "scenarios.json", "w", encoding="utf-8"),
        indent=1,
        ensure_ascii=False,
    )
    print(f"[{tag}] constructed: {run.id}", flush=True)


# ---------------------------------------------------------------------------
# Construction helpers (RECORDED_RESPONSE_CONSTRUCTED — fake transport
# only)
# ---------------------------------------------------------------------------


def _v2_response(
    decision: str = "MATCH",
    confidence: str = "HIGH",
    reason_code: str = "MATCH_DESCRIPTION_AND_ATTRIBUTES",
    matched: list[dict] | None = None,
    conflicting: list[dict] | None = None,
    conflicts: list[str] | None = None,
    missing: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "decision": decision,
            "confidence": confidence,
            "reason_code": reason_code,
            "matched_attributes": matched or [],
            "conflicting_attributes": conflicting or [],
            "missing_critical_attributes": missing or [],
            "conflict_classes": conflicts or [],
        }
    )


MATCH_RESP = _v2_response(matched=[{"dimension": "CAPACITY", "detail": "3840GB"}])
UNCERTAIN_RESP = _v2_response(
    decision="UNCERTAIN",
    confidence="MEDIUM",
    reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
    missing=["PACKAGING_QUANTITY"],
)


def _runtime(response: str) -> SemanticRuntimeV2:
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses={"UNKNOWN": response},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


def _observation(url: str = URL, **kw) -> ListingObservation:
    base = dict(
        source_url=url,
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Generic drive",
        price_text="1500",
        currency_text="USD",
        availability_text="In stock",
        condition_text="New",
    )
    base.update(kw)
    return ListingObservation(**base)


OBS_U1 = _observation(product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
OBS_U1B = _observation(
    url="https://e.com/b", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"
)
OBS_EXACT = _observation(manufacturer_part_number_text="MZ-QL23T800")


def _build_run(
    *,
    policy: str,
    observations: tuple = (OBS_U1,),
    runtime: SemanticRuntimeV2 | None = None,
    create_v2_candidate: bool = False,
    final_state: str = "COMPLETED",
) -> ResearchRun:
    if policy == REVIEW_ENGINE_POLICY_V1_FIRST:
        run = ResearchRun.objects.create_from_request(REQUEST)
    else:
        run = ResearchRun.objects.create(
            manufacturer_part_number=REQUEST.manufacturer_part_number,
            description=REQUEST.description,
            review_engine_policy=policy,
        )
    run.transition_to(ResearchRunState.RUNNING)
    assessments = tuple(
        assess_listing_identity(REQUEST, normalize_listing_observation(o))
        for o in observations
    )
    price_result = aggregate_listing_prices(REQUEST, assessments)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=encode_price_aggregation_result_v2(price_result),
    )
    if runtime is not None:
        outcomes = evaluate_semantic_matches_v2(
            REQUEST,
            assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=runtime,
        )
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
    if create_v2_candidate:
        create_v2_review_candidates(run)
    if final_state == "COMPLETED":
        run.transition_to(ResearchRunState.COMPLETED)
    return run


def _row(run: ResearchRun, index: int = 0) -> SemanticDecisionRecordRow:
    return SemanticDecisionRecordRow.objects.get(
        run=run, assessment_index=index
    )


def _legacy_v2_row(run: ResearchRun, index: int) -> None:
    """A coherent LEGACY V2 record (the earlier frozen contract family)
    persisted through the trusted write path."""
    from product_intelligence.execution.semantic_decision_persistence import (
        persist_semantic_decision,
    )
    from product_intelligence.research.price_result_codec import (
        decode_price_aggregation_result,
    )

    snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    result = decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    )
    assessment = result.assessments[index]
    context = derive_identity_state_v2(assessment)
    profile = build_v2_product_evidence_profile(
        observation=assessment.normalized_listing.observation,
        context_provenances=frozenset(),
        matched_facts=frozenset(),
    )
    case = build_semantic_match_case_v2(
        case_id="sv2ffu2-render-legacy",
        request=run.to_research_request(),
        assessment=assessment,
        context=context,
        product_evidence=profile,
        context_provenances=frozenset(),
        reviewed_target_context=None,
    )
    evaluation = SemanticEvaluationV2.evaluated(
        V2SemanticDecision.MATCH, V2Confidence.HIGH, frozenset()
    )
    tier = derive_authority_tier(
        context, evaluation, case.context_provenances, profile
    )
    artifact = SemanticDecisionRecordV2.build(
        run_id=str(run.id),
        assessment_index=index,
        source_url=case.candidate_source_url,
        case=case,
        evaluation_state=SemanticEvaluationStateV2.EVALUATED,
        decision=V2SemanticDecision.MATCH,
        confidence=V2Confidence.HIGH,
        reason_code=SemanticReasonCodeV2.MATCH_DESCRIPTION_AND_ATTRIBUTES,
        conflict_classes=frozenset(),
        matched_attributes=(),
        conflicting_attributes=(),
        missing_critical_attributes=(),
        attempts=(
            SemanticDecisionAttempt(
                AttemptRole.PRIMARY,
                1,
                "amax",
                "qwen3.8-27b",
                AttemptOutcome.OK,
            ),
        ),
        fallback_used=False,
        fallback_reason=None,
        error_type=None,
        actual_provider="amax",
        actual_model="qwen3.8-27b",
        evaluation_started_at="2026-02-10T12:00:00Z",
        evaluation_finished_at="2026-02-10T12:00:03Z",
        product_evidence_quality=derive_product_evidence_quality(
            profile, frozenset()
        ),
        relationship_authority=derive_relationship_authority(context, frozenset()),
        authority_tier=tier.tier,
        fired_rules=tier.fired_rules,
    )
    persist_semantic_decision(run, artifact)


def _v1_candidate(run: ResearchRun, index: int) -> None:
    from product_intelligence.research.price_result_codec import (
        decode_price_aggregation_result,
    )

    snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    result = decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    )
    obs = result.assessments[index].normalized_listing.observation
    AiAssistedReviewCandidate.objects.create(
        run=run,
        assessment_index=index,
        source_url=obs.source_url,
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=obs.product_title or "",
        candidate_mpn_field=obs.manufacturer_part_number_text or "",
        candidate_sku=obs.sku_text or "",
        evidence_source="TITLE_TEXT",
        semantic_confidence="HIGH",
        semantic_reason_code="",
        semantic_matched_attributes=[],
        semantic_conflicting_attributes=[],
        actual_provider="amax",
        actual_model="qwen3.8-27b",
        prompt_version="1.0",
    )


def _coherent_v2_metadata_for(candidate, row) -> None:
    metadata = encode_v2_review_admission_record(
        V2ReviewAdmissionRecord(
            contract_version=V2_REVIEW_ADMISSION_CONTRACT,
            advisory_class=V2AdvisoryClass.V2_ADVISORY_SAME_PRODUCT,
            admission_provenance=UncertainSubstateV2.U1_TITLE_MPN,
            ledger_row_id=str(row.id),
            ledger_payload_digest=row.payload_digest,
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
    )
    AiAssistedReviewCandidate.objects.filter(pk=candidate.pk).update(
        v2_review_admission=metadata
    )


def _foreign_row_at(run: ResearchRun, index: int, helper_run: ResearchRun) -> None:
    """An internally consistent re-addressed foreign V2-PERF row
    (the recorded unexpected-evidence mechanism)."""
    source_row = _row(helper_run, 0)
    payload = json.loads(json.dumps(source_row.payload))
    payload["binding"]["run_id"] = str(run.id)
    payload["binding"]["assessment_index"] = index
    payload["integrity"]["input_digest"] = canonical_sha256(
        {
            "binding": payload["binding"],
            "contract": payload["contract"],
            "case": payload["case"],
        }
    )
    SemanticDecisionRecordRow.objects.create(
        run=run,
        assessment_index=index,
        schema_version=source_row.schema_version,
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _all_not_evaluated(run: ResearchRun, observations: tuple) -> None:
    from product_intelligence.research.semantic_decision_v2_perf import (
        SemanticDecisionRecordV2Perf,
    )

    for index, obs in enumerate(observations):
        row = _row(run, index)
        rec = decode_semantic_decision_record(
            row.payload, schema_version=row.schema_version
        )
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).delete()
        not_evaluated = SemanticDecisionRecordV2Perf.build(
            run_id=str(run.id),
            assessment_index=index,
            source_url=obs.source_url,
            case=rec.case,
            evaluation_state=SemanticEvaluationStateV2.NOT_EVALUATED,
            decision=None,
            confidence=None,
            reason_code=None,
            conflict_classes=frozenset(),
            matched_attributes=(),
            conflicting_attributes=(),
            missing_critical_attributes=(),
            attempts=(),
            fallback_used=False,
            fallback_reason=None,
            error_type=None,
            actual_provider=None,
            actual_model=None,
            evaluation_started_at=None,
            evaluation_finished_at=None,
            product_evidence_quality=rec.product_evidence_quality,
            relationship_authority=rec.relationship_authority,
            authority_tier=rec.authority_tier,
            fired_rules=rec.fired_rules,
        )
        payload = encode_semantic_decision_record(not_evaluated)
        SemanticDecisionRecordRow.objects.create(
            run=run,
            assessment_index=index,
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
            payload=payload,
            payload_digest=canonical_payload_digest(payload),
        )


# ---------------------------------------------------------------------------
# F1 — the legitimate legacy V2 display path
# ---------------------------------------------------------------------------

r = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST, runtime=None)
_legacy_v2_row(r, 0)
record(
    "F1a_legacy_v2_display_path",
    r,
    "F1 positive control: a legacy V2 ledger row (the earlier frozen "
    "contract family) verifies for display under its own contract — "
    "the decision renders, display-only under V1_FIRST; the B1 "
    "admission entry refuses the same row at the V2-PERF-only gate",
)

# ---------------------------------------------------------------------------
# F2 — the admission display binds to the same verified ledger evidence
# ---------------------------------------------------------------------------

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U1, OBS_U1B),
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
# Candidate 0's metadata is re-pointed at ROW 1 (independently
# consistent evidence for a different ledger row than the displayed
# evidence of its own index).
cand_0 = AiAssistedReviewCandidate.objects.filter(
    run=r, assessment_index=0
).first()
row_1 = _row(r, 1)
_coherent_v2_metadata_for(cand_0, row_1)
record(
    "F2a_foreign_row_metadata",
    r,
    "F2 negative control: the candidate at index 0 carries coherent "
    "metadata naming the row at index 1 — independently inconsistent "
    "ledger evidence; no ADMITTED disposition, no candidate link, no "
    "verified admission (index 1's own candidate still admits)",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
record(
    "F2b_control_equivalent_evidence",
    r,
    "F2 positive control: the verifier's returned evidence IS the "
    "displayed evidence (identity / run / index / digest / contract "
    "binding) — the admitted disposition holds",
)

# ---------------------------------------------------------------------------
# F3 — the mixed-policy isolation
# ---------------------------------------------------------------------------

r = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST, runtime=_runtime(MATCH_RESP))
_v1_candidate(r, 0)
record(
    "F3a_v1_first_legitimate_candidate",
    r,
    "F3 positive control: the legitimate V1_FIRST candidate (null V2 "
    "admission metadata) keeps its evidence-only association — never "
    "a V2 admission",
)

r = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST, runtime=_runtime(MATCH_RESP))
_v1_candidate(r, 0)
cand = AiAssistedReviewCandidate.objects.get(run=r)
_coherent_v2_metadata_for(cand, _row(r, 0))
record(
    "F3b_v1_first_out_of_band_metadata",
    r,
    "F3 negative control: V1_FIRST + non-null V2 admission metadata "
    "(out of contract, N2) — fails closed: no candidate association, "
    "no human-review state; the raw candidate stays the separately "
    "labeled population",
)

r = _build_run(policy=REVIEW_ENGINE_POLICY_V1_FIRST, runtime=_runtime(MATCH_RESP))
_v1_candidate(r, 0)
ResearchRun.objects.filter(pk=r.pk).update(
    review_engine_policy="V2_SECONDARY"
)
record(
    "F3c_uninterpretable_policy_with_candidate",
    r,
    "F3 negative control: an uninterpretable persisted review engine "
    "policy (V2_SECONDARY) — fails closed: no disposition of any "
    "kind, no candidate association, no human-review state",
)

# ---------------------------------------------------------------------------
# F4 — truthful no-applicable and ineligible-candidate wording
# ---------------------------------------------------------------------------

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_EXACT,),
    runtime=None,
)
record(
    "F4a_no_applicable_clean",
    r,
    "F4 positive control: no-applicable state with no recorded "
    "evidence — the truthful required-not-invoked wording, no "
    "historical execution claim, no verification-failure disclosure",
)

helper = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_EXACT,),
    runtime=None,
)
_foreign_row_at(r, 0, helper)
record(
    "F4b_no_applicable_unexpected_row",
    r,
    "F4 negative control: no-applicable state + an unexpected "
    "(foreign) ledger row — the summary discloses accurately that the "
    "recorded evidence could not be verified; no decision, no "
    "historical claim",
)

helper2 = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U1, OBS_EXACT),
    runtime=_runtime(MATCH_RESP),
)
_foreign_row_at(r, 1, helper2)
record(
    "F4c_ineligible_source_with_unexpected_row",
    r,
    "F4: the ineligible per-source notice (no execution claim) + the "
    "accurate disclosure of the unexpected recorded evidence for that "
    "source",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U1, OBS_EXACT),
    runtime=_runtime(MATCH_RESP),
)
record(
    "F4d_ineligible_source_clean",
    r,
    "F4 positive control: the ineligible per-source notice (no "
    "execution claim) with no recorded evidence for the source — no "
    "verification-failure disclosure",
)

obs_a = _observation(url="https://e.com/a")
obs_b = _observation(
    url="https://e.com/b", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"
)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_a, obs_b),
    runtime=_runtime(UNCERTAIN_RESP),
)
_all_not_evaluated(r, (obs_a, obs_b))
record(
    "F4e_verified_not_evaluated_control",
    r,
    "F4 positive control: explicit VERIFIED NOT_EVALUATED records "
    "continue to establish the recorded no-call fact (the persisted "
    "record of 'no semantic call happened')",
)


print(f"\n[done] {len(scenarios)} scenario runs constructed", flush=True)

# ---------------------------------------------------------------------------
# The isolated loopback runserver + real HTTP rendering + screenshots
# ---------------------------------------------------------------------------

SERVER_PORT = 18474
_server_proc: subprocess.Popen | None = None


def _start_server() -> str:
    global _server_proc
    env = dict(os.environ)
    env["PI_SQLITE_PATH"] = str(_db_path)
    log = open(OUT / "runserver.log", "wb")
    _server_proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{SERVER_PORT}", "--noreload"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{SERVER_PORT}"
    for _ in range(60):
        try:
            with urllib.request.urlopen(base + "/healthz", timeout=2) as resp:
                if resp.status == 200:
                    return base
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("isolated runserver did not come up")


def _stop_server() -> None:
    global _server_proc
    if _server_proc is not None:
        _server_proc.terminate()
        try:
            _server_proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _server_proc.kill()
        _server_proc = None


def _save_page(tag: str, run: ResearchRun, base: str) -> dict:
    url = base + reverse("research-detail", kwargs={"run_id": run.id})
    with urllib.request.urlopen(url, timeout=30) as resp:
        html = resp.read().decode("utf-8")
    html_path = OUT / f"{tag}.html"
    html_path.write_text(html, encoding="utf-8")
    png_path = SHOTS / f"{tag}.png"
    shot = None
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if Path(chrome).exists():
        try:
            subprocess.run(
                [
                    chrome,
                    "--headless=new", "--disable-gpu", "--no-sandbox",
                    "--hide-scrollbars", "--window-size=1280,2400",
                    f"--screenshot={png_path}",
                    url,
                ],
                check=True, timeout=120, capture_output=True,
            )
            if png_path.exists():
                shot = str(png_path.relative_to(ROOT))
        except Exception as exc:
            print(f"[{tag}] screenshot failed: {exc}", flush=True)
    return {
        "url": url,
        "html": str(html_path.relative_to(ROOT)),
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "screenshot": shot,
    }


def main() -> None:
    base = _start_server()
    try:
        manifest = []
        for entry in scenarios:
            run = ResearchRun.objects.get(pk=entry["run_id"])
            page = _save_page(entry["tag"], run, base)
            manifest.append({**entry, **page})
            json.dump(
                manifest,
                open(OUT / "render_manifest.json", "w", encoding="utf-8"),
                indent=1,
                ensure_ascii=False,
            )
            print(f"[render] {entry['tag']}: {page['html']} shot={page['screenshot'] is not None}", flush=True)
    finally:
        _stop_server()

    dev_after = hashlib.sha256(DEV_DB.read_bytes()).hexdigest() if DEV_DB.exists() else None
    isolation = {
        "disposable_db": str(_db_path),
        "owner_token": OWNER_TOKEN,
        "dev_db_path": str(DEV_DB),
        "dev_db_sha256_before": dev_before,
        "dev_db_sha256_after": dev_after,
        "dev_db_byte_invariant": dev_before == dev_after,
    }
    json.dump(isolation, open(OUT / "isolation.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(isolation, indent=1), flush=True)
    print("[done] corrective rendered-page evidence complete", flush=True)


if __name__ == "__main__":
    main()
