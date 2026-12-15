"""PRODUCT-INTEL.SEMANTIC-V2-F — evidence sensitive-data review BEFORE
staging (standing project discipline: checked hostnames / key values are
NEVER printed — presence/absence is reported as booleans only, values
never echoed).

Covers every new/changed artifact of this task: the new production +
test + evidence files and the docs updates.
"""
from __future__ import annotations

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

# New / changed artifacts of THIS task (boolean-only checked).
ARTIFACTS = [
    "product_intelligence/runs/semantic_v2_review_surface.py",
    "product_intelligence/runs/__init__.py",
    "product_intelligence/web/presentation.py",
    "product_intelligence/web/views.py",
    "product_intelligence/web/compact_quote_presentation.py",
    "product_intelligence/web/templates/web/research_detail.html",
    "product_intelligence/web/templates/web/_ai_candidate_card.html",
    "tests/web/test_semantic_v2_f_review_surface.py",
    "tests/runs/test_research_run_boundaries.py",
    "tests/research/test_price_aggregation_boundaries.py",
    "tests/research/test_research_identity_boundaries.py",
    "tmp_sv2f_workstream_a_inventory.md",
    "tmp_sv2f_render_scenarios.py",
    "docs/PRODUCT_INTELLIGENCE_STATUS.md",
    "docs/PRODUCT_INTELLIGENCE_PLAN.md",
]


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
    for name in ARTIFACTS:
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
    # The rendered-page evidence set (23 HTML pages + screenshots are
    # binary — the HTML set only is text-scanned).
    rendered = ROOT / "tmp_sv2f_rendered"
    n_html = 0
    for p in sorted(rendered.glob("*.html")):
        probs = scan_text(p.read_text(encoding="utf-8", errors="replace"))
        n_html += 1
        if probs:
            print(f"FAIL {p.name}: {probs} problem(s) [boolean-only]")
            fail += 1
    print(f"rendered HTML evidence: {n_html} scan-clean" if not fail else "see failures above")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
