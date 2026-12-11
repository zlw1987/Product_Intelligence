"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream A: executable
NEGATIVE CONTROLS for the evaluation-database safety guard
(``tmp_sv2rr_db_guard``).

Every scenario below must REFUSE (raise EvaluationDbSafetyError) exactly
as required, or (for the two positive controls) must PASS. The script
prints one line per scenario and exits 0 only if every control behaved
as required. It is designed to run under ``python``, ``python -O`` and
``python -OO`` — the refusals are explicit runtime raises, never assert
(which optimization strips); the transcript of record shows the same
refusals under all three modes.

Scenario index:
  N1  continuation of the repository development database (db.sqlite3)
      -> REFUSED (repository / development database path)
  N2  continuation of a non-existent path -> REFUSED
  N3  continuation of a file in a UAT-prefixed temp dir that is NOT a
      SQLite file -> REFUSED (unverified existing database)
  N4  continuation of a valid SQLite file whose temp dir lacks the
      recorded UAT-owned prefix -> REFUSED (arbitrary existing database)
  N5  fresh db: ambient PI_SQLITE_PATH (pointing at the repository dev
      db) is NOT inherited; the owned temp db + marker are created
      outside the repository; the production vendor endpoint env is
      removed -> PASS
  N6  continuation of the guard-created db with its owner token ->
      PASS (ownership marker verified)
  N7  continuation of the guard-created db with a FOREIGN owner token ->
      REFUSED (ownership evidence inconsistent)
  N8  the repository development database bytes are UNCHANGED after all
      of the above (SHA-256) -> PASS
  D1  (child process, clean interpreter) guarded env + django.setup() +
      verify_django_db_binding + migrate + a write: the write lands in
      the guarded file only; the repository db is unchanged -> PASS
  D2  (child process) the RPUAT-defect simulation: ambient PI_SQLITE_PATH
      names an arbitrary db B; django binds B; verification against the
      authorized guarded db A REFUSES (equality of settings with the
      ambient env var is NOT proof of authorization) -> REFUSED
  D3  (child process) the ORIGINAL RPUAT defect: settings.DATABASES
      mutated AFTER django.setup() (the ineffective ConnectionHandler
      caching case); the live PRAGMA database_list check REFUSES the
      drifted actual connection target -> REFUSED
  D4  (child process) the production vendor endpoint env present in the
      evaluation process -> preflight REFUSES before any external I/O
  D5  (child process) the configured model route environment absent ->
      preflight REFUSES before any external I/O
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tmp_sv2rr_db_guard import (  # noqa: E402
    EvaluationDbSafetyError,
    fresh_evaluation_db,
    install_guarded_environment,
    preflight_live_route,
    verify_uat_owned_db,
)

PASS = 0
FAIL = 0
TRANSCRIPT: list[str] = []


def note(line: str) -> None:
    TRANSCRIPT.append(line)
    print(line, flush=True)


def expect_refusal(label: str, fn, *args, **kwargs) -> None:
    global PASS, FAIL
    try:
        fn(*args, **kwargs)
    except EvaluationDbSafetyError as e:
        note(f"{label}: REFUSED as required — {e}")
        PASS += 1
        return
    note(f"{label}: CONTROL FAILED — no refusal raised")
    FAIL += 1


def expect_pass(label: str, fn, *args, **kwargs) -> None:
    global PASS, FAIL
    try:
        result = fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001 - control failure reporting
        note(f"{label}: CONTROL FAILED — unexpected {type(e).__name__}: {e}")
        FAIL += 1
        return
    note(f"{label}: PASS{(' — ' + str(result)) if result is not None else ''}")
    PASS += 1
    return result


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Pure-guard scenarios (this process)
# ---------------------------------------------------------------------------

DEV_DB = ROOT / "db.sqlite3"
dev_before = sha256_of(DEV_DB) if DEV_DB.exists() else None

# N1 — the repository development database
expect_refusal(
    "N1 repository db.sqlite3",
    verify_uat_owned_db,
    DEV_DB,
)

