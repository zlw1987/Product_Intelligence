"""PRODUCT-INTEL.SEMANTIC-V2-F — rendered-page acceptance evidence.

Generates the ACTUAL rendered HTML (and, via the existing recorded
headless-Chrome mechanism of the REAL-PRODUCT-UAT of record, browser
screenshots) for the thirteen mandated scenarios of the task of record.

Isolation (the recorded guarded mechanism — tmp_sv2rr_db_guard):
* a FRESH disposable evaluation database (explicit owner token +
  ownership marker; the recorded UAT-owned prefix; OS temp directory);
* the ambient vendor environment removed before any Django import;
* Django's live connection binding verified against the guarded file;
* the isolated loopback runserver (127.0.0.1 only);
* the repository's untracked development db.sqlite3 is digested before
  and after and proven byte-invariant (never opened by this script).

Evidence labeling: every semantic response in the constructed runs is
a RECORDED_RESPONSE_CONSTRUCTED value through the existing
FakeSemanticModelTransport (the B2-B web isolation mechanism of
record) — ZERO live model calls, ZERO production vendor calls. The
placeholder URL is the recorded F-UX-3 sentinel of the REAL-PRODUCT-UAT
construction of record; the unsafe URL is a recorded test shape. No
replacement URL is invented; no public search or vendor call is made.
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

OUT = ROOT / "tmp_sv2f_rendered"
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
    ExtractionMethod,
    ListingObservation,
    aggregate_listing_prices,
    assess_listing_identity,
    encode_price_aggregation_result_v2,
    normalize_listing_observation,
)
from product_intelligence.research.price_result_codec import (  # noqa: E402
    decode_price_aggregation_result,
)
from product_intelligence.research.semantic_v2_review_admission import (  # noqa: E402
    V2ReviewAdmissionRecord,
    encode_v2_review_admission_record,
)
from product_intelligence.research import (  # noqa: E402
    CandidateSalesUnitEvidenceV2,
    PackagingEvidenceStateV2,
    SemanticEvaluationStateV2,
    UncertainSubstateV2,
    V2AdvisoryClass,
    V2Confidence,
    V2SemanticDecision,
    V2_REVIEW_ADMISSION_CONTRACT,
    V2_PERF_CONTRACT_BINDING,
)
from product_intelligence.runs import (  # noqa: E402
    confirm_candidate,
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
PLACEHOLDER_URL = "https://recorded-in-repo/see-provenance"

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
# Construction (RECORDED_RESPONSE_CONSTRUCTED — fake transport only)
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


def _mixed_runtime(by_url: dict, observations: tuple) -> SemanticRuntimeV2:
    case_ids = tuple(_case_id_for(o.source_url, i) for i, o in enumerate(observations))
    responses = {cid: by_url[o.source_url] for cid, o in zip(case_ids, observations)}
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses=responses,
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
OBS_U5 = _observation(manufacturer_part_number_text="MZ-QL23T800B")
OBS_U4 = _observation(product_title="Enterprise NVMe SSD 3.84TB")
OBS_EXACT = _observation(manufacturer_part_number_text="MZ-QL23T800")


def _build_run(
    *,
    policy: str,
    observations: tuple = (OBS_U1,),
    runtime=None,
    create_v2_candidate: bool = False,
    create_v1_candidate: bool = False,
    confirm: bool = False,
    final_state: str = "COMPLETED",
    drop_snapshot: bool = False,
    tamper=None,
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
    elif create_v1_candidate:
        obs = observations[0]
        AiAssistedReviewCandidate.objects.create(
            run=run,
            assessment_index=0,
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
    if tamper is not None:
        tamper(run)
    if final_state == "COMPLETED":
        run.transition_to(ResearchRunState.COMPLETED)
    elif final_state == "PARTIALLY_COMPLETED":
        run.transition_to(ResearchRunState.PARTIALLY_COMPLETED)
    if drop_snapshot:
        PriceIntelligenceSnapshot.objects.filter(run=run).delete()
    if confirm:
        candidate = AiAssistedReviewCandidate.objects.get(run=run)
        confirm_candidate(candidate.id, run_id=run.id)
    return run


def _tamper_payload(mutate):
    def _t(run):
        row = SemanticDecisionRecordRow.objects.get(run=run)
        payload = json.loads(json.dumps(row.payload))
        mutate(payload)
        SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
            payload=payload
        )

    return _t


def _foreign_carrier(run):
    from product_intelligence.research.semantic_decision_codec import (
        canonical_payload_digest,
    )

    row = SemanticDecisionRecordRow.objects.get(run=run)
    payload = json.loads(json.dumps(row.payload))
    payload["binding"]["source_url"] = "https://foreign.example/x"
    SemanticDecisionRecordRow.objects.filter(pk=row.pk).update(
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _out_of_range_row(run):
    from product_intelligence.research.semantic_decision_codec import (
        canonical_payload_digest,
    )

    row = SemanticDecisionRecordRow.objects.get(run=run)
    payload = json.loads(json.dumps(row.payload))
    SemanticDecisionRecordRow.objects.create(
        run=run,
        assessment_index=99,
        schema_version=row.schema_version,
        payload=payload,
        payload_digest=canonical_payload_digest(payload),
    )


def _mixed_policy_metadata(run):
    candidate = AiAssistedReviewCandidate.objects.get(run=run)
    row = SemanticDecisionRecordRow.objects.get(
        run=run, assessment_index=candidate.assessment_index
    )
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


MATCH_RESP = _v2_response(
    matched=[{"dimension": "CAPACITY", "detail": "3840GB"}]
)
NO_MATCH_RESP = _v2_response(
    decision="NO_MATCH",
    reason_code="NO_MATCH_CAPACITY",
    conflicting=[{"dimension": "CAPACITY", "detail": "3840GB vs 1920GB"}],
    conflicts=["CAPACITY"],
)
UNCERTAIN_RESP = _v2_response(
    decision="UNCERTAIN",
    confidence="MEDIUM",
    reason_code="UNCERTAIN_MISSING_CRITICAL_ATTRIBUTES",
    missing=["PACKAGING_QUANTITY"],
)
VARIANT_RESP = _v2_response(
    conflicting=[{"dimension": "REVISION_OR_SUFFIX", "detail": "B suffix"}],
    conflicts=["REVISION_OR_SUFFIX"],
)

# ---------------------------------------------------------------------------
# The thirteen mandated scenarios (each a constructed, labeled run)
# ---------------------------------------------------------------------------

# 1. MATCH with an admissible same-product proposal awaiting review
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
record("S01_match_admitted_awaiting_review", r, "V2_PRIMARY; U1 MATCH; admitted; UNREVIEWED")

# 2. MATCH refused by B1 (U4 grounded bar not met) — no review action
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U4,),
    runtime=_runtime(MATCH_RESP),
)
record("S02_match_refused_by_b1", r, "V2_PRIMARY; U4 MATCH refused (grounded evidence bar); no candidate")

# 3. All evaluations UNCERTAIN, zero admitted candidates
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(
        _observation(url="https://e.com/unc1", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"),
        _observation(url="https://e.com/unc2", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"),
    ),
    runtime=_runtime(UNCERTAIN_RESP),
)
record("S03_all_uncertain_zero_admitted", r, "V2_PRIMARY; 2 x UNCERTAIN; 0 admitted — summary visible (F-UX-1)")

# 4. NO_MATCH with a concrete hard conflict
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_U5,),
    runtime=_runtime(NO_MATCH_RESP),
)
record("S04_nomatch_hard_conflict", r, "V2_PRIMARY; U5 NO_MATCH/HIGH (CAPACITY conflict)")

# 5. Mixed MATCH / NO_MATCH / UNCERTAIN with reconciled counts
obs_m = _observation(url="https://e.com/m", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
obs_n = _observation(url="https://e.com/n", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB")
obs_u = _observation(url="https://e.com/u", product_title="Enterprise NVMe SSD 3.84TB")
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(obs_m, obs_n, obs_u),
    runtime=_mixed_runtime(
        {
            "https://e.com/m": MATCH_RESP,
            "https://e.com/n": NO_MATCH_RESP,
            "https://e.com/u": UNCERTAIN_RESP,
        },
        (obs_m, obs_n, obs_u),
    ),
    create_v2_candidate=True,
)
record("S05_mixed_reconciled_counts", r, "V2_PRIMARY; MATCH(admitted)/NO_MATCH/UNCERTAIN; counts reconcile")

# 6. Evaluation unavailable / failed / not invoked (no fabricated decisions)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=None,  # eligible candidate, no ledger row (legacy shape)
)
record("S06a_evaluation_evidence_unavailable", r, "V2_PRIMARY; eligible candidate, NO recorded ledger row — explicit unavailable state")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime_all_fail(),
)
record("S06b_evaluation_runtime_failure", r, "V2_PRIMARY; both attempts failed — RUNTIME_FAILURE counted separately")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    final_state="RUNNING",
    runtime=None,
    drop_snapshot=True,  # in progress: nothing published yet
)
record("S06c_evaluation_in_progress", r, "V2_PRIMARY; run RUNNING — lifecycle-backed in-progress state")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(OBS_EXACT,),
    runtime=None,  # deterministic exact only — zero V2-eligible
)
record("S06d_no_applicable_candidates", r, "V2_PRIMARY; deterministic-verified only — 'no applicable candidates' (no invocation claim)")

# 7. Human-confirmed same product with a valid Reviewed Price contribution
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
    confirm=True,
)
record("S07_confirmed_with_price_contribution", r, "V2_PRIMARY; U1 MATCH confirmed — contributes to Reviewed Price")

# 8. Human-confirmed same product WITHOUT a Reviewed Price contribution
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(
        _observation(
            product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB",
            price_text=None,
            currency_text=None,
        ),
    ),
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
    confirm=True,
)
record("S08_confirmed_without_price_contribution", r, "V2_PRIMARY; confirmed but no persisted price evidence — truthfully excluded")

# 9. Suspected variant awaiting / confirmed (outside same-product price)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(VARIANT_RESP),
    create_v2_candidate=True,
)
record("S09a_variant_awaiting_review", r, "V2_PRIMARY; U1 MATCH + REVISION_OR_SUFFIX — suspected variant, UNREVIEWED")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(VARIANT_RESP),
    create_v2_candidate=True,
    confirm=True,
)
record("S09b_variant_confirmed", r, "V2_PRIMARY; suspected variant CONFIRMED — Variant Offers block only, zero same-product price")

# 10. V1 Excluded + V2 Confirmed overlap (F-UX-2)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
    confirm=True,
)
record("S10_v1_excluded_v2_confirmed_overlap", r, "V2_PRIMARY; deterministic exclusion + human-confirmed semantic review cross-referenced (F-UX-2)")

# 11. Missing / placeholder / unsafe / valid source URLs (F-UX-3)
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(
        _observation(url=PLACEHOLDER_URL, product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"),
    ),
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
record("S11a_source_url_placeholder", r, "recorded F-UX-3 placeholder URL — never a trustworthy link")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    observations=(
        _observation(url="javascript:alert(1)", product_title="MZ-QL23T800 Enterprise NVMe SSD 3.84TB"),
    ),
    runtime=_runtime(MATCH_RESP),
)
record("S11b_source_url_unsafe", r, "unsafe (javascript:) recorded URL — escaped data, explicit unavailable state")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V1_FIRST,
    create_v1_candidate=True,
)
AiAssistedReviewCandidate.objects.filter(run=r).update(assessment_index=999)
record("S11c_source_url_missing", r, "unbound candidate (missing-URL shape) — explicit unavailable state, no action")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
)
record("S11d_source_url_valid", r, "valid https source — hyperlinked as before")

# 12. Tampered / foreign / unbound semantic evidence
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(NO_MATCH_RESP),
    tamper=_tamper_payload(
        lambda p: p["evaluation"].__setitem__("decision", "MATCH")
    ),
)
record("S12a_ledger_tampered", r, "payload digest anchor fails — row displayed unverified, no decision")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    tamper=_foreign_carrier,
)
record("S12b_ledger_foreign_carrier", r, "rewritten binding (row digest recomputed) — record integrity refuses it")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    runtime=_runtime(MATCH_RESP),
    create_v2_candidate=True,
    tamper=_out_of_range_row,
)
record("S12c_ledger_unbound_row", r, "foreign row at an out-of-range index — counted unverified, bounded")

# 13. Legacy V1_FIRST behavior + mixed-policy isolation
r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V1_FIRST,
    runtime=_runtime(MATCH_RESP),
    create_v1_candidate=True,
    confirm=True,
)
record("S13a_v1_first_legacy", r, "V1_FIRST; V2 ledger row = evidence only; V1 confirmed candidate renders the legacy Reviewed Price")

r = _build_run(
    policy=REVIEW_ENGINE_POLICY_V1_FIRST,
    runtime=_runtime(MATCH_RESP),
    create_v1_candidate=True,
    tamper=_mixed_policy_metadata,
)
record("S13b_mixed_policy_isolation", r, "V1_FIRST + out-of-band V2 metadata — isolated, no price authority, no admission claim")

print(f"\n[done] {len(scenarios)} scenario runs constructed", flush=True)

# ---------------------------------------------------------------------------
# The isolated loopback runserver + real HTTP rendering + screenshots
# ---------------------------------------------------------------------------

SERVER_PORT = 18472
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
    print("[done] rendered-page evidence complete", flush=True)


if __name__ == "__main__":
    main()
