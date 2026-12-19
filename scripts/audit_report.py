"""
CLI Executable Report Auditor — Cross-checks numbers in EXECUTIVE_REPORT.md against 03_eda_summary.json
and scans for unmasked PII leaks.
Usage: python scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp-server"))

from analyst_core import audit_report  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit Executive Report numbers against verified EDA JSON and scan for PII leaks."
    )
    parser.add_argument("report", help="Path to EXECUTIVE_REPORT.md")
    parser.add_argument("--summary", required=True, help="Path to 03_eda_summary.json")
    parser.add_argument("--rel-tol", type=float, default=1e-3, help="Relative numeric tolerance (default: 0.001)")
    parser.add_argument("--abs-tol", type=float, default=0.05, help="Absolute numeric tolerance (default: 0.05)")
    parser.add_argument("--skip-pii-check", action="store_true", help="Skip scanning report text for raw PII leaks")
    args = parser.parse_args()

    result = audit_report(
        report_md_path=args.report,
        summary_json_path=args.summary,
        check_pii=not args.skip_pii_check,
        rel_tol=args.rel_tol,
        abs_tol=args.abs_tol,
    )

    if "error" in result:
        print(f"[ERROR] {result['error']}")
        sys.exit(1)

    print(json.dumps(result, indent=2))
    sys.exit(0 if result.get("status") == "PASS" else 1)


if __name__ == "__main__":
    main()
