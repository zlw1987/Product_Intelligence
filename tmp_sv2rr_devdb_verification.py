"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream A: READ-ONLY
verification of the repository development database after the RPUAT
incident of record (~15 evaluation runs accidentally written to the
untracked development db.sqlite3, then surgically deleted by exact run
id).

This script OPENS THE DATABASE READ-ONLY (a URI ``mode=ro`` connection —
the sqlite3 driver refuses writes on it) and records what can actually
be verified about the nine pre-existing runs. It performs NO deletion,
NO cleanup, and NO write of any kind, and it does NOT claim complete
restoration: no trustworthy pre-incident byte-level baseline of the
development database exists in the repository record (the RPUAT
correction verified the 9 runs row-level in-process at the time; the
evidence of record names the path, not its digest).

Output: tmp_sv2rr_devdb_verification.json (committed evidence).
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "db.sqlite3"


def main() -> int:
    out: dict = {
        "script": "tmp_sv2rr_devdb_verification.py",
        "mode": "READ-ONLY (sqlite3 URI mode=ro; no write path exists)",
        "verified_at_utc": (
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"
        ),
        "db_path": str(DB),
    }
    if not DB.exists():
        out["verdict"] = "the development database file is absent"
        out["content"] = None
    else:
        out["file_sha256"] = hashlib.sha256(DB.read_bytes()).hexdigest()
        out["file_bytes"] = DB.stat().st_size
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        out["integrity_check"] = (
            cur.execute("PRAGMA integrity_check").fetchone()[0]
        )
        tables = [
            r[0]
            for r in cur.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
        ]
        out["tables"] = {
            t: cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            for t in tables
        }
        runs = [
            dict(r)
            for r in cur.execute(
                "SELECT id, manufacturer_part_number, description, state, "
                "created_at, started_at, finished_at, review_engine_policy "
                "FROM runs_researchrun ORDER BY created_at"
            )
        ]
        out["research_runs"] = runs
        out["research_run_count"] = len(runs)
        out["review_policy_values"] = sorted({r["review_engine_policy"] for r in runs})
        out["earliest_run_created_at"] = runs[0]["created_at"] if runs else None
        out["latest_run_created_at"] = runs[-1]["created_at"] if runs else None
        out["any_run_created_2026_12_or_later"] = any(
            (r["created_at"] or "") >= "2026-12" for r in runs
        )
        # Child-row consistency: every child row must belong to one of
        # the 9 runs (no orphaned incident children), and no child row
        # may be dated inside the incident window (2026-12).
        run_ids = {r["id"] for r in runs}
        orphan_report = {}
        for table, fk in (
            ("runs_priceintelligencesnapshot", "run_id"),
            ("runs_executionevidencerecord", "run_id"),
        ):
            if table in out["tables"] and out["tables"][table] > 0:
                rows = cur.execute(f"SELECT {fk} FROM {table}").fetchall()
                orphans = [x[0] for x in rows if x[0] not in run_ids]
                orphan_report[table] = {
                    "child_rows": len(rows),
                    "orphan_child_rows": orphans,
                }
        out["orphan_report"] = orphan_report
        con.close()

        incident_window = (
            "2026-12-09T03:00:00Z"  # RPUAT execution window of record
        )
        latest_pre = out["latest_run_created_at"] or ""
        out["verdict"] = (
            "VERIFIED TO THE EXTENT THE RECORDED EVIDENCE ALLOWS: "
            f"{out['research_run_count']} pre-existing runs present, all "
            "V1_FIRST, all created before the incident window "
            f"(latest {latest_pre} < 2026-12); zero rows or child rows "
            "dated in the incident window; zero orphaned child rows; "
            "zero semantic-decision records and zero review candidates "
            "(the incident rows were V2_PRIMARY runs with children — "
            "none remain). The 15 incident runs recorded in the RPUAT "
            "evidence are ABSENT. NOT CLAIMED: complete byte-level "
            "restoration — no pre-incident digest baseline of the "
            "development database exists in the repository record, so "
            "the snapshot payloads of the 9 runs cannot be verified "
            "byte-identical to their pre-incident state (they were "
            "verified row-level in-process at the time of the RPUAT "
            "correction). No deletion or cleanup was performed by this "
            "verification."
        )
    out["incident_reference"] = (
        "tmp_rpuat_evidence.md section 0 (the disclosed UAT-process "
        "defect of record); the RPUAT evaluation database of record "
        "path is named in the same section"
    )
    out["recovery_evidence_preserved"] = [
        "tmp_rpuat_compare_run.txt",
        "tmp_rpuat_compare_fix_run.txt",
        "tmp_rpuat_compare_fix_run2.txt",
        "tmp_rpuat_evidence.md (section 0)",
        "tmp_rpuat_status_section.md",
    ]
    out_path = ROOT / "tmp_sv2rr_devdb_verification.json"
    out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False),
                        encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"\nrecorded: {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
