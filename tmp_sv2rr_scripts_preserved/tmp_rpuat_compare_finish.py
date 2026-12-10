"""SEMANTIC-V2-REAL-PRODUCT-UAT — bounded completion pass: the 5
budget-exhausted eligible cases (RPUAT-069/071/072/073/074). Total live
calls for the UAT become 65 (the original 60 + this bounded 5). No new
cases are added; only the NOT_EVALUATED_BUDGET rows are replaced by
actual evaluations.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.environ.pop("PI_VENDOR_LOOKUP_BASE_URL", None)
# Reuse the Workstream B evaluation DB so every run of the UAT lives in
# ONE isolated database (the path of record from the comparison run).
WORKB_DB = r"C:\Users\LEVIN-Z\AppData\Local\Temp\tmp_rpuat_evaldb_1bytnrjw\rpuat.sqlite3"
os.environ["PI_SQLITE_PATH"] = WORKB_DB
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import importlib.util

spec = importlib.util.spec_from_file_location("cmp", os.path.join(ROOT, "tmp_rpuat_compare.py"))
cmp = importlib.util.module_from_spec(spec)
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
