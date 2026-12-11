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

import ast
import importlib.util
import json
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


# ---------------------------------------------------------------------------
# Q3-C-QUALIFICATION-READINESS Workstream A — the strengthened negative
# controls of record (A1 markerless-bypass closure, A2 in-memory / empty
# PRAGMA main refusal, A4 install-boundary / fresh-name escape). The
# executable transcript of these controls (normal / -O / -OO) is
# tmp_sv2q3c_guard_negative_controls_transcript.json; the pre-existing
# seven nodes above are preserved unchanged.
# ---------------------------------------------------------------------------


def test_markerless_continuation_is_refused(guard) -> None:
    """A1: an existing SQLite DB in a correctly prefixed temp dir but
    WITHOUT ownership evidence (no marker, no token) is refused — a
    directory prefix + SQLite header alone never authorize
    continuation."""
    d = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_nomark_"))
    f = d / "eval.sqlite3"
    con = sqlite3.connect(str(f))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="ownership evidence"
        ):
            guard.verify_uat_owned_db(f)
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="ownership marker"
        ):
            guard.verify_uat_owned_db(f, owner_token="someone")
    finally:
        f.unlink(missing_ok=True)
        d.rmdir()


def test_symlink_and_traversal_continuation_are_refused(guard) -> None:
    """A1: indirection (symlink / reparse point at any component) and
    raw ``..`` traversal in the supplied continuation path invalidate
    the bounded ownership guarantee and are refused."""
    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    con = sqlite3.connect(str(fresh))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    link = fresh.parent / "link.sqlite3"
    try:
        os.symlink(str(fresh), str(link))
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="symlink"
        ):
            guard.verify_uat_owned_db(link, owner_token="pytest")
    except OSError:
        pytest.skip("symlink creation unavailable on this host")
    finally:
        link.unlink(missing_ok=True)
    with pytest.raises(
        guard.EvaluationDbSafetyError, match="traversal"
    ):
        guard.verify_uat_owned_db(
            fresh.parent / ".." / fresh.parent.name / fresh.name,
            owner_token="pytest")
    fresh.unlink(missing_ok=True)
    for e in fresh.parent.iterdir():
        e.unlink(missing_ok=True)
    fresh.parent.rmdir()


def test_backdated_database_file_is_refused(guard) -> None:
    """A1 (bounded file-replacement detection): a database file that
    predates its ownership marker was not established by the guard —
    refused."""
    import time

    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    con = sqlite3.connect(str(fresh))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    old = time.time() - 3600
    os.utime(fresh, (old, old))
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="predates"
        ):
            guard.verify_uat_owned_db(fresh, owner_token="pytest")
    finally:
        fresh.unlink(missing_ok=True)
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


def test_empty_and_inmemory_pragma_main_are_refused(guard) -> None:
    """A2: an EMPTY or ``:memory:`` live PRAGMA main file (in-memory /
    unbound connection) is refused — only the authorized file-backed
    SQLite database may be bound."""
    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="in-memory or unbound"
        ):
            guard.check_pragma_main_file("", fresh)
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="in-memory or unbound"
        ):
            guard.check_pragma_main_file(":memory:", fresh)
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="drifted"
        ):
            guard.check_pragma_main_file(str(fresh) + "x", fresh)
        # the authorized file passes
        guard.check_pragma_main_file(str(fresh), fresh)
    finally:
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


def test_malformed_marker_timestamp_is_refused(guard) -> None:
    """Q3-B-FU1-REVIEW-AND-POLICY-GATE (residual fail-open closure):
    a marker whose ``created_utc`` is present but UNPARSEABLE cannot
    silently skip the file-replacement check — the continuation is
    explicitly refused (it was previously skipped, letting a file that
    predates the marker pass when the marker's timestamp was
    malformed)."""
    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    con = sqlite3.connect(str(fresh))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    marker = fresh.parent / guard._MARKER_TEMPLATE.format(token="pytest")
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
        payload["created_utc"] = "not-a-timestamp"
        marker.write_text(
            json.dumps(payload, indent=1, sort_keys=True),
            encoding="utf-8",
        )
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="malformed"
        ):
            guard.verify_uat_owned_db(fresh, owner_token="pytest")
        # a valid marker over the same database still verifies
        payload["created_utc"] = "2026-12-11T00:00:00.000000Z"
        marker.write_text(
            json.dumps(payload, indent=1, sort_keys=True),
            encoding="utf-8",
        )
        os.utime(fresh, (0, 0))  # the file now predates the marker
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="predates"
        ):
            guard.verify_uat_owned_db(fresh, owner_token="pytest")
    finally:
        fresh.unlink(missing_ok=True)
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


