"""SEMANTIC-V2-REAL-PRODUCT-UAT — Workstream B: V1 vs V2 over recorded
candidate evidence, with LIVE calls on the configured V2 route.

One bounded diagnostic script calling EXISTING production interfaces only:

  research layer      normalize_listing_observation,
                      assess_listing_identity, aggregate_listing_prices,
                      derive_identity_state_v2, is_v2_semantic_eligible
  execution layer     evaluate_semantic_matches_v2 (the real V2 execution
                      entry), build_semantic_decision_records_v2,
                      persist_semantic_decision_records_v2,
                      load_semantic_decision
  research admission  derive_v2_advisory_classification,
                      is_v2_review_admissible (the B1 engine)
  semantic runtime    get_default_runtime_v2 — the pinned
                      amax/qwen3.8-27b route from the server environment
                      (an EXISTING CONFIGURED V2 provider; LIVE calls are
                      the point of this UAT — no mocked responses are
                      substituted when reporting live results)

Isolation (corrected by RECALL-RECOVERY Workstream A of record — the
original assert-based block, which inherited an arbitrary ambient
PI_SQLITE_PATH, is preserved under tmp_sv2rr_scripts_preserved/):
  * unique, explicitly owned temporary evaluation directory + database
    created via tmp_sv2rr_db_guard BEFORE Django initialization; an
    ambient PI_SQLITE_PATH is NEVER inherited; repository / development /
    production / unverified-existing database paths are refused before
    open, migrate or write (explicit runtime raises — not assert, which
    python -O strips);
  * continuation of the earlier UAT evaluation is permitted only via the
    explicitly supplied, ownership-verified RPUAT_EVAL_DB TOGETHER WITH
    RPUAT_EVAL_DB_OWNER_TOKEN (the marker's owner token — the A1
    correction of record: a directory prefix + SQLite header alone never
    authorize continuation; the pre-guard historical RPUAT database is
    retired from writable continuation and is evidence only);
  * the production vendor endpoint (PI_VENDOR_LOOKUP_BASE_URL /
    PI_VENDOR_PRICE_ALLOWED_CIDRS) is removed for the whole process
    (F-2 HOLD territory — the vendor commercial endpoint is out of scope
    for this UAT);
  * after django.setup() the ACTUAL Django binding is verified (settings
    backend sqlite3, configured NAME, opened-connection NAME, and the
    live PRAGMA database_list file) — equality with PI_SQLITE_PATH alone
    is not proof of isolation (the RPUAT defect of record);
  * the public web search provider is NOT invoked (candidates come from
    recorded evidence; equivalence of V1/V2 inputs is the recorded
    observation, not a live search);
  * bounded live budget (manifest.live_v2_budget_max); calls beyond it
    are recorded as NOT_EVALUATED_BUDGET, never silently dropped.

Every (target, candidate) pair gets its OWN run so the persisted ledger +
snapshot + (in Workstream C) the review workflow bind to one candidate at a
time; the mixed-report scenario in Workstream C builds its own run.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

# ---- isolation (BEFORE django import) — RECALL-RECOVERY Workstream A ----
# The project's documented DB-location mechanism (config/settings.py reads
# PI_SQLITE_PATH at import time). The pre-correction defect (of record):
# mutating settings.DATABASES after django.setup() is silently ineffective
# (Django 5.2 ConnectionHandler caching), and checking settings equality
# against an INHERITED ambient PI_SQLITE_PATH does not prove that path is
# an authorized disposable database. The guard below (a) never inherits
# the ambient PI_SQLITE_PATH, (b) creates a unique owned temp db (or
# verifies an explicitly supplied UAT-owned continuation db) BEFORE any
# Django import, (c) removes the production vendor endpoint, and (d) after
# django.setup() verifies the actual binding (backend + configured NAME +
# opened-connection NAME + live PRAGMA database_list) with explicit
# runtime raises (not assert).
from tmp_sv2rr_db_guard import (  # noqa: E402
    fresh_evaluation_db,
    install_guarded_environment,
    verify_django_db_binding,
    verify_uat_owned_db,
)

_cont_db = os.environ.get("RPUAT_EVAL_DB")
_cont_token = os.environ.get("RPUAT_EVAL_DB_OWNER_TOKEN")
if _cont_db:
    if not _cont_token:
        raise SystemExit(
            "usage: RPUAT_EVAL_DB must be supplied together with "
            "RPUAT_EVAL_DB_OWNER_TOKEN (the ownership marker's owner "
            "token). The markerless continuation bypass of record is "
            "closed (Q3-C-QUALIFICATION-READINESS A1); a directory "
            "prefix and a SQLite header alone never authorize "
            "continuation, and the pre-guard historical RPUAT database "
            "is evidence only (retired from writable continuation)."
        )
    _db_path = verify_uat_owned_db(_cont_db, owner_token=_cont_token)
    print(f"[isolation] continuing verified UAT-owned evaluation db: {_db_path}"
          f" (ownership marker verified for the supplied token)",
          flush=True)
else:
    _db_path = fresh_evaluation_db("rpuat", prefix="tmp_rpuat_evaldb_")
    print(f"[isolation] fresh owned evaluation db: {_db_path}", flush=True)
_ambient = install_guarded_environment(_db_path)
print(
    "[isolation] ambient env removed before any import: vendor_lookup="
    f"{_ambient['PI_VENDOR_LOOKUP_BASE_URL']} vendor_cidrs="
    f"{_ambient['PI_VENDOR_PRICE_ALLOWED_CIDRS']} PI_SQLITE_PATH="
    f"{_ambient['PI_SQLITE_PATH']} (booleans only; values never echoed; "
    "an ambient PI_SQLITE_PATH is never inherited)",
    flush=True,
)

import django  # noqa: E402

django.setup()
verify_django_db_binding(_db_path)
from django.core.management import call_command  # noqa: E402

call_command("migrate", run_syncdb=True, verbosity=0)
print(f"[isolated db] {_db_path} (binding verified: backend + PRAGMA "
      "database_list)", flush=True)
from product_intelligence.domain import ResearchRequest  # noqa: E402
from product_intelligence.domain.enums import ResearchRunState  # noqa: E402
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
from product_intelligence.research.semantic_authority_v2 import (  # noqa: E402
    derive_identity_state_v2,
)
from product_intelligence.research.semantic_v2_review_admission import (  # noqa: E402
    derive_v2_advisory_classification,
    is_v2_review_admissible,
)
from product_intelligence.runs.models import (  # noqa: E402
    PriceIntelligenceSnapshot,
    ResearchRun,
    REVIEW_ENGINE_POLICY_V2_PRIMARY,
)
from product_intelligence.semantic.runtime_v2 import (  # noqa: E402
    get_default_runtime_v2,
)

MANIFEST = json.loads(
    open(os.path.join(ROOT, "tmp_rpuat_case_manifest.json"), encoding="utf-8"
).read()
)
CASES = MANIFEST["cases"]
TARGETS = {t["target_id"]: t for t in MANIFEST["targets"]}
CORPUS = json.loads(
    open(os.path.join(ROOT, "evaluation/semantic_corpus/cases.json"),
         encoding="utf-8").read()
)
CORPUS_BY_ID = {c["case_id"]: c for c in CORPUS["cases"]}
BUDGET = MANIFEST["live_v2_budget_max"]

# Recorded page fixtures: (fixture name, canonical URL)
FIXTURE_PAGES = {
    "tests/fixtures/pages/oempcworld_pm9a3_mz_ql23t800.html":
        "https://oempcworld.com/products/samsung-pm9a3-3-84tb-mz-ql23t800-nvme-pcie-4-0-x4",
    "tests/fixtures/pages/samsung_us_pm9a3_mz_ql23t800.html":
        "https://www.samsung.com/us/business/memory-storage/nvme-ssd/pm9a3-nvme-u-2-ssd-3-8tb-sku-mz-ql23t800/",
    "tests/fixtures/pages/exxactcorp_pm9a3_mz_ql23t800.html":
        "https://www.exxactcorp.com/Samsung-MZ-QL23T800-E5387548",
    "tests/fixtures/pages/newegg_pm9a3_mz_ql23t800.html":
        "https://www.newegg.com/p/2RC-0034-00762",
    "tests/fixtures/pages/directmacro_bcm957608_p2200gqf00_search.html":
        "https://directmacro.com/catalogsearch/result/?q=BCM957608-P2200GQF00",
}


def _fixture_observations(fixture: str, url: str):
    text = open(os.path.join(ROOT, fixture), encoding="utf-8").read()
    return extract_listing_observations(text, source_url=url)


def build_observation(case: dict) -> tuple[ListingObservation | None, str]:
    """Return (observation, note). observation is None when the recorded
    page publishes no structured product data (the newegg case)."""
    of = case.get("observed_fields")
    if of and "fixture" in of:
        obs = _fixture_observations(of["fixture"], of["url"])
        if len(obs) == 0:
            return None, "recorded page yields ZERO observations (generic 3A)"
        if len(obs) > 1:
            return None, f"recorded page yields {len(obs)} observations; " \
                          "ambiguous for this UAT shape — not used"
        return obs[0], "production extractor over the recorded fixture bytes"
    # Corpus-derived rows: the recorded evidence source governs WHERE
    # the identifier value lives. A TITLE_TEXT- or SKU_FIELD-sourced row
    # keeps its recorded MPN value in the title/sku only — never promoted
    # into the structured MPN field (that would fabricate evidence the
    # recorded candidate did not publish).
    mpn_field = case.get("mpn_field")
    if case.get("corpus_ref"):
        corpus_source = CORPUS_BY_ID[case["corpus_ref"]]["candidate_evidence_source"]
        if corpus_source in ("TITLE_TEXT", "SKU_FIELD", "NONE"):
            mpn_field = None
    # Hand-built from the manifest's recorded field report (pilot audit /
    # manufacturer catalog / synthetic-labeled candidates).
    obs = ListingObservation(
        source_url=case.get("source_url")
        or "https://recorded-in-repo/see-provenance",
        extraction_method=ExtractionMethod.JSON_LD,
        product_title=case.get("title"),
        manufacturer_part_number_text=mpn_field,
        sku_text=case.get("sku"),
        brand_text=None,
        price_text=case.get("price"),
        currency_text=case.get("currency"),
        availability_text=case.get("availability"),
        condition_text=case.get("condition"),
        seller_text=None,
        description_text=case.get("description"),
    )
    return obs, case.get("evidence_source", "")


def _dim(value):
    return getattr(value, "value", str(value))


def evaluate_case(case: dict, target: dict, live_calls: list[int]) -> dict:
    # Corpus-derived cases bind to the CORPUS's own recorded target
    # (provenance-consistent): the T-group in the manifest is the human
    # grouping only.
    if case.get("corpus_ref"):
        ctarget = CORPUS_BY_ID[case["corpus_ref"]]["target"]
        mpn = ctarget["manufacturer_part_number"]
        description = ctarget["description"]
    else:
        mpn = target["mpn"]
        description = case.get("target_description_for_case",
                               target["description"])
    request = ResearchRequest(mpn, description)

    out = {
        "case_id": case["case_id"],
        "target": {"mpn": mpn, "description": description,
                   "provenance": target["provenance"]},
        "candidate_recorded": {
            "title": case.get("title"),
            "mpn_field": case.get("mpn_field"),
            "sku": case.get("sku"),
            "evidence_source_recorded": case.get("evidence_source"),
            "source_url": case.get("source_url"),
            "price": case.get("price"),
            "currency": case.get("currency"),
            "availability": case.get("availability"),
            "condition": case.get("condition"),
            "provenance": case.get("provenance"),
        },
        "expected_relationship": case["expected_relationship"],
        "expected_grounds": case["expected_grounds"],
    }

    obs, obs_note = build_observation(case)
    out["observation_build_note"] = obs_note
    if obs is None:
        out["v1"] = None
        out["v2"] = None
        out["outcome_note"] = "no candidate observation exists to evaluate"
        return out

    out["observed_fields"] = {
        "product_title": obs.product_title,
        "manufacturer_part_number_text": obs.manufacturer_part_number_text,
        "sku_text": obs.sku_text,
        "price_text": obs.price_text,
        "currency_text": obs.currency_text,
        "availability_text": obs.availability_text,
        "condition_text": obs.condition_text,
        "description_text": obs.description_text,
        "source_url": obs.source_url,
    }

    # ---------------- V1 (deterministic) ----------------
    normalized = normalize_listing_observation(obs)
    assessment = assess_listing_identity(request, normalized)
    v1 = {
        "decision": _dim(assessment.decision),
        "match_type": _dim(assessment.match_type),
        "rejection_reason": _dim(assessment.rejection_reason)
        if assessment.rejection_reason is not None else None,
        "evidence_source": _dim(assessment.candidate_evidence_source),
        "candidate_part_number_raw": assessment.candidate_part_number_raw,
        "candidate_part_number_compared": assessment.candidate_part_number_compared,
    }
    out["v1"] = v1

    # ---------------- S2-A derived state ----------------
    context = derive_identity_state_v2(assessment)
    out["s2a_state"] = _dim(context.state)
    out["s2a_substate"] = _dim(context.substate) if context.substate else None
    out["s2a_primary_signal"] = _dim(context.primary_relationship_signal) \
        if context.primary_relationship_signal else None

    eligible = is_v2_semantic_eligible(assessment)
    out["v2_eligible"] = eligible

    if not eligible:
        out["v2"] = {"evaluated": False,
                     "note": f"not V2-execution-eligible ({out['s2a_state']}/"
                             f"{out['s2a_substate']}) — the frozen S2-A "
                             "mapping does not route this shape to V2 today"}
        return out

    # ---------------- V2 (LIVE, bounded budget) ----------------
    if len(live_calls) >= BUDGET:
        out["v2"] = {"evaluated": False, "note": "NOT_EVALUATED_BUDGET"}
        return out

    run = ResearchRun.objects.create(
        manufacturer_part_number=mpn,
        description=description,
        review_engine_policy=REVIEW_ENGINE_POLICY_V2_PRIMARY,
    )
    run.transition_to(ResearchRunState.RUNNING)
    price_result = aggregate_listing_prices(request, (assessment,))
    PriceIntelligenceSnapshot.objects.create(
        run=run,
        schema_version=CURRENT_PRICE_RESULT_SCHEMA_VERSION,
        payload=encode_price_aggregation_result_v2(price_result),
    )

    runtime = get_default_runtime_v2()
    started = datetime.now(timezone.utc).isoformat()
    v2rec = {"evaluated": True, "run_id": str(run.id),
             "evaluation_requested_at": started}
    try:
        outcomes = evaluate_semantic_matches_v2(
            request,
            (assessment,),
            context_provenances_by_assessment={},
            reviewed_target_context=None,
            runtime_v2=runtime,
        )
        live_calls.append(len(live_calls))
        if not outcomes:
            v2rec["note"] = "execution entry returned zero outcomes"
            out["v2"] = v2rec
            return out
        (outcome,) = outcomes
        result = outcome.result
        if result.response is not None:
            r = result.response
            v2rec.update({
                "decision": _dim(r.decision),
                "confidence": _dim(r.confidence),
                "reason_code": _dim(r.reason_code),
                "matched_attributes": [
                    {"dimension": _dim(a.dimension), "detail": a.detail}
                    for a in r.matched_attributes
                ],
                "conflicting_attributes": [
                    {"dimension": _dim(a.dimension), "detail": a.detail}
                    for a in r.conflicting_attributes
                ],
                "conflict_classes": [_dim(c) for c in r.conflict_classes],
                "missing_critical_attributes": [
                    _dim(d) for d in r.missing_critical_attributes
                ],
            })
        v2rec["actual_provider"] = result.actual_provider
        v2rec["actual_model"] = result.actual_model
        v2rec["fallback_used"] = result.fallback_used
        v2rec["fallback_reason"] = _dim(result.fallback_reason) \
            if result.fallback_reason else None
        v2rec["error_type"] = _dim(result.error_type) \
            if result.error_type else None
        v2rec["evaluation_started_at"] = result.evaluation_started_at
        v2rec["evaluation_finished_at"] = result.evaluation_finished_at
        v2rec["attempts"] = [
            {
                "provider": a.provider,
                "model": a.model,
                "status": _dim(a.status),
                "latency_ms": a.latency_ms,
                "prompt_tokens": (a.token_usage or {}).get("prompt_tokens"),
                "completion_tokens": (a.token_usage or {}).get("completion_tokens"),
                "finish_reason": a.finish_reason,
            }
            for a in result.attempts
        ]
        v2rec["runtime_config"] = {
            "primary_provider": runtime.config.primary_provider,
            "primary_model": runtime.config.primary_model,
            "fallback_provider": runtime.config.fallback_provider,
            "fallback_model": runtime.config.fallback_model,
            "temperature": runtime.config.temperature,
            "max_tokens": runtime.config.max_tokens,
            "request_timeout_seconds": runtime.config.request_timeout_seconds,
            "prompt_version": result.prompt_version,
        }
    except Exception:
        v2rec["exception"] = traceback.format_exc(limit=5)
        out["v2"] = v2rec
        return out

    # ---------------- persist + advisory classification ----------------
    try:
        records = build_semantic_decision_records_v2(
            run, price_result.assessments, outcomes
        )
        persist_semantic_decision_records_v2(run, records)
        record = load_semantic_decision(str(run.id), 0)
        if record is None:
            v2rec["advisory"] = "LOAD_FAILED: no persisted record"
        else:
            # The PERSISTED record is the UAT's authoritative evaluation
            # evidence (digest-verified load through the production entry).
            v2rec["persisted"] = {
                "evaluation_state": _dim(record.evaluation_state),
                "decision": _dim(record.decision) if record.decision else None,
                "confidence": _dim(record.confidence) if record.confidence else None,
                "reason_code": _dim(record.reason_code) if record.reason_code else None,
                "conflict_classes": [_dim(c) for c in record.conflict_classes],
                "authority_tier": _dim(record.authority_tier),
                "product_evidence_quality": _dim(record.product_evidence_quality),
                "relationship_authority": _dim(record.relationship_authority),
                "attempts": [
                    {
                        "role": _dim(a.role),
                        "provider": a.provider,
                        "model": a.model,
                        "outcome": _dim(a.outcome),
                        "latency_ms": a.latency_ms,
                        "prompt_tokens": a.prompt_tokens,
                        "completion_tokens": a.completion_tokens,
                        "finish_reason": a.finish_reason,
                    }
                    for a in record.attempts
                ],
                "contract_binding": [
                    record.semantic_contract_version, record.prompt_version,
                    record.input_schema_version, record.output_schema_version,
                    record.authority_contract_version,
                ],
            }
            classification = derive_v2_advisory_classification(
                assessment, record, None,
                run_id=str(run.id), assessment_index=0,
            )
            admissible = is_v2_review_admissible(
                assessment, record, None,
                run_id=str(run.id), assessment_index=0,
            )
            v2rec["advisory_class"] = _dim(classification.advisory_class) \
                if classification.advisory_class else None
            v2rec["admission_reason"] = _dim(classification.not_admitted_reason) \
                if classification.not_admitted_reason else None
            v2rec["human_review_admissible"] = admissible
            v2rec["admission_provenance"] = _dim(
                classification.admission_provenance
            ) if classification.admission_provenance else None
        run.transition_to(ResearchRunState.COMPLETED)
    except Exception:
        v2rec["persistence_exception"] = traceback.format_exc(limit=5)
    out["v2"] = v2rec
    return out


def main() -> None:
    results = []
    live_calls: list[int] = []
    for i, case in enumerate(CASES):
        target = TARGETS.get(case.get("target_id"), {"mpn": "?",
                                                     "description": "?"})
        try:
            res = evaluate_case(case, target, live_calls)
        except Exception:
            res = {
                "case_id": case["case_id"],
                "target": {"mpn": target["mpn"], "description": target["description"]},
                "case_exception": traceback.format_exc(limit=8),
            }
        results.append(res)
        line = (
            f"[{i + 1}/{len(CASES)}] {res['case_id']} "
            f"target={target['mpn'] or '(no MPN)'} "
        )
        if res.get("v1"):
            line += f"V1={res['v1']['decision']}/{res['v1']['rejection_reason']} "
        if res.get("v2"):
            v2 = res["v2"]
            if v2.get("evaluated"):
                line += (
                    f"V2={v2.get('decision')}/{v2.get('confidence')} "
                    f"advisory={v2.get('advisory_class') or v2.get('admission_reason')} "
                    f"calls={len(live_calls)}"
                )
            else:
                line += f"V2=NOT_EVALUATED ({v2.get('note', '')[:60]})"
        elif res.get("observation_build_note") and "ZERO" in res["observation_build_note"]:
            line += "V1=n/a (zero observations)"
        print(line, flush=True)
        # incremental save (a crash must not lose completed cases)
        json.dump(
            {"manifest_id": MANIFEST["manifest_id"], "results": results},
            open(os.path.join(ROOT, "tmp_rpuat_comparison_partial.json"), "w",
                 encoding="utf-8"),
            indent=1, ensure_ascii=False,
        )

    json.dump(
        {"manifest_id": MANIFEST["manifest_id"],
         "live_model_calls_made": len(live_calls),
         "live_budget_max": BUDGET,
         "results": results},
        open(os.path.join(ROOT, "tmp_rpuat_comparison.json"), "w",
             encoding="utf-8"),
        indent=1, ensure_ascii=False,
    )
    print(f"\nDONE: {len(results)} cases, {len(live_calls)} live model calls",
          flush=True)


if __name__ == "__main__":
    main()
