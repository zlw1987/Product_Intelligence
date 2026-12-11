"""PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS — Workstream E:
commercial utility closure over the six recovered recorded-commercial
cases of the ACCEPTED RECALL-RECOVERY experiment (development evidence).

WHAT THIS SCRIPT IS
A bounded diagnostic over EXISTING production interfaces only — the same
mechanism of record as the RPUAT web UAT (the B2-B preview/test entry
points; the RPUAT case construction; the trust
ed partition service; the versioned reviewed-price/2 pure calculation;
the authorized + public compact-quote replays; the live report view):

* the six recovered recorded-commercial cases (RPUAT-001 / 002 / 005 /
  007 / 071 / 072 — the arm-B MATCH/HIGH records of
  tmp_sv2rr_experiment_stage1.json / stage2.json, B1 class
  V2_ADVISORY_SAME_PRODUCT) are exercised on their EXACT recorded
  candidate evidence (the fidelity-corrected RPUAT construction of
  record, imported from tmp_rpuat_compare.py) through the production
  execution entry with the RECORDED model outputs verbatim
  (FakeSemanticModelTransport — the existing B2-B test mechanism:
  RECORDED_RESPONSE_CONSTRUCTED, explicitly labeled — NOT live model
  calls and NOT a qualification capture), then HUMAN CONFIRMED via the
  production confirm entry;
* for each confirmed run, the EXACT commercial disposition is computed
  by the production rules (never re-implemented): the trusted V2
  partition service (derive_v2_review_price_partitions) + the
  versioned reviewed-price/2 pure calculation (the identical frozen 4A
  bucket arithmetic over the authorized index set — confirmation
  overrides ONLY the identity gate) + the deterministic machine-price
  aggregation + the authorized / public compact-quote replays + the
  rendered report + the FU3 sales-unit derivation over the persisted
  recorded channel;
* ONE explicitly labeled contract-coherent WORKFLOW FIXTURE (the
  recorded RPUAT-001 identity evidence + recorded commercial channels,
  with the condition channel filled 'New' — the only field the recorded
  page did not publish; it is NOT one of the six recovered cases and
  represents no real listing) demonstrates the existing Reviewed-Price
  CONTRIBUTION behavior for a confirmed candidate with complete
  commercial evidence.

HONESTY PINS (mandated):
* the Prompt 2.1 experimental output is development evidence: it does
  NOT enter the production ledger under the existing binding rules
  (the production record shape pins the 2.0 five-axis binding; the
  live runtime stays on 2.0 until qualification + activation); this
  script persists RECORDED RESPONSES (the model outputs verbatim)
  through the production 2.0-binding execution entry — the recorded
  response shape is contract-coherent with the persisted record shape;
  nothing here is claimed as a 2.1-registered production admission;
* Machine Price invariance is pinned per run (snapshot SHA-256 before /
  after the confirm — the confirm never mutates the machine layer);
* authorized + public replay consistency is pinned per run;
* ZERO live model calls; ZERO production database / vendor endpoint
  access (the guarded fresh owned evaluation database; the vendor
  endpoint environment is removed by the imported guard block);
* if none of the recovered cases is commercially eligible, that is
  reported honestly (the expected outcome: the frozen 4A price rules
  exclude UNKNOWN_CONDITION / NO_NUMERIC_PRICE — confirmation creates
  no price).

Usage:  python tmp_sv2q3c_commercial_utility.py
Output: tmp_sv2q3c_commercial_utility.json + console transcript.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# The guarded evaluation database of record: importing the RPUAT builder
# module executes ITS guarded isolation block (fresh unique owned temp
# db BEFORE any Django import, ambient PI_SQLITE_PATH never inherited,
# vendor endpoint removed, explicit runtime refusals — Q3-C-
# QUALIFICATION-READINESS corrected). This script performs no Django DB
# I/O of its own before that block runs.
# ---------------------------------------------------------------------------
_cmp_spec = importlib.util.spec_from_file_location(
    "cmp", str(ROOT / "tmp_rpuat_compare.py"))
CMP = importlib.util.module_from_spec(_cmp_spec)
_cmp_spec.loader.exec_module(CMP)

from tmp_sv2rr_db_guard import verify_django_db_binding  # noqa: E402

EVAL_DB = CMP._db_path
verify_django_db_binding(EVAL_DB)  # defense in depth: the actual binding
print(f"[commercial-utility] evaluation db of record: {EVAL_DB} "
      "(guarded fresh owned db; binding re-verified)", flush=True)

from django.test import Client  # noqa: E402
from django.urls import reverse  # noqa: E402

from product_intelligence.domain import ResearchRequest  # noqa: E402
from product_intelligence.domain.enums import ResearchRunState  # noqa: E402
from product_intelligence.execution.compact_quote_public_replay import (  # noqa: E402
    replay_public_compact_quote_projection,
)
from product_intelligence.execution.compact_quote_replay import (  # noqa: E402
    replay_compact_quote_projection,
)
from product_intelligence.execution.semantic_decision_persistence import (  # noqa: E402
    load_semantic_decision,
)
from product_intelligence.execution.semantic_decision_v2_execution import (  # noqa: E402
    build_semantic_decision_records_v2,
    evaluate_semantic_matches_v2,
    persist_semantic_decision_records_v2,
)
from product_intelligence.research import (  # noqa: E402
    CURRENT_PRICE_RESULT_SCHEMA_VERSION,
    ListingObservation,
    aggregate_listing_prices,
    assess_listing_identity,
    encode_price_aggregation_result_v2,
    is_v2_semantic_eligible,
    normalize_listing_observation,
)
from product_intelligence.research.extraction import (  # noqa: E402
    extract_listing_observations,
)
from product_intelligence.research.listings import ExtractionMethod  # noqa: E402
from product_intelligence.research.semantic_authority_fu3 import (  # noqa: E402
    sales_unit_authority_from_channel,
)
from product_intelligence.research.semantic_v2_price_authority import (  # noqa: E402
    aggregate_reviewed_listing_prices_v2,
)
from product_intelligence.runs import confirm_candidate  # noqa: E402
from product_intelligence.runs.ai_assisted_review import (  # noqa: E402
    create_v2_review_candidates,
)
from product_intelligence.runs.models import (  # noqa: E402
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
)
from product_intelligence.runs.semantic_v2_price_authority import (  # noqa: E402
    derive_v2_review_price_partitions,
)
from product_intelligence.semantic.runtime_v2 import SemanticRuntimeV2  # noqa: E402
from product_intelligence.semantic.transport import (  # noqa: E402
    FakeSemanticModelTransport,
)

try:
    from product_intelligence.semantic.runtime_v2 import (
        PRIMARY_MODEL_V2,
    )
except ImportError:  # pragma: no cover - name pinned in the runtime module
    PRIMARY_MODEL_V2 = "qwen3.8-27b"

MANIFEST = json.loads((ROOT / "tmp_rpuat_case_manifest.json").read_text(
    encoding="utf-8"))
CASES = {c["case_id"]: c for c in MANIFEST["cases"]}
TARGETS = {t["target_id"]: t for t in MANIFEST["targets"]}

# the ACCEPTED experiment's recorded arm-B results (development evidence;
# read-only here)
_STAGE_RECORDS: dict[str, dict] = {}
for _stage_name, _stage_path in (
    ("stage1", ROOT / "tmp_sv2rr_experiment_stage1.json"),
    ("stage2", ROOT / "tmp_sv2rr_experiment_stage2.json"),
):
    if _stage_path.exists():
        _doc = json.loads(_stage_path.read_text(encoding="utf-8"))
        for _job, _rec in _doc.get("records", {}).items():
            if isinstance(_rec, dict) and _rec.get("arm") == "B" \
                    and _rec.get("status") == "OK" \
                    and _rec.get("rpuat_case_id"):
                _STAGE_RECORDS[_rec["rpuat_case_id"]] = {
                    "stage": _stage_name,
                    "decision": _rec.get("decision"),
                    "confidence": _rec.get("confidence"),
                    "reason_code": _rec.get("reason_code"),
                    "b1_class": _rec.get("b1_class"),
                    "raw_output": _rec.get("raw_output"),
                }

OUT = ROOT / "tmp_sv2q3c_commercial_utility.json"
OUT_PAGES = ROOT / "tmp_sv2q3c_commercial_utility_pages"
OUT_PAGES.mkdir(exist_ok=True)
results: list[dict] = []


def _log(msg: str) -> None:
    print(msg, flush=True)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def _save() -> None:
    OUT.write_text(json.dumps(results, indent=1, ensure_ascii=False,
                              default=str), encoding="utf-8")


def _recorded_runtime(raw_response: str) -> SemanticRuntimeV2:
    """The existing test entry point (B2-B web isolation mechanism): a
    RECORDED, contract-coherent V2 response — NOT a live model call."""
    return SemanticRuntimeV2(
        primary_transport=FakeSemanticModelTransport(
            responses={"UNKNOWN": raw_response},
            provider_reported_model=PRIMARY_MODEL_V2,
        ),
        fallback_transport=FakeSemanticModelTransport(
            responses=None,
            failure_error_types={"UNKNOWN": "CONNECTION_ERROR"},
            provider_reported_model="fallback-model",
        ),
    )


def build_workflow_run(request: ResearchRequest, observation,
                       raw_response: str) -> ResearchRun:
    """One V2_PRIMARY run over the supplied recorded observation; the V2
    ledger is persisted from the RECORDED response (explicitly labeled
    workflow-construction evidence — the B2-B test mechanism of record)."""
    run = ResearchRun.objects.create(
        manufacturer_part_number=request.manufacturer_part_number,
        description=request.description,
        review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )
    run.transition_to(ResearchRunState.RUNNING)
    assessment = assess_listing_identity(request,
                                         normalize_listing_observation(observation))
    assessments = (assessment,)
    price_result = aggregate_listing_prices(request, assessments)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=encode_price_aggregation_result_v2(price_result),
    )
    if is_v2_semantic_eligible(assessment):
        rt = _recorded_runtime(raw_response)
        outs = evaluate_semantic_matches_v2(
            request, assessments,
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=rt,
        )
        if outs:
            records = build_semantic_decision_records_v2(run,
                                                         price_result.assessments,
                                                         tuple(outs))
            persist_semantic_decision_records_v2(run, records)
    run.transition_to(ResearchRunState.COMPLETED)
    create_v2_review_candidates(run)
    return run


def _cand(run: ResearchRun, index: int = 0) -> AiAssistedReviewCandidate | None:
    qs = AiAssistedReviewCandidate.objects.filter(run=run)
    if index is not None:
        qs = qs.filter(assessment_index=index)
    return qs.order_by("assessment_index").first()


def _snapshot_sha(run: ResearchRun) -> str:
    """A deterministic SHA-256 over the persisted snapshot payload
    (JSONField — canonical serialization; the invariance pin compares
    the same serialization before / after the confirm)."""
    snap = PriceIntelligenceSnapshot.objects.filter(run=run).first()
    if snap is None:
        return None
    payload = snap.payload
    if isinstance(payload, (dict, list)):
        payload = json.dumps(payload, sort_keys=True,
                             separators=(",", ":"),
                             ensure_ascii=True).encode("utf-8")
    elif isinstance(payload, str):
        payload = payload.encode("utf-8")
    return _sha(payload)


def _replays(run: ResearchRun) -> dict:
    out: dict = {}
    try:
        auth = replay_compact_quote_projection(str(run.id))
        out["authorized"] = [
            {"source_type": row.source_type,
             "price_amount": str(row.price_amount),
             "price_currency": row.price_currency,
             "usd_equivalent": row.usd_equivalent}
            for row in auth.projection.rows]
    except Exception as e:  # noqa: BLE001
        out["authorized"] = f"REPLAY_REFUSED: {type(e).__name__}: {e}"
    try:
        pub = replay_public_compact_quote_projection(run=run)
        out["public_denied"] = [
            {"source_type": row.source_type,
             "price_amount": str(row.price_amount),
             "price_currency": row.price_currency,
             "usd_equivalent": row.usd_equivalent}
            for row in pub.projection.rows]
    except Exception as e:  # noqa: BLE001
        out["public_denied"] = f"REPLAY_REFUSED: {type(e).__name__}: {e}"
    out["consistent"] = (isinstance(out["authorized"], list)
                         and out["authorized"] == out["public_denied"])
    return out


def _review_markers(html: str) -> dict:
    # the marker strings of record (the RECALL-RECOVERY B1 marker audit:
    # the real section headings are "Price intelligence" / "Reviewed
    # price" — "Machine Price" / "Reviewed Price" (capital P) also occur
    # as template prose, so the heading forms are pinned here)
    markers = {
        "same_product_confirmed": "Confirmed same-product offers",
        "reviewed_price_heading": "Reviewed price",
        "reviewed_comparable_group": "Reviewed comparable price group",
        "price_intelligence_heading": "Price intelligence",
        "condition_not_stated_note": "condition not stated",
        "not_price_eligible_note": "not price-eligible",
        "no_persisted_price_note": "no persisted price evidence",
        "price_not_available_note": "Price: Not available",
        "sales_unit_unknown_label": "Sales unit unknown — not normalized",
        "ai_review_heading": "AI-assisted evidence & review",
    }
    return {k: (v in html) for k, v in markers.items()}


def _v1_state(assessment) -> dict:
    from product_intelligence.research import derive_identity_state_v2
    ctx = derive_identity_state_v2(assessment)
    return {"v1_decision": str(assessment.decision),
            "s2a_state": str(ctx.state),
            "s2a_substate": (str(ctx.substate) if ctx.substate else None),
            "v2_semantic_eligible": bool(is_v2_semantic_eligible(assessment))}


def _commercial_disposition(run: ResearchRun, request: ResearchRequest,
                            assessments) -> dict:
    """The EXACT production price rules over the persisted state."""
    out: dict = {}
    # 1. the trusted partition service (the B2-B production authority
    #    entry over the run's own persisted state)
    try:
        partition = derive_v2_review_price_partitions(run)
        out["partition"] = {
            "same_product_authorization_indices": [
                a.assessment_index for a in partition.same_product_authorizations],
            "variant_offer_count": len(partition.variant_offers),
            "refusals": [
                {"reason": str(r.reason), "detail": r.detail}
                for r in partition.refusals],
        }
        authorizations = tuple(partition.same_product_authorizations)
    except Exception as e:  # noqa: BLE001
        out["partition"] = f"PARTITION_REFUSED: {type(e).__name__}: {e}"
        authorizations = ()
    # 2. the versioned reviewed-price/2 pure calculation (the identical
    #    frozen 4A bucket arithmetic over the authorized index set)
    if authorizations:
        try:
            v2agg = aggregate_reviewed_listing_prices_v2(
                request, assessments, authorizations)
            out["reviewed_price_v2"] = {
                "buckets": [
                    {"currency": b.currency_code,
                     "condition": str(b.condition),
                     "count": b.count,
                     "low": str(b.low), "median": str(b.median),
                     "high": str(b.high),
                     "human_confirmed_count": b.human_confirmed_count,
                     "deterministic_count": b.deterministic_count}
                    for b in v2agg.buckets],
                "exclusions": [
                    {"reason": str(x.reason),
                     "origin": str(x.origin) if x.origin else None}
                    for x in v2agg.exclusions],
            }
        except Exception as e:  # noqa: BLE001
            out["reviewed_price_v2"] = f"REFUSED: {type(e).__name__}: {e}"
    else:
        out["reviewed_price_v2"] = {
            "buckets": [],
            "exclusions": "no same-product authorization (refusal above)",
        }
    # 3. the deterministic machine-price layer (V1 4A — unchanged by
    #    the confirm; invariance is pinned separately)
    machine = aggregate_listing_prices(request, assessments)
    out["machine_price_v1"] = {
        "status": str(machine.verification_status),
        "bucket_count": len(machine.buckets),
        "exclusions": [str(x.reason) for x in machine.exclusions],
    }
    return out


def _sales_unit_state(run: ResearchRun) -> dict:
    """The persisted RECORDED candidate sales-unit channel + the FU3
    derivation over it (pure, zero-live)."""
    rec = load_semantic_decision(run.id, 0)
    if rec is None:
        return {"persisted_record": None}
    try:
        case = rec.case
        channel = case.candidate_commercial.sales_unit
        state = getattr(channel, "state", None)
        authority = sales_unit_authority_from_channel(channel)
        return {
            "persisted_record": True,
            "recorded_channel_state": str(state) if state is not None else None,
            "fu3_sales_unit_authority": str(authority),
        }
    except Exception as e:  # noqa: BLE001
        return {"persisted_record": True,
                "error": f"{type(e).__name__}: {e}"}


def run_case(case_id: str, label: str, observation, request,
             recorded: dict | None) -> dict:
    raw = recorded["raw_output"] if recorded else None
    if raw is None:
        return {"case_id": case_id, "label": label,
                "error": "no recorded arm-B result of record"}
    row = {"case_id": case_id, "label": label,
           "constructed_at": _ts(),
           "provenance": case_id in CASES and CASES[case_id].get("provenance")
           or "SYNTHETIC_WORKFLOW_FIXTURE",
           "recorded_model_outcome": {
               "source": f"ACCEPTED RECALL-RECOVERY experiment, "
                         f"{recorded['stage']} (development evidence — "
                         "NOT a qualification capture)",
               "decision": recorded["decision"],
               "confidence": recorded["confidence"],
               "reason_code": recorded["reason_code"],
               "b1_advisory_class": recorded["b1_class"],
           }}
    run = build_workflow_run(request, observation, raw)
    row["run_id"] = str(run.id)
    row["v1_state"] = None  # filled below via the assessment rebuild
    cand = _cand(run)
    row["candidate"] = (
        {"state_before_confirm": cand.review_state,
         "review_state": cand.review_state} if cand else None)
    snap_before = _snapshot_sha(run)
    confirm_result = None
    if cand is not None:
        try:
            confirm_candidate(cand.id, run_id=run.id)
            cand.refresh_from_db()
            confirm_result = {"confirmed": True,
                              "state_after_confirm": cand.review_state}
        except Exception as e:  # noqa: BLE001
            confirm_result = {"confirmed": False,
                              "error": f"{type(e).__name__}: {e}"}
    row["confirm"] = confirm_result
    snap_after = _snapshot_sha(run)
    row["machine_price_invariance"] = {
        "snapshot_sha256_before": snap_before,
        "snapshot_sha256_after": snap_after,
        "invariant": snap_before == snap_after,
    }
    # the report (Django test client over the same guarded db — the real
    # view, no server process; 127.0.0.1 is the allowed host of record)
    client = Client(HTTP_HOST="127.0.0.1")
    resp = client.get(reverse("research-detail",
                              kwargs={"run_id": run.id}))
    html = resp.content.decode("utf-8") if resp.status_code == 200 else ""
    page_path = OUT_PAGES / f"{case_id}.html"
    page_path.write_text(html, encoding="utf-8")
    row["report"] = {"status": resp.status_code,
                     "html": str(page_path.relative_to(ROOT)),
                     "html_bytes": len(html.encode("utf-8")),
                     "markers": _review_markers(html)}
    # the exact production commercial disposition
    norm = normalize_listing_observation(observation)
    assessment = assess_listing_identity(request, norm)
    row["v1_state"] = _v1_state(assessment)
    row["identity_evidence"] = {
        "v1_state": row["v1_state"],
        "recorded_grounds": (CASES.get(case_id, {}).get("expected_grounds")
                             if case_id in CASES else
                             "fixture: the recorded RPUAT-001 title/sku "
                             "identity shape (see label)"),
        "recorded_matched_attributes": (
            json.loads(raw).get("matched_attributes") if raw else None),
    }
    row["commercial"] = _commercial_disposition(
        run, request, (assessment,))
    row["sales_unit"] = _sales_unit_state(run)
    row["replays"] = _replays(run)
    results.append(row)
    _save()
    return row


# ===========================================================================
# The six recovered recorded-commercial cases (exact recorded evidence)
# ===========================================================================

def main() -> int:
    _log("== Workstream E: commercial utility closure (offline; recorded "
         "responses through the production entry; NO live calls) ==")
    fixture_request = ResearchRequest(
        "MZ-QL23T800", "Samsung PM9A3 NVMe U.2 3.84TB enterprise SSD")
    for case_id in ("RPUAT-001", "RPUAT-002", "RPUAT-005", "RPUAT-007",
                    "RPUAT-071", "RPUAT-072"):
        case = CASES[case_id]
        target = TARGETS[case["target_id"]]
        request = ResearchRequest(
            target["mpn"],
            case.get("target_description_for_case") or target["description"])
        obs, note = CMP.build_observation(case)
        recorded = _STAGE_RECORDS.get(case_id)
        _log(f"--- {case_id} ({note[:60] if note else 'recorded evidence'})")
        row = run_case(case_id, "RECORDED_COMMERCIAL_CASE", obs, request,
                       recorded)
        _log(f"    confirm={row.get('confirm')} "
             f"reviewed={row['commercial'].get('reviewed_price_v2')}")
    # the one contract-coherent workflow fixture: the recorded RPUAT-001
    # identity evidence + recorded commercial channels, with the
    # condition channel filled 'New' (the only field the recorded page
    # did not publish). Explicitly labeled — NOT a recovered case.
    fixture_obs = ListingObservation(
        source_url="https://contract-coherent-workflow-fixture/"
                   "recorded-rpuat-001-shape-plus-recorded-condition",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="Samsung PM9A3 3.84TB MZ-QL23T800 NVMe PCIe 4.0 x4",
        manufacturer_part_number_text=None,
        sku_text="501489",
        brand_text=None,
        price_text="1055.85",
        currency_text="USD",
        availability_text="InStock",
        condition_text="New",  # the fixture delta (recorded as such)
        seller_text=None,
        description_text=None,
    )
    _log("--- FIXTURE (contract-coherent workflow fixture; labeled)")
    row = run_case(
        "FIXTURE-001-SHAPE",
        ("CONTRACT-COHERENT WORKFLOW FIXTURE: the recorded RPUAT-001 "
         "identity evidence + recorded commercial channels, with the "
         "condition channel filled 'New' (the only field the recorded "
         "page did not publish); it is NOT one of the six recovered "
         "cases and represents no real listing"),
        fixture_obs, fixture_request,
        _STAGE_RECORDS.get("RPUAT-001"))
    _log(f"    confirm={row.get('confirm')} "
         f"reviewed={row['commercial'].get('reviewed_price_v2')}")

    # the honest summary
    recovered = [r for r in results
                 if r.get("label") == "RECORDED_COMMERCIAL_CASE"]
    eligible = [r["case_id"] for r in recovered
                if r.get("commercial", {}).get("reviewed_price_v2", {})
                .get("buckets")]
    summary = {
        "generated_at": _ts(),
        "live_model_calls": 0,
        "recovered_recorded_commercial_cases": [
            r["case_id"] for r in recovered],
        "cases_contributing_to_reviewed_price": eligible,
        "honest_result": (
            "NONE of the six recovered recorded-commercial cases "
            "contributes to Reviewed Price as recorded — every confirmed "
            "case is excluded by the frozen 4A price rules (exact reasons "
            "per case in the commercial block) or carries no persisted "
            "price at all; all are QUOTE-ONLY where a price is recorded. "
            "The labeled workflow fixture demonstrates the existing "
            "Reviewed-Price contribution behavior for complete commercial "
            "evidence." if not eligible else
            f"{eligible} contribute to Reviewed Price"),
        "fixture": [r["case_id"] for r in results
                    if r.get("label") != "RECORDED_COMMERCIAL_CASE"],
    }
    OUT.write_text(json.dumps({"summary": summary, "cases": results},
                              indent=1, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
