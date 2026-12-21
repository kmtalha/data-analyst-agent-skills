"""
Data Analyst Agent Skills — Local MCP Server (stdio).
Provides 5 zero-API-key, deterministic tools powered by analyst_core.py & pbip_builder.py:
  1. profile_dataset (Single-pass DuckDB SUMMARIZE + Excel .xlsx profiling)
  2. mask_pii_csv (Auto-detect & salted SHA-256 hash PII columns)
  3. run_readonly_sql (Strictly allowlisted single-statement read-only SQL via DuckDB)
  4. audit_report_numbers (Sign/rounding-aware numeric cross-check + PII leak scan)
  5. generate_powerbi_project (Builds a real Power BI Desktop .pbip + TMDL + PBIR project)
"""
import json
import sys
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# Ensure sibling modules are importable regardless of working directory
sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyst_core import (  # noqa: E402
    audit_report,
    mask_pii_csv_file,
    profile_dataset_file,
    run_readonly_sql_query,
)
from pbip_builder import generate_pbip_project  # noqa: E402

mcp = FastMCP("analyst-tools")


@mcp.tool()
def profile_dataset(file_path: str, output_json: str = "", sheet_name: str = "") -> str:
    """Profile a local CSV, Parquet, JSON, or Excel (.xlsx/.xls) file and return schema, row count, null %, distinct counts, and summary stats."""
    result = profile_dataset_file(file_path=file_path, output_json=output_json, sheet_name=sheet_name)
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def mask_pii_csv(input_csv: str, output_csv: str, salt: str = "", allow_overwrite: bool = False) -> str:
    """Auto-detect and salted SHA-256 mask PII columns (email, phone, NID, SSN, name, DOB, account numbers) in a CSV file."""
    result = mask_pii_csv_file(
        input_csv=input_csv,
        output_csv=output_csv,
        salt=salt,
        allow_overwrite=allow_overwrite,
    )
    return json.dumps(result, indent=2)


@mcp.tool()
def run_readonly_sql(query: str, max_rows: int = 100) -> str:
    """Execute a strictly read-only, single-statement SQL query (SELECT / WITH / EXPLAIN / DESCRIBE / SHOW / SUMMARIZE) via DuckDB."""
    result = run_readonly_sql_query(query=query, max_rows=max_rows)
    return json.dumps(result, default=str, indent=2)


@mcp.tool()
def audit_report_numbers(
    report_md_path: str,
    summary_json_path: str,
    check_pii: bool = True,
    charts_dir: str = "",
    charts_script: str = "",
    readme_path: str = "",
    powerbi_dir: str = "",
) -> str:
    """Cross-check numeric values in an Executive Report, scan for raw PII leaks, and optionally audit chart/README/Power BI reproducibility."""
    result = audit_report(
        report_md_path=report_md_path,
        summary_json_path=summary_json_path,
        check_pii=check_pii,
        charts_dir=charts_dir,
        charts_script=charts_script,
        readme_path=readme_path,
        powerbi_dir=powerbi_dir,
    )
    return json.dumps(result, indent=2)


@mcp.tool()
def generate_powerbi_project(
    csv_path: str,
    output_dir: str = "analysis/powerbi",
    project_name: str = "Executive_Dashboard",
    table_name: str = "FactData",
    company: str = "",
    title: str = "",
    subtitle: str = "Commercial Performance, Category Mix & Trend Intelligence",
    palette: str = "corporate",
    header_color: str = "",
    accent_color: str = "",
    spec_path: str = "",
    star_schema_dir: str = "",
    data_folder: str = "",
    use_local_path: bool = False,
    report_format: str = "legacy",
) -> str:
    """Generate a SaaS-grade Power BI Desktop Project (.pbip + Multi-Table Star Schema TMDL + DataFolderPath parameter + 2x Retina PNG wallpaper)."""
    result = generate_pbip_project(
        csv_path=csv_path,
        output_dir=output_dir,
        project_name=project_name,
        table_name=table_name,
        company=company,
        title=title,
        subtitle=subtitle,
        palette=palette,
        header_color=header_color,
        accent_color=accent_color,
        spec_path=spec_path,
        star_schema_dir=star_schema_dir,
        data_folder=data_folder,
        use_local_path=use_local_path,
        report_format=report_format,
    )
    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run()
