"""SEMANTIC-V2-REAL-PRODUCT-UAT — evidence sensitive-data review.

Scans every UAT evidence artifact for credential / token / key material
and private network identifiers before commit (the project's standing
sensitive-data review discipline). Prints a per-file verdict; exits
non-zero if anything suspicious is found.

Rules (documented):
  * API keys / bearer tokens / private key blocks: FAIL
  * the amax base URL and vendor base URL: FAIL if they appear with a
    hostname beyond scheme:// (the workstation LAN / production vendor
    endpoints must not be committed — the PHASE0 UAT sanitization
    precedent: "no API keys, no provider base URLs")
  * public source URLs (samsung.com, micron.com, retailer pages): OK —
    they are the evidence provenance itself (recorded fixtures carry
    them already)
  * localhost / 127.0.0.1 references: OK (isolation records)
  * the preview-fixture TEST CONSTANTS 'ab12cd34ef56' /
    'cd34ef56ab12' / 'tttttttttttt' (tests/scripts/test_preview_fixtures_safety.py
    synthetic placeholder tokens — they surface in the 33-node
    baseline failure output; the same strings appear in the committed
    B2-B-FU1 full-run console of record, which was sensitive-
    data-reviewed clean): OK (documented test fixtures, not
    credentials)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Documented test-fixture constants (see the rule above): these
# placeholder tokens are synthetic 12-hex-character values in the
# preview-fixture safety test source (tests/scripts/
# test_preview_fixtures_safety.py), not credentials.
ALLOWED_FIXTURE_TOKENS = ("ab12cd34ef56", "cd34ef56ab12", "tttttttttttt")

ARTIFACTS = [
    "tmp_rpuat_case_manifest.json",
    "tmp_rpuat_case_manifest.md",
    "tmp_rpuat_build_manifest.py",
    "tmp_rpuat_compare.py",
    "tmp_rpuat_compare_run.txt",
    "tmp_rpuat_comparison.json",
    "tmp_rpuat_comparison.md",
    "tmp_rpuat_build_comparison_md.py",
    "tmp_rpuat_web_uat.py",
    "tmp_rpuat_gap_matrix.md",
    "tmp_rpuat_gap_matrix.json",
    "tmp_rpuat_build_gap_matrix.py",
    "tmp_rpuat_evidence.md",
    "tmp_rpuat_compare_finish.py",
    "tmp_rpuat_compare_finish_run.txt",
    "tmp_rpuat_compare_fix_run.txt",
    "tmp_rpuat_compare_fix_run2.txt",
    "tmp_rpuat_col_base_nodes.txt",
    "tmp_rpuat_col_cur_nodes.txt",
    "tmp_rpuat_col_diff.txt",
    "tmp_rpuat_full_run.txt",
    "tmp_rpuat_full_failed_sorted.txt",
    "tmp_rpuat_failed_reconciliation.txt",
    "tmp_rpuat_build_manifest_md.py",
]

KEY_PATTERNS = [
    (r"sk-[A-Za-z0-9]{16,}", "API key material"),
    (r"AIza[0-9A-Za-z_-]{30,}", "Google API key material"),
    (r"BEGIN (RSA|EC|OPENSSH) PRIVATE KEY", "private key block"),
    (r"Bearer\s+[A-Za-z0-9._\-]{20,}", "bearer token"),
    (r"(?i)(api[_-]?key|apikey|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}",
     "key/secret assignment"),
    (r"PI_SEMANTIC_AMAX_API_KEY=\S+", "inline credential"),
    (r"PI_SEMANTIC_AMAX_BASE_URL=(?!http://127\.)\S+", "provider base URL with value"),
    (r"PI_VENDOR_LOOKUP_BASE_URL=(?!http://127\.)\S+", "vendor base URL with value"),
    (r"http://api\.[a-z0-9.\-]+\.local/", "workstation LAN endpoint"),
    (r"157\.\d{1,3}\.\d{1,3}\.\d{1,3}", "production vendor IP"),
]


def main() -> int:
    failed = 0
    # (fixture-token filtering is applied below)
    for name in ARTIFACTS:
        p = ROOT / name
        if not p.exists():
            print(f"MISSING  {name}")
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = []
        for pat, label in KEY_PATTERNS:
            for m in re.finditer(pat, text):
                if any(tok in m.group(0) for tok in ALLOWED_FIXTURE_TOKENS):
                    continue  # documented preview-fixture test constant
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"    L{line} {label}: {m.group(0)[:60]}")
        if hits:
            failed += 1
            print(f"FAIL     {name}")
            print("\n".join(hits[:20]))
        else:
            print(f"CLEAN    {name}")
    # the web uat artifacts (html + screenshots + results)
    art = ROOT / "tmp_rpuat_web_uat_artifacts"
    if art.exists():
        for p in sorted(art.rglob("*")):
            if p.is_file() and p.suffix in (".html", ".json", ".log", ".txt"):
                text = p.read_text(encoding="utf-8", errors="replace")
                hits = [label for pat, label in KEY_PATTERNS
                        if re.search(pat, text)]
                if hits:
                    failed += 1
                    print(f"FAIL     {p.relative_to(ROOT)}: {hits}")
                else:
                    print(f"CLEAN    {p.relative_to(ROOT)}")
    print()
    if failed:
        print(f"SENSITIVE-DATA REVIEW: {failed} file(s) FAILED")
        return 1
    print("SENSITIVE-DATA REVIEW: all artifacts clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
