"""
CLI wrapper for skills/analysis-auditor/scripts/audit_report.py.
Usage: python scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "analysis-auditor" / "scripts"))

from audit_report import main  # noqa: E402

if __name__ == "__main__":
    main()
