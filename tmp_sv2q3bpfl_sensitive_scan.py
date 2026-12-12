"""PRODUCT-INTEL.SEMANTIC-V2-QUALIFICATION-FINAL-PREFLIGHT — evidence
sensitive-data review + the credential-incident JUnit record
(standing project discipline: checked hostnames / key values are NEVER
printed — presence/absence is reported as booleans only, values never
echoed).

This scan additionally records the previously disclosed working-JUnit
credential exposure: the committed JUnit evidence set is re-checked
boolean-only over ALL committed *.xml artifacts (absence from the
commit does NOT establish absence from other logs or caches — the
record states exactly that).
"""
from __future__ import annotations

import os
import re
import subprocess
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

#: Committed JUnit / XML evidence of record (the credential-incident
#: surface: the previously disclosed working-JUnit exposure).
committed_xml = subprocess.run(
    ["git", "ls-files"], capture_output=True, text=True, check=False
).stdout.splitlines()
JUNIT_ARTIFACTS = [
    l for l in committed_xml
    if l.endswith(".xml") and ("junit" in l or l.startswith("tmp_"))
]

#: New / changed artifacts of THIS task (boolean-only checked).
ARTIFACTS = [
    "tmp_sv2q3bpfl_work_plan.md",
    "tmp_sv2q3bpfl_col_base.txt",
    "tmp_sv2q3bpfl_policy_approved_applicability.txt",
    "tmp_sv2q3bpfl_policy_approved_nocapture_console.txt",
    "tmp_sv2q3bpfl_live_capture_dryrun_21.txt",
    "tmp_sv2q3bpfl_invariance_digs.txt",
    "evaluation/semantic_v2_qualification/policy/qualification_policy_approved_1.json",
    "tests/evaluation/semantic_v2/test_q3bpfl_live_capture_append_only.py",
    "tests/evaluation/semantic_v2/test_q3bpfl_qualification_policy_approved.py",
    "product_intelligence/evaluation/semantic_v2/live_capture.py",
    "docs/PRODUCT_INTELLIGENCE_STATUS.md",
]
import glob

for pat in (
    "tmp_sv2q3bpfl_*",
    "tmp_sv2q3bpfl_policy_approved_nocapture/*",
):
    for p in sorted(glob.glob(str(ROOT / pat))):
        if not Path(p).is_file():
            continue  # directories are covered by their inner globs
        rel = str(Path(p).relative_to(ROOT))
        # the scanner itself + its own result + the STATUS scratch
        # (content already merged into STATUS) are not evidence.
        if rel in (
            "tmp_sv2q3bpfl_sensitive_scan.py",
            "tmp_sv2q3bpfl_sensitive_scan_result.txt",
        ):
            continue
        ARTIFACTS.append(rel)

ALLOWED_FIXTURE_TOKENS = (
    "ab12cd34ef56",
    "cd34ef56ab12",
    "tttttttttttt",
    "sk-fu1-synthetic",
    "sentinel-not-a-real-key",
)

KEY_PATTERNS = (
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)authorization\s*[:=]\s*['\"]?[\w\-\.]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
)


def scan_text(text: str) -> int:
    """Boolean-only: returns the COUNT of problems (never the values)."""
    problems = 0
    for host in FORBIDDEN_HOSTS:
        if host and host in text:
            problems += 1
    for key in (API_KEY, VENDOR_KEY, AIDO_KEY):
        if key and len(key) >= 12 and key in text:
            problems += 1
    for pat in KEY_PATTERNS:
        for m in pat.finditer(text):
            snippet = m.group(0)
            if any(tok in snippet for tok in ALLOWED_FIXTURE_TOKENS):
                continue
            problems += 1
    return problems


def main() -> int:
    fail = 0
    print(
        "forbidden hostnames checked: %d (ambient credential values "
        "checked: %d) [values never echoed]"
        % (
            len(FORBIDDEN_HOSTS),
            sum(1 for k in (API_KEY, VENDOR_KEY, AIDO_KEY) if len(k) >= 12),
        )
    )
    # Credential-incident record: the committed JUnit/XML evidence set.
    n_clean = 0
    for name in JUNIT_ARTIFACTS:
        p = ROOT / name
        if not p.exists():
            print(f"MISSING committed xml {name}")
            fail += 1
            continue
        probs = scan_text(p.read_text(encoding="utf-8", errors="replace"))
        if probs:
            print(f"FAIL committed {name}: {probs} problem(s) [boolean-only]")
            fail += 1
        else:
            n_clean += 1
    print(
        f"committed JUnit/XML evidence of record: {n_clean}/{len(JUNIT_ARTIFACTS)} "
        "scan-clean (boolean-only; absence from the commit does NOT "
        "establish absence from other logs or caches)"
    )
    # New / changed artifacts of this task.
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
        probs = scan_text(p.read_text(encoding="utf-8", errors="replace"))
        if probs:
            print(f"FAIL {name}: {probs} problem(s) [boolean-only]")
            fail += 1
        else:
            print(f"clean {name} ({p.stat().st_size} bytes)")
    # Boolean-only check that no forbidden host entered the new PLAN /
    # STATUS content of this task.
    plan_doc = (ROOT / "docs/PRODUCT_INTELLIGENCE_PLAN.md").read_text(
        encoding="utf-8", errors="replace"
    )
    ad110_lines = [
        l for l in plan_doc.splitlines() if l.startswith("| AD-110 ")
    ]
    host_in_ad110 = any(
        h and h in l for h in FORBIDDEN_HOSTS for l in ad110_lines
    )
    status_doc = (ROOT / "docs/PRODUCT_INTELLIGENCE_STATUS.md").read_text(
        encoding="utf-8", errors="replace"
    )
    host_in_status = any(h and h in status_doc for h in FORBIDDEN_HOSTS)
    print(
        f"PLAN/STATUS boolean check: forbidden host in AD-110 line = "
        f"{host_in_ad110}; in STATUS = {host_in_status}"
    )
    if host_in_ad110 or host_in_status:
        fail += 1
    print(
        "\nSENSITIVE-DATA REVIEW + CREDENTIAL-INCIDENT JUNIT RECORD:",
        "FAIL" if fail else "CLEAN",
        f"({fail} problem(s))",
    )
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
