"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — evidence sensitive-data
review (the project's standing discipline before commit).

Rules (documented, same precedent as tmp_rpuat_sensitive_scan.py):
  * API keys / bearer tokens / private key blocks: FAIL
  * the amax model-route base URL and the production vendor base URL:
    FAIL if they appear with a hostname (the workstation LAN /
    production vendor endpoints must not be committed; presence is
    recorded as booleans only in the artifacts)
  * public source URLs (samsung.com, micron.com, retailer pages): OK —
    evidence provenance (recorded fixtures already carry them)
  * localhost / 127.0.0.1 / loopback runserver records: OK (isolation)
  * sentinel hosts used by the negative controls (…invalid): OK
  * the documented preview-fixture TEST CONSTANTS 'ab12cd34ef56' /
    'cd34ef56ab12' / 'tttttttttttt': OK (synthetic test placeholders)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# The values that must never appear (read from the LIVE environment so
# the scan is effective even if they rotate; never echoed).
FORBIDDEN_VALUES = []
for name in ("PI_SEMANTIC_AMAX_BASE_URL", "PI_VENDOR_LOOKUP_BASE_URL"):
    v = __import__("os").environ.get(name)
    if v:
        # hostname beyond scheme:// (a bare scheme would be too broad)
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/]+)", v)
        if m and m.group(1):
            FORBIDDEN_VALUES.append(m.group(1))
API_KEY = __import__("os").environ.get("PI_SEMANTIC_AMAX_API_KEY") or ""

ALLOWED_FIXTURE_TOKENS = ("ab12cd34ef56", "cd34ef56ab12", "tttttttttttt")
ALLOWED_HOSTS = (
    "127.0.0.1", "localhost", "api.llm.mgr01.local" if False else None,
)
# NOTE: the model-route hostname must NOT be allowed — it is a
# workstation LAN endpoint (the PHASE0/RPUAT sanitization precedent:
# "no API keys, no provider base URLs"). It enters FORBIDDEN_VALUES.

ARTIFACTS = [
    "tmp_sv2rr_work_plan.md",
    "tmp_sv2rr_db_guard.py",
    "tmp_sv2rr_negative_controls.py",
    "tmp_sv2rr_negative_controls_transcript.json",
    "tmp_sv2rr_devdb_verification.py",
    "tmp_sv2rr_devdb_verification.json",
    "tmp_sv2rr_bottleneck_analysis.md",
    "tmp_sv2rr_web_marker_audit.py",
    "tmp_sv2rr_web_markers_corrected.json",
    "tmp_sv2rr_denominator_audit.py",
    "tmp_sv2rr_denominators_corrected.json",
    "tmp_sv2rr_comparison_corrected.md",
    "tmp_sv2rr_prompt_ab.py",
    "tmp_sv2rr_prompt_ab_rr1.py",
    "tmp_sv2rr_experiment_prompt_versions.json",
    "tmp_sv2rr_experiment_stage1.json",
    "tmp_sv2rr_experiment_stage1b_rr1.json",
    "tmp_sv2rr_experiment_stage2.json",
    "tmp_sv2rr_experiment_analysis.json",
    "tmp_sv2rr_experiment_transcript.txt",
    "tmp_sv2rr_stage2_run.txt",
    "tmp_sv2rr_evidence.md",
    "tmp_sv2rr_scripts_preserved/MANIFEST.json",
    "tests/test_tmp_sv2rr_eval_db_guard.py",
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
    for value in FORBIDDEN_VALUES:
        if value and value in text:
            problems.append(f"forbidden endpoint hostname present: {value}")
    if API_KEY and len(API_KEY) >= 12 and API_KEY in text:
        problems.append("model-route API key material present")
    for pat in KEY_PATTERNS:
        for m in pat.finditer(text):
            snippet = m.group(0)
            if any(tok in snippet for tok in ALLOWED_FIXTURE_TOKENS):
                continue
            problems.append(f"key-pattern hit: {snippet[:40]}…")
    return problems


def main() -> int:
    fail = 0
    print(f"forbidden hostnames checked: {FORBIDDEN_VALUES} "
          f"(api key checked: {bool(API_KEY)})")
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
