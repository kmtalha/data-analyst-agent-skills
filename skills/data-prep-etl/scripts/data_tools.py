"""
Self-contained Data Profiling, Salted PII Masking, and Read-Only SQL CLI.
Bundled directly inside skills/data-prep-etl/scripts/ so 1-line `npx skills add` works standalone.

Usage:
  python skills/data-prep-etl/scripts/data_tools.py profile data.csv --output analysis/state/01_schema.json
  python skills/data-prep-etl/scripts/data_tools.py mask-pii data.csv --output analysis/masked_data.csv
  python skills/data-prep-etl/scripts/data_tools.py sql "SELECT COUNT(*) FROM read_csv_auto('data.csv')"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
from pathlib import Path
from typing import Any

ALLOWED_SQL_STARTS = {"SELECT", "WITH", "EXPLAIN", "DESCRIBE", "SHOW", "SUMMARIZE"}
FORBIDDEN_SQL = re.compile(
    r"\b("
    r"DROP|DELETE|UPDATE|INSERT|TRUNCATE|ALTER|GRANT|REVOKE|CREATE|REPLACE|"
    r"COPY|ATTACH|DETACH|EXPORT|IMPORT|INSTALL|LOAD|PRAGMA|SET|CALL|EXECUTE|"
    r"VACUUM|CHECKPOINT"
    r")\b",
    re.IGNORECASE,
)

PII_COL_PATTERN = re.compile(
    r"(email|e_mail|phone|mobile|cell|nid|ssn|national_id|passport|bank|"
    r"account_no|card_no|address|full_name|customer_name|first_name|last_name|"
    r"dob|birth_date|date_of_birth|ip_address)",
    re.IGNORECASE,
)
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
PHONE_REGEX = re.compile(r"^(?:\+?\d[\d\-\s\(\)]{7,16}\d)$")
ISO_DATE_REGEX = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}$")
SSN_REGEX = re.compile(r"^\d{3}-\d{2}-\d{4}$")


def _strip_sql_comments_and_strings(query: str) -> str:
    no_block = re.sub(r"/\*[\s\S]*?\*/", " ", query)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", no_line)
    return no_strings.strip()


def validate_readonly_sql(query: str) -> tuple[bool, str]:
    """Validate that a SQL query is strictly read-only and single-statement."""
    if not query or not query.strip():
        return False, "Blocked: Empty SQL query."

    sanitized = _strip_sql_comments_and_strings(query)
    if not sanitized:
        return False, "Blocked: Empty SQL query after stripping comments."

    trimmed = sanitized.rstrip().rstrip(";").strip()
    if ";" in trimmed:
        return False, "Blocked: Multi-statement SQL queries are not allowed."

    first_token_match = re.match(r"^([A-Za-z_]+)", trimmed)
    if not first_token_match or first_token_match.group(1).upper() not in ALLOWED_SQL_STARTS:
        return False, (
            "Blocked: Query must start with a read-only statement "
            f"({', '.join(sorted(ALLOWED_SQL_STARTS))})."
        )

    forbidden_match = FORBIDDEN_SQL.search(trimmed)
    if forbidden_match:
        return False, f"Blocked: Forbidden SQL keyword '{forbidden_match.group(1).upper()}'."

    return True, "OK"


def _is_phone_value(value: str) -> bool:
    s = value.strip()
    if ISO_DATE_REGEX.match(s) or "." in s:
        return False
    if not PHONE_REGEX.match(s):
        return False
    digits = re.sub(r"\D", "", s)
    return 8 <= len(digits) <= 15


def _profile_with_pandas(df: Any, file_path: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    import pandas as pd

    row_count = int(len(df))
    columns = []
    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        null_pct = round((null_count / row_count) * 100, 2) if row_count > 0 else 0.0
        distinct_count = int(series.nunique(dropna=True))
        col_info: dict[str, Any] = {
            "name": str(col),
            "type": str(series.dtype),
            "null_count": null_count,
            "null_pct": null_pct,
            "distinct_count": distinct_count,
        }
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            non_null = series.dropna()
            if len(non_null) > 0:
                col_info["min"] = float(non_null.min())
                col_info["max"] = float(non_null.max())
                col_info["avg"] = round(float(non_null.mean()), 4)
        columns.append(col_info)

    result: dict[str, Any] = {
        "file": str(file_path),
        "row_count": row_count,
        "column_count": len(columns),
        "columns": columns,
    }
    if extra:
        result.update(extra)
    return result


def profile_dataset_file(file_path: str, output_json: str = "", sheet_name: str = "") -> dict[str, Any]:
    """Profile a local CSV, Parquet, JSON, or Excel (.xlsx/.xls) file."""
    path = Path(file_path)
    if not path.exists():
        return {"error": f"File not found: {file_path}"}

    ext = path.suffix.lower()

    if ext in {".xlsx", ".xls"}:
        import pandas as pd

        with pd.ExcelFile(path) as xl:
            sheets = list(xl.sheet_names)
            target_sheet = sheet_name if sheet_name else sheets[0]
            if target_sheet not in sheets:
                return {"error": f"Sheet '{target_sheet}' not found. Available sheets: {sheets}"}
            df = pd.read_excel(xl, sheet_name=target_sheet)
        result = _profile_with_pandas(
            df,
            path,
            extra={"engine": "pandas_excel", "sheets": sheets, "active_sheet": target_sheet},
        )
    elif ext in {".csv", ".parquet", ".json"}:
        try:
            import duckdb
        except ImportError:
            duckdb = None

        if duckdb is not None:
            safe_posix = path.as_posix().replace("'", "''")
            if ext == ".csv":
                source = f"read_csv_auto('{safe_posix}')"
            elif ext == ".parquet":
                source = f"read_parquet('{safe_posix}')"
            else:
                source = f"read_json_auto('{safe_posix}')"

            with duckdb.connect(database=":memory:") as con:
                summary_rows = con.execute(f"SUMMARIZE SELECT * FROM {source}").fetchall()
                row_count = int(summary_rows[0][10]) if summary_rows else 0

                columns = []
                for row in summary_rows:
                    (
                        col_name,
                        col_type,
                        col_min,
                        col_max,
                        approx_unique,
                        col_avg,
                        col_std,
                        q25,
                        q50,
                        q75,
                        col_count,
                        null_pct_raw,
                    ) = row
                    null_pct = round(float(str(null_pct_raw).rstrip("%")), 2) if null_pct_raw is not None else 0.0
                    null_count = int(round((null_pct / 100.0) * row_count)) if row_count > 0 else 0
                    col_entry: dict[str, Any] = {
                        "name": col_name,
                        "type": col_type,
                        "null_count": null_count,
                        "null_pct": null_pct,
                        "distinct_count": int(approx_unique) if approx_unique is not None else 0,
                        "min": col_min,
                        "max": col_max,
                    }
                    if col_avg is not None:
                        col_entry["avg"] = col_avg
                    if col_std is not None:
                        col_entry["std"] = col_std
                    if q50 is not None:
                        col_entry["q25"] = q25
                        col_entry["q50"] = q50
                        col_entry["q75"] = q75
                    columns.append(col_entry)

            result = {
                "file": str(path),
                "engine": "duckdb",
                "row_count": row_count,
                "column_count": len(columns),
                "columns": columns,
            }
        else:
            import pandas as pd

            if ext == ".csv":
                df = pd.read_csv(path)
            elif ext == ".json":
                df = pd.read_json(path)
            else:
                try:
                    df = pd.read_parquet(path)
                except ImportError:
                    return {"error": "duckdb or pyarrow is required to profile .parquet files."}
            result = _profile_with_pandas(df, path, extra={"engine": "pandas_fallback"})
    else:
        return {"error": f"Unsupported extension for dataset profiler: {ext}"}

    if output_json:
        out_path = Path(output_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    return result


def mask_pii_csv_file(
    input_csv: str,
    output_csv: str,
    salt: str = "",
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Auto-detect and salted SHA-256 mask PII columns in a CSV file without losing leading zeros."""
    import pandas as pd

    in_path = Path(input_csv)
    if not in_path.exists():
        return {"error": f"File not found: {input_csv}"}

    out_path = Path(output_csv)
    if not allow_overwrite and in_path.resolve() == out_path.resolve():
        return {
            "error": (
                "Refusing to overwrite input CSV in place. "
                "Specify a separate output_csv path (or set allow_overwrite=True)."
            )
        }

    if salt:
        effective_salt = salt
        salt_mode = "custom"
    elif os.environ.get("PII_SALT"):
        effective_salt = os.environ["PII_SALT"]
        salt_mode = "env"
    else:
        effective_salt = secrets.token_hex(16)
        salt_mode = "ephemeral"

    df = pd.read_csv(in_path, dtype=str, keep_default_na=True)
    masked_cols: list[str] = []

    for col in df.columns:
        is_pii = bool(PII_COL_PATTERN.search(str(col)))
        if not is_pii:
            sample = df[col].dropna().astype(str).head(50)
            if len(sample) > 0:
                email_hits = sample.apply(lambda x: bool(EMAIL_REGEX.match(x.strip()))).mean()
                phone_hits = sample.apply(_is_phone_value).mean()
                ssn_hits = sample.apply(lambda x: bool(SSN_REGEX.match(x.strip()))).mean()
                if email_hits > 0.5 or phone_hits > 0.5 or ssn_hits > 0.5:
                    is_pii = True

        if is_pii:
            df[col] = df[col].apply(
                lambda v: v
                if pd.isna(v)
                else "MASKED_"
                + hashlib.sha256(f"{effective_salt}:{str(v).strip()}".encode("utf-8")).hexdigest()[:12]
            )
            masked_cols.append(str(col))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)

    return {
        "status": "success",
        "input_file": str(in_path),
        "output_file": str(out_path),
        "rows": int(len(df)),
        "masked_columns": masked_cols,
        "salt_mode": salt_mode,
    }


