"""SEMANTIC-V2-REAL-PRODUCT-UAT — bounded completion pass: the 5
budget-exhausted eligible cases (RPUAT-069/071/072/073/074). Total live
calls for the UAT become 65 (the original 60 + this bounded 5). No new
cases are added; only the NOT_EVALUATED_BUDGET rows are replaced by
actual evaluations.

RECALL-RECOVERY Workstream A correction of record: the hardcoded ambient
evaluation-db path (a pre-guard continuation WITHOUT ownership
verification) is replaced by the explicit RPUAT_EVAL_DB supply + the
guard's ownership verification (outside the repository, under the OS
temp directory, recorded UAT-owned prefix, SQLite header) BEFORE any
Django import; a missing or unverified database is refused fail-closed.
The original bytes are preserved under tmp_sv2rr_scripts_preserved/.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from tmp_sv2rr_db_guard import (  # noqa: E402
    install_guarded_environment,
    verify_uat_owned_db,
)

# Continuation of the Workstream B evaluation DB is permitted ONLY via an
# explicitly supplied, ownership-verified path (the recorded UAT-owned
# evaluation db of tmp_rpuat_evidence.md; never an arbitrary existing
# database, never inherited from the ambient environment).
WORKB_DB = os.environ.get("RPUAT_EVAL_DB")
if not WORKB_DB:
    raise SystemExit(
        "usage: RPUAT_EVAL_DB=<verified UAT-owned eval db> python "
        "tmp_rpuat_compare_finish.py (a hardcoded / unverified continuation "
        "path is refused — RECALL-RECOVERY Workstream A)"
    )
_db_path = verify_uat_owned_db(WORKB_DB)
_ambient = install_guarded_environment(_db_path)
print(f"[isolation] continuing verified UAT-owned evaluation db: {_db_path}"
      f" (ambient removed: vendor_lookup="
      f"{_ambient['PI_VENDOR_LOOKUP_BASE_URL']} PI_SQLITE_PATH="
      f"{_ambient['PI_SQLITE_PATH']})", flush=True)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import importlib.util

spec = importlib.util.spec_from_file_location("cmp", os.path.join(ROOT, "tmp_rpuat_compare.py"))
cmp = importlib.util.module_from_spec(spec)
# NOTE: executing cmp re-runs ITS guarded isolation block. The cmp module
# sees RPUAT_EVAL_DB already verified + installed in the environment and
# continues the SAME verified db (its guard verifies it a second time —
# the double verification is deliberate: each process entry point
# independently refuses unsafe configurations).
spec.loader.exec_module(cmp)

DONE = {"RPUAT-069", "RPUAT-071", "RPUAT-072", "RPUAT-073", "RPUAT-074"}
# the bounded +5 ceiling (total 65 live calls for the UAT)
cmp.BUDGET = cmp.BUDGET + len(DONE)
data = json.loads(
    open(os.path.join(ROOT, "tmp_rpuat_comparison.json"),
         encoding="utf-8").read()
)
live_calls = list(range(data["live_model_calls_made"]))  # 60 already
replaced = []
for r in data["results"]:
    if r["case_id"] in DONE and not (r.get("v2") or {}).get("evaluated"):
        case = next(c for c in cmp.MANIFEST["cases"] if c["case_id"] == r["case_id"])
        target = cmp.TARGETS.get(case["target_id"],
                                 {"mpn": "?", "description": "?"})
        fresh = cmp.evaluate_case(case, target, live_calls)
        # keep the original recorded/expected fields from the first pass
        fresh["v2"]["budget_completion"] = True
        r.update({k: fresh[k] for k in
                  ("v1", "s2a_state", "s2a_substate", "s2a_primary_signal",
                   "v2_eligible", "v2", "observed_fields",
                   "observation_build_note") if k in fresh})
        replaced.append((r["case_id"],
                         (r.get("v2") or {}).get("decision"),
                         (r.get("v2") or {}).get("confidence"),
                         (r.get("v2") or {}).get("advisory_class")
                         or (r.get("v2") or {}).get("admission_reason")))

data["live_model_calls_made"] = len(live_calls)
data["budget_completion_note"] = (
    "RPUAT-069/071/072/073/074 were NOT_EVALUATED_BUDGET in the first "
    "pass (the 60-call ceiling was reached); this bounded +5 pass "
    "evaluated them on the same isolated evaluation DB. Total live "
    f"calls: {len(live_calls)}."
)
json.dump(data, open(os.path.join(ROOT, "tmp_rpuat_comparison.json"), "w",
                     encoding="utf-8"), indent=1, ensure_ascii=False)
print("replaced:", replaced)
print("total live calls now:", data["live_model_calls_made"])
