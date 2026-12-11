"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream A: narrow
evaluation-database safety guard for UAT / experiment diagnostic scripts.

WHY THIS EXISTS
The SEMANTIC-V2-REAL-PRODUCT-UAT of record accidentally wrote ~15
evaluation runs into the repository's untracked development ``db.sqlite3``
(the script mutated ``settings.DATABASES`` after ``django.setup()``, which
Django's ConnectionHandler caching silently ignored, and the subsequent
"fix" only checked that Django's path equaled ``PI_SQLITE_PATH`` — which
does not prove ``PI_SQLITE_PATH`` names an authorized disposable
database). This guard is the bounded correction of record.

WHAT THIS IS (and is not)
* A narrow, task-scoped safety guard for diagnostic / experiment scripts
  that need a disposable Django SQLite database or must prove that the
  process can never touch an existing development / production database.
* NOT a generic database-management framework: it creates one file
  database in a unique owned temp directory (or verifies one explicitly
  supplied UAT-owned file), installs the environment, and verifies the
  Django binding. It manages no connections, no schemas, no migrations
  beyond calling the project's own ``migrate`` from the caller, and no
  multiple databases.

GUARANTEES (explicit runtime checks that RAISE — never ``assert``, which
``python -O`` strips; the negative controls of record run this guard
under ``-O`` and ``-OO`` and the refusals hold):

1. A FRESH evaluation database is created in a unique, explicitly owned
   temporary directory (``tempfile.mkdtemp``) BEFORE any Django import;
   an ownership marker file (this task's token + creation instant + db
   file name) is written into that directory. The directory is verified
   to be outside the repository tree. The fresh directory prefix must be
   one of the recorded UAT-owned prefixes and the db file name must be a
   single path component (it cannot escape the owned directory). The
   fresh path is recorded in this process's ownership ledger.
2. An ambient ``PI_SQLITE_PATH`` is NEVER inherited: the guard removes
   it and installs the path it owns. A script cannot be pointed at an
   arbitrary existing database by its environment.
3. Existing development databases, production databases, repository
   database paths, and unverified existing databases are REJECTED before
   they are opened, migrated, or written:
   - any path inside the repository tree (including the repository's
     ``db.sqlite3``) is refused;
   - continuation of an earlier evaluation is permitted ONLY through an
     explicitly supplied path (the caller passes it; the guard never
     discovers it) that is under the OS temporary directory, whose
     parent directory name carries the recorded UAT-owned prefix
     (``tmp_rpuat_evaldb_`` / ``tmp_sv2rr_evaldb_``), that is a valid
     SQLite file, and that carries the matching OWNERSHIP MARKER —
     ``owner_token`` is mandatory: a directory prefix and a SQLite
     header ALONE never authorize continuation (the
     Q3-C-QUALIFICATION-READINESS A1 correction; the pre-guard
     historical RPUAT database of record — named in
     ``tmp_rpuat_evidence.md`` — has no marker and is therefore RETIRED
     from writable continuation, preserved as historical evidence only).
     A supplied path containing a symlink / reparse point or a ``..``
     traversal component is refused, a database file whose mtime
     predates the ownership marker is refused as a file-replacement
     case (bounded: the marker is written before the file is ever
     legitimately created), and a marker whose ``created_utc``
     timestamp is present but malformed (unparseable) is REFUSED:
     the file-replacement check can never be silently skipped over
     inconsistent ownership evidence (the Q3-B-FU1-REVIEW-AND-POLICY-
     GATE correction of the residual malformed-marker fail-open).
4. The production vendor endpoint is unavailable to the evaluation
   process: ``PI_VENDOR_LOOKUP_BASE_URL`` and
   ``PI_VENDOR_PRICE_ALLOWED_CIDRS`` are removed (presence recorded as
   booleans ONLY — the values are never echoed or persisted) before any
   import, and ``preflight_live_route`` refuses to proceed when the
   configured model route is missing, before any external I/O.
