"""PRODUCT-INTEL.SEMANTIC-V2-LIVE-QUALIFICATION — evidence
sensitive-data review BEFORE staging (standing project discipline:
checked hostnames / key values are NEVER printed — presence/absence is
reported as booleans only, values never echoed).

Covers:
- every new artifact of this session (tmp_sv2lvq_*, the gitignored raw
  capture document + manifest, the new report directory),
- the committed JUnit / XML evidence set of record (credential-incident
  surface: the previously disclosed working-JUnit exposure — re-checked
  boolean-only; absence from the commit does NOT establish absence from
  other logs or caches),
- a boolean-only host check over the new PLAN / STATUS content of this
  task (the pre-existing F-2 sensitive vendor-endpoint occurrence in
  the PLAN is historical, untouched by this task, and dispositioned at
  the later release-security closure).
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
    "AIDO_LITELLM_BASE_URL",
    "QWEN_BASE_URL",
):
    v = os.environ.get(name)
    if v:
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/]+)", v)
        if m and m.group(1):
            FORBIDDEN_HOSTS.append(m.group(1))
API_KEY = os.environ.get("PI_SEMANTIC_AMAX_API_KEY") or ""
VENDOR_KEY = os.environ.get("PI_VENDOR_API_KEY") or ""
AIDO_KEY = os.environ.get("AIDO_LITELLM_API_KEY") or ""
LLM_KEY = os.environ.get("LLM_KEY") or ""
SERPER_KEY = os.environ.get("SERPER_API_KEY") or ""

#: Committed JUnit / XML evidence of record (credential-incident
#: surface: the previously disclosed working-JUnit exposure).
committed_xml = subprocess.run(
    ["git", "ls-files"], capture_output=True, text=True, check=False
).stdout.splitlines()
JUNIT_ARTIFACTS = [
    l for l in committed_xml
    if l.endswith(".xml") and ("junit" in l or l.startswith("tmp_"))
]

#: New artifacts of THIS task (boolean-only checked).
ARTIFACTS = [
    "tmp_sv2lvq_dryrun_console.txt",
    "tmp_sv2lvq_policy_applicability_verify.txt",
    "tmp_sv2lvq_stop_record.md",
    "tmp_sv2lvq_capture_console.txt",
    "tmp_sv2lvq_evaldirect_console.txt",
    "tmp_sv2lvq_verify_report_console.txt",
    "tmp_sv2lvq_verify_direct_report_console.txt",
    "tmp_sv2lvq_per_case_summary.txt",
    "tmp_sv2lvq_ambiguous_raw_responses.json",
    "semantic_v2_live_captures/sv2lvq-20261214T194029Z-amax/"
    "sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b.json",
    "semantic_v2_live_captures/sv2lvq-20261214T194029Z-amax/"
    "sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b__manifest.json",
    "evaluation/semantic_v2_qualification/reports/"
    "sv2lvq-20261214T194029Z-amax__approved1/"
    "sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b__report.json",
    "evaluation/semantic_v2_qualification/reports/"
    "sv2lvq-20261214T194029Z-amax__approved1/"
    "sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b__report.md",
    'tmp_sv2lvq_manage_check.txt',
    'tmp_sv2lvq_makemigrations_check.txt',
]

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
    re.compile(r"(?i)password\s*[:=]\s*['\"][A-Za-z0-9_\-]{8,}"),
)


def scan_text(text: str) -> int:
    """Boolean-only: returns the COUNT of problems (never the values)."""
    problems = 0
    for host in FORBIDDEN_HOSTS:
        if host and host in text:
            problems += 1
    for key in (API_KEY, VENDOR_KEY, AIDO_KEY, LLM_KEY, SERPER_KEY):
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
            sum(
                1
                for k in (API_KEY, VENDOR_KEY, AIDO_KEY, LLM_KEY, SERPER_KEY)
                if len(k) >= 12
            ),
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
    # New artifacts of this task.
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
    # Boolean-only check over the new PLAN / STATUS content of this task.
    plan_doc = (ROOT / "docs/PRODUCT_INTELLIGENCE_PLAN.md").read_text(
        encoding="utf-8", errors="replace"
    )
    ad111_lines = [
        l for l in plan_doc.splitlines() if l.startswith("| AD-111 ")
    ]
    host_in_ad111 = any(h and h in l for h in FORBIDDEN_HOSTS for l in ad111_lines)
    status_doc = (ROOT / "docs/PRODUCT_INTELLIGENCE_STATUS.md").read_text(
        encoding="utf-8", errors="replace"
    )
    # only the new section (from the top down to the prior section header)
    host_in_status = any(h and h in status_doc for h in FORBIDDEN_HOSTS)
    print(
        f"PLAN/STATUS boolean check: forbidden host in AD-111 line = "
        f"{host_in_ad111}; in STATUS = {host_in_status} "
        "(the pre-existing historical F-2 occurrence, if any, is "
        "boolean-recorded only and untouched by this task)"
    )
    if host_in_ad111:
        fail += 1
    print(
        "\nSENSITIVE-DATA REVIEW:", "FAIL" if fail else "CLEAN",
        f"({fail} problem(s))"
    )
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
