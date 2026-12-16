"""Boolean-only sensitive-data scan for SV2-F-FU1 (repo convention).

Scans the new/changed artifacts of this task for credential-shaped
content. Prints BOOLEAN results only — values are NEVER echoed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

TARGETS = [
    "tests/web/test_semantic_v2_f_fu1_surface_binding.py",
    "tmp_sv2ffu1_render_scenarios.py",
    "tmp_sv2ffu1_before_run.txt",
    "tmp_sv2ffu1_full_run.txt",
    "tmp_sv2ffu1_focused_final.txt",
    "tmp_sv2ffu1_col_cur_perfile.txt",
    "tmp_sv2ffu1_failed_reconciliation.txt",
]
# The rendered corrective evidence (every page + manifest).
RENDERED = ROOT / "tmp_sv2ffu1_rendered"

PATTERNS = {
    "sk_api_key_shape": re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
    "openai_key_shape": re.compile(r"\b[A-Za-z0-9]{20,}\.[A-Za-z0-9]{20,}\.[A-Za-z0-9_-]{20,}\b"),
    "bearer_token": re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{16,}", re.I),
    "password_assignment": re.compile(r"\bpassword\s*[:=]\s*['\"][^'\"]{8,}", re.I),
    "secret_assignment": re.compile(r"\bsecret\s*[:=]\s*['\"][^'\"]{8,}", re.I),
    "api_key_assignment": re.compile(r"\bapi[_-]?key\s*[:=]\s*['\"][^'\"]{8,}", re.I),
    "private_key_block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "aws_key_shape": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "connection_string_credential": re.compile(
        r"://[^/\s:@'\"\]]+:[^/\s@'\"\]]+@", re.I
    ),
    "jwt_shape": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
}

def scan_text(text: str) -> dict:
    return {name: bool(pat.search(text)) for name, pat in PATTERNS.items()}

results: dict = {}
for rel in TARGETS:
    p = ROOT / rel
    if not p.exists():
        results[rel] = {"present": False}
        continue
    r = scan_text(p.read_text(encoding="utf-8", errors="replace"))
    r["present"] = True
    r["clean"] = not any(r.values())
    results[rel] = r

rendered_pages = sorted(RENDERED.glob("*.html")) if RENDERED.exists() else []
for p in rendered_pages:
    r = scan_text(p.read_text(encoding="utf-8", errors="replace"))
    r["present"] = True
    r["clean"] = not any(r.values())
    results[str(p.relative_to(ROOT))] = r
if RENDERED.exists():
    for mf in ("render_manifest.json", "isolation.json", "scenarios.json", "runserver.log"):
        p = RENDERED / mf
        if p.exists():
            r = scan_text(p.read_text(encoding="utf-8", errors="replace"))
            r["present"] = True
            r["clean"] = not any(r.values())
            results[str(p.relative_to(ROOT))] = r

overall_clean = all(v.get("clean", True) for v in results.values() if v.get("present"))
out = {"targets_scanned": sum(1 for v in results.values() if v.get("present")),
       "any_hit": {k: {n: v for n, v in val.items() if n in PATTERNS and val.get(n)}
                   for k, val in results.items() if val.get("present") and any(val.values())},
       "OVERALL_CLEAN": overall_clean}
(ROOT / "tmp_sv2ffu1_sensitive_scan_result.txt").write_text(
    json.dumps(out, indent=1), encoding="utf-8"
)
print(json.dumps({"targets": out["targets_scanned"], "OVERALL_CLEAN": out["OVERALL_CLEAN"]}))