5. ``install_guarded_environment`` accepts ONLY a path with ownership
   evidence established in THIS process (created by
   ``fresh_evaluation_db`` or verified by ``verify_uat_owned_db`` with
   an owner token); an arbitrary caller-supplied path is refused before
   the environment is installed (the Q3-C-QUALIFICATION-READINESS A4
   correction).
6. AFTER ``django.setup()``, ``verify_django_db_binding`` re-checks the
   ACTUAL binding, not the environment variable, in this exact order
   (the Q3-C-QUALIFICATION-READINESS A3 correction — the wrapper's
   configured target is checked BEFORE any connection is opened):
   (a) the expected path carries ownership evidence of this process or
   of a supplied token; (b) the settings backend is
   ``django.db.backends.sqlite3`` and the configured NAME is exactly the
   guarded file; (c) the connection WRAPPER's settings (backend + NAME)
   name exactly the guarded file — checked before ``ensure_connection``;
   (d) only then is the connection established; (e) the live SQLite
   ``PRAGMA database_list`` must show the main database attached to
   exactly that file — an EMPTY or ``:memory:`` main file is REFUSED
   (the A2 correction: only an authorized file-backed SQLite database is
   accepted). Any mismatch raises before the caller may write anything.
   If a connection was already open before the verification, this
   verifies the actual binding — it does NOT prove that the
   already-open connection never opened another database; the ordering
   only guarantees that the guard itself opens nothing before the
   wrapper checks pass.

All checks raise ``EvaluationDbSafetyError`` (a ``RuntimeError``); none
use ``assert``.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

__all__ = [
    "EvaluationDbSafetyError",
    "UAT_OWNED_DB_PREFIXES",
    "fresh_evaluation_db",
    "install_guarded_environment",
    "preflight_live_route",
    "repo_root",
    "verify_django_db_binding",
    "verify_uat_owned_db",
    "write_ownership_marker",
    "read_ownership_marker",
    "check_pragma_main_file",
]

_OwnerTokenRe = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_DbNameRe = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")

#: The recorded UAT-owned temp-directory prefixes. A fresh evaluation
#: directory must be created with one of these prefixes, and a
#: continued database must live in a directory named with one of them —
#: but the prefix is NEVER sufficient on its own: continuation
#: additionally requires the matching ownership marker (the A1
#: correction of record).
UAT_OWNED_DB_PREFIXES: tuple[str, ...] = (
    "tmp_rpuat_evaldb_",
    "tmp_sv2rr_evaldb_",
)

_MARKER_TEMPLATE = ".{token}.sv2rr_owner"

# Process-local ownership ledger (the A4 boundary): paths for which THIS
# process has established (fresh_evaluation_db) or independently verified
# (verify_uat_owned_db with a matching marker) ownership evidence. This
# is NOT a general ownership registry — it is the in-process record that
# install_guarded_environment / verify_django_db_binding consult so an
# arbitrary caller-supplied path can never be installed unverified.
_FRESH_OWNED: dict[Path, str] = {}
_VERIFIED_OWNED: dict[Path, str] = {}


def _ownership_evidence(real: Path) -> str | None:
    """A description of this process's ownership evidence at ``real``
    (fresh-established or marker-verified in-process), or None."""
    if real in _FRESH_OWNED:
        return f"fresh (this process, token {_FRESH_OWNED[real]})"
    if real in _VERIFIED_OWNED:
        return f"marker-verified (this process, token {_VERIFIED_OWNED[real]})"
    return None


class EvaluationDbSafetyError(RuntimeError):
    """The evaluation process is about to touch a database it may not
    touch (or the binding drifted) — refuse before any DB I/O or
    external vendor I/O."""


def _validate_owner_token(token: str) -> str:
    if not isinstance(token, str) or _OwnerTokenRe.fullmatch(token) is None:
        raise EvaluationDbSafetyError(
            "owner token must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}; "
            f"got {type(token).__name__} (value not echoed)"
        )
    return token


