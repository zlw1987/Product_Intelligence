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
  G1  (A1) a valid SQLite file in a CORRECTLY PREFIXED temp dir WITHOUT
      an ownership marker, supplied with no token -> REFUSED (the
      markerless bypass of record is closed)
  G2  (A1) the same file supplied with a WRONG owner token -> REFUSED
      (wrong ownership marker)
  G3  (A1) tmp_rpuat_compare_finish.py execution -> REFUSED fail-closed
      (writable continuation of the pre-guard historical database is
      RETIRED — the bounded +5 pass already executed + recorded)
  G4  (A1) tmp_rpuat_compare.py continuation WITHOUT the token env ->
      REFUSED (usage, before any import)
  G5  (A1) tmp_rpuat_compare.py continuation WITH a token over a
      markerless prefixed db -> REFUSED (ownership marker missing)
  G6  (A1) tmp_rpuat_web_uat.py continuation WITHOUT the token env ->
      REFUSED (usage, before any import)
  G7  (A1) tmp_rpuat_web_uat.py continuation WITH a token over a
      markerless prefixed db -> REFUSED (ownership marker missing)
  G8  (A1) continuation via a SYMLINK path to a verified db -> REFUSED
      (no indirection)
  G9  (A1) continuation via a path with a ``..`` traversal component ->
      REFUSED
  G10 (A4) install_guarded_environment over an ARBITRARY absolute path
      with no process-local ownership evidence -> REFUSED
  G11 (A1) a database file BACKDATED to predate its ownership marker ->
      REFUSED (bounded file-replacement detection)
  G12 (A2) check_pragma_main_file over "" / ":memory:" / a foreign file
      -> REFUSED; over the authorized file -> PASS
  G13 (A4) fresh_evaluation_db with an escaping db_name or a
      non-recorded prefix -> REFUSED
  G14 (A3, child process) a STALE connection wrapper pointing at an
      unauthorized database -> REFUSED before ensure_connection; the
      proof line shows no connection was opened by the guard
  G15 (A2, child process) the live SQLite main attachment is IN-MEMORY
      -> REFUSED
  D1  (child process, clean interpreter) guarded env + django.setup() +
      verify_django_db_binding + migrate + a write: the write lands in
      the guarded file only; the repository db is unchanged -> PASS
  D2  (child process) the RPUAT-defect simulation: ambient PI_SQLITE_PATH
      names an arbitrary db B; django binds B; verification against the
      authorized guarded db A REFUSES (equality of settings with the
      ambient env var is NOT proof of authorization) -> REFUSED
  D3  (child process) the ORIGINAL RPUAT defect: settings.DATABASES
      mutated AFTER django.setup() (the ineffective ConnectionHandler
      caching case); the verification REFUSES — at the expected-path
      ownership check (the mutated target has no ownership evidence in
      this process; before any settings / wrapper / PRAGMA check) ->
      REFUSED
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
    check_pragma_main_file,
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
# G scenarios — the Q3-C-QUALIFICATION-READINESS A1/A2/A3/A4 negative
# controls of record (all must REFUSE, except the named PASS controls)
# ---------------------------------------------------------------------------

# a CORRECTLY PREFIXED temp dir with a valid SQLite file and NO marker
pfx_dir = Path(tempfile.mkdtemp(prefix="tmp_sv2rr_evaldb_nomark_"))
pfx_file = pfx_dir / "eval.sqlite3"
con = sqlite3.connect(str(pfx_file))
con.execute("CREATE TABLE t (x INTEGER)")
con.commit()
con.close()
expect_refusal("G1 prefixed dir, valid SQLite, NO marker, no token",
               verify_uat_owned_db, pfx_file)
expect_refusal("G2 prefixed dir, valid SQLite, NO marker, WRONG token",
               verify_uat_owned_db, pfx_file, owner_token="g2intruder")

# G3 — the finish script is RETIRED (writable continuation of the
# pre-guard historical database): even with a verified-looking supply it
# must refuse fail-closed.
g3_env = dict(os.environ)
g3_env["RPUAT_EVAL_DB"] = str(pfx_file)
g3_env["RPUAT_EVAL_DB_OWNER_TOKEN"] = "g3token"
proc = subprocess.run([sys.executable, str(ROOT / "tmp_rpuat_compare_finish.py")],
                      capture_output=True, text=True, cwd=str(ROOT),
                      env=g3_env, timeout=120)
g3out = (proc.stdout or "") + (proc.stderr or "")
if proc.returncode != 0 and "RETIRED" in g3out:
    note("G3 finish script retired: REFUSED as required (exit "
         f"{proc.returncode}; 'RETIRED' in output)")
    PASS += 1
else:
    note(f"G3 finish script: CONTROL FAILED — exit={proc.returncode}")
    FAIL += 1

