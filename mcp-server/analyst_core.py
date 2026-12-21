"""
Thin re-export layer for MCP server and root scripts.
Single source of truth lives inside:
  - skills/data-prep-etl/scripts/data_tools.py
  - skills/analysis-auditor/scripts/audit_report.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (
    ROOT / "skills" / "data-prep-etl" / "scripts",
    ROOT / "skills" / "analysis-auditor" / "scripts",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from audit_report import audit_artifacts, audit_report, scan_pii_leaks  # noqa: E402, F401
from data_tools import (  # noqa: E402, F401
    mask_pii_csv_file,
    profile_dataset_file,
    run_readonly_sql_query,
    validate_readonly_sql,
)
