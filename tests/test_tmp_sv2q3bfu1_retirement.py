"""PRODUCT-INTEL.SEMANTIC-V2-Q3-B-FU1-REVIEW-AND-POLICY-GATE — Workstream A:
narrowly scoped negative controls proving that the ACTUAL retired
RECALL-RECOVERY diagnostic live-execution entry points (
``tmp_sv2rr_prompt_ab.py`` stage1 / stage2 / smoke, and
``tmp_sv2rr_prompt_ab_rr1.py`` main) cannot invoke the transport.

Design (all offline; ZERO live model calls):

* each retired entry point is executed IN A SUBPROCESS, as a real
  command, with the model route CONFIGURED (so the pre-existing
  preflight passes) but pointed at a non-routable sentinel
  (``http://127.0.0.1:9`` — the discard port; no provider can be
  reached through it), and with the global live-call ceiling set to
  permit calls (``SV2RR_LIVE_CALL_CEILING=3``) — so only the
  retirement refusal can explain the absence of any transport
  activity;
* the stage outputs are redirected to fresh temporary paths (a
  bypass could never overwrite the committed evidence of record), and
  the byte invariance of every committed experimental artifact is
  asserted before/after each execution;
* the refusal is asserted to occur BEFORE transport construction or
  external I/O: exit 1, the bounded RETIRED message, no stage-start
  log, no budget log, and no stage artifact created;
* a source-ordering pin asserts that in the actual retired functions
  the refusal statement precedes every ``get_openai_transport_for_
  provider`` call;
* the offline ``analyze`` path is pinned as preserved and NOT
  refused (the retirement touches live execution only).

Subprocess cost note: importing ``tmp_sv2rr_prompt_ab.py`` executes
the module of record — the guard preflight + the RPUAT builder
module's WORKSTREAM-A isolation block (a FRESH disposable evaluation
db outside the repository, verified binding, migrate). That fresh
disposable db is the authorized mechanism for any new DB-backed
offline work; no live model call occurs (the refusal precedes
transport construction, and the sentinel route is non-routable in
any case).
"""
from __future__ import annotations

import ast
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

AB_SCRIPT = REPO_ROOT / "tmp_sv2rr_prompt_ab.py"
RR1_SCRIPT = REPO_ROOT / "tmp_sv2rr_prompt_ab_rr1.py"

#: The committed experimental evidence of record (the accepted
#: 110-call experiment): byte-untouched by every control below.
EVIDENCE_ARTIFACTS = (
    "tmp_sv2rr_experiment_stage1.json",
    "tmp_sv2rr_experiment_stage1b_rr1.json",
    "tmp_sv2rr_experiment_stage2.json",
    "tmp_sv2rr_experiment_transcript.txt",
    "tmp_sv2rr_experiment_prompt_versions.json",
    "tmp_sv2rr_experiment_analysis.json",
)

#: The non-routable sentinel route (the discard port — a connection
#: attempt would fail instantly and can never reach a provider).
SENTINEL_BASE_URL = "http://127.0.0.1:9"
SENTINEL_API_KEY = "sentinel-not-a-real-key"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _controlled_env(tmp_path: Path) -> dict:
    """The MINIMAL controlled environment for one retired-entry
    execution (no ambient environment is inherited — no ambient
    credential or vendor value can enter the child process, and a
    failure repr can never echo one): the model route configured but
    pointed at the non-routable sentinel, the global live-call ceiling
    PERMITTING calls (so only the retirement refusal can explain the
    absence of transport activity), and the outputs redirected to
    fresh temp paths."""
    return {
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
        "SV2RR_STAGE1_OUT": str(tmp_path / "stage1.json"),
        "SV2RR_STAGE1B_OUT": str(tmp_path / "stage1b.json"),
        "SV2RR_STAGE2_OUT": str(tmp_path / "stage2.json"),
        "SV2RR_TRANSCRIPT_OUT": str(tmp_path / "transcript.txt"),
    }


def _run_retired_entry(tmp_path: Path, script: Path, *argv: str) -> (
    subprocess.CompletedProcess,
):
    """Execute one actual retired entry point in a subprocess and
    prove: bounded refusal before transport, no transport activity,
    no artifact created, committed evidence byte-untouched."""
    before = {n: _sha256(REPO_ROOT / n) for n in EVIDENCE_ARTIFACTS}
    try:
        proc = subprocess.run(
            [sys.executable, str(script), *argv],
            cwd=str(REPO_ROOT),
            env=_controlled_env(tmp_path),
            capture_output=True,
            text=True,
            timeout=600,
        )
    except (OSError, subprocess.SubprocessError):
        # A Popen infrastructure failure (the documented load-sensitive
        # WinError 6/50 class) is NOT a behavior of the retired entry
        # point: name it bounded (no env / kwargs echo) and fail the
        # node for an isolated re-run, exactly the reconciliation of
        # record for that class.
        raise AssertionError(
            "the retired entry point subprocess could not be STARTED "
            "(Popen infrastructure failure — the documented load-"
            "sensitive WinError 6/50 class, not a behavior of the "
            "entry point); re-run this node in isolation"
        ) from None
    after = {n: _sha256(REPO_ROOT / n) for n in EVIDENCE_ARTIFACTS}
    assert before == after, (
        "committed experimental evidence was modified by a retired "
        f"entry point: {sorted(set(before) - set(after)) or {k for k in before if before[k] != after[k]}}"
    )
    combined = proc.stdout + proc.stderr
    # (1) the bounded retirement refusal, nonzero exit
    assert proc.returncode == 1, combined[-2000:]
    assert "refusal: live execution" in combined
    assert "RETIRED" in combined
    # (2) BEFORE transport construction or external I/O: the stage
    # never started (no start log), the budget wiring was never
    # reached (no budget log)
    assert "=== stage" not in proc.stdout
    assert "live-call budget" not in proc.stdout
    # (3) no stage artifact created anywhere in the redirected
    # outputs (a bypass would at minimum log + persist)
    for name in ("stage1.json", "stage1b.json", "stage2.json",
                 "transcript.txt"):
        assert not (tmp_path / name).exists(), name
    return proc


