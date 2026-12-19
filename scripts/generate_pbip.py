"""
CLI Power BI Project (.pbip + TMDL + PBIR) Generator.
Builds a real, double-clickable Power BI Desktop dashboard project from a cleaned CSV file.

Usage:
  python scripts/generate_pbip.py --csv analysis/cleaned_data.csv --output analysis/powerbi --name Executive_Dashboard
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp-server"))

from pbip_builder import generate_pbip_project  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a working Power BI Desktop Project (.pbip + TMDL + PBIR) from a cleaned CSV."
    )
    parser.add_argument("--csv", required=True, help="Path to the cleaned CSV dataset")
    parser.add_argument("--output", default="analysis/powerbi", help="Output folder for the .pbip project")
    parser.add_argument("--name", default="Executive_Dashboard", help="Power BI project display name")
    parser.add_argument("--table", default="FactData", help="Fact table name inside the semantic model")
    args = parser.parse_args()

    result = generate_pbip_project(
        csv_path=args.csv,
        output_dir=args.output,
        project_name=args.name,
        table_name=args.table,
    )

    if "error" in result:
        print(f"[ERROR] {result['error']}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
