"""
Core deterministic engine for Data Analyst Agent Skills.
Shared by the local MCP server (mcp-server/analyst_mcp.py) and CLI scripts (scripts/audit_report.py).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
from pathlib import Path
from typing import Any

# --- SQL Guardrails ---
ALLOWED_SQL_STARTS = {"SELECT", "WITH", "EXPLAIN", "DESCRIBE", "SHOW", "SUMMARIZE"}
FORBIDDEN_SQL = re.compile(
    r"\b("
    r"DROP|DELETE|UPDATE|INSERT|TRUNCATE|ALTER|GRANT|REVOKE|CREATE|REPLACE|"
    r"COPY|ATTACH|DETACH|EXPORT|IMPORT|INSTALL|LOAD|PRAGMA|SET|CALL|EXECUTE|"
    r"VACUUM|CHECKPOINT"
    r")\b",
    re.IGNORECASE,
)

# --- PII Detection ---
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

# Inline PII leak scanners for free-text reports
TEXT_EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")
TEXT_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
TEXT_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,5}|01[3-9]\d{8}|\(\d{3}\)\s?\d{3}-\d{4})(?!\w)"
)

# --- Report Number Extraction ---
MULTIPLIERS = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}
CURRENCY_PREFIX = r"(?:BDT|USD|EUR|GBP|INR|[$€£৳])\s*"
REPORT_NUM_RE = re.compile(
    rf"(?<![\w/.])"
    rf"(?P<currency>{CURRENCY_PREFIX})?"
    rf"(?P<sign>[-+])?"
    rf"(?P<num>\d{{1,3}}(?:,\d{{3}})+|\d+)"
    rf"(?P<frac>\.\d+)?"
    rf"(?P<suffix>[KMBTkmbt](?![a-zA-Z]))?"
    rf"(?P<pct>%)?"
    rf"(?![\w])"
)


def _strip_sql_comments_and_strings(query: str) -> str:
    """Remove SQL comments and single-quoted string literals for safe keyword inspection."""
    no_block = re.sub(r"/\*[\s\S]*?\*/", " ", query)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    # Replace single-quoted string literals (handling escaped '') with ''
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", no_line)
    return no_strings.strip()


def validate_readonly_sql(query: str) -> tuple[bool, str]:
    """Validate that a SQL query is strictly read-only and single-statement."""
    if not query or not query.strip():
        return False, "Blocked: Empty SQL query."

    sanitized = _strip_sql_comments_and_strings(query)
    if not sanitized:
        return False, "Blocked: Empty SQL query after stripping comments."

    # Allow a single trailing semicolon, but reject multi-statement queries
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

    # Read as strings so phone numbers / NIDs / SSNs preserve leading zeros for regex detection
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
        return {"error": "duckdb is not installed. Run 'python scripts/setup_mcp.py' first."}

    with duckdb.connect(database=":memory:") as con:
        rel = con.sql(query).limit(max_rows)
        cols = list(rel.columns)
        rows = rel.fetchall()

    records = [dict(zip(cols, row)) for row in rows]
    return {"row_count": len(records), "columns": cols, "rows": records}


def _collect_json_numbers(obj: Any, out: set[float]) -> None:
    """Recursively collect numeric values from parsed JSON (preserving signs)."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        if math.isfinite(obj):
            out.add(float(obj))
        return
    if isinstance(obj, str):
        s = obj.strip()
        # Accept standalone numeric strings (optionally with currency, commas, %, or K/M/B/T)
        m = re.fullmatch(
            rf"(?:{CURRENCY_PREFIX})?(?P<sign>[-+])?(?P<num>\d{{1,3}}(?:,\d{{3}})+|\d+)(?P<frac>\.\d+)?(?P<suffix>[KMBTkmbt])?(?P<pct>%)?",
            s,
        )
        if m:
            val = float((m.group("sign") or "") + m.group("num").replace(",", "") + (m.group("frac") or ""))
            if m.group("suffix"):
                val *= MULTIPLIERS[m.group("suffix").lower()]
            out.add(val)
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _collect_json_numbers(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_json_numbers(item, out)


def _clean_markdown_for_audit(text: str) -> str:
    """Remove code blocks, inline code, link URLs, ISO dates, and heading/list numbering."""
    # Remove fenced code blocks
    cleaned = re.sub(r"```[\s\S]*?```", " ", text)
    # Remove inline code spans (paths, filenames, column names)
    cleaned = re.sub(r"`[^`]+`", " ", cleaned)
    # Replace markdown links [label](url) with just label
    cleaned = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", cleaned)
    # Remove raw PII spans so phone numbers/SSNs never echo into unverified_numbers
    cleaned = TEXT_EMAIL_RE.sub(" ", cleaned)
    cleaned = TEXT_SSN_RE.sub(" ", cleaned)
    cleaned = TEXT_PHONE_RE.sub(" ", cleaned)
    # Remove ISO dates (2026-12-19 or 2026/12/19)
    cleaned = re.sub(r"\b\d{4}[-/]\d{2}[-/]\d{2}\b", " ", cleaned)
    # Strip markdown heading markers & leading section numbers (e.g. "## 2.1 Findings")
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?", "", cleaned)
    # Strip numbered list prefixes (e.g. "1. ", "2) ")
    cleaned = re.sub(r"(?m)^\s*\d+[.)]\s+", "", cleaned)
    return cleaned


def _matches_any_summary_value(
    reported_val: float,
    decimals: int,
    scale: float,
    is_pct: bool,
    summary_values: set[float],
    rel_tol: float,
    abs_tol: float,
) -> bool:
    """Check if a reported number matches any verified summary number (preserving sign & rounding)."""
    for s in summary_values:
        # Strict sign consistency (except zero)
        if reported_val != 0 and s != 0 and (reported_val < 0) != (s < 0):
            continue

        candidates = [s]
        # If report writes 24.7% and summary stored fraction 0.2468, also compare s * 100
        if is_pct and -1.0 <= s <= 1.0:
            candidates.append(s * 100.0)

        for cand in candidates:
            # 1. Exact or relative/absolute tolerance match
            if math.isclose(reported_val, cand, rel_tol=rel_tol, abs_tol=abs_tol):
                return True
            # 2. Precision-aware rounding match (e.g. 24.6789 rounded to 1 decimal == 24.7; 1,254,000 -> 1.25M)
            scaled_cand = cand / scale
            scaled_rep = reported_val / scale
            if math.isclose(round(scaled_cand, decimals), scaled_rep, rel_tol=0.0, abs_tol=1e-9):
                return True
    return False


def _redact_sample(raw: str) -> str:
    if "@" in raw:
        local, domain = raw.split("@", 1)
        return f"{local[:1]}***@{domain}"
    if len(raw) <= 4:
        return "***"
    return f"{raw[:2]}***{raw[-2:]}"


def scan_pii_leaks(text: str) -> list[dict[str, str]]:
    """Scan report or log text for unmasked PII leaks (emails, phone numbers, SSNs)."""
    leaks: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for kind, pattern in (
        ("email", TEXT_EMAIL_RE),
        ("ssn", TEXT_SSN_RE),
        ("phone", TEXT_PHONE_RE),
    ):
        for match in pattern.finditer(text):
            val = match.group(0)
            if "MASKED_" in val:
                continue
            key = (kind, val)
            if key not in seen:
                seen.add(key)
                leaks.append({"type": kind, "redacted_sample": _redact_sample(val)})
    return leaks


def audit_report(
    report_md_path: str,
    summary_json_path: str,
    check_pii: bool = True,
    rel_tol: float = 1e-3,
    abs_tol: float = 0.05,
) -> dict[str, Any]:
    """Cross-check report numbers against verified JSON state and scan for raw PII leaks."""
    rep_path = Path(report_md_path)
    sum_path = Path(summary_json_path)

    if not rep_path.exists() or not sum_path.exists():
        return {"error": "Report or summary JSON file not found."}

    report_text = rep_path.read_text(encoding="utf-8")
    try:
        summary_data = json.loads(sum_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"error": f"Invalid JSON in summary file: {exc}"}

    summary_values: set[float] = set()
    _collect_json_numbers(summary_data, summary_values)

    cleaned_report = _clean_markdown_for_audit(report_text)
    unverified: list[str] = []
    checked_count = 0

    for m in REPORT_NUM_RE.finditer(cleaned_report):
        raw_token = m.group(0).strip()
        currency = m.group("currency")
        sign = m.group("sign") or ""
        num_str = m.group("num").replace(",", "")
        frac = m.group("frac") or ""
        suffix = m.group("suffix")
        pct = m.group("pct")

        has_metric_marker = bool(currency or frac or suffix or pct or sign == "-")

        # Skip bare single-digit prose integers (e.g. "3 to 5 recommendations", "Top 5")
        if not has_metric_marker and len(num_str) == 1:
            continue

        # Skip bare standalone calendar years (1990-2099) without currency, sign, decimal, or %
        if not has_metric_marker and not "," in m.group("num") and len(num_str) == 4:
            yr = int(num_str)
            if 1990 <= yr <= 2099:
                continue

        base_val = float(sign + num_str + frac)
        scale = MULTIPLIERS[suffix.lower()] if suffix else 1.0
        reported_val = base_val * scale
        decimals = len(frac) - 1 if frac else 0

        checked_count += 1
        if not _matches_any_summary_value(
            reported_val=reported_val,
            decimals=decimals,
            scale=scale,
            is_pct=bool(pct),
            summary_values=summary_values,
            rel_tol=rel_tol,
            abs_tol=abs_tol,
        ):
            if raw_token not in unverified:
                unverified.append(raw_token)

    pii_leaks = scan_pii_leaks(report_text) if check_pii else []
    passed = not unverified and not pii_leaks

    return {
        "status": "PASS" if passed else "REVIEW_REQUIRED",
        "checked_report": str(rep_path),
        "verified_against": str(sum_path),
        "checked_number_count": checked_count,
        "unverified_numbers": sorted(unverified),
        "pii_leaks": pii_leaks,
    }
