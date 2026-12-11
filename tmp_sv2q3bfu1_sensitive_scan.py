"""PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE — evidence
sensitive-data review (the project's standing discipline before commit;
same precedent as tmp_sv2q3c_sensitive_scan.py: the checked endpoint
hostnames / key values are NEVER printed — presence/absence is reported
as booleans only, values never echoed).

Additional discipline of record: the retirement negative-control child
processes run under a MINIMAL environment (no ambient variables
inherited), so no ambient credential value can enter a failure repr /
JUnit artifact — this scan verifies that over the full new / changed
set.
"""
from __future__ import annotations

import glob
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FORBIDDEN_HOSTS = []
for name in (
    "PI_SEMANTIC_AMAX_BASE_URL",
    "PI_VENDOR_LOOKUP_BASE_URL",
    "PI_VENDOR_API_BASE_URL",
):
    v = os.environ.get(name)
    if v:
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/]+)", v)
        if m and m.group(1):
            FORBIDDEN_HOSTS.append(m.group(1))
API_KEY = os.environ.get("PI_SEMANTIC_AMAX_API_KEY") or ""
VENDOR_KEY = os.environ.get("PI_VENDOR_API_KEY") or ""
AIDO_KEY = os.environ.get("AIDO_LITELLM_API_KEY") or ""

ALLOWED_FIXTURE_TOKENS = ("ab12cd34ef56", "cd34ef56ab12", "tttttttttttt")

ARTIFACTS = [
    "tmp_sv2q3bfu1_work_plan.md",
    "tmp_sv2q3bfu1_col_base.txt",
    "tmp_sv2q3bfu1_runner_diff_since_fu1.txt",
    "tmp_sv2q3bfu1_q3b_fu1.xml",
    "tmp_sv2q3bfu1_live_capture_dryrun_21.txt",
    "tmp_sv2q3bfu1_policy_metric_interpretation.md",
    "tmp_sv2q3bfu1_policy_draft2_applicability.txt",
    "tmp_sv2q3bfu1_policy_draft2_nocapture_console.txt",
    "tmp_sv2q3bfu1_exposure_reconciliation.md",
    "tmp_sv2q3bfu1_execution_preparation.md",
    "tmp_sv2q3bfu1_retirement_negative_controls.py",
    "tmp_sv2q3bfu1_retirement_negative_controls_transcript.json",
    "tmp_sv2q3bfu1_retirement.xml",
    "tmp_sv2q3bfu1_retirement_isolated.txt",
    "tmp_sv2q3bfu1_retirement_isolated.xml",
    "tmp_sv2q3bfu1_p5iso.xml",
    "tmp_sv2q3bfu1_focused.xml",
    "tmp_sv2q3bfu1_focused_console.txt",
    "evaluation/semantic_v2_qualification/policy/qualification_policy_draft_2.json",
    "tests/test_tmp_sv2q3bfu1_retirement.py",
    "tmp_sv2rr_prompt_ab.py",
    "tmp_sv2rr_prompt_ab_rr1.py",
    "tmp_sv2rr_db_guard.py",
    "tests/test_tmp_sv2rr_eval_db_guard.py",
    "docs/PRODUCT_INTELLIGENCE_STATUS.md",
    # NOTE (documented disposition, precedent tmp_sv2q3c_sensitive_scan): the
    # PLAN is NOT scanned as a whole because it carries the PRE-EXISTING
    # F-2 sensitive vendor-endpoint occurrence of record (line 4580 at the
    # reviewed SHA — untouched by this task; the AD-109 line inserted by
    # this task contains no endpoint value — verified boolean-only below).
    # Its disposition remains with the later release-security closure.
]
for pat in (
    "tmp_sv2q3bfu1_policy_draft2_nocapture/*",
    "tmp_sv2q3bfu1_negctl_normal/*",
    "tmp_sv2q3bfu1_negctl_O/*",
    "tmp_sv2q3bfu1_negctl_OO/*",
    "tmp_sv2q3bfu1_full_*",
):
    for p in sorted(glob.glob(str(ROOT / pat))):
        ARTIFACTS.append(str(Path(p).relative_to(ROOT)))

KEY_PATTERNS = (
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)authorization\s*[:=]\s*['\"]?[\w\-\.]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
)


def scan_file(path: Path) -> list[str]:
    problems = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return [f"unreadable: {e}"]
    for i, host in enumerate(FORBIDDEN_HOSTS):
        if host and host in text:
            problems.append(f"forbidden endpoint hostname #{i} present")
    for i, key in enumerate((API_KEY, VENDOR_KEY, AIDO_KEY)):
        if key and len(key) >= 12 and key in text:
            problems.append(f"ambient credential value #{i} present")
    for pat in KEY_PATTERNS:
        for m in pat.finditer(text):
            snippet = m.group(0)
            if any(tok in snippet for tok in ALLOWED_FIXTURE_TOKENS):
                continue
            if "sentinel-not-a-real-key" in snippet:
                continue
            problems.append(f"key-pattern hit: {snippet[:40]}…")
    return problems


def main() -> int:
    fail = 0
    print(f"forbidden hostnames checked: {len(FORBIDDEN_HOSTS)} "
          f"(ambient credential values checked: "
          f"{sum(1 for k in (API_KEY, VENDOR_KEY, AIDO_KEY) if len(k) >= 12)}"
          f") [values never echoed]")
    # Boolean-only check over the PLAN (the pre-existing F-2 occurrence is
    # documented above): it exists in the committed PLAN (unchanged by this
    # task) and is ABSENT from the AD-109 line this task inserted.
    plan_text = (ROOT / "docs/PRODUCT_INTELLIGENCE_STATUS.md").read_text(
        encoding="utf-8", errors="replace")
    plan_doc = (ROOT / "docs/PRODUCT_INTELLIGENCE_PLAN.md").read_text(
        encoding="utf-8", errors="replace")
    host_in_status = any(h and h in plan_text for h in FORBIDDEN_HOSTS)
    ad109_lines = [l for l in plan_doc.splitlines() if l.startswith("| AD-109 ")]
    host_in_ad109 = any(h and h in l for h in FORBIDDEN_HOSTS for l in ad109_lines)
    host_in_plan_committed = any(h and h in plan_doc for h in FORBIDDEN_HOSTS)
    print(f"PLAN boolean check: pre-existing occurrence present in "
          f"committed PLAN = {host_in_plan_committed} (untouched, of record); "
          f"in the AD-109 line of this task = {host_in_ad109}; in STATUS = "
          f"{host_in_status}")
    if host_in_ad109 or host_in_status:
        fail += 1
    seen = set()
    for name in ARTIFACTS:
        if name in seen:
            continue
        seen.add(name)
        p = ROOT / name
        if not p.exists():
            print(f"MISSING {name}")
            fail += 1
            continue
        probs = scan_file(p)
        if probs:
            print(f"FAIL {name}: {probs}")
            fail += 1
        else:
            print(f"clean {name} ({p.stat().st_size} bytes)")
    print("\nSENSITIVE-DATA REVIEW:", "FAIL" if fail else "CLEAN",
          f"({fail} problem(s))")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