# G4 — compare continuation WITHOUT the token env (usage refusal before
# any import; no Django, fast)
g4_env = {k: v for k, v in os.environ.items()
          if k not in ("RPUAT_EVAL_DB", "RPUAT_EVAL_DB_OWNER_TOKEN")}
g4_env["RPUAT_EVAL_DB"] = str(pfx_file)
proc = subprocess.run([sys.executable, str(ROOT / "tmp_rpuat_compare.py")],
                      capture_output=True, text=True, cwd=str(ROOT),
                      env=g4_env, timeout=120)
g4out = (proc.stdout or "") + (proc.stderr or "")
if proc.returncode != 0 and "RPUAT_EVAL_DB_OWNER_TOKEN" in g4out:
    note("G4 compare continuation without token: REFUSED as required "
         f"(exit {proc.returncode}; token requirement in output)")
    PASS += 1
else:
    note(f"G4 compare continuation without token: CONTROL FAILED — exit={proc.returncode}")
    note("  stdout: " + (proc.stdout or "")[-800:].replace("\n", "\n  "))
    note("  stderr: " + (proc.stderr or "")[-800:].replace("\n", "\n  "))
    FAIL += 1

# G5 — compare continuation WITH a token over the MARKERLESS prefixed db
# (the markerless bypass is closed: a token without a matching marker is
# refused before any Django import)
g5_env = dict(g4_env)
g5_env["RPUAT_EVAL_DB_OWNER_TOKEN"] = "g5token"
proc = subprocess.run([sys.executable, str(ROOT / "tmp_rpuat_compare.py")],
                      capture_output=True, text=True, cwd=str(ROOT),
                      env=g5_env, timeout=120)
g5out = (proc.stdout or "") + (proc.stderr or "")
if proc.returncode != 0 and "EvaluationDbSafetyError" in g5out:
    note("G5 compare continuation with token over markerless db: REFUSED "
         "as required (ownership marker missing)")
    PASS += 1
else:
    note(f"G5: CONTROL FAILED — exit={proc.returncode}")
    note("  stderr: " + (proc.stderr or "")[-800:].replace("\n", "\n  "))
    FAIL += 1

# G6 — web UAT continuation WITHOUT the token env
g6_env = {k: v for k, v in os.environ.items()
          if k not in ("RPUAT_EVAL_DB", "RPUAT_EVAL_DB_OWNER_TOKEN")}
g6_env["RPUAT_EVAL_DB"] = str(pfx_file)
proc = subprocess.run([sys.executable, str(ROOT / "tmp_rpuat_web_uat.py")],
                      capture_output=True, text=True, cwd=str(ROOT),
                      env=g6_env, timeout=120)
g6out = (proc.stdout or "") + (proc.stderr or "")
if proc.returncode != 0 and "RPUAT_EVAL_DB_OWNER_TOKEN" in g6out:
    note("G6 web UAT continuation without token: REFUSED as required")
    PASS += 1
else:
    note(f"G6: CONTROL FAILED — exit={proc.returncode}")
    FAIL += 1

# G7 — web UAT continuation WITH a token over the MARKERLESS prefixed db
g7_env = dict(g6_env)
g7_env["RPUAT_EVAL_DB_OWNER_TOKEN"] = "g7token"
proc = subprocess.run([sys.executable, str(ROOT / "tmp_rpuat_web_uat.py")],
                      capture_output=True, text=True, cwd=str(ROOT),
                      env=g7_env, timeout=120)
g7out = (proc.stdout or "") + (proc.stderr or "")
if proc.returncode != 0 and "EvaluationDbSafetyError" in g7out:
    note("G7 web UAT continuation with token over markerless db: REFUSED "
         "as required (ownership marker missing)")
    PASS += 1
else:
    note(f"G7: CONTROL FAILED — exit={proc.returncode}")
    FAIL += 1

# G8 — continuation via a SYMLINK to a verified db
try:
    link = pfx_dir / "link.sqlite3"
    os.symlink(str(fresh), str(link))
    expect_refusal("G8 symlinked continuation path",
                   verify_uat_owned_db, link, owner_token="negctl")
    link.unlink()
except OSError as e:
    note(f"G8 symlink creation unavailable on this host "
         f"({type(e).__name__}); control SKIPPED (recorded)")

# G9 — continuation via a path with a ``..`` traversal component
expect_refusal("G9 traversal component in continuation path",
               verify_uat_owned_db,
               fresh.parent / ".." / fresh.parent.name / fresh.name,
               owner_token="negctl")

# G10 — install over an ARBITRARY absolute path (no process evidence)
expect_refusal("G10 install_guarded_environment arbitrary path",
               install_guarded_environment, pfx_file)