def repo_root() -> Path:
    """The repository root this guard protects (the guard file lives at
    the root of the Product_Intelligence repository)."""
    return Path(__file__).resolve().parent


def _is_inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(repo_root())
        return True
    except ValueError:
        return False


def _is_under_os_temp(path: Path) -> bool:
    try:
        path.resolve().relative_to(Path(tempfile.gettempdir()).resolve())
        return True
    except ValueError:
        return False


def _sqlite_header_ok(path: Path) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(16)
    except OSError:
        return False
    return head.startswith(b"SQLite format 3\x00")


def write_ownership_marker(db_dir: Path, token: str, db_name: str) -> Path:
    """Write the ownership marker into the evaluation directory. The
    marker is the establishment-of-ownership evidence: who created the
    directory, when, and which db file it owns."""
    _validate_owner_token(token)
    marker = db_dir / _MARKER_TEMPLATE.format(token=token)
    payload = {
        "owner_token": token,
        "db_file": db_name,
        "created_utc": (
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"
        ),
        "established_by": "fresh_evaluation_db",
        "purpose": "disposable UAT/experiment evaluation database",
    }
    marker.write_text(json.dumps(payload, indent=1, sort_keys=True),
                      encoding="utf-8")
    return marker


def _marker_created_epoch(marker: dict) -> float | None:
    """Parse the marker's ``created_utc`` to an epoch float (None when
    unparseable — the caller REFUSES the continuation: malformed
    ownership evidence never silently skips the file-replacement
    check)."""
    value = marker.get("created_utc")
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(
            tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def read_ownership_marker(db_dir: Path, token: str) -> dict | None:
    """Read + verify the ownership marker for ``token`` (None when
    absent or inconsistent — never raises on absence; the caller decides
    whether the marker is required)."""
    _validate_owner_token(token)
    marker = db_dir / _MARKER_TEMPLATE.format(token=token)
    if not marker.is_file():
        return None
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("owner_token") != token or not isinstance(
        payload.get("created_utc"), str
    ):
        return None
    return payload


def fresh_evaluation_db(
    owner_token: str,
    *,
    prefix: str | None = None,
    db_name: str = "eval.sqlite3",
) -> Path:
    """Create a unique, explicitly owned temporary evaluation directory
    + database path (BEFORE Django initialization, before any DB I/O).

    The database FILE is not created here (the caller migrates it
    through Django); the directory + marker are, so ownership is
    established before anything can open the file. The file must not
    pre-exist (a fresh mkdtemp directory guarantees it; the check is
    explicit, not structural). The db file name must be a single path
    component (it cannot escape the owned directory — the A4
    correction), and the directory prefix must be one of the recorded
    UAT-owned prefixes. The fresh path is recorded in this process's
    ownership ledger.
    """
    _validate_owner_token(owner_token)
    if not isinstance(db_name, str) or _DbNameRe.fullmatch(db_name) is None:
        raise EvaluationDbSafetyError(
            "refusal: the fresh database file name must be a single path "
            "component matching [A-Za-z0-9][A-Za-z0-9._-]{0,99} (a name "
            "with separators or a leading dot could escape or shadow the "
            "owned temporary directory)"
        )
    if Path(db_name).name != db_name or db_name in (".", ".."):
        raise EvaluationDbSafetyError(
            "refusal: the fresh database file name carries a path "
            "component; it cannot escape the owned temporary directory"
        )
    if not _is_under_os_temp(Path(tempfile.gettempdir())):
        raise EvaluationDbSafetyError(
            "the OS temporary directory is unavailable; a fresh owned "
            "evaluation database cannot be established"
        )
    if prefix is None:
        prefix = "tmp_sv2rr_evaldb_"
    if prefix not in UAT_OWNED_DB_PREFIXES:
        raise EvaluationDbSafetyError(
            "refusal: the fresh evaluation directory prefix must be one "
            f"of the recorded UAT-owned prefixes {UAT_OWNED_DB_PREFIXES}"
        )
    db_dir = Path(tempfile.mkdtemp(prefix=f"{prefix}{owner_token}_"))
    real = db_dir.resolve()
    if _is_inside_repo(real):
        raise EvaluationDbSafetyError(
            "refusal: the fresh evaluation directory was created inside "
            "the repository tree; this must not happen — aborting before "
            "any DB I/O (path not echoed)"
        )
    if not real.is_dir():
        raise EvaluationDbSafetyError(
            "refusal: the fresh evaluation directory vanished before the "
            "ownership marker was written"
        )
    db_path = real / db_name
    if db_path.exists():
        raise EvaluationDbSafetyError(
            "refusal: the evaluation database file already exists in a "
            "freshly created directory; refusing to open, migrate or "
            "write it"
        )
    write_ownership_marker(real, owner_token, db_name)
    _FRESH_OWNED[db_path] = owner_token
    return db_path


def _refuse_symlink_or_traversal(candidate: Path) -> None:
    """Refuse a supplied path whose components invalidate the bounded
    ownership guarantee (A1): a symlink / reparse point at any component
    (no indirection may substitute a different directory or file for the
    one whose marker is checked) or a ``..`` traversal component (the
    resolved location is checked separately, but a raw traversal in the
    supplied path is refused explicitly)."""
    if ".." in candidate.parts:
        raise EvaluationDbSafetyError(
            "refusal: the supplied continuation path contains a path-"
            "traversal component; the literal verified location must be "
            "supplied (no indirection)"
        )
    probe = Path(os.sep) if candidate.is_absolute() else Path.cwd()
    for part in candidate.parts:
        if part in ("", os.sep, "."):
            continue
        probe = probe / part
        if probe.is_symlink():
            raise EvaluationDbSafetyError(
                "refusal: the supplied continuation path contains a "
                "symlink / reparse point; a literal path to the verified "
                "database is required (no indirection)"
            )


def verify_uat_owned_db(
    path: str | os.PathLike,
    *,
    owner_token: str | None = None,
) -> Path:
    """Verify an EXPLICITLY SUPPLIED existing evaluation database before
    it may be opened, migrated or written (continuation path).

    Acceptance requires ALL of:
    * no symlink / reparse point and no ``..`` component in the
      supplied path (literal location only);
    * the path exists and is a regular file (unverified existing
      databases are refused);
    * it is OUTSIDE the repository tree (development / repository
      database paths — including ``db.sqlite3`` — are refused);
    * it is UNDER the OS temporary directory (a production or
      arbitrary-location database is refused);
    * its parent directory name starts with one of the recorded
      UAT-owned prefixes;
    * it carries the SQLite header (it is a database file, not an
      arbitrary file);
    * ``owner_token`` is supplied AND the matching ownership marker is
      present and consistent (A1 correction of record: a directory
      prefix and a SQLite header ALONE never authorize continuation —
      ``owner_token=None`` is refused; the pre-guard historical RPUAT
      database of record has no marker and is retired from writable
      continuation, preserved as historical evidence only);
    * the database file does not predate the ownership marker (bounded
      file-replacement detection: a file created before the marker was
      written was not established by the guard).

    A successful verification is recorded in this process's ownership
    ledger (the A4 boundary for ``install_guarded_environment``).

    Returns the verified absolute path. Raises
    ``EvaluationDbSafetyError`` on any refusal (BEFORE any open).
    """
    candidate = Path(path)
    _refuse_symlink_or_traversal(candidate)
    if not candidate.exists():
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database does not exist at "
            "the supplied path; continuation of an earlier evaluation "
            "requires an explicitly supplied, verified UAT-owned "
            "database"
        )
    if not candidate.is_file():
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database path is not a "
            "regular file"
        )
    real = candidate.resolve()
    if _is_inside_repo(real):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database is inside the "
            "repository tree (repository / development database paths "
            "are never authorized); refusing before open"
        )
    if not _is_under_os_temp(real):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database is not under the "
            "OS temporary directory (production / arbitrary-location "
            "databases are never authorized); refusing before open"
        )
    parent_name = real.parent.name
    if not any(parent_name.startswith(p) for p in UAT_OWNED_DB_PREFIXES):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database's directory does "
            f"not carry a recorded UAT-owned prefix {UAT_OWNED_DB_PREFIXES!r}; "
            "unverified existing databases are refused"
        )
    if not _sqlite_header_ok(real):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database does not carry a "
            "SQLite header; it is not a verified database file"
        )
    if owner_token is None:
        raise EvaluationDbSafetyError(
            "refusal: continuation requires verified ownership evidence "
            "— an owner token whose ownership marker must match; a "
            "directory prefix and a SQLite header alone never authorize "
            "continuation (the markerless bypass of record is closed; "
            "the pre-guard historical UAT database is evidence only)"
        )
    marker = read_ownership_marker(real.parent, owner_token)
    if marker is None:
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database lacks the "
            "ownership marker for the supplied owner token; "
            "established ownership evidence is missing"
        )
    if marker.get("db_file") != real.name:
        raise EvaluationDbSafetyError(
            "refusal: the ownership marker names a different db file "
            "than the supplied path; the ownership evidence is "
            "inconsistent"
        )
    created = _marker_created_epoch(marker)
    if created is None:
        # The marker's created_utc is present (a str — read_ownership_
        # marker verified that) but unparseable: the file-replacement
        # check CANNOT be applied to inconsistent ownership evidence.
        # The residual fail-open of record (the check was silently
        # skipped for a malformed timestamp) is closed: refuse.
        raise EvaluationDbSafetyError(
            "refusal: the ownership marker's created_utc timestamp is "
            "malformed (present but unparseable); the file-replacement "
            "check cannot be applied to inconsistent ownership evidence "
            "— the continuation is refused (the malformed-marker "
            "timestamp fail-open of record is closed)"
        )
    try:
        file_epoch = real.stat().st_mtime
    except OSError:
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database file could "
            "not be stat'd after marker verification"
        ) from None
    if file_epoch + 1.0 < created:  # 1 s clock-skew tolerance
        raise EvaluationDbSafetyError(
            "refusal: the database file predates the ownership "
            "marker — a file-replacement case that invalidates the "
            "bounded ownership guarantee"
        )
    _VERIFIED_OWNED[real] = owner_token
    return real


