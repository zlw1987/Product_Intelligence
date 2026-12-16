"""PRODUCT-INTEL.SEMANTIC-V2-F-FU1 — corrective rendered evidence.

Renders the AFFECTED F1 / F2 / F3 scenarios (the SV2-F independent-
review findings of record) through the ACTUAL report view + templates,
under the same recorded guarded mechanism as the SV2-F render evidence
of record (tmp_sv2f_render_scenarios.py):

* a FRESH disposable evaluation database (explicit owner token +
  ownership marker; the recorded UAT-owned prefix; OS temp directory);
* the ambient vendor environment removed before any Django import;
* Django's live connection binding verified against the guarded file;
* the isolated loopback runserver (127.0.0.1 only);
* the repository's untracked development db.sqlite3 is digested before
  and after and proven byte-invariant (never opened by this script).

The EXISTING rendered evidence (tmp_sv2f_rendered/) is NOT touched —
the corrective evidence is published under the NEW path
tmp_sv2ffu1_rendered/ with its own digest-bound manifest.

Evidence labeling: every semantic response in the constructed runs is
a RECORDED_RESPONSE_CONSTRUCTED value through the existing
FakeSemanticModelTransport — ZERO live model calls, ZERO production
vendor calls. The F1 negative controls are INTERNALLY CONSISTENT
rewrites (the record's self-verification input digest AND the row's
digest anchor recomputed), not stale-digest corruption.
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

OUT = ROOT / "tmp_sv2ffu1_rendered"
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
    CandidateSalesUnitEvidenceV2,
    ExtractionMethod,
    ListingObservation,
    PackagingEvidenceStateV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2Confidence,
    V2SemanticDecision,
    V2_PERF_CONTRACT_BINDING,
    V2_REVIEW_ADMISSION_CONTRACT,
    aggregate_listing_prices,
    assess_listing_identity,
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
from product_intelligence.research.semantic_decision_v2_perf import (  # noqa: E402
    SemanticDecisionRecordV2Perf,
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


MATCH_RESP = _v2_response(
    matched=[{"dimension": "CAPACITY", "detail": "3840GB"}]
)
UNCERTAIN_RESP = _v2_response(
    decision="UNCERTAIN",
    confidence="MEDIUM",
    reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
    missing=["PACKAGING_QUANTITY"],
)
NO_MATCH_RESP = _v2_response(
    decision="NO_MATCH",
    reason_code="NO_MATCH_CAPACITY",
    conflicting=[{"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}],
    conflicts=["CAPACITY"],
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


def _runtime_all_fail() -> SemanticRuntimeV2:
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


def _case_id_for(url: str, index: int) -> str:
    return f"candidate-{hashlib.sha256(url.encode()).hexdigest()[:8]}-{index}"


def _mixed_runtime(
    by_url: dict, observations: tuple, fail_urls: frozenset[str]
) -> SemanticRuntimeV2:
    case_ids = tuple(_case_id_for(o.source_url, i) for i, o in enumerate(observations))
    responses = {
        cid: by_url[o.source_url]
        for cid, o in zip(case_ids, observations)
        if o.source_url not in fail_urls
    }
    failures = {
        cid: "CONNECTION_ERROR"
        for cid, o in zip(case_ids, observations)
        if o.source_url in fail_urls
    }
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses=responses,
            failure_error_types=failures,
            case_ids=case_ids,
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


def _rewrite_row_payload(run: ResearchRun, index: int, mutate) -> None:
    """Internally consistent rewrite (record input digest + row anchor
    recomputed) — the F1 negative-control discipline of record."""
    row = _row(run, index)
    payload = json.loads(json.dumps(row.payload))
    mutate(payload)
    payload["integrity"]["input_digest"] = canonical_sha256(
        {
            "binding": payload["binding"],
            "contract": payload["contract"],
            "case": payload["case"],
        }
    )
    SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _reattach_candidate_metadata(run: ResearchRun, index: int = 0) -> None:
    candidate = AiAssistedReviewCandidate.objects.get(
        run=run, assessment_index=index
    )
    row = _row(run, index)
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


def _replace_with_not_evaluated(run: ResearchRun, observations: tuple) -> None:
    for index, obs in enumerate(observations):
        row = _row(run, index)
        record = decode_semantic_decision_record(
            row.payload, schema_version=row.schema_version
        )
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).delete()
        not_evaluated = SemanticDecisionRecordV2Perf.build(
            run_id=str(run.id),
            assessment_index=index,
            source_url=obs.source_url,
            case=record.case,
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
            product_evidence_quality=record.product_evidence_quality,
            relationship_authority=record.relationship_authority,
            authority_tier=record.authority_tier,
            fired_rules=record.fired_rules,
        )
        payload = encode_semantic_decision_record(not_evaluated)
        SemanticDecisionRecordRow.objects.create(
            run=run,
            assessment_index=index,
            schema_version=SEMANTIC_DECISION_SCHEMA_VERSION,
            payload=payload,
            payload_digest=canonical_payload_digest(payload),
        )


def _decode_assessments(run: ResearchRun):
    from product_intelligence.research.price_result_codec import (
        decode_price_aggregation_result,
    )

    snapshot = PriceIntelligenceSnapshot.objects.get(run=run)
    result = decode_price_aggregation_result(
        snapshot.payload, schema_version=snapshot.schema_version
    )
    return result.assessments


# ---------------------------------------------------------------------------
# F1 — complete semantic evidence binding (internally consistent
# rewrites; the decision must not render)
# ---------------------------------------------------------------------------

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
)
_rewrite_row_payload(
    r, 0, lambda p: p["case"]["target"].__setitem__("mpn", "ZZ-OTHER-MPN")
)
record(
    "F1a_target_mpn_rewritten",
    r,
    "F1 negative control: same run/index/URL, different target MPN — "
    "internally consistent rewrite (both digests recomputed) — fails "
    "closed, no decision rendered",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
)
_rewrite_row_payload(
    r,
    0,
    lambda p: p["case"]["candidate"]["product"].__setitem__(
        "raw_title_text", "Different published title"
    ),
)
record(
    "F1b_candidate_title_rewritten",
    r,
    "F1 negative control: same run/index/URL, different candidate "
    "product title — fails closed, no decision rendered",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
)
_rewrite_row_payload(
    r,
    0,
    lambda p: p["case"]["deterministic_identity_context"].__setitem__(
        "normalized_candidate_part_number", "MZ-QL23T801"
    ),
)
record(
    "F1c_recorded_context_rewritten",
    r,
    "F1 negative control: recorded deterministic context inconsistent "
    "with the actual assessment — fails closed, no decision rendered",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
record(
    "F1d_control_fully_bound",
    r,
    "F1 positive control: the fully bound record still verifies, "
    "renders the decision and the admitted disposition",
)

# ---------------------------------------------------------------------------
# F2 — admission display requires verified persisted evidence
# ---------------------------------------------------------------------------

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
SemanticDecisionRecordRow.objects.filter(run=r).delete()
record(
    "F2a_missing_ledger",
    r,
    "F2 negative control: valid persisted candidate with the ledger "
    "row deleted out-of-band — no admitted display claim",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
_rewrite_row_payload(
    r, 0, lambda p: p["case"]["target"].__setitem__("mpn", "ZZ-OTHER-MPN")
)
_reattach_candidate_metadata(r)
record(
    "F2b_consistently_rewritten_unbound",
    r,
    "F2 negative control (sharpest): consistently rewritten ledger "
    "(both digests recomputed) + coherently re-attached candidate "
    "metadata — the pre-F2 defect rendered this as ADMITTED",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
row = _row(r)
payload = json.loads(json.dumps(row.payload))
payload["evaluation"]["confidence"] = "LOW"
SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(payload=payload)
record(
    "F2c_stale_ledger_digest",
    r,
    "F2 negative control: candidate metadata over a stale-digest "
    "ledger row — no admitted display claim",
)

# ---------------------------------------------------------------------------
# F3 — accurate completion and population semantics
# ---------------------------------------------------------------------------

obs_a = _observation(url="https://e.com/a")
obs_b = _observation(
    url="https://e.com/b", product_title="Generic enterprise SSD"
)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_a, obs_b),
    runtime=None,
)
assessments = tuple(
    assess_listing_identity(REQUEST, normalize_listing_observation(o))
    for o in (obs_a, obs_b)
)
outcomes = evaluate_semantic_matches_v2(
    REQUEST,
    assessments,
    context_provenances_by_assessment={},
    reviewed_target_context=None,
    runtime_v2=_runtime(UNCERTAIN_RESP),
)
records = build_semantic_decision_records_v2(r, assessments, outcomes)
persist_semantic_decision_records_v2(r, records[:1])
record(
    "F3a_partial_coverage",
    r,
    "F3: one valid evaluation + one eligible candidate without ledger "
    "evidence — PARTIAL_COVERAGE, no completeness overclaim",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_a, obs_b),
    runtime=_mixed_runtime(
        {"https://e.com/a": NO_MATCH_RESP}, (obs_a, obs_b), frozenset({"https://e.com/b"})
    ),
)
record(
    "F3b_mixed_success_and_runtime_failure",
    r,
    "F3: mixed successful + runtime-failure outcomes — "
    "COMPLETED_WITH_FAILURES (the failure is not a model decision)",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_a, obs_b),
    runtime=_runtime_all_fail(),
)
record(
    "F3c_all_runtime_failures",
    r,
    "F3: all runtime failures — COMPLETED_WITH_FAILURES, zero model "
    "decisions",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_a, obs_b),
    runtime=_runtime(UNCERTAIN_RESP),
)
_replace_with_not_evaluated(r, (obs_a, obs_b))
record(
    "F3d_all_not_evaluated",
    r,
    "F3: all NOT_EVALUATED records — COMPLETED_WITH_FAILURES, zero "
    "model decisions",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U1, OBS_EXACT),
    runtime=_runtime(MATCH_RESP),
)
source_row = _row(r, 0)
foreign_payload = json.loads(json.dumps(source_row.payload))
foreign_payload["binding"]["assessment_index"] = 1
foreign_payload["binding"]["source_url"] = OBS_EXACT.source_url
foreign_payload["integrity"]["input_digest"] = canonical_sha256(
    {
        "binding": foreign_payload["binding"],
        "contract": foreign_payload["contract"],
        "case": foreign_payload["case"],
    }
)
SemanticDecisionRecordRow.objects.create(
    run=r,
    assessment_index=1,
    schema_version=source_row.schema_version,
    payload=foreign_payload,
    payload_digest=canonical_payload_digest(foreign_payload),
)
record(
    "F3e_unexpected_row_ineligible_assessment",
    r,
    "F3: unexpected ledger evidence on an ineligible assessment — "
    "counted unverified, the evaluated population is not inflated, no "
    "contradictory state",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V1_FIRST,
    observations=(obs_a, obs_b),
    runtime=None,
)
obs0 = _decode_assessments(r)[0].normalized_listing.observation
for idx in (0, 1):
    AiAssistedReviewCandidate.objects.create(
        run=r,
        assessment_index=idx,
        source_url=obs_a.source_url if idx == 0 else obs_b.source_url,
        target_mpn=REQUEST.manufacturer_part_number,
        target_description=REQUEST.description,
        candidate_title=obs0.product_title or "",
        candidate_mpn_field=obs0.manufacturer_part_number_text or "",
        candidate_sku=obs0.sku_text or "",
        evidence_source="TITLE_TEXT",
        semantic_confidence="HIGH",
        semantic_reason_code="",
        semantic_matched_attributes=[],
        semantic_conflicting_attributes=[],
        actual_provider="amax",
        actual_model="qwen3.8-27b",
        prompt_version="1.0",
    )
record(
    "F3f_v1_first_candidate_population",
    r,
    "F3: V1_FIRST candidate population — the persisted review-"
    "candidate population is distinct from the verified V2 admission "
    "count (zero)",
)

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    final_state="RUNNING",
    runtime=None,
)
# An in-progress run has no snapshot yet (nothing published).
PriceIntelligenceSnapshot.objects.filter(run=r).delete()
record(
    "F3g_in_progress_no_running_claim",
    r,
    "F3: persisted lifecycle RUNNING — the in-progress state is "
    "lifecycle-backed and never claims semantic execution is running",
)


print(f"\n[done] {len(scenarios)} scenario runs constructed", flush=True)

# ---------------------------------------------------------------------------
# The isolated loopback runserver + real HTTP rendering + screenshots
# ---------------------------------------------------------------------------

SERVER_PORT = 18473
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