def run_readonly_sql_query(query: str, max_rows: int = 100) -> dict[str, Any]:
    """Execute a validated read-only SQL query via DuckDB."""
    ok, msg = validate_readonly_sql(query)
    if not ok:
        return {"error": msg}

    try:
        import duckdb
    except ImportError:
        return {"error": "duckdb is not installed. Install it via 'pip install duckdb'."}

    with duckdb.connect(database=":memory:") as con:
        rel = con.sql(query).limit(max_rows)
        cols = list(rel.columns)
        rows = rel.fetchall()

    records = [dict(zip(cols, row)) for row in rows]
    return {"row_count": len(records), "columns": cols, "rows": records}


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone Data Analyst CLI (profile, mask-pii, sql)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prof = sub.add_parser("profile", help="Profile a CSV, Parquet, JSON, or Excel file")
    p_prof.add_argument("file", help="Input dataset path")
    p_prof.add_argument("--output", default="", help="Optional output JSON path")
    p_prof.add_argument("--sheet", default="", help="Optional Excel sheet name")

    p_mask = sub.add_parser("mask-pii", help="Auto-detect and salted SHA-256 mask PII columns in CSV")
    p_mask.add_argument("input_csv", help="Input CSV path")
    p_mask.add_argument("--output", required=True, help="Output masked CSV path")
    p_mask.add_argument("--salt", default="", help="Optional custom deterministic salt")
    p_mask.add_argument("--allow-overwrite", action="store_true", help="Allow overwriting input file in place")

    p_sql = sub.add_parser("sql", help="Run a validated read-only DuckDB SQL query")
    p_sql.add_argument("query", help="Read-only SQL query")
    p_sql.add_argument("--max-rows", type=int, default=100, help="Max rows to return")

    args = parser.parse_args()
    if args.command == "profile":
        result = profile_dataset_file(args.file, output_json=args.output, sheet_name=args.sheet)
    elif args.command == "mask-pii":
        result = mask_pii_csv_file(args.input_csv, args.output, salt=args.salt, allow_overwrite=args.allow_overwrite)
    else:
        result = run_readonly_sql_query(args.query, max_rows=args.max_rows)

    print(json.dumps(result, indent=2, default=str))
    sys.exit(1 if "error" in result else 0)


if __name__ == "__main__":
    main()