def install_guarded_environment(db_path: str | os.PathLike) -> dict:
    """Install the guarded environment BEFORE Django import.

    * removes the production vendor endpoint environment (unavailable to
      the evaluation process — F-2 HOLD territory); presence is recorded
      as booleans only, values never echoed;
    * removes ANY ambient ``PI_SQLITE_PATH`` (never inherited) and
      installs the guarded path;
    * sets ``DJANGO_SETTINGS_MODULE`` to the project settings (the
      documented ``PI_SQLITE_PATH`` mechanism reads it at import time).

    Ownership evidence of THIS process (the path was established by
    ``fresh_evaluation_db`` or verified by ``verify_uat_owned_db`` with
    an owner token in this process) is mandatory (A4 correction of
    record); an arbitrary caller-supplied path is refused. Returns the
    recorded ambient-presence booleans (for the evidence transcript).
    Raises if the guarded db_path is not an absolute path (a relative
    path could resolve differently per caller cwd).
    """
    real = Path(db_path)
    if not real.is_absolute():
        raise EvaluationDbSafetyError(
            "refusal: the guarded database path must be absolute (a "
            "relative path could resolve to an arbitrary existing file)"
        )
    evidence = _ownership_evidence(real.resolve())
    if evidence is None:
        raise EvaluationDbSafetyError(
            "refusal: no ownership evidence for the supplied guarded "
            "path in this process — the path must have been established "
            "by fresh_evaluation_db or verified by verify_uat_owned_db "
            "with an owner token BEFORE installation (an arbitrary "
            "caller-supplied path cannot bypass the ownership boundary; "
            "the A4 correction of record)"
        )
    recorded = {
        "PI_VENDOR_LOOKUP_BASE_URL": "PI_VENDOR_LOOKUP_BASE_URL" in os.environ,
        "PI_VENDOR_PRICE_ALLOWED_CIDRS": (
            "PI_VENDOR_PRICE_ALLOWED_CIDRS" in os.environ
        ),
        "PI_SQLITE_PATH": "PI_SQLITE_PATH" in os.environ,
    }
    os.environ.pop("PI_VENDOR_LOOKUP_BASE_URL", None)
    os.environ.pop("PI_VENDOR_PRICE_ALLOWED_CIDRS", None)
    os.environ.pop("PI_SQLITE_PATH", None)
    os.environ["PI_SQLITE_PATH"] = str(real)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    return recorded