# G11 — backdated database file (bounded file-replacement detection)
db_rep = fresh_evaluation_db("g11rep", prefix="tmp_sv2rr_evaldb_")
con = sqlite3.connect(str(db_rep))
con.execute("CREATE TABLE t (x INTEGER)")
con.commit()
con.close()
import time as _time
_old = _time.time() - 3600
os.utime(db_rep, (_old, _old))
expect_refusal("G11 database file predates its ownership marker",
               verify_uat_owned_db, db_rep, owner_token="g11rep")
db_rep.unlink(missing_ok=True)
for _e in db_rep.parent.iterdir():
    _e.unlink(missing_ok=True)
db_rep.parent.rmdir()

# G12 — check_pragma_main_file: empty / in-memory / foreign -> refuse;
# the authorized file -> pass
expect_refusal("G12a PRAGMA main file empty", check_pragma_main_file, "", fresh)
expect_refusal("G12b PRAGMA main file :memory:", check_pragma_main_file,
               ":memory:", fresh)
expect_refusal("G12c PRAGMA main file foreign", check_pragma_main_file,
               str(pfx_file), fresh)
expect_pass("G12d PRAGMA main file the authorized file",
            check_pragma_main_file, str(fresh), fresh)

# G13 — fresh db name escape / non-recorded prefix
expect_refusal("G13a fresh db_name with traversal", fresh_evaluation_db,
               "g13a", db_name="../escape.sqlite3")
expect_refusal("G13b fresh prefix not recorded", fresh_evaluation_db,
               "g13b", prefix="tmp_arbitrary_")

# cleanup the markerless prefixed dir
pfx_file.unlink(missing_ok=True)
pfx_dir.rmdir()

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
            proof = [ln for ln in (proc.stdout or "").splitlines()
                     if "WRAPPER_CHECK_PROOF" in ln]
            note(f"{label}: REFUSED as required (child) — "
                 f"{(errline[-1] if errline else 'refusal raised')}")
            if proof:
                note(f"  proof: {proof[-1].strip()}")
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
# pass; the guard must refuse — at the expected-path ownership check (the
# mutated target has no ownership evidence in this process), BEFORE any
# settings / wrapper / PRAGMA check, and before the guard opens anything.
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

# G14 — a STALE connection wrapper pointing at an unauthorized database:
# refused BEFORE ensure_connection; the proof line shows no connection
# was opened by the guard (A3).
g14 = CHILD_PREAMBLE + """
from pathlib import Path
db_a = fresh_evaluation_db("negctl_g14", prefix="tmp_sv2rr_evaldb_")
install_guarded_environment(db_a)
import django
django.setup()
from django.db import connection
# the stale-wrapper defect shape: the wrapper's OWN settings_dict is
# pointed at an unauthorized file (settings.DATABASES still names A;
# nothing is open yet)
import tempfile as _tf, sqlite3 as _s3
arb_dir = Path(_tf.mkdtemp(prefix="tmp_sv2rr_evaldb_arb_"))
db_b = arb_dir / "eval.sqlite3"
c = _s3.connect(str(db_b)); c.execute("CREATE TABLE t (x INTEGER)"); c.commit(); c.close()
# reassign the wrapper's OWN settings dict (a stale wrapper created
# from an earlier configuration) — settings.DATABASES still names A
connection.settings_dict = dict(connection.settings_dict, NAME=str(db_b))
try:
    verify_django_db_binding(db_a)
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    print(f"WRAPPER_CHECK_PROOF: guard_opened_connection={connection.connection is not None}")
    raise SystemExit(3)
print("CHILD-FAIL: stale wrapper was not caught")
"""
run_child("G14 stale connection wrapper (refused before ensure_connection)",
          g14, "refusal")

# G15 — the live SQLite main attachment is IN-MEMORY (the A2 defect
# shape): refused by the PRAGMA main-file check.
g15 = CHILD_PREAMBLE + """
from pathlib import Path
db_a = fresh_evaluation_db("negctl_g15", prefix="tmp_sv2rr_evaldb_")
install_guarded_environment(db_a)
import django
django.setup()
from django.db import connection
connection.ensure_connection()
import sqlite3 as _s3
live = connection.connection
live.close()
connection.connection = _s3.connect(":memory:")
try:
    verify_django_db_binding(db_a)
except EvaluationDbSafetyError as e:
    print(f"EvaluationDbSafetyError: {e}")
    raise SystemExit(3)
print("CHILD-FAIL: in-memory main was not caught")
"""
run_child("G15 live main in-memory (refused by the PRAGMA check)",
          g15, "refusal")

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
out = ROOT / "tmp_sv2q3c_guard_negative_controls_transcript.json"
out.write_text(json.dumps({"transcript": TRANSCRIPT,
                           "pass": PASS, "fail": FAIL}, indent=1),
               encoding="utf-8")
sys.exit(1 if FAIL else 0)
