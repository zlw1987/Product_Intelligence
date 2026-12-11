"""SEMANTIC-V2-REAL-PRODUCT-UAT — bounded completion pass: the 5
budget-exhausted eligible cases (RPUAT-069/071/072/073/074). Total live
calls for the UAT become 65 (the original 60 + this bounded 5). No new
cases are added; only the NOT_EVALUATED_BUDGET rows are replaced by
actual evaluations.

RECALL-RECOVERY Workstream A correction of record: the hardcoded ambient
evaluation-db path (a pre-guard continuation WITHOUT ownership
verification) is replaced by the explicit RPUAT_EVAL_DB supply + the
guard's ownership verification BEFORE any Django import.

Q3-C-QUALIFICATION-READINESS A1 correction of record (this file,
superseding the RECALL-RECOVERY version preserved under
tmp_sv2q3c_scripts_preserved/): WRITABLE CONTINUATION OF THE PRE-GUARD
HISTORICAL RPUAT DATABASE IS RETIRED (the mandated Option 1 — the
simpler option, because historical writable continuation is
unnecessary). This bounded +5 completion pass was ALREADY EXECUTED and
RECORDED (the 65/65 evaluations of record in
tmp_rpuat_comparison.json; the historical database of record is named
in tmp_rpuat_evidence.md). The historical database is preserved as
READ-ONLY historical evidence; no marker exists for it (it predates the
guard) and no owner token can therefore verify it. Executing this
script now is refused fail-closed, regardless of what RPUAT_EVAL_DB /
RPUAT_EVAL_DB_OWNER_TOKEN name.
"""
from __future__ import annotations

import sys

sys.exit(
    "RETIRED (Q3-C-QUALIFICATION-READINESS A1, Option 1): writable "
    "continuation of the pre-guard historical RPUAT evaluation database "
    "is retired — the bounded +5 completion pass was already executed "
    "and recorded (tmp_rpuat_comparison.json: 65/65 evaluations of "
    "record). The historical database is preserved as read-only "
    "historical evidence (named in tmp_rpuat_evidence.md) and carries "
    "no ownership marker, so no owner token can verify it for writable "
    "continuation. No further evaluation work is authorized on it by "
    "this script."
)
