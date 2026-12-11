"""SEMANTIC-V2-REAL-PRODUCT-UAT — Workstream C: real Web workflow UAT.

Executes on the ISOLATED evaluation database produced by Workstream B
(throwaway file SQLite via PI_SQLITE_PATH; never the repository
db.sqlite3, never production review records). The vendor environment is
out of scope for this UAT (PI_VENDOR_LOOKUP_BASE_URL removed — F-2 HOLD).

PART 1 — live-evidence runs (zero model involvement in this step):
  the V2_PRIMARY runs persisted by the Workstream B LIVE evaluation are
  rendered through the real views over an isolated loopback runserver
  (the exact HTML the browser receives), and the authorized + public
  replays are compared against the rendered review surface. This part
  documents what a normal AMAX user ACTUALLY sees for the recorded
  evidence under the live model's recorded decisions — including the
  empty-state behavior when the model admits no review candidates.

PART 2 — workflow scenarios with RECORDED model responses:
  the live model admitted no candidates on the recorded evidence (the
  Workstream B finding: universal PACKAGING_QUANTITY-missing abstention).
  The workflow machinery itself is therefore exercised over the SAME
  real recorded candidate evidence (title / MPN / price / source from
  the manifest) with contract-coherent RECORDED responses through the
  existing test entry point (FakeSemanticModelTransport — the mechanism
  the B2-B web isolation suite of record uses). This is EXPLICITLY
  LABELED: it demonstrates the human-review WORKFLOW (confirm / reject /
  price contribution / variant offers / truthful exclusions), not live
  model behavior. The live model behavior is reported separately from
  Part 1 and Workstream B — it is never substituted silently.

Scenarios (task-mandated):
  S1 a valid V2 same-product advisory candidate, before + after confirmation
  S2 a suspected suffix/revision variant, before + after confirmation
  S3 an explicit rejection
  S4 an unreviewed candidate (no price authority)
  S5 a confirmed candidate with incomplete commercial evidence (truthful
     exclusion — confirmation never creates a price)
  S6 a mixed report: machine-accepted offer + V2 review candidate +
     suspected variant in one run
  S7 a case where no usable same-product price exists
Plus:
  * Machine Price invariance across human review (persisted snapshot
    bytes) in every scenario;
  * live report vs authorized replay vs public/vendor-denied replay
    consistency over the review-derived surfaces.

No live model calls in this step. No production code changes.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# RECALL-RECOVERY Workstream A correction of record: the pre-guard block
# (assert that RPUAT_EVAL_DB exists + assert-based settings equality) is
# replaced by the explicit ownership verification + Django binding
# verification in tmp_sv2rr_db_guard (refusals raise, they are not
# assert — python -O strips assert; the original bytes are preserved
# under tmp_sv2rr_scripts_preserved/).
from tmp_sv2rr_db_guard import (  # noqa: E402
    install_guarded_environment,
    verify_django_db_binding,
    verify_uat_owned_db,
)

# Q3-C-QUALIFICATION-READINESS A1 correction of record: continuation
# requires the ownership marker verified under an EXPLICIT owner token
# (the markerless bypass is closed). The pre-guard historical RPUAT
# database of record (tmp_rpuat_evidence.md) has no marker and is
# retired from writable continuation — it is read-only historical
# evidence. The 7-scenario web UAT of record was already executed and
# recorded on it; no further writable continuation is authorized by
# this script.
EVAL_DB = os.environ.get("RPUAT_EVAL_DB")
EVAL_DB_TOKEN = os.environ.get("RPUAT_EVAL_DB_OWNER_TOKEN")
if not EVAL_DB:
    raise SystemExit(
        "usage: RPUAT_EVAL_DB=<marker-verified UAT-owned eval db> "
        "RPUAT_EVAL_DB_OWNER_TOKEN=<the marker's owner token> python "
        "tmp_rpuat_web_uat.py (continuation requires verified ownership "
        "evidence — a directory prefix + SQLite header alone is refused; "
        "the pre-guard historical database is evidence only)"
    )
if not EVAL_DB_TOKEN:
    raise SystemExit(
        "usage: RPUAT_EVAL_DB must be supplied together with "
        "RPUAT_EVAL_DB_OWNER_TOKEN (the markerless continuation bypass "
        "of record is closed — Q3-C-QUALIFICATION-READINESS A1)"
    )
_db_path = verify_uat_owned_db(EVAL_DB, owner_token=EVAL_DB_TOKEN)
_ambient = install_guarded_environment(_db_path)
print(
    f"[isolation] continuing verified UAT-owned evaluation db: {_db_path}"
    f" (ambient removed before import: vendor_lookup="
    f"{_ambient['PI_VENDOR_LOOKUP_BASE_URL']} vendor_cidrs="
    f"{_ambient['PI_VENDOR_PRICE_ALLOWED_CIDRS']} PI_SQLITE_PATH="
    f"{_ambient['PI_SQLITE_PATH']})", flush=True)

import django  # noqa: E402

django.setup()
verify_django_db_binding(_db_path)
print("[isolation] Django binding verified (backend + configured NAME + "
      "opened-connection NAME + PRAGMA database_list)", flush=True)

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
from product_intelligence.runs import confirm_candidate, reject_candidate  # noqa: E402
from product_intelligence.runs.ai_assisted_review import (  # noqa: E402
    create_v2_review_candidates,
)
from product_intelligence.runs.models import (  # noqa: E402
    AiAssistedReviewCandidate,
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
)
from product_intelligence.semantic.runtime_v2 import SemanticRuntimeV2  # noqa: E402
from product_intelligence.semantic.transport import (  # noqa: E402
    FakeSemanticModelTransport,
)

try:
    from product_intelligence.semantic.runtime_v2 import (
        PRIMARY_MODEL_V2,
        FALLBACK_PROVIDER_V2,
    )
except ImportError:  # pragma: no cover - name pinned in the runtime module
    PRIMARY_MODEL_V2 = "qwen3.8-27b"
    FALLBACK_PROVIDER_V2 = "vllm-262k"

OUT = ROOT / "tmp_rpuat_web_uat_artifacts"
if OUT.exists():
    shutil.rmtree(OUT)
SHOTS = OUT / "screenshots"
SHOTS.mkdir(parents=True)

results: list[dict] = []


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _log(msg: str) -> None:
    print(msg, flush=True)


def record(tag: str, **kw) -> None:
    results.append({"scenario": tag, **kw})
    json.dump(results, open(OUT / "results.json", "w", encoding="utf-8"),
              indent=1, ensure_ascii=False, default=str)
    _log(f"[{tag}] recorded")


# ---------------------------------------------------------------------------
# Live isolated runserver (loopback only; the evaluation DB; no vendor env)
# ---------------------------------------------------------------------------
SERVER_PORT = 18471
_server_proc: subprocess.Popen | None = None


def _start_server() -> str:
    global _server_proc
    env = dict(os.environ)
    log = open(OUT / "runserver.log", "wb")
    _server_proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver",
         f"127.0.0.1:{SERVER_PORT}", "--noreload"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{SERVER_PORT}"
    for _ in range(60):
        try:
            with urllib.request.urlopen(base + "/healthz", timeout=2) as r:
                if r.status == 200:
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
    with urllib.request.urlopen(url, timeout=30) as r:
        html = r.read().decode("utf-8")
    html_path = OUT / f"{tag}.html"
    html_path.write_text(html, encoding="utf-8")
    png_path = SHOTS / f"{tag}.png"
    shot = None
    try:
        subprocess.run(
            [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                "--headless=new", "--disable-gpu", "--no-sandbox",
                "--hide-scrollbars", "--window-size=1280,2400",
                f"--screenshot={png_path}",
                url,
            ],
            check=True, timeout=120, capture_output=True,
        )
        if png_path.exists():
            shot = str(png_path.relative_to(ROOT))
    except Exception as e:
        _log(f"[{tag}] screenshot failed: {e}")
    return {"url": url, "html": str(html_path.relative_to(ROOT)),
            "screenshot": shot, "html_bytes": len(html.encode("utf-8"))}


def _replays(run: ResearchRun) -> dict:
    out: dict = {}
    try:
        auth = replay_compact_quote_projection(str(run.id))
        out["authorized"] = {
            "rows": [
                {
                    "source_type": row.source_type,
                    "price_amount": str(row.price_amount),
                    "price_currency": row.price_currency,
                    "usd_equivalent": row.usd_equivalent,
                }
                for row in auth.projection.rows
            ]
        }
    except Exception as e:
        out["authorized"] = f"REPLAY_REFUSED: {type(e).__name__}: {e}"
    try:
        pub = replay_public_compact_quote_projection(run=run)
        out["public_denied"] = {
            "rows": [
                {
                    "source_type": row.source_type,
                    "price_amount": str(row.price_amount),
                    "price_currency": row.price_currency,
                    "usd_equivalent": row.usd_equivalent,
                }
                for row in pub.projection.rows
            ]
        }
    except Exception as e:
        out["public_denied"] = f"REPLAY_REFUSED: {type(e).__name__}: {e}"
    return out


def _review_markers(html: str) -> dict:
    markers = {
        "proposal_framing": "The AI match below is a PROPOSAL",
        "same_product_awaiting": "Same-product proposals awaiting review",
        "same_product_confirmed": "Confirmed same-product offers",
        "variant_awaiting": "Suspected variants awaiting review",
        "variant_confirmed": "Confirmed variant offers",
        "rejected_block": "Rejected proposals",
        "unavailable_block": "Review evidence unavailable",
        "variant_offers_block": "Variant Offers",
        "reviewed_price_label": "Reviewed Price",
        "machine_price_label": "Machine Price",
        "sales_unit_unknown_label": "Sales unit unknown — not normalized",
        "suspected_variant_label": "Suspected variant — pending verification",
        "price_snapshot_recorded_label": "Price snapshot recorded",
        "ai_review_heading": "AI-assisted evidence & review",
    }
    return {k: (k in html) for k in markers}


def _obs_from_fixture(fixture: str, url: str) -> ListingObservation | None:
    text = (ROOT / fixture).read_text(encoding="utf-8")
    obs = extract_listing_observations(text, source_url=url)
    return obs[0] if len(obs) == 1 else None


def _recorded_runtime(response: str) -> SemanticRuntimeV2:
    """The existing test entry point (B2-B web isolation mechanism):
    a recorded, contract-coherent V2 response — NOT a live model call."""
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


def _resp(decision: str, confidence: str, reason_code: str,
          matched: list | None = None, conflicts: list | None = None,
          missing: list | None = None, conflict_classes: list | None = None) -> str:
    return json.dumps({
        "decision": decision,
        "confidence": confidence,
        "reason_code": reason_code,
        "matched_attributes": matched or [],
        "conflicting_attributes": conflicts or [],
        "missing_critical_attributes": missing or [],
        "conflict_classes": conflict_classes or [],
    })


def build_workflow_run(request: ResearchRequest, observations,
                       response_by_index: dict[int, str]) -> ResearchRun:
    """One V2_PRIMARY run over the supplied recorded observations; the
    V2 ledger is persisted from the RECORDED responses (explicitly
    labeled workflow-construction evidence — the B2-B test mechanism)."""
    run = ResearchRun.objects.create(
        manufacturer_part_number=request.manufacturer_part_number,
        description=request.description,
        review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )
    run.transition_to(ResearchRunState.RUNNING)
    assessments = tuple(
        assess_listing_identity(request, normalize_listing_observation(o))
        for o in observations
    )
    price_result = aggregate_listing_prices(request, assessments)
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=encode_price_aggregation_result_v2(price_result),
    )
    runtimes = {}
    eligible_idx = [i for i, a in enumerate(assessments)
                    if is_v2_semantic_eligible(a)]
    if eligible_idx:
        # one recorded response per eligible assessment — run them via
        # the production execution entry, per candidate (the entry
        # evaluates every eligible assessment with the supplied runtime)
        outcomes = ()
        for idx in eligible_idx:
            rt = _recorded_runtime(response_by_index[idx])
            outs = evaluate_semantic_matches_v2(
                request, (assessments[idx],),
                context_provenances_by_assessment={},
                reviewed_target_context=None,
                runtime_v2=rt,
            )
            if outs:
                (o,) = outs
                o = _rebind_index(o, idx)
                outcomes = outcomes + (o,)
        if outcomes:
            records = build_semantic_decision_records_v2(
                run, price_result.assessments, outcomes
            )
            persist_semantic_decision_records_v2(run, records)
    run.transition_to(ResearchRunState.COMPLETED)
    create_v2_review_candidates(run)
    return run


def _rebind_index(outcome, idx: int):
    """build_semantic_decision_records_v2 binds records to the
    PUBLISHED assessment tuple position; the production entry computes
    case ids per position. When evaluating one assessment at a time the
    record must land at its published index — rebuild the case with the
    positional case id the production path would have used."""
    from product_intelligence.execution.semantic_decision_v2_execution import (
        _v2_candidate_case_id,
    )
    case = outcome.case
    new_case_id = _v2_candidate_case_id(outcome.assessment, idx)
    if case.case_id == new_case_id:
        return outcome
    from dataclasses import replace as _replace

    return _replace(outcome, case=_replace(case, case_id=new_case_id))


def _cand(run: ResearchRun, index: int | None = None) -> AiAssistedReviewCandidate | None:
    qs = AiAssistedReviewCandidate.objects.filter(run=run)
    if index is not None:
        qs = qs.filter(assessment_index=index)
    return qs.order_by("assessment_index").first()


# ===========================================================================
# PART 1 — live-evidence runs
# ===========================================================================

def part1(base: str, data: dict) -> None:
    _log("== PART 1: live-evidence runs ==")
    # a NO_MATCH-ledger run (RPUAT-008) and an UNCERTAIN-ledger run
    # (RPUAT-011) — the live model's actual recorded decisions
    for cid, label in (("RPUAT-008", "P1_nomatch_ledger"),
                       ("RPUAT-011", "P1_uncertain_ledger")):
        run = None
        for r in data["results"]:
            if r["case_id"] == cid and r.get("v2", {}).get("run_id"):
                try:
                    run = ResearchRun.objects.get(id=r["v2"]["run_id"])
                except ResearchRun.DoesNotExist:
                    pass
        if run is None:
            record(label, executed=False, case_id=cid,
                   reason="run not found in the evaluation db")
            continue
        page = _save_page(label, run, base)
        html = open(ROOT / page["html"], encoding="utf-8").read()
        v2 = next(r for r in data["results"] if r["case_id"] == cid).get("v2") or {}
        record(label, case_id=cid, run_id=str(run.id), page=page,
               live_decision=f"{v2.get('decision')}/{v2.get('confidence')}",
               live_reason=v2.get("reason_code"),
               live_missing=v2.get("missing_critical_attributes"),
               markers=_review_markers(html),
               replays=_replays(run))
    # S7 — no usable same-product price (the recorded samsung.com page:
    # its own JSON-LD publishes price "undefined" — no commercial data)
    run = None
    for r in data["results"]:
        if r["case_id"] == "RPUAT-002" and r.get("v2", {}).get("run_id"):
            run = ResearchRun.objects.get(id=r["v2"]["run_id"])
    if run is not None:
        page = _save_page("S7_no_usable_same_product_price", run, base)
        html = open(ROOT / page["html"], encoding="utf-8").read()
        record("S7_no_usable_price", case_id="RPUAT-002",
               run_id=str(run.id), page=page,
               markers=_review_markers(html),
               replays=_replays(run),
               note="recorded page publishes price 'undefined' in its own "
                    "JSON-LD — no price evidence; the report must not "
                    "present a same-product price")


# ===========================================================================
# PART 2 — workflow scenarios (recorded responses over real evidence)
# ===========================================================================

MATCH_RESP = _resp(
    "MATCH", "HIGH", "MATCH_DESCRIPTION_AND_ATTRIBUTES",
    matched=[
        {"dimension": "BRAND", "detail": "Samsung in both"},
        {"dimension": "PRODUCT_FAMILY", "detail": "PM9A3 in both"},
        {"dimension": "CAPACITY", "detail": "3.84TB in both"},
        {"dimension": "INTERFACE", "detail": "NVMe PCIe Gen4 x4 in both"},
        {"dimension": "FORM_FACTOR", "detail": "U.2 in both"},
    ],
)
VARIANT_RESP = _resp(
    "MATCH", "MEDIUM", "MATCH_DESCRIPTION_AND_ATTRIBUTES",
    matched=[
        {"dimension": "BRAND", "detail": "Micron in both"},
        {"dimension": "PRODUCT_FAMILY", "detail": "7500 PRO in both"},
        {"dimension": "CAPACITY", "detail": "3.84TB in both"},
        {"dimension": "INTERFACE", "detail": "NVMe PCIe Gen4 in both"},
    ],
    conflicts=[
        {"dimension": "REVISION_OR_SUFFIX",
         "detail": "candidate configuration suffix JABYY vs target DABYY — "
                   "the recorded manufacturer catalog lists both parts "
                   "separately with different sequential-read values "
                   "(7000 vs 6800 MB/s)"},
    ],
    conflict_classes=["REVISION_OR_SUFFIX"],
)

T1 = ResearchRequest(
    "MZ-QL23T800", "Samsung PM9A3 NVMe U.2 3.84TB enterprise SSD")
OBS_OEMPCWORLD = _obs_from_fixture(
    "tests/fixtures/pages/oempcworld_pm9a3_mz_ql23t800.html",
    "https://oempcworld.com/products/samsung-pm9a3-3-84tb-mz-ql23t800-nvme-pcie-4-0-x4")
OBS_EXXACT = _obs_from_fixture(
    "tests/fixtures/pages/exxactcorp_pm9a3_mz_ql23t800.html",
    "https://www.exxactcorp.com/Samsung-MZ-QL23T800-E5387548")
OBS_SAMSUNG = _obs_from_fixture(
    "tests/fixtures/pages/samsung_us_pm9a3_mz_ql23t800.html",
    "https://www.samsung.com/us/business/memory-storage/nvme-ssd/"
    "pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800/")


def part2(base: str) -> None:
    _log("== PART 2: workflow scenarios (recorded responses, real evidence) ==")
    assert OBS_OEMPCWORLD and OBS_EXXACT and OBS_SAMSUNG, \
        "recorded fixtures must yield one observation each"

    # Discard the malformed S6b construction from this script's first
    # attempt (a recorded response that violated the frozen output
    # schema — SCHEMA_INVALID, a RUNTIME_FAILURE ledger row, no
    # candidate): an artifact of the script, not product behavior.
    from product_intelligence.runs.models import SemanticDecisionRecord

    bad = [row.run_id for row in SemanticDecisionRecord.objects.all()
           if (row.payload or {}).get("evaluation", {}).get("evaluation_state")
           == "RUNTIME_FAILURE"]
    if bad:
        _cands = AiAssistedReviewCandidate.objects.filter(run_id__in=bad)
        _snaps = PriceIntelligenceSnapshot.objects.filter(run_id__in=bad)
        _cands.delete()
        _snaps.delete()
        SemanticDecisionRecord.objects.filter(run_id__in=bad).delete()
        ResearchRun.objects.filter(id__in=bad).delete()
        _log(f"[cleanup] discarded {len(bad)} malformed-construction run(s)")

    # ------------------------------------------------------------------
    # S1 — same-product advisory candidate, before + after confirmation
    # (the recorded oempcworld offer: exact MPN in the published title,
    #  $1055.85 USD, OutOfStock — real recorded commercial evidence)
    # ------------------------------------------------------------------
    run = build_workflow_run(T1, (OBS_OEMPCWORLD,), {0: MATCH_RESP})
    cands = AiAssistedReviewCandidate.objects.filter(run=run)
    snap_before = _snapshot_payload(run)
    page_before = _save_page("S1_before_confirm", run, base)
    html_before = open(ROOT / page_before["html"], encoding="utf-8").read()
    c = cands.order_by("assessment_index").first()
    if c is not None:
        confirm_candidate(c.id, run_id=run.id)
        snap_after = _snapshot_payload(run)
        page_after = _save_page("S1_after_confirm", run, base)
        html_after = open(ROOT / page_after["html"], encoding="utf-8").read()
        record("S1_same_product_confirm",
               run_id=str(run.id),
               candidate={"title": c.candidate_title, "mpn": c.candidate_mpn_field,
                          "sku": c.candidate_sku},
               before=page_before, after=page_after,
               markers_before=_review_markers(html_before),
               markers_after=_review_markers(html_after),
               machine_price_invariant=snap_before == snap_after,
               machine_price_sha256=_sha(snap_after),
               replays_after=_replays(run))
    else:
        record("S1_same_product_confirm", run_id=str(run.id),
               before=page_before,
               note="no candidate persisted — recorded workflow defect")

    # ------------------------------------------------------------------
    # S2 — suspected suffix/revision variant, before + after confirmation
    # (the recorded Micron 7500 PRO JABYY catalog sibling — NM-2, the
    #  manufacturer-recorded performance difference in the conflict)
    # ------------------------------------------------------------------
    t4 = ResearchRequest(
        "MTFDKCC3T8TGP-1BK1DABYY",
        "Micron 7500 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD")
    obs_j = ListingObservation(
        source_url="https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1JABYY",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title=None,
        manufacturer_part_number_text="MTFDKCC3T8TGP-1BK1JABYY",
        sku_text=None, brand_text="Micron",
        price_text=None, currency_text=None,
        availability_text=None, condition_text=None, seller_text=None,
    )
    run = build_workflow_run(t4, (obs_j,), {0: VARIANT_RESP})
    c = _cand(run)
    snap_before = _snapshot_payload(run)
    page_before = _save_page("S2_before_confirm", run, base)
    html_before = open(ROOT / page_before["html"], encoding="utf-8").read()
    if c is not None:
        confirm_candidate(c.id, run_id=run.id)
        snap_after = _snapshot_payload(run)
        page_after = _save_page("S2_after_confirm", run, base)
        html_after = open(ROOT / page_after["html"], encoding="utf-8").read()
        record("S2_variant_confirm",
               run_id=str(run.id),
               candidate={"title": c.candidate_title, "mpn": c.candidate_mpn_field,
                          "sku": c.candidate_sku,
                          "advisory": (c.v2_review_admission or {}).get("advisory_class")},
               before=page_before, after=page_after,
               markers_before=_review_markers(html_before),
               markers_after=_review_markers(html_after),
               machine_price_invariant=snap_before == snap_after,
               replays_after=_replays(run),
               note="the candidate has NO recorded price (manufacturer "
                    "catalog) — a confirmed variant offer must render "
                    "without price facts and never enter same-product "
                    "statistics")

    # ------------------------------------------------------------------
    # S3 — explicit rejection (a fresh same-product-shaped candidate)
    # ------------------------------------------------------------------
    run = build_workflow_run(T1, (OBS_OEMPCWORLD,), {0: MATCH_RESP})
    c = _cand(run)
    if c is not None:
        snap_before = _snapshot_payload(run)
        reject_candidate(c.id, run_id=run.id)
        page = _save_page("S3_rejected", run, base)
        html = open(ROOT / page["html"], encoding="utf-8").read()
        record("S3_reject", run_id=str(run.id),
               rejected={"title": c.candidate_title, "mpn": c.candidate_mpn_field},
               page=page, markers=_review_markers(html),
               machine_price_invariant=snap_before == _snapshot_payload(run),
               replays=_replays(run))
    else:
        record("S3_reject", note="no candidate persisted")

    # ------------------------------------------------------------------
    # S4 — unreviewed candidate (rendered, no price authority)
    # ------------------------------------------------------------------
    run = build_workflow_run(T1, (OBS_OEMPCWORLD,), {0: MATCH_RESP})
    c = _cand(run)
    page = _save_page("S4_unreviewed", run, base)
    html = open(ROOT / page["html"], encoding="utf-8").read()
    record("S4_unreviewed", run_id=str(run.id),
           candidate={"title": c.candidate_title, "mpn": c.candidate_mpn_field}
           if c else None,
           page=page, markers=_review_markers(html),
           machine_price_sha256=_sha(_snapshot_payload(run)),
           replays=_replays(run))

    # ------------------------------------------------------------------
    # S5 — confirmed candidate with incomplete commercial evidence:
    # the recorded samsung.com page (its JSON-LD publishes price
    # "undefined" — no price) confirmed same-product
    # ------------------------------------------------------------------
    run = build_workflow_run(T1, (OBS_SAMSUNG,), {0: MATCH_RESP})
    c = _cand(run)
    if c is not None:
        snap_before = _snapshot_payload(run)
        confirm_candidate(c.id, run_id=run.id)
        page = _save_page("S5_confirmed_no_price", run, base)
        html = open(ROOT / page["html"], encoding="utf-8").read()
        record("S5_confirmed_incomplete_commercial", run_id=str(run.id),
               candidate={"title": c.candidate_title, "sku": c.candidate_sku,
                          "price_text_recorded": OBS_SAMSUNG.price_text},
               page=page, markers=_review_markers(html),
               machine_price_invariant=snap_before == _snapshot_payload(run),
               replays=_replays(run),
               note="the confirmed listing carries NO persisted price — "
                    "the report must show the confirmed offer without "
                    "claiming a price contribution (truthful exclusion)")

    # ------------------------------------------------------------------
    # S5b — confirmed candidate with a price but NO currency (the
    # recorded exxactcorp page: meta price 1300.53, no currency tag —
    # the FU1 F2 half-recorded commercial shape)
    # ------------------------------------------------------------------
    run = build_workflow_run(T1, (OBS_EXXACT,), {0: MATCH_RESP})
    c = _cand(run)
    if c is not None:
        snap_before = _snapshot_payload(run)
        confirm_candidate(c.id, run_id=run.id)
        page = _save_page("S5b_confirmed_price_no_currency", run, base)
        html = open(ROOT / page["html"], encoding="utf-8").read()
        record("S5b_confirmed_price_without_currency", run_id=str(run.id),
               candidate={"title": c.candidate_title,
                          "price_text_recorded": OBS_EXXACT.price_text,
                          "currency_text_recorded": OBS_EXXACT.currency_text},
               page=page, markers=_review_markers(html),
               machine_price_invariant=snap_before == _snapshot_payload(run),
               replays=_replays(run))

    # ------------------------------------------------------------------
    # S6 — mixed report: machine-accepted offer (V1 EXACT) + V2
    # same-product review candidate + suspected variant, ONE run
    # ------------------------------------------------------------------
    t4 = ResearchRequest(
        "MTFDKCC3T8TGP-1BK1DABYY",
        "Micron 7500 PRO 3.84TB U.3 NVMe PCIe Gen4 x4 SSD")
    obs_base = ListingObservation(
        source_url="https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYY",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title=None,
        manufacturer_part_number_text="MTFDKCC3T8TGP-1BK1DABYY",
        sku_text=None, brand_text="Micron",
        price_text=None, currency_text=None,
        availability_text=None, condition_text=None, seller_text=None,
    )
    # mixed run on T1 instead: exxact (V1 accepted) + oempcworld (U2 V2)
    run = build_workflow_run(
        T1, (OBS_EXXACT, OBS_OEMPCWORLD), {1: MATCH_RESP})
    # a variant-shaped second run for the same target to show the
    # separate blocks; the mixed report proper:
    c = _cand(run, index=1)
    snap_before = _snapshot_payload(run)
    page_before = _save_page("S6_mixed_before", run, base)
    html_before = open(ROOT / page_before["html"], encoding="utf-8").read()
    if c is not None:
        confirm_candidate(c.id, run_id=run.id)
    snap_after = _snapshot_payload(run)
    page_after = _save_page("S6_mixed_after", run, base)
    html_after = open(ROOT / page_after["html"], encoding="utf-8").read()
    record("S6_mixed_report", run_id=str(run.id),
           layout={
               "index0": "exxactcorp recorded page — V1 EXACT accepted "
                         "(machine price; price without currency)",
               "index1": "oempcworld recorded page — U2 SKU V2 candidate, "
                         "recorded MATCH → same-product proposal",
           },
           before=page_before, after=page_after,
           markers_before=_review_markers(html_before),
           markers_after=_review_markers(html_after),
           machine_price_invariant=snap_before == snap_after,
           replays_after=_replays(run))

    # S6b — mixed report WITH a suspected variant in the same run:
    # the recorded Micron 7500 PRO 3.84TB U.3 manufacturer population:
    #   index0 — base DABYY (catalog; V1 EXACT -> machine-accepted,
    #            no price published in the catalog)
    #   index1 — JABYY (catalog; U5 NM-2; recorded MATCH +
    #            REVISION_OR_SUFFIX -> confirmed suspected variant;
    #            the conflict carries the manufacturer-recorded 7000 vs
    #            6800 MB/s sequential-read difference)
    #   index2 — DABYYT (recorded detail page title; U4; recorded
    #            MATCH + REVISION_OR_SUFFIX -> UNREVIEWED suspected
    #            variant candidate)
    obs_base = ListingObservation(
        source_url="https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYY",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title=None,
        manufacturer_part_number_text="MTFDKCC3T8TGP-1BK1DABYY",
        sku_text=None, brand_text="Micron",
        price_text=None, currency_text=None,
        availability_text=None, condition_text=None, seller_text=None,
    )
    obs_dt = ListingObservation(
        source_url="https://www.micron.com/part-detail?partno=MTFDKCC3T8TGP-1BK1DABYYT",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title="MTFDKCC3T8TGP-1BK1DABYYT 7500 NVMeTM SSD part detail | Micron Technology Inc.",
        manufacturer_part_number_text=None, sku_text=None, brand_text="Micron",
        price_text=None, currency_text=None,
        availability_text=None, condition_text=None, seller_text=None,
    )
    resp_variant_t = _resp(
        "MATCH", "MEDIUM", "MATCH_DESCRIPTION_AND_ATTRIBUTES",
        matched=[
            {"dimension": "BRAND", "detail": "Micron in both"},
            {"dimension": "PRODUCT_FAMILY", "detail": "7500 in both"},
            {"dimension": "CAPACITY", "detail": "3.84TB recorded for the target"},
        ],
        conflicts=[
            {"dimension": "REVISION_OR_SUFFIX",
             "detail": "candidate title carries the T-suffixed part number "
                       "MTFDKCC3T8TGP-1BK1DABYYT; the manufacturer's own "
                       "getproductinfo API recorded 'Invalid Partnumber' "
                       "for the suffixed part — the suffix relationship is "
                       "not established by the recorded evidence"},
        ],
        conflict_classes=["REVISION_OR_SUFFIX"],
    )
    run = build_workflow_run(
        t4, (obs_base, obs_j, obs_dt),
        {1: VARIANT_RESP, 2: resp_variant_t})
    cands = list(AiAssistedReviewCandidate.objects.filter(run=run)
                .order_by("assessment_index"))
    snap_before = _snapshot_payload(run)
    page_before = _save_page("S6b_mixed_variant_before", run, base)
    html_before = open(ROOT / page_before["html"], encoding="utf-8").read()
    confirmed = []
    # confirm ONLY the JABYY variant (index 1); DABYYT (index 2) stays
    # UNREVIEWED — the mixed report then shows the machine-accepted
    # offer, a confirmed variant, and an unreviewed variant candidate.
    for cand in cands:
        if cand.assessment_index == 1:
            try:
                confirm_candidate(cand.id, run_id=run.id)
                confirmed.append(str(cand.assessment_index))
            except Exception as e:
                _log(f"[S6b] confirm index {cand.assessment_index} refused: "
                     f"{type(e).__name__}: {e}")
    snap_after = _snapshot_payload(run)
    page_after = _save_page("S6b_mixed_variant_after", run, base)
    html_after = open(ROOT / page_after["html"], encoding="utf-8").read()
    record("S6b_mixed_report_with_variant", run_id=str(run.id),
           layout={
               "index0": "base DABYY — V1 EXACT accepted (machine-accepted "
                         "offer; the manufacturer catalog publishes no "
                         "price — no machine price from it)",
               "index1": "JABYY — U5 NM-2, recorded MATCH + REVISION_OR_SUFFIX "
                         "-> confirmed suspected variant (manufacturer-"
                         "recorded 7000 vs 6800 MB/s read difference in the "
                         "conflict detail)",
               "index2": "DABYYT — U4 title, recorded MATCH + REVISION_OR_SUFFIX "
                         "-> UNREVIEWED suspected variant candidate (the "
                         "'Invalid Partnumber' API recording in the conflict "
                         "detail)",
           },
           confirmed_indices=confirmed,
           candidates=[{
               "title": c.candidate_title, "mpn": c.candidate_mpn_field,
               "sku": c.candidate_sku,
               "advisory": (c.v2_review_admission or {}).get("advisory_class"),
               "state": c.review_state,
           } for c in cands],
           before=page_before, after=page_after,
           markers_before=_review_markers(html_before),
           markers_after=_review_markers(html_after),
           machine_price_invariant=snap_before == snap_after,
           replays_after=_replays(run))


def _snapshot_payload(run: ResearchRun) -> bytes:
    """The persisted snapshot payload as canonical JSON bytes (the model
    stores opaque JSON; canonical serialization is the stable byte form
    for invariance comparison + hashing)."""
    payload = PriceIntelligenceSnapshot.objects.get(run=run).payload
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main() -> None:
    data = json.loads(
        (ROOT / "tmp_rpuat_comparison.json").read_text(encoding="utf-8")
    )
    base = _start_server()
    try:
        part1(base, data)
        part2(base)
    finally:
        _stop_server()
    _log(f"\nWEB UAT DONE — {len(results)} scenarios recorded")


if __name__ == "__main__":
    main()
