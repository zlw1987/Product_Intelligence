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
   to be outside the repository tree.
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
     SQLite file, and that carries the ownership marker when one is
     required (guard-created databases always do; the pre-guard UAT
     database of record is verified by prefix + location + header and is
     named in ``tmp_rpuat_evidence.md`` as the established ownership
     evidence).
4. The production vendor endpoint is unavailable to the evaluation
   process: ``PI_VENDOR_LOOKUP_BASE_URL`` and
   ``PI_VENDOR_PRICE_ALLOWED_CIDRS`` are removed (presence recorded as
   booleans ONLY — the values are never echoed or persisted) before any
   import, and ``preflight_live_route`` refuses to proceed when the
   configured model route is missing, before any external I/O.
5. AFTER ``django.setup()``, ``verify_django_db_binding`` re-checks the
   ACTUAL binding, not the environment variable: the settings backend
   must be ``django.db.backends.sqlite3``, the configured file must be
   exactly the guarded file, the opened connection's settings must name
   exactly the guarded file, and the live SQLite ``PRAGMA database_list``
   must show the main database attached to exactly that file. Any
   mismatch raises before the caller may write anything.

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
]

_OwnerTokenRe = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

#: The recorded UAT-owned temp-directory prefixes. A continued database
#: must live in a directory named with one of these prefixes (this is the
#: established-ownership evidence for guard-created databases, together
#: with the marker file; for the pre-guard RPUAT database of record it is
#: the named path in tmp_rpuat_evidence.md).
UAT_OWNED_DB_PREFIXES: tuple[str, ...] = (
    "tmp_rpuat_evaldb_",
    "tmp_sv2rr_evaldb_",
)

_MARKER_TEMPLATE = ".{token}.sv2rr_owner"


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
        "purpose": "disposable UAT/experiment evaluation database",
    }
    marker.write_text(json.dumps(payload, indent=1, sort_keys=True),
                      encoding="utf-8")
    return marker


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
    explicit, not structural).
    """
    _validate_owner_token(owner_token)
    if not _is_under_os_temp(Path(tempfile.gettempdir())):
        raise EvaluationDbSafetyError(
            "the OS temporary directory is unavailable; a fresh owned "
            "evaluation database cannot be established"
        )
    if prefix is None:
        prefix = "tmp_sv2rr_evaldb_"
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
    return db_path


def verify_uat_owned_db(
    path: str | os.PathLike,
    *,
    owner_prefixes: tuple[str, ...] = UAT_OWNED_DB_PREFIXES,
    owner_token: str | None = None,
) -> Path:
    """Verify an EXPLICITLY SUPPLIED existing evaluation database before
    it may be opened, migrated or written (continuation path).

    Acceptance requires ALL of:
    * the path exists and is a regular file (unverified existing
      databases are refused);
    * it is OUTSIDE the repository tree (development / repository
      database paths — including ``db.sqlite3`` — are refused);
    * it is UNDER the OS temporary directory (a production or
      arbitrary-location database is refused);
    * its parent directory name starts with one of the recorded
      UAT-owned prefixes (``owner_prefixes``);
    * it carries the SQLite header (it is a database file, not an
      arbitrary file);
    * when ``owner_token`` is supplied, the matching ownership marker
      must be present and consistent (guard-created databases); when it
      is None, the prefix + location + header are the verification (the
      pre-guard UAT database of record is named in
      tmp_rpuat_evidence.md — its established ownership evidence).

    Returns the verified absolute path. Raises
    ``EvaluationDbSafetyError`` on any refusal (BEFORE any open).
    """
    candidate = Path(path)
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
    if not any(parent_name.startswith(p) for p in owner_prefixes):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database's directory does "
            f"not carry a recorded UAT-owned prefix {owner_prefixes!r}; "
            "unverified existing databases are refused"
        )
    if not _sqlite_header_ok(real):
        raise EvaluationDbSafetyError(
            "refusal: the supplied evaluation database does not carry a "
            "SQLite header; it is not a verified database file"
        )
    if owner_token is not None:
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

    Returns the recorded ambient-presence booleans (for the evidence
    transcript). Raises if the guarded db_path is not an absolute path
    (a relative path could resolve differently per caller cwd).
    """
    real = Path(db_path)
    if not real.is_absolute():
        raise EvaluationDbSafetyError(
            "refusal: the guarded database path must be absolute (a "
            "relative path could resolve to an arbitrary existing file)"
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


def verify_django_db_binding(expected_db_path: str | os.PathLike) -> None:
    """Verify the ACTUAL Django database binding AFTER ``django.setup()``
    (call before any DB I/O). Explicit runtime checks; raises
    ``EvaluationDbSafetyError`` on any drift. This is the correction of
    the RPUAT defect: equality with ``PI_SQLITE_PATH`` alone is not
    proof the connection opened the authorized file — the settings
    backend, the configured NAME, the opened connection's settings, and
    the live SQLite ``PRAGMA database_list`` are all checked.
    """
    from django.conf import settings  # deferred: guard imports pre-Django
    from django.db import connection

    expected = Path(expected_db_path).resolve()
    if not expected.is_absolute():
        raise EvaluationDbSafetyError(
            "refusal: the expected database binding path must be absolute"
        )
    if _is_inside_repo(expected):
        raise EvaluationDbSafetyError(
            "refusal: Django is bound to a database inside the "
            "repository tree; aborting before any DB I/O"
        )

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

    connection.ensure_connection()
    opened = Path(str(connection.settings_dict.get("NAME", ""))).resolve()
    if opened != expected:
        raise EvaluationDbSafetyError(
            "refusal: the opened Django connection's settings name a "
            "database file that is not the guarded evaluation file"
        )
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
    if main not in (":memory:", ""):
        live = Path(str(main)).resolve()
        if live != expected:
            raise EvaluationDbSafetyError(
                "refusal: the live SQLite connection has its main "
                "database attached to a file that is not the guarded "
                "evaluation file (the actual connection target drifted)"
            )
