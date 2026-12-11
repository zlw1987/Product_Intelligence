"""PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE —
Workstream A: the executable retirement negative-control transcript.

Runs the FOUR actual retired entry points
(``tmp_sv2rr_prompt_ab.py`` stage1 / stage2 / smoke, and
``tmp_sv2rr_prompt_ab_rr1.py``) in a controlled minimal environment
(model route CONFIGURED at a non-routable sentinel; the live-call
ceiling PERMITTING calls — so only the retirement refusal can explain
the absence of transport activity) in normal, ``-O`` and ``-OO``
modes, and records for each: exit code, the bounded refusal, the
absence of any stage-start / budget log, and the absence of any stage
artifact. Offline only; zero live model calls.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SENTINEL_BASE_URL = "http://127.0.0.1:9"
SENTINEL_API_KEY = "sentinel-not-a-real-key"
ENTRIES = [
    ("tmp_sv2rr_prompt_ab.py", ("stage1",)),
    ("tmp_sv2rr_prompt_ab.py", ("stage2",)),
    ("tmp_sv2rr_prompt_ab.py", ("smoke",)),
    ("tmp_sv2rr_prompt_ab_rr1.py", ()),
]


def run_entry(mode_args, script, argv, outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "SYSTEMDRIVE": os.environ.get("SYSTEMDRIVE", ""),
        "TEMP": os.environ.get("TEMP", ""),
        "TMP": os.environ.get("TMP", ""),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PI_SEMANTIC_AMAX_BASE_URL": SENTINEL_BASE_URL,
        "PI_SEMANTIC_AMAX_API_KEY": SENTINEL_API_KEY,
        "SV2RR_LIVE_CALL_CEILING": "3",
        "SV2RR_STAGE1_OUT": str(outdir / "stage1.json"),
        "SV2RR_STAGE1B_OUT": str(outdir / "stage1b.json"),
        "SV2RR_STAGE2_OUT": str(outdir / "stage2.json"),
        "SV2RR_TRANSCRIPT_OUT": str(outdir / "transcript.txt"),
    }
    console = outdir / (f"{script}_{argv[0] if argv else 'main'}.txt")
    with open(console, "w", encoding="utf-8") as fh:
        proc = subprocess.run(
            [sys.executable, *mode_args, str(ROOT / script), *argv],
            cwd=str(ROOT), env=env, stdout=fh, stderr=subprocess.STDOUT,
            timeout=600, text=True,
        )
    text = console.read_text(encoding="utf-8")
    artifacts = [p.name for p in outdir.glob("*.json")]
    return {
        "script": script,
        "argv": list(argv),
        "exit_code": proc.returncode,
        "refusal_seen": ("refusal: live execution" in text
                         and "RETIRED" in text),
        "stage_start_log_seen": "=== stage" in text,
        "budget_log_seen": "live-call budget" in text,
        "stage_artifacts_created": artifacts,
        "console": str(console),
        "required_behavior": {
            "exit_code": 1,
            "refusal_seen": True,
            "stage_start_log_seen": False,
            "budget_log_seen": False,
            "stage_artifacts_created": [],
        },
        "behaved_as_required": (
            proc.returncode == 1
            and "refusal: live execution" in text
            and "RETIRED" in text
            and "=== stage" not in text
            and "live-call budget" not in text
            and artifacts == []
        ),
    }


def main() -> int:
    result = {"modes": {}, "all_behaved_as_required": False}
    for mode, mode_args in (("normal", ()), ("-O", ("-O",)),
                            ("-OO", ("-OO",))):
        outdir = ROOT / f"tmp_sv2q3bfu1_negctl_{mode.strip('-') or 'N'}"
        entries = []
        for script, argv in ENTRIES:
            rec = run_entry(mode_args, script, argv, outdir)
            entries.append(rec)
            print(f"[{mode}] {script} {' '.join(argv) or '(main)'}: "
                  f"{'OK' if rec['behaved_as_required'] else 'DEFECT'} "
                  f"(exit={rec['exit_code']})", flush=True)
        result["modes"][mode] = {
            "entries": entries,
            "all_behaved_as_required": all(
                e["behaved_as_required"] for e in entries),
        }
    result["all_behaved_as_required"] = all(
        m["all_behaved_as_required"] for m in result["modes"].values())
    out = ROOT / "tmp_sv2q3bfu1_retirement_negative_controls_transcript.json"
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    print(f"transcript: {out.name}; all_behaved_as_required="
          f"{result['all_behaved_as_required']}")
    return 0 if result["all_behaved_as_required"] else 1


if __name__ == "__main__":
    sys.exit(main())
