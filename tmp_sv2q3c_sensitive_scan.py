"""PRODUCT-INTEL.SEMANTIC-V2-Q3-C-QUALIFICATION-READINESS — evidence
sensitive-data review (the project's standing discipline before commit;
strictly tightened vs the RECALL-RECOVERY scan of record: the checked
endpoint hostnames are NEVER printed — presence/absence is reported as
booleans only, values never echoed).

Rules (documented, same precedent as tmp_sv2rr_sensitive_scan.py):
  * API keys / bearer tokens / private key blocks: FAIL
  * the amax model-route base URL hostname and the production vendor
    base URL hostname: FAIL if present (the workstation LAN /
    production vendor endpoints must not be committed)
  * public source URLs (samsung.com, micron.com, retailer pages): OK —
    evidence provenance (recorded fixtures already carry them)
  * localhost / 127.0.0.1 / loopback records: OK (isolation)
  * sentinel hosts (.invalid) used by the controls: OK
  * the documented preview-fixture TEST CONSTANTS 'ab12cd34ef56' /
    'cd34ef56ab12' / 'tttttttttttt': OK (synthetic test placeholders)
  * the workstation temp path of the guarded evaluation databases: OK
    (development paths, per the RPUAT evidence precedent — never the
    repository development db, never the production database)
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FORBIDDEN_HOSTS = []
for name in ("PI_SEMANTIC_AMAX_BASE_URL", "PI_VENDOR_LOOKUP_BASE_URL"):
    v = os.environ.get(name)
    if v:
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/]+)", v)
        if m and m.group(1):
            FORBIDDEN_HOSTS.append(m.group(1))
API_KEY = os.environ.get("PI_SEMANTIC_AMAX_API_KEY") or ""
VENDOR_KEY = os.environ.get("PI_VENDOR_API_KEY") or ""

ALLOWED_FIXTURE_TOKENS = ("ab12cd34ef56", "cd34ef56ab12", "tttttttttttt")

ARTIFACTS = [
    "tmp_sv2q3c_work_plan.md",
    "tmp_sv2q3c_guard_negative_controls_transcript.json",
    "tmp_sv2q3c_negctl_normal.txt",
    "tmp_sv2q3c_negctl_O.txt",
    "tmp_sv2q3c_negctl_OO.txt",
    "tmp_sv2q3c_budget_smoke_transcript.txt",
    "tmp_sv2q3c_stage_digs_before.txt",
    "tmp_sv2q3c_reuse_budget.py",
    "tmp_sv2q3c_commercial_utility.py",
    "tmp_sv2q3c_commercial_utility_run.txt",
    "tmp_sv2q3c_commercial_utility.json",
    "tmp_sv2q3c_commercial_utility_pages/FIXTURE-001-SHAPE.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-001.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-002.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-005.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-007.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-071.html",
    "tmp_sv2q3c_commercial_utility_pages/RPUAT-072.html",
    "tmp_sv2q3c_prompt_identity_check.txt",
    "tmp_sv2q3c_corpus_seal_check.txt",
    "tmp_sv2q3c_no_capture_check.txt",
    "tmp_sv2q3c_live_capture_dryrun_21.txt",
    "tmp_sv2q3c_qualification_readiness_matrix.md",
    "tmp_sv2q3c_variant_sv2g_next_scope.md",
    "tmp_sv2q3c_scripts_preserved/MANIFEST.json",
    "tmp_sv2rr_db_guard.py",
    "tmp_sv2rr_negative_controls.py",
    "tmp_rpuat_compare.py",
    "tmp_rpuat_compare_finish.py",
    "tmp_rpuat_web_uat.py",
    "tmp_sv2rr_prompt_ab.py",
    "tmp_sv2rr_prompt_ab_rr1.py",
    "tests/test_tmp_sv2rr_eval_db_guard.py",
    "tests/test_tmp_sv2q3c_reuse_budget.py",
]

KEY_PATTERNS = (
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)authorization\s*[:=]\s*['\"]?[\w\-\.]{20,}"),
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
    if API_KEY and len(API_KEY) >= 12 and API_KEY in text:
        problems.append("model-route API key material present")
    if VENDOR_KEY and len(VENDOR_KEY) >= 12 and VENDOR_KEY in text:
        problems.append("vendor API key material present")
    for pat in KEY_PATTERNS:
        for m in pat.finditer(text):
            snippet = m.group(0)
            if any(tok in snippet for tok in ALLOWED_FIXTURE_TOKENS):
                continue
            problems.append(f"key-pattern hit: {snippet[:40]}…")
    return problems


def main() -> int:
    fail = 0
    print(f"forbidden hostnames checked: {len(FORBIDDEN_HOSTS)} "
          f"(model-route api key checked: {bool(API_KEY)}; "
          f"vendor api key checked: {bool(VENDOR_KEY)}) "
          f"[values never echoed]")
    for name in ARTIFACTS:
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
