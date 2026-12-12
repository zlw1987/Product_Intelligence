"""Final-preflight regression: the canonical live-capture runner's
append-only artifact contract under LATE collisions (the G1 correction
of record).

The runner reserves artifact paths at initialization (an existing
artifact is refused before any transport is built), but a reservation
is a check, not an exclusive lock: an artifact that appears AFTER
successful runner initialization must still never be truncated,
replaced, or overwritten. The correction under test creates BOTH the
manifest sidecar and the capture document exclusively
(``O_CREAT | O_EXCL``) and refuses a late collision with a bounded
``LiveCaptureError`` (the CLI's exit-2 class — never the exit-3
unexpected-failure path, never a config error, never a silent
overwrite, never a false success).

Mandated properties (all offline: every model call in this file goes
through a scripted, recording test double — ZERO real model calls):

1. a manifest collision introduced AFTER successful runner
   initialization is refused;
2. a capture-document collision introduced AFTER successful runner
   initialization is refused;
3. the existing sentinel bytes remain unchanged after EACH refusal
   (a repeated refusal leaves every pre-existing byte as found);
4. normal exclusive creation + strict loader round-trip still work
   (the frozen schema is unchanged; the initialization-time
   reservation remains the early gate).

The run is not retried under a new run id automatically, and any
artifact the run already wrote when the collision is refused (the
manifest, when the capture document collides) is preserved as partial
evidence.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.evaluation.semantic_v2._q3a_helpers import (
    default_response_for,
    load_corpus_bundle,
    primary_route,
)
from product_intelligence.evaluation.semantic.transport import (
    TransportResult,
)
from product_intelligence.evaluation.semantic_v2.direct_capture import (
    load_direct_capture,
    verify_direct_capture_against_corpus,
)
from product_intelligence.evaluation.semantic_v2.live_capture import (
    LiveCaptureConfig,
    LiveCaptureConfigError,
    LiveCaptureError,
    LiveCaptureRunner,
)
from product_intelligence.semantic.contract_v2 import (
    build_semantic_prompt_v2,
)


@pytest.fixture(scope="module")
def corpus():
    return load_corpus_bundle()


# ---------------------------------------------------------------------------
# The scripted, recording test double (declared fixtures, not model
# output; no network)
# ---------------------------------------------------------------------------


class ScriptedAllOkTransport:
    """Every eligible case is answered EXACTLY ONCE with its
    label-consistent declared response. Any dispatch beyond the
    scripted boundary fails loudly: the runner is thereby proven never
    to retry and never to do best-of-N."""

    def __init__(self, corpus) -> None:
        self.model = primary_route()[1]
        self.calls: list[str] = []
        self._consumed: set[str] = set()
        self._prompt_to_case: dict[str, object] = {}
        for case in corpus.semantic_cases:
            prompt = build_semantic_prompt_v2(case.build_semantic_case())
            self._prompt_to_case[prompt.user_prompt] = case

    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> TransportResult:
        case = self._prompt_to_case.get(user_prompt)
        assert case is not None, (
            "a prompt that is not the frozen builder output for an "
            "eligible semantic case was sent to the model"
        )
        assert case.case_id not in self._consumed, (
            f"case {case.case_id} was called twice - unbounded retry or "
            "best-of-N"
        )
        self._consumed.add(case.case_id)
        self.calls.append(case.case_id)
        return TransportResult(
            raw_output=default_response_for(case),
            latency_ms=1.0,
            provider_status="200",
            provider_id="fake",
            model_id=model,
            provider_reported_model=model,
            finish_reason="stop",
            token_usage=None,
        )


def make_runner(
    corpus, tmp_path: Path, run_id: str
) -> tuple[LiveCaptureRunner, ScriptedAllOkTransport]:
    route = primary_route()
    transport = ScriptedAllOkTransport(corpus)
    config = LiveCaptureConfig(
        provider=route[0],
        model=route[1],
        run_id=run_id,
        transport=transport,
        output_dir=tmp_path / "artifacts",
    )
    return LiveCaptureRunner(config, corpus), transport


def precreate(path: Path, sentinel: bytes) -> None:
    """Introduce a pre-existing artifact at ``path`` AFTER successful
    runner initialization (the output directory is created exactly as
    the runner would create it - no other artifact is touched)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(sentinel)


# ===========================================================================
# 1. Manifest collision introduced AFTER successful runner
#    initialization
# ===========================================================================


class TestLateManifestCollision:
    def test_manifest_collision_after_init_is_refused(
        self, corpus, tmp_path
    ) -> None:
        runner, transport = make_runner(corpus, tmp_path, "pfl-man-col")
        outcome = runner.run()
        # The collision appears AFTER the successful initialization
        # reservation: the manifest path is written by the test.
        sentinel = b"SENTINEL-MANIFEST-PREEXISTING-EVIDENCE-0123\n"
        precreate(runner.manifest_path, sentinel)
        with pytest.raises(LiveCaptureError) as caught:
            runner.write_artifacts(outcome)
        # Bounded refusal: the exit-2 collision class, NOT a config
        # error (the configuration was valid at initialization) and NOT
        # the unexpected-failure path (no raw detail, no new run id).
        exc = caught.value
        assert not isinstance(exc, LiveCaptureConfigError)
        message = str(exc)
        assert "append-only" in message
        assert str(runner.manifest_path) in message
        # The pre-existing manifest is preserved byte-for-byte (never
        # truncated, replaced, or overwritten).
        assert runner.manifest_path.read_bytes() == sentinel
        # The capture document is never written in place of the
        # collision and no success is reported.
        assert not runner.capture_path.exists()
        # The scripted run itself was complete and bounded: the
        # refusal is at artifact-write time, not an execution defect.
        assert len(transport.calls) == 43