def test_fresh_db_name_cannot_escape_the_owned_directory(guard) -> None:
    """A4: a fresh database file name cannot escape the owned temp
    directory (no separators / traversal), and the fresh directory
    prefix must be one of the recorded UAT-owned prefixes."""
    with pytest.raises(
        guard.EvaluationDbSafetyError, match="single path component"
    ):
        guard.fresh_evaluation_db("pytest", db_name="../escape.sqlite3")
    with pytest.raises(
        guard.EvaluationDbSafetyError, match="single path component"
    ):
        guard.fresh_evaluation_db("pytest", db_name="sub\\inner.sqlite3")
    with pytest.raises(
        guard.EvaluationDbSafetyError, match="UAT-owned prefixes"
    ):
        guard.fresh_evaluation_db("pytest", prefix="tmp_arbitrary_")


def test_install_refuses_arbitrary_path_without_process_evidence(
    guard,
) -> None:
    """A4: an arbitrary absolute path cannot bypass the ownership
    boundary through environment installation — the path must have
    been established or verified IN THIS PROCESS first."""
    d = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_arb_"))
    f = d / "eval.sqlite3"
    con = sqlite3.connect(str(f))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    try:
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="no ownership evidence"
        ):
            guard.install_guarded_environment(f)
    finally:
        f.unlink(missing_ok=True)
        d.rmdir()


def test_valid_fresh_flow_still_succeeds(guard) -> None:
    """A5 positive control: normal valid fresh-database operation
    (fresh -> install -> marker-verified continuation -> PRAGMA match)
    still succeeds end to end."""
    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    con = sqlite3.connect(str(fresh))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    try:
        ambient = guard.install_guarded_environment(fresh)
        assert ambient["PI_SQLITE_PATH"] is False  # no ambient to remove
        assert os.environ["PI_SQLITE_PATH"] == str(fresh)
        verified = guard.verify_uat_owned_db(fresh, owner_token="pytest")
        assert verified == fresh
        guard.check_pragma_main_file(str(fresh), fresh)
    finally:
        old = os.environ.get("PI_SQLITE_PATH")
        os.environ.pop("PI_SQLITE_PATH", None)
        if old is not None:
            os.environ["PI_SQLITE_PATH"] = old
        fresh.unlink(missing_ok=True)
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


COMPARISON_SCRIPT = REPO_ROOT / "tmp_rpuat_compare.py"
FINISH_SCRIPT = REPO_ROOT / "tmp_rpuat_compare_finish.py"
WEB_UAT_SCRIPT = REPO_ROOT / "tmp_rpuat_web_uat.py"


def test_finish_script_writable_continuation_is_retired() -> None:
    """A1 (Option 1 of record): the pre-guard historical RPUAT database
    is retired from writable continuation — the finish script is a
    fail-closed ``sys.exit`` with the RETIRED contract: no Django
    import, no database open, no evaluation path of any kind (pinned by
    AST; the executable refusal of record is negative control G3).
    """
    import ast

    tree = ast.parse(FINISH_SCRIPT.read_text(encoding="utf-8"))
    exits = [n for n in ast.walk(tree)
             if isinstance(n, ast.Call) and (
                 (isinstance(n.func, ast.Attribute) and n.func.attr == "exit")
                 or (isinstance(n.func, ast.Name) and n.func.id in
                     ("SystemExit", "quit")))]
    assert exits, "the retired finish script must fail closed via sys.exit"
    msg = ""
    for e in exits:
        if e.args and isinstance(e.args[0], ast.Constant):
            msg = str(e.args[0].value)
    assert "RETIRED" in msg, msg[:200]
    # no Django / database / evaluation surface anywhere in the module
    imports = [n for n in ast.walk(tree)
               if isinstance(n, (ast.Import, ast.ImportFrom))]
    for imp in imports:
        names = ([a.name for a in imp.names]
                 if isinstance(imp, ast.Import)
                 else [imp.module or ""])
        for name in names:
            assert not name.startswith(("django", "product_intelligence",
                                        "tmp_sv2rr_db_guard")), \
                f"retired script must not import {name}"


def test_continuation_scripts_cannot_use_the_markerless_bypass() -> None:
    """A1: the actual continuation scripts (compare + web UAT) cannot
    use the markerless bypass — pinned by AST: every
    ``verify_uat_owned_db`` call carries the ``owner_token`` keyword,
    and the token-missing branch fails closed with a usage refusal
    (the executable refusals of record are negative controls
    G4 / G5 / G6 / G7).
    """
    import ast

    for script in (COMPARISON_SCRIPT, WEB_UAT_SCRIPT):
        tree = ast.parse(script.read_text(encoding="utf-8"))
        verifies = [n for n in ast.walk(tree)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id == "verify_uat_owned_db"]
        assert verifies, f"{script.name} lost its ownership verification"
        for call in verifies:
            kw = {k.arg for k in call.keywords}
            assert "owner_token" in kw, (
                f"{script.name}: verify_uat_owned_db without owner_token "
                "is the markerless bypass of record")
        # the token-missing branch must fail closed before any import
        raises = [n for n in ast.walk(tree) if isinstance(n, ast.Raise)]
        usage_msgs = []
        for r in raises:
            if (isinstance(r.exc, ast.Call)
                    and isinstance(r.exc.func, ast.Name)
                    and r.exc.func.id == "SystemExit"):
                for a in r.exc.args:
                    if isinstance(a, ast.Constant):
                        usage_msgs.append(str(a.value))
        assert any("RPUAT_EVAL_DB_OWNER_TOKEN" in m for m in usage_msgs), (
            f"{script.name}: no fail-closed usage refusal naming the "
            "mandatory RPUAT_EVAL_DB_OWNER_TOKEN")