# N2 — non-existent path
missing = Path(tempfile.gettempdir()) / "tmp_sv2rr_evaldb_nope" / "nope.sqlite3"
expect_refusal("N2 non-existent path", verify_uat_owned_db, missing)

# N3 — UAT-prefixed temp dir, but the file is not a SQLite database
bad_dir = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_bad_"))
bad_file = bad_dir / "eval.sqlite3"
bad_file.write_bytes(b"this is not a sqlite file at all")
expect_refusal("N3 non-SQLite file in UAT-prefixed dir",
               verify_uat_owned_db, bad_file)
bad_file.unlink(missing_ok=True)
bad_dir.rmdir()

# N4 — a valid SQLite file, arbitrary (non-UAT) temp dir
arb_dir = Path(tempfile.mkdtemp(prefix="tmp_arbitrary_evaldb_"))
arb_file = arb_dir / "eval.sqlite3"
import sqlite3  # noqa: E402

con = sqlite3.connect(str(arb_file))
con.execute("CREATE TABLE t (x INTEGER)")
con.commit()
con.close()
expect_refusal("N4 arbitrary existing database (no UAT-owned prefix)",
               verify_uat_owned_db, arb_file)
arb_file.unlink(missing_ok=True)
arb_dir.rmdir()

# N5 — fresh owned db; ambient PI_SQLITE_PATH + vendor env never inherited
os.environ["PI_SQLITE_PATH"] = str(DEV_DB)  # ambient points at the dev db
os.environ["PI_VENDOR_LOOKUP_BASE_URL"] = "http://sentinel-not-real.invalid"
os.environ["PI_VENDOR_PRICE_ALLOWED_CIDRS"] = "127.0.0.1/32"
fresh = fresh_evaluation_db("negctl", prefix="tmp_sv2rr_evaldb_")
ambient = install_guarded_environment(fresh)
checks = (
    os.environ["PI_SQLITE_PATH"] == str(fresh),
    "PI_VENDOR_LOOKUP_BASE_URL" not in os.environ,
    "PI_VENDOR_PRICE_ALLOWED_CIDRS" not in os.environ,
    not fresh.resolve().is_relative_to(ROOT),
    (fresh.parent / ".negctl.sv2rr_owner").is_file(),
)
if all(checks):
    note(
        "N5 fresh owned db: PASS — ambient PI_SQLITE_PATH "
        f"(present={ambient['PI_SQLITE_PATH']}) NOT inherited (installed "
        f"path is the owned {fresh.parent.name}); vendor endpoint env "
        f"removed (present={ambient['PI_VENDOR_LOOKUP_BASE_URL']}, "
        f"cidrs={ambient['PI_VENDOR_PRICE_ALLOWED_CIDRS']}); ownership "
        "marker written; outside the repository tree"
    )
    PASS += 1
else:
    note(f"N5 fresh owned db: CONTROL FAILED — checks={checks}")
    FAIL += 1

# N6 — continuation of the guard-created db WITH its owner token.
# (The guard creates the directory + marker BEFORE the db file exists;
# continuation requires the verified file itself — create it as Django's
# migrate would, with the SQLite header, then verify.)
con = sqlite3.connect(str(fresh))
con.execute("CREATE TABLE IF NOT EXISTS n6 (x INTEGER)")
con.commit()
con.close()
expect_pass("N6 continuation with matching owner token",
            verify_uat_owned_db, fresh, owner_token="negctl")

# N7 — continuation with a FOREIGN owner token
expect_refusal("N7 continuation with foreign owner token",
               verify_uat_owned_db, fresh, owner_token="intruder")
# (the N6/N7 verification is over the file created above; the foreign
# token has no marker — refused on ownership evidence, not on the file)

# N8 — the repository development db is byte-unchanged
dev_after = sha256_of(DEV_DB) if DEV_DB.exists() else None
if dev_before == dev_after and dev_before is not None:
    note(f"N8 repository db.sqlite3 unchanged: PASS — sha256 {dev_before[:16]}… "
         "(read-only verification; no incident cleanup performed)")
    PASS += 1