# ===========================================================================
# 2. Capture-document collision introduced AFTER successful runner
#    initialization
# ===========================================================================


class TestLateCaptureDocumentCollision:
    def test_capture_collision_after_init_is_refused_and_partial_evidence_preserved(
        self, corpus, tmp_path
    ) -> None:
        runner, transport = make_runner(corpus, tmp_path, "pfl-cap-col")
        outcome = runner.run()
        # The collision appears AFTER the successful initialization
        # reservation: the capture-document path is written by the
        # test.
        sentinel = b"SENTINEL-CAPTURE-PREEXISTING-EVIDENCE-0456\n"
        precreate(runner.capture_path, sentinel)
        with pytest.raises(LiveCaptureError) as caught:
            runner.write_artifacts(outcome)
        # Bounded refusal, same exit-2 collision class.
        exc = caught.value
        assert not isinstance(exc, LiveCaptureConfigError)
        message = str(exc)
        assert "append-only" in message
        assert str(runner.capture_path) in message
        # The pre-existing capture document is preserved
        # byte-for-byte (never truncated, replaced, or overwritten).
        assert runner.capture_path.read_bytes() == sentinel
        # The artifact the run already wrote (the manifest - the first
        # exclusive write) is PRESERVED as partial evidence, not
        # cleaned up and not reported as a complete capture.
        assert runner.manifest_path.exists()
        manifest = json.loads(
            runner.manifest_path.read_text(encoding="utf-8")
        )
        assert manifest["run_id"] == "pfl-cap-col"
        assert manifest["run_status"] == "COMPLETED"
        # The scripted run itself was complete and bounded.
        assert len(transport.calls) == 43


# ===========================================================================
# 3. Existing sentinel bytes remain unchanged after EACH refusal
# ===========================================================================


class TestSentinelsUnchangedAfterEachRefusal:
    def test_repeated_refusals_leave_every_preexisting_byte_as_found(
        self, corpus, tmp_path
    ) -> None:
        runner, _ = make_runner(corpus, tmp_path, "pfl-sentinels")
        outcome = runner.run()
        manifest_sentinel = b"SENTINEL-A-PREEXISTING-MANIFEST\n"
        capture_sentinel = b"SENTINEL-B-PREEXISTING-CAPTURE\n"

        # First refusal: the manifest collision (after init).
        precreate(runner.manifest_path, manifest_sentinel)
        with pytest.raises(LiveCaptureError):
            runner.write_artifacts(outcome)
        assert runner.manifest_path.read_bytes() == manifest_sentinel
        assert not runner.capture_path.exists()

        # Second refusal: the capture document is now pre-existing as
        # well; the run is refused again (at the manifest this time)
        # and NEITHER pre-existing byte is touched.
        runner.capture_path.write_bytes(capture_sentinel)  # dir exists now
        with pytest.raises(LiveCaptureError):
            runner.write_artifacts(outcome)
        assert runner.manifest_path.read_bytes() == manifest_sentinel
        assert runner.capture_path.read_bytes() == capture_sentinel

        # A third refusal on the fully colliding reservation: still
        # byte-for-byte unchanged (no retry under a new run id can
        # ever succeed against pre-existing evidence).
        with pytest.raises(LiveCaptureError):
            runner.write_artifacts(outcome)
        assert runner.manifest_path.read_bytes() == manifest_sentinel
        assert runner.capture_path.read_bytes() == capture_sentinel
        # No other artifact was created by any refused attempt.
        assert sorted(p.name for p in (tmp_path / "artifacts").iterdir()) == [
            "pfl-sentinels__direct__amax_qwen3.8-27b.json",
            "pfl-sentinels__direct__amax_qwen3.8-27b__manifest.json",
        ]


# ===========================================================================
# 4. Normal exclusive creation + strict loader round-trip still work
# ===========================================================================


class TestNormalExclusiveCreation:
    def test_normal_exclusive_creation_round_trips_the_strict_loader(
        self, corpus, tmp_path
    ) -> None:
        runner, transport = make_runner(corpus, tmp_path, "pfl-normal")
        outcome = runner.run()
        manifest_path, capture_path = runner.write_artifacts(outcome)
        # Both artifacts were created exclusively by the run.
        assert manifest_path == runner.manifest_path
        assert capture_path == runner.capture_path
        assert capture_path is not None
        # The capture document round-trips the UNCHANGED frozen strict
        # loader + corpus verification.
        document = load_direct_capture(capture_path)
        verify_direct_capture_against_corpus(document, corpus)
        assert len(document.records) == 43
        raw = json.loads(capture_path.read_text(encoding="utf-8"))
        assert raw["capture_run_id"] == "pfl-normal"
        # The manifest is valid JSON with the bounded completed shape.
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["run_id"] == "pfl-normal"
        assert manifest["run_status"] == "COMPLETED"
        assert manifest["not_attempted_case_ids"] == []
        assert manifest["undocumented_cases"] == {}
        # The scripted double made exactly one call per case.
        assert len(transport.calls) == 43
        # The initialization-time reservation remains the early gate:
        # a second runner for the same run id + out dir is refused
        # before any execution (unchanged behavior).
        with pytest.raises(LiveCaptureConfigError):
            make_runner(corpus, tmp_path, "pfl-normal")