@pytest.mark.parametrize("script,argv", [
    (AB_SCRIPT, ("stage1",)),
    (AB_SCRIPT, ("stage2",)),
    (AB_SCRIPT, ("smoke",)),
    (RR1_SCRIPT, ()),
], ids=["stage1", "stage2", "smoke", "rr1-verification"])
def test_retired_entry_point_refuses_before_transport(
    tmp_path, script, argv
) -> None:
    """The ACTUAL retired entry points refuse live execution before
    transport construction or external I/O (subprocess proof; the
    sentinel route + permitting ceiling isolate the refusal as the
    only possible stop)."""
    _run_retired_entry(tmp_path, script, *argv)


# ---------------------------------------------------------------------------
# Source-ordering pin: in the actual retired functions the refusal
# statement precedes every transport-construction call (defense in
# depth for the subprocess proof above — a refactor that moves the
# refusal below the transport line fails loudly here).
# ---------------------------------------------------------------------------


def _find_function(tree: ast.AST, name: str) -> ast.FunctionDef:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"function {name!r} not found")


def _calls(func: ast.AST, *, name_id: str | None = None,
           attr: str | None = None) -> list[ast.Call]:
    out = []
    for node in ast.walk(func):
        if not isinstance(node, ast.Call):
            continue
        if name_id is not None:
            if (isinstance(node.func, ast.Name)
                    and node.func.id == name_id):
                out.append(node)
        elif attr is not None:
            if (isinstance(node.func, ast.Attribute)
                    and node.func.attr == attr):
                out.append(node)
    return out


def test_refusal_precedes_transport_construction_in_source() -> None:
    """The refusal sits BEFORE ``get_openai_transport_for_provider``
    in every actual retired function (``run_stage`` / both ``main``
    bodies) — pinned by source order, no execution needed."""
    ab_src = AB_SCRIPT.read_text(encoding="utf-8")
    ab_tree = ast.parse(ab_src)

    run_stage = _find_function(ab_tree, "run_stage")
    first = run_stage.body[0]
    assert isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
    assert (isinstance(first.value.func, ast.Name)
            and first.value.func.id == "_refuse_retired_live_execution")
    transports = _calls(run_stage, name_id="get_openai_transport_for_provider")
    assert transports, "run_stage lost its transport construction"
    assert first.value.lineno < min(t.lineno for t in transports)

    ab_main = _find_function(ab_tree, "main")
    refusals = _calls(ab_main, name_id="_refuse_retired_live_execution")
    assert refusals, "main() lost its retirement refusal"

    rr1_src = RR1_SCRIPT.read_text(encoding="utf-8")
    rr1_tree = ast.parse(rr1_src)
    rr1_main = _find_function(rr1_tree, "main")
    first = rr1_main.body[0]
    assert isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
    assert (isinstance(first.value.func, ast.Attribute)
            and first.value.func.attr == "_refuse_retired_live_execution")
    transports = _calls(rr1_main, attr="get_openai_transport_for_provider")
    assert transports, "rr1 main lost its transport construction"
    assert first.value.lineno < min(t.lineno for t in transports)


def test_analyze_path_preserved_and_not_refused() -> None:
    """The OFFLINE ``analyze`` entry is preserved: its branch is still
    dispatched to ``analyze()`` (after the offline prompt-versions
    write) and carries NO retirement refusal — the retirement covers
    live execution only."""
    ab_src = AB_SCRIPT.read_text(encoding="utf-8")
    ab_tree = ast.parse(ab_src)
    ab_main = _find_function(ab_tree, "main")

    analyze_if = None
    for node in ast.walk(ab_main):
        if not isinstance(node, ast.If):
            continue
        test_src = ast.get_source_segment(ab_src, node.test) or ""
        if "sys.argv" in test_src and '"analyze"' in test_src:
            analyze_if = node
    assert analyze_if is not None, "the analyze dispatch branch is gone"
    branch = ast.walk(analyze_if)
    branch_calls = [n for n in branch if isinstance(n, ast.Call)]
    assert any(
        isinstance(c.func, ast.Name) and c.func.id == "analyze"
        for c in branch_calls
    ), "the analyze branch no longer calls analyze()"
    assert not any(
        isinstance(c.func, ast.Name)
        and c.func.id == "_refuse_retired_live_execution"
        for c in branch_calls
    ), "the offline analyze path must not be refused"
    # the refusal lives in main OUTSIDE the analyze branch
    main_refusals = _calls(ab_main, name_id="_refuse_retired_live_execution")
    assert main_refusals
    for r in main_refusals:
        assert r is not None  # presence pinned above