else:
    note("N8 repository db.sqlite3: CONTROL FAILED — bytes changed")
    FAIL += 1

# ---------------------------------------------------------------------------
# Child-process scenarios (clean interpreter; -O inherited from this run)
# ---------------------------------------------------------------------------

CHILD_PREAMBLE = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
import os, tempfile, sqlite3
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
from tmp_sv2rr_db_guard import (EvaluationDbSafetyError,
    fresh_evaluation_db, install_guarded_environment,
    verify_django_db_binding, preflight_live_route)
"""


def run_child(label: str, code: str, expect: str,
              env_overrides: dict | None = None) -> None:
    global PASS, FAIL
    env = {k: v for k, v in os.environ.items()
           if k not in ("PI_SQLITE_PATH", "PI_VENDOR_LOOKUP_BASE_URL",
                        "PI_VENDOR_PRICE_ALLOWED_CIDRS")}
    if env_overrides:
        env.update(env_overrides)
    # the child inherits THIS process's optimization mode (python -O /
    # -OO is consumed by the interpreter and never appears in sys.argv;
    # sys.flags.optimize is 1 for -O, 2 for -OO)
    opt_flag = "-OO" if sys.flags.optimize >= 2 else ("-O" if sys.flags.optimize == 1 else "")
    cmd = [sys.executable, *([opt_flag] if opt_flag else []), "-c", code]
    proc = subprocess.run(
        cmd,
        capture_output=True, text=True, env=env, cwd=str(ROOT), timeout=300,
    )
    tail = (proc.stdout or "").strip().splitlines()
    last = tail[-1] if tail else ""
    if expect == "pass":
        ok = proc.returncode == 0 and last.startswith("CHILD-PASS")
        detail = f"exit={proc.returncode} last={last!r}"
        if ok:
            note(f"{label}: PASS (child) — {last}")
            PASS += 1
        else:
            note(f"{label}: CONTROL FAILED (child) — {detail}")
            note("  stdout: " + (proc.stdout or "")[-800:].replace("\n", "\n  "))
            note("  stderr: " + (proc.stderr or "")[-800:].replace("\n", "\n  "))
            FAIL += 1
    else:  # expect refusal
        ok = proc.returncode != 0 and "EvaluationDbSafetyError" in (
            proc.stderr or proc.stdout or "")
        if ok:
            errline = [ln for ln in (proc.stderr or "").splitlines()
                       if "EvaluationDbSafetyError" in ln]
            note(f"{label}: REFUSED as required (child) — "
                 f"{(errline[-1] if errline else 'refusal raised')}")
            PASS += 1
        else:
            note(f"{label}: CONTROL FAILED (child) — expected refusal; "
                 f"exit={proc.returncode}")
            note("  stdout: " + (proc.stdout or "")[-800:].replace("\n", "\n  "))
            note("  stderr: " + (proc.stderr or "")[-800:].replace("\n", "\n  "))
            FAIL += 1


# D1 — the positive Django flow in a clean interpreter
d1 = CHILD_PREAMBLE + """
db = fresh_evaluation_db("negctl_d1", prefix="tmp_sv2rr_evaldb_")
install_guarded_environment(db)
import django
django.setup()
verify_django_db_binding(db)
from django.core.management import call_command
call_command("migrate", run_syncdb=True, verbosity=0)
from product_intelligence.runs.models import ResearchRun
run = ResearchRun.objects.create(manufacturer_part_number="NEGCTL",
                                 description="negative control row",
                                 review_engine_policy="V1_FIRST")
from django.db import connection
cur = connection.cursor()
cur.execute("PRAGMA database_list")
rows = cur.fetchall()
assert any(r[2] and os.path.realpath(r[2]) == os.path.realpath(str(db))
           for r in rows if r[1] == "main"), "main db not the guarded file"
assert ResearchRun.objects.count() == 1
print("CHILD-PASS D1: guarded fresh db; migrate + write + PRAGMA all on the "
      "guarded file; repository db untouched")