def test_stale_connection_wrapper_refused_before_open(guard) -> None:
    """A3: a stale connection wrapper pointing at an unauthorized
    database is rejected BEFORE ``ensure_connection`` opens anything.

    The default Django connection is stubbed (the suite's own in-memory
    test database is untouched): the stub records every
    ``ensure_connection`` call, and its ``settings_dict`` names an
    unauthorized file while the settings still name the guarded file —
    the wrapper-check must fire first. The real-Django child-process
    proof of record is negative control G14.
    """
    from types import SimpleNamespace

    import django.db as _djdb
    from django.conf import settings as _djsettings

    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    old_connection = _djdb.connection
    old_databases = getattr(_djsettings, "DATABASES", None)
    stub = SimpleNamespace(
        settings_dict={"ENGINE": "django.db.backends.sqlite3",
                       "NAME": str(_unauthorized_target())},
    )
    stub.ensure_connection_calls = 0

    def _ensure():
        stub.ensure_connection_calls += 1

    stub.ensure_connection = _ensure
    try:
        _djdb.connection = stub
        _djsettings.DATABASES = {
            "default": {"ENGINE": "django.db.backends.sqlite3",
                        "NAME": str(fresh)},
        }
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="connection wrapper"
        ):
            guard.verify_django_db_binding(fresh)
        assert stub.ensure_connection_calls == 0, (
            "the guard opened a connection before the wrapper check"
        )
    finally:
        _djdb.connection = old_connection
        if old_databases is not None:
            _djsettings.DATABASES = old_databases
        else:
            delattr(_djsettings, "DATABASES")
        fresh.unlink(missing_ok=True)
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


def _unauthorized_target() -> Path:
    """A UAT-prefixed, valid-SQLite, markerless temp file (an
    unauthorized database the stale wrapper points at)."""
    d = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_arb_"))
    f = d / "eval.sqlite3"
    con = sqlite3.connect(str(f))
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    _UNAUTHORIZED_TMP_DIRS.append(d)
    return f


_UNAUTHORIZED_TMP_DIRS: list[Path] = []


def test_live_main_inmemory_refused_through_full_binding_check(guard) -> None:
    """A2 (full flow): with the wrapper stubbed for a completed open on
    the guarded file, a live ``PRAGMA database_list`` reporting an EMPTY
    main file is refused by the binding verification (the real-Django
    child-process proof of record is negative control G15)."""
    from types import SimpleNamespace

    import django.db as _djdb
    from django.conf import settings as _djsettings

    fresh = guard.fresh_evaluation_db("pytest", prefix="tmp_sv2rr_evaldb_")
    old_connection = _djdb.connection
    old_databases = getattr(_djsettings, "DATABASES", None)

    class _StubCursor:
        def execute(self, sql):
            assert sql == "PRAGMA database_list"
            return self

        def fetchall(self):
            return [(0, "main", "")]

        def close(self):
            pass

    stub = SimpleNamespace(
        settings_dict={"ENGINE": "django.db.backends.sqlite3",
                       "NAME": str(fresh)},
        connection=object(),  # already "open"
    )
    stub.ensure_connection = lambda: None
    stub.cursor = lambda: _StubCursor()
    try:
        _djdb.connection = stub
        _djsettings.DATABASES = {
            "default": {"ENGINE": "django.db.backends.sqlite3",
                        "NAME": str(fresh)},
        }
        with pytest.raises(
            guard.EvaluationDbSafetyError, match="in-memory or unbound"
        ):
            guard.verify_django_db_binding(fresh)
    finally:
        _djdb.connection = old_connection
        if old_databases is not None:
            _djsettings.DATABASES = old_databases
        else:
            delattr(_djsettings, "DATABASES")
        fresh.unlink(missing_ok=True)
        for e in fresh.parent.iterdir():
            e.unlink(missing_ok=True)
        fresh.parent.rmdir()


@pytest.fixture(autouse=True)
def _cleanup_unauthorized_tmp_dirs():
    yield
    for d in _UNAUTHORIZED_TMP_DIRS:
        for e in d.iterdir():
            e.unlink(missing_ok=True)
        if d.exists():
            d.rmdir()
    _UNAUTHORIZED_TMP_DIRS.clear()
