"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream A: focused
regression nodes for the evaluation-database safety guard
(``tmp_sv2rr_db_guard`` — the RECALL-RECOVERY correction of the RPUAT
UAT-process defect of record, where an inherited ambient
``PI_SQLITE_PATH`` + assert-based checks let ~15 evaluation runs reach
the repository development database).

The guard is a task-scoped root-level module (like the recorded UAT
diagnostic scripts); these nodes load it by file path so no production
package imports a tmp evidence module. Every refusal is an explicit
``EvaluationDbSafetyError`` raise (never assert), so the nodes hold
under ``python -O`` as well. The executable negative-control transcript
of record (including the Django binding child-process scenarios and the
``-O`` / ``-OO`` runs) is ``tmp_sv2rr_negative_controls_transcript.json``.
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GUARD_PATH = REPO_ROOT / "tmp_sv2rr_db_guard.py"


@pytest.fixture(scope="module")
def guard():
    spec = importlib.util.spec_from_file_location(
        "tmp_sv2rr_db_guard_under_test", str(GUARD_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def repo_dev_db() -> Path:
    return REPO_ROOT / "db.sqlite3"


def test_repository_development_database_is_refused(
    guard, repo_dev_db
) -> None:
    """N1: the repository db.sqlite3 (development database path) is
    refused before open — even when it exists and is a valid SQLite
    file (as on this workstation)."""
    with pytest.raises(guard.EvaluationDbSafetyError, match="repository tree"):
        guard.verify_uat_owned_db(repo_dev_db)


def test_any_path_inside_the_repository_tree_is_refused(guard) -> None:
    """A valid SQLite file placed anywhere inside the repository tree
    (tests/, docs/, ...) is a repository path — refused."""
    scratch = REPO_ROOT / "tests" / "tmp_sv2rr_guard_scratch.db"
    try:
        con = sqlite3.connect(str(scratch))
        con.execute("CREATE TABLE t (x INTEGER)")
        con.commit()
        con.close()
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="repository tree"
        ):
            guard.verify_uat_owned_db(scratch)
    finally:
        scratch.unlink(missing_ok=True)


def test_nonexistent_path_is_refused(guard) -> None:
    missing = Path(tempfile.gettempdir()) / "tmp_sv2rr_evaldb_never" / "x.db"
    with pytest.raises(
        guard.EvaluationDbSafetyError, match="does not exist"
    ):
        guard.verify_uat_owned_db(missing)


def test_unverified_existing_database_is_refused(guard) -> None:
    """An existing SQLite file whose temp directory lacks the recorded
    UAT-owned prefix (an arbitrary existing database) is refused; so is
    a UAT-prefixed directory whose file is not a SQLite database."""
    arb_dir = Path(tempfile.mkdtemp(prefix="tmp_arbitrary_evaldb_"))
    arb_file = arb_dir / "eval.sqlite3"
    con = sqlite3.connect(str(arb_file))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="UAT-owned prefix"
        ):
            guard.verify_uat_owned_db(arb_file)
    finally:
        arb_file.unlink(missing_ok=True)
        arb_dir.rmdir()

    uat_dir = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_"))
    not_sqlite = uat_dir / "eval.sqlite3"
    not_sqlite.write_bytes(b"not a sqlite database at all")
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="SQLite header"
        ):
            guard.verify_uat_owned_db(not_sqlite)
    finally:
        not_sqlite.unlink(missing_ok=True)
        uat_dir.rmdir()


def test_fresh_db_never_inherits_ambient_pi_sqlite_path(guard) -> None:
    """The ambient PI_SQLITE_PATH is removed, never inherited, and the
    production vendor endpoint environment is removed — presence is
    recorded as booleans only. The fresh db lives outside the
    repository with its ownership marker."""
    old_sqlite = os.environ.get("PI_SQLITE_PATH")
    old_vendor = os.environ.get("PI_VENDOR_LOOKUP_BASE_URL")
    old_cidrs = os.environ.get("PI_VENDOR_PRICE_ALLOWED_CIDRS")
    os.environ["PI_SQLITE_PATH"] = str(REPO_ROOT / "db.sqlite3")
    os.environ["PI_VENDOR_LOOKUP_BASE_URL"] = "http://sentinel.invalid"
    os.environ["PI_VENDOR_PRICE_ALLOWED_CIDRS"] = "127.0.0.1/32"
    try:
        fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
        ambient = guard.install_guarded_environment(fresh)
        try:
            assert ambient["PI_SQLITE_PATH"] is True  # was present...
            assert ambient["PI_VENDOR_LOOKUP_BASE_URL"] is True
            assert os.environ["PI_SQLITE_PATH"] == str(fresh)
            assert "PI_VENDOR_LOOKUP_BASE_URL" not in os.environ
            assert "PI_VENDOR_PRICE_ALLOWED_CIDRS" not in os.environ
            assert not fresh.resolve().is_relative_to(REPO_ROOT)
            marker = fresh.parent / ".pytest.sv2rr_owner"
            assert marker.is_file()
            # continuation with the matching token is verified...
            con = sqlite3.connect(str(fresh))
            con.execute("CREATE TABLE t (x INTEGER)")
            con.commit()
            con.close()
            verified = guard.verify_uat_owned_db(fresh, owner_token="pytest")
            assert verified == fresh
            # ...and with a foreign token it is refused.
            with pytest.raises(
                guard.EvaluationDbSafetyError, match="ownership marker"
            ):
                guard.verify_uat_owned_db(fresh, owner_token="intruder")
        finally:
            fresh.unlink(missing_ok=True)
            for entry in fresh.parent.iterdir():
                entry.unlink(missing_ok=True)
            fresh.parent.rmdir()
    finally:
        for name, old in (
            ("PI_SQLITE_PATH", old_sqlite),
            ("PI_VENDOR_LOOKUP_BASE_URL", old_vendor),
            ("PI_VENDOR_PRICE_ALLOWED_CIDRS", old_cidrs),
        ):
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old


def test_preflight_refuses_vendor_endpoint_and_missing_route(guard) -> None:
    """Refusals happen BEFORE any external I/O: the production vendor
    endpoint present in the process, or the configured model route
    incomplete, both refuse the experiment."""
    old_vendor = os.environ.get("PI_VENDOR_LOOKUP_BASE_URL")
    old_base = os.environ.get("PI_SEMANTIC_AMAX_BASE_URL")
    old_key = os.environ.get("PI_SEMANTIC_AMAX_API_KEY")
    os.environ["PI_VENDOR_LOOKUP_BASE_URL"] = "http://sentinel.invalid"
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError,
            match="PI_VENDOR_LOOKUP_BASE_URL",
        ):
            guard.preflight_live_route()
        os.environ.pop("PI_VENDOR_LOOKUP_BASE_URL", None)
        os.environ.pop("PI_SEMANTIC_AMAX_BASE_URL", None)
        os.environ.pop("PI_SEMANTIC_AMAX_API_KEY", None)
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="incomplete"
        ):
            guard.preflight_live_route()
    finally:
        for name, old in (
            ("PI_VENDOR_LOOKUP_BASE_URL", old_vendor),
            ("PI_SEMANTIC_AMAX_BASE_URL", old_base),
            ("PI_SEMANTIC_AMAX_API_KEY", old_key),
        ):
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old


def test_relative_guarded_path_is_refused(guard) -> None:
    """A relative guarded path could resolve per-caller cwd — refused
    before any open."""
    with pytest.raises(guard.EvaluationDbSafetyError, match="absolute"):
        guard.install_guarded_environment("relative/eval.sqlite3")