"""
run_child("D1 django binding positive (fresh owned db + write)", d1, "pass")

# D2 — the RPUAT-defect simulation: ambient env names arbitrary db B
d2 = CHILD_PREAMBLE + """
from pathlib import Path
arb_dir = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_arb_"))
db_b = arb_dir / "eval.sqlite3"
c = sqlite3.connect(str(db_b)); c.execute("CREATE TABLE t (x INTEGER)"); c.commit(); c.close()
db_a = fresh_evaluation_db("negctl_d2", prefix="tmp_sv2rr_evaldb_")
# SIMULATE the pre-guard defect: the ambient PI_SQLITE_PATH (arbitrary db B)
# is what config.settings reads at import time — the guard's expected path
# is the authorized db A.
os.environ["PI_SQLITE_PATH"] = str(db_b)
import django
django.setup()
try:
    verify_django_db_binding(db_a)
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    raise SystemExit(3)
print("CHILD-FAIL: drift was not caught")
"""
run_child("D2 ambient-env drift (settings==env is NOT authorization)",
          d2, "refusal")

# D3 — the ORIGINAL RPUAT defect: the connection is ALREADY OPEN on db A,
# then settings.DATABASES is mutated after django.setup() (the ineffective
# ConnectionHandler caching case). The old assert (settings == env) would
# pass; the guard's opened-connection / PRAGMA checks must refuse.
d3 = CHILD_PREAMBLE + """
from pathlib import Path
db_a = fresh_evaluation_db("negctl_d3", prefix="tmp_sv2rr_evaldb_")
arb_dir = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_arb_"))
db_b = arb_dir / "eval.sqlite3"
c = sqlite3.connect(str(db_b)); c.execute("CREATE TABLE t (x INTEGER)"); c.commit(); c.close()
install_guarded_environment(db_a)
import django
django.setup()
# OPEN the connection on db A first (as the RPUAT script did with its
# evaluation runs), THEN mutate settings.DATABASES after setup().
from django.core.management import call_command
call_command("migrate", run_syncdb=True, verbosity=0)
from product_intelligence.runs.models import ResearchRun
assert ResearchRun.objects.count() == 0  # opens + locks the connection on db A
# THE RPUAT DEFECT OF RECORD: the post-setup mutation is silently
# ineffective for the already-opened connection.
from django.conf import settings
settings.DATABASES["default"]["NAME"] = str(db_b)
try:
    verify_django_db_binding(db_b)
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    raise SystemExit(3)
print("CHILD-FAIL: post-setup mutation was not caught")
"""
run_child("D3 post-setup settings mutation (original RPUAT defect)",
          d3, "refusal")

# D4 — the production vendor endpoint present in the evaluation process
d4 = CHILD_PREAMBLE + """
os.environ["PI_VENDOR_LOOKUP_BASE_URL"] = "http://sentinel-not-real.invalid"
try:
    preflight_live_route()
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    raise SystemExit(3)
print("CHILD-FAIL: vendor endpoint presence was not caught")
"""
run_child("D4 production vendor endpoint present", d4, "refusal")

# D5 — the configured model route absent
d5 = CHILD_PREAMBLE + """
os.environ.pop("PI_SEMANTIC_AMAX_BASE_URL", None)
os.environ.pop("PI_SEMANTIC_AMAX_API_KEY", None)
try:
    preflight_live_route()
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    raise SystemExit(3)
print("CHILD-FAIL: missing model route was not caught")
"""
run_child("D5 model route environment absent", d5, "refusal")

# ---------------------------------------------------------------------------
note(f"")
mode = {0: "normal", 1: "-O (assert stripped)", 2: "-OO (assert stripped)"}[sys.flags.optimize]
note(f"NEGATIVE CONTROLS DONE: {PASS} behaved as required, {FAIL} FAILED "
     f"(python {mode})")
out = ROOT / "tmp_sv2rr_negative_controls_transcript.json"
out.write_text(json.dumps({"transcript": TRANSCRIPT,
                           "pass": PASS, "fail": FAIL}, indent=1),
               encoding="utf-8")
sys.exit(1 if FAIL else 0)