def preflight_live_route(*, required_provider_env: tuple[str, ...] = (
    "PI_SEMANTIC_AMAX_BASE_URL",
    "PI_SEMANTIC_AMAX_API_KEY",
)) -> None:
    """Refuse BEFORE any external vendor (model route) I/O when the
    configured model route is absent or when the production vendor
    endpoint environment has reappeared in the process. Presence is
    checked only; values are never read into messages or artifacts."""
    if "PI_VENDOR_LOOKUP_BASE_URL" in os.environ:
        raise EvaluationDbSafetyError(
            "refusal: the production vendor endpoint environment "
            "(PI_VENDOR_LOOKUP_BASE_URL) is present in the evaluation "
            "process; it must be removed before any external I/O"
        )
    missing = [name for name in required_provider_env if name not in os.environ]
    if missing:
        raise EvaluationDbSafetyError(
            "refusal: the configured model route is incomplete (missing "
            f"{', '.join(missing)}); the experiment refuses to proceed "
            "before any external vendor I/O"
        )


def verify_django_db_binding(
    expected_db_path: str | os.PathLike,
    *,
    owner_token: str | None = None,
) -> None:
    """Verify the ACTUAL Django database binding AFTER ``django.setup()``
    (call before any migration or write). Explicit runtime checks;
    raises ``EvaluationDbSafetyError`` on any drift. This is the
    correction of the RPUAT defect — equality with ``PI_SQLITE_PATH``
    alone is not proof the connection opened the authorized file — plus
    the Q3-C-QUALIFICATION-READINESS A2/A3 corrections: the checks run
    in this exact order, and the guard opens NOTHING before the
    wrapper-level checks pass:

    1. the EXPECTED path carries ownership evidence of this process
       (fresh/verified) or, when ``owner_token`` is supplied, the
       structural + marker checks of ``verify_uat_owned_db``;
    2. Django's settings backend is sqlite3 and the configured NAME is
       exactly the guarded file;
    3. the connection WRAPPER's settings (backend + NAME) name exactly
       the guarded file — checked BEFORE ``ensure_connection`` (a stale
       wrapper pointing at an unauthorized database is rejected before
       the guard opens anything);
    4. only then is the connection established;
    5. the live SQLite ``PRAGMA database_list`` main database must be
       attached to exactly the guarded file — an EMPTY or ``:memory:``
       main file is REFUSED (only an authorized file-backed SQLite
       database may be bound).

    If a connection was already open before this verification (opened
    by the caller, e.g. by an earlier query), step 5 verifies the
    ACTUAL binding of that open connection. This does NOT prove the
    already-open connection never opened another database at some
    earlier instant — the ordering guarantee covers only what the guard
    itself opens.
    """
    from django.conf import settings  # deferred: guard imports pre-Django
    from django.db import connection

    expected = Path(expected_db_path)
    if not expected.is_absolute():
        raise EvaluationDbSafetyError(
            "refusal: the expected database binding path must be absolute"
        )
    expected = expected.resolve()
    if _is_inside_repo(expected):
        raise EvaluationDbSafetyError(
            "refusal: the expected database binding is inside the "
            "repository tree; aborting before any DB I/O"
        )
    if _ownership_evidence(expected) is None:
        # No process-local evidence: fall back to the full structural +
        # marker verification with the supplied token (a token is
        # REQUIRED on this path — the markerless bypass is closed).
        verify_uat_owned_db(expected, owner_token=owner_token)
        # verify_uat_owned_db re-raises if the token is None / mismatched

    databases = getattr(settings, "DATABASES", None)
    if not isinstance(databases, dict) or "default" not in databases:
        raise EvaluationDbSafetyError(
            "refusal: Django settings carry no DATABASES['default']; the "
            "binding cannot be verified"
        )
    default = databases["default"]
    if default.get("ENGINE") != "django.db.backends.sqlite3":
        raise EvaluationDbSafetyError(
            "refusal: the Django database backend is not sqlite3 "
            f"(got {type(default.get('ENGINE')).__name__}); the "
            "evaluation may only bind a disposable SQLite file"
        )
    configured = Path(str(default.get("NAME", ""))).resolve()
    if configured != expected:
        raise EvaluationDbSafetyError(
            "refusal: Django's configured database file is not the "
            "guarded evaluation file (settings drift; the documented "
            "PI_SQLITE_PATH mechanism must be installed BEFORE Django "
            "import)"
        )

    # A3: the wrapper's ACTUAL configured target is checked BEFORE any
    # connection is opened by the guard.
    wrapper = connection.settings_dict
    if not isinstance(wrapper, dict) or wrapper.get("ENGINE") != (
        "django.db.backends.sqlite3"
    ):
        raise EvaluationDbSafetyError(
            "refusal: the Django connection wrapper's backend is not "
            "sqlite3; the evaluation may only bind a disposable SQLite "
            "file (checked before the connection is opened)"
        )
    opened_cfg = Path(str(wrapper.get("NAME", ""))).resolve()
    if opened_cfg != expected:
        raise EvaluationDbSafetyError(
            "refusal: the Django connection wrapper is configured for a "
            "database file that is not the guarded evaluation file "
            "(a stale wrapper pointing at an unauthorized database is "
            "rejected BEFORE ensure_connection opens anything)"
        )

    connection.ensure_connection()
    cursor = connection.cursor()
    try:
        rows = cursor.execute("PRAGMA database_list").fetchall()
    finally:
        cursor.close()
    main = None
    for row in rows:
        # (seq, name, file) — the main database is seq 0 / name 'main'
        if len(row) >= 3 and (row[0] == 0 or row[1] == "main"):
            main = row[2]
            break
    if main is None:
        raise EvaluationDbSafetyError(
            "refusal: the live SQLite connection reports no main "
            "database; the actual connection target cannot be verified"
        )
    check_pragma_main_file(main, expected)


def check_pragma_main_file(main_file: object, expected_db_path: str | os.PathLike) -> None:
    """The live ``PRAGMA database_list`` main-file check (pure; the A2
    correction of record). The main database must be attached to
    EXACTLY the expected file-backed SQLite database: an EMPTY main
    file, ``:memory:``, or a missing main file is REFUSED, as is any
    other file. Raises ``EvaluationDbSafetyError``."""
    expected = Path(expected_db_path)
    if not expected.is_absolute():
        raise EvaluationDbSafetyError(
            "refusal: the expected database file must be absolute"
        )
    expected = expected.resolve()
    if main_file is None or str(main_file) in (":memory:", ""):
        raise EvaluationDbSafetyError(
            "refusal: the live SQLite main database is in-memory or "
            "unbound (empty PRAGMA main file); only the authorized "
            "file-backed SQLite database may be bound"
        )
    live = Path(str(main_file)).resolve()
    if live != expected:
        raise EvaluationDbSafetyError(
            "refusal: the live SQLite connection has its main database "
            "attached to a file that is not the guarded evaluation file "
            "(the actual connection target drifted)"
        )
