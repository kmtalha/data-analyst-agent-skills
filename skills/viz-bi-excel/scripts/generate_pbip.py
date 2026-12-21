"""
Self-contained Executive Power BI Project (.pbip + TMDL + SaaS Canvas Wallpaper) Generator (v2).
Bundled directly inside skills/viz-bi-excel/scripts/ so 1-line `npx skills add` works standalone.

Key features:
  - 2x Retina (2560x1440) SaaS Canvas Wallpaper PNG per page (left nav sidebar, header bar,
    soft Gaussian drop-shadow card slots, minimalist KPI icon badges) embedded in RegisteredResources.
  - Clickable transparent sidebar Page Navigation buttons (actionButton -> PageNavigation).
  - Blueprint-driven `--spec dashboard_spec.json` supporting custom DAX measures & rich visuals:
      card, combo (lineClusteredColumnComboChart), scatter (scatterChart), treemap, bar (Top-N),
      column, area, line, donut, matrix (pivotTable), table (tableEx), and horizontal slicer.
  - PBIR-Legacy (report.json) by default — opens with ZERO preview flags in every Power BI Desktop build.
  - Multi-year safe DimDate (YearMonthSort = YEAR([Date]) * 100 + MONTH([Date])).
  - Smart auto-mode: tiered KPI ranking, non-additive exclusion, true-COGS-only Gross Margin %,
    and cardinality-aware dimension selection (never puts 2-value binary cols on main Bar Charts).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

# Allow sibling canvas_designer import regardless of working directory
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from canvas_designer import (  # noqa: E402
    SIDEBAR_W,
    render_page_wallpaper,
    sidebar_nav_rects,
)

# --- Executive Brand Palettes ---
PALETTES: dict[str, dict[str, Any]] = {
    "corporate": {
        "header_bg": "#0F172A",
        "header_text": "#FFFFFF",
        "header_sub": "#CBD5E1",
        "accent": "#2563EB",
        "canvas_bg": "#F1F5F9",
        "outspace_bg": "#E2E8F0",
        "card_bg": "#FFFFFF",
        "card_border": "#E2E8F0",
        "title_text": "#0F172A",
        "muted_text": "#64748B",
        "kpi_value": "#0F172A",
        "data_colors": [
            "#2563EB", "#0D9488", "#F59E0B", "#7C3AED",
            "#EC4899", "#0284C7", "#10B981", "#64748B",
        ],
    },
    "ecommerce": {
        "header_bg": "#1E1B4B",
        "header_text": "#FFFFFF",
        "header_sub": "#C7D2FE",
        "accent": "#EA580C",
        "canvas_bg": "#F8FAFC",
        "outspace_bg": "#E2E8F0",
        "card_bg": "#FFFFFF",
        "card_border": "#E2E8F0",
        "title_text": "#1E1B4B",
        "muted_text": "#64748B",
        "kpi_value": "#1E1B4B",
        "data_colors": [
            "#EA580C", "#4F46E5", "#10B981", "#F59E0B",
            "#06B6D4", "#8B5CF6", "#E11D48", "#64748B",
        ],
    },
    "fintech": {
        "header_bg": "#064E3B",
        "header_text": "#FFFFFF",
        "header_sub": "#A7F3D0",
        "accent": "#10B981",
        "canvas_bg": "#F0FDF4",
        "outspace_bg": "#DCFCE7",
        "card_bg": "#FFFFFF",
        "card_border": "#D1FAE5",
        "title_text": "#064E3B",
        "muted_text": "#475569",
        "kpi_value": "#065F46",
        "data_colors": [
            "#059669", "#0284C7", "#D97706", "#0D9488",
            "#4F46E5", "#E11D48", "#65A30D", "#64748B",
        ],
    },
    "healthcare": {
        "header_bg": "#134E4A",
        "header_text": "#FFFFFF",
        "header_sub": "#99F6E4",
        "accent": "#0284C7",
        "canvas_bg": "#F0F9FF",
        "outspace_bg": "#E0F2FE",
        "card_bg": "#FFFFFF",
        "card_border": "#BAE6FD",
        "title_text": "#0F172A",
        "muted_text": "#475569",
        "kpi_value": "#0369A1",
        "data_colors": [
            "#0284C7", "#0D9488", "#10B981", "#6366F1",
            "#F59E0B", "#E11D48", "#06B6D4", "#64748B",
        ],
    },
    "dark": {
        "header_bg": "#020617",
        "header_text": "#F8FAFC",
        "header_sub": "#94A3B8",
        "accent": "#22D3EE",
        "canvas_bg": "#0B1220",
        "outspace_bg": "#020617",
        "card_bg": "#111827",
        "card_border": "#1F2937",
        "title_text": "#F8FAFC",
        "muted_text": "#94A3B8",
        "kpi_value": "#22D3EE",
        "data_colors": [
            "#22D3EE", "#10B981", "#F59E0B", "#A78BFA",
            "#F472B6", "#38BDF8", "#34D399", "#94A3B8",
        ],
    },
}

NON_ADDITIVE_RE = re.compile(
    r"(_pct$|_percent$|_ratio$|_rate$|_share$|_index$|_score$|_rating$|_avg$|_mean$|^is_|^has_|_flag$|senior_?citizen|percentage|ratio|rate$)",
    re.IGNORECASE,
)
INT_COUNT_RE = re.compile(r"(_count$|_cnt$|_qty$|quantity|units|items|orders|calls|tickets)", re.IGNORECASE)


def _new_guid() -> str:
    return str(uuid.uuid4())


def _safe_identifier(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_")
    return cleaned or "Dashboard"


def _human_label(col: str) -> str:
    return col.replace("_", " ").strip().title()


def _tmdl_quote(name: str) -> str:
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        return name
    escaped = name.replace("'", "''")
    return f"'{escaped}'"


def _m_escape(text: str) -> str:
    return text.replace('"', '""')


def _pbi_lit_str(text: str) -> dict[str, Any]:
    escaped = text.replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def _pbi_lit_bool(val: bool) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": "true" if val else "false"}}}


def _pbi_lit_num(val: int | float, suffix: str = "D") -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": f"{val}{suffix}"}}}


def _pbi_solid_color(hex_color: str) -> dict[str, Any]:
    return {"solid": {"color": _pbi_lit_str(hex_color)}}


def _parse_entity_col(ref: str, default_entity: str) -> tuple[str, str]:
    """Parse 'DimDate.YearMonth' -> ('DimDate', 'YearMonth') or 'category' -> (default_entity, 'category')."""
    if "." in ref:
        ent, col = ref.split(".", 1)
        return ent.strip(), col.strip()
    return default_entity, ref.strip()


def _infer_date_columns(df: pd.DataFrame) -> list[str]:
    date_cols: list[str] = []
    for col in df.columns:
        col_str = str(col)
        series = df[col]
        if pd.api.types.is_datetime64_any_dtype(series):
            date_cols.append(col_str)
            continue
        if re.search(r"(date|timestamp|created_at|order_at|purchase|time)", col_str, re.IGNORECASE):
            sample = series.dropna().astype(str).head(50)
            if len(sample) == 0:
                continue
            parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
            if parsed.notna().mean() >= 0.7:
                date_cols.append(col_str)
    return date_cols


def _kpi_tier(col_name: str) -> tuple[int, str]:
    c = col_name.lower()
    if NON_ADDITIVE_RE.search(c):
        return (4, c)
    if re.search(r"(net_revenue|total_revenue|revenue|net_sales|sales|gross_amount|gmv|turnover)", c):
        return (0, c)
    if re.search(r"(net_profit|gross_profit|profit|payment_value|payment|price|amount|aov|margin_value)", c):
        return (1, c)
    if re.search(r"(cogs|cost_of_goods|product_cost|unit_cost|cost|freight|expense|discount|refund)", c):
        return (2, c)
    if re.search(r"(qty|quantity|units|items|orders|volume)", c):
        return (3, c)
    return (5, c)


def _detect_schema_roles(df: pd.DataFrame) -> dict[str, Any]:
    date_cols = _infer_date_columns(df)
    primary_date = date_cols[0] if date_cols else None

    additive_cols: list[str] = []
    rate_or_score_cols: list[str] = []
    rich_categorical_cols: list[str] = []   # 3..100 distinct values -> great for Bar/Treemap/Scatter
    binary_categorical_cols: list[str] = []  # 2 distinct values -> better for Donut/Slicer

    for col in df.columns:
        col_str = str(col)
        if col_str in date_cols:
            continue
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            continue
        if pd.api.types.is_numeric_dtype(series):
            if re.search(r"(^id$|_id$|zip|postal|code$|^year$|^month$|^day$)", col_str, re.IGNORECASE):
                continue
            if NON_ADDITIVE_RE.search(col_str):
                rate_or_score_cols.append(col_str)
            else:
                additive_cols.append(col_str)
        else:
            nunique = int(series.nunique(dropna=True))
            sample_vals = series.dropna().astype(str).head(10)
            is_masked = len(sample_vals) > 0 and sample_vals.str.startswith("MASKED_").mean() > 0.5
            is_id = bool(re.search(r"(^id$|_id$|email|phone|name$|hash|token)", col_str, re.IGNORECASE))
            if is_masked or is_id:
                continue
            if 3 <= nunique <= 100:
                rich_categorical_cols.append(col_str)
            elif nunique == 2:
                binary_categorical_cols.append(col_str)

    additive_cols.sort(key=_kpi_tier)
    rate_or_score_cols.sort(key=lambda c: (0 if re.search(r"(score|rating|late|margin|return|churn)", c, re.I) else 1, c.lower()))

    cat_priority = re.compile(
        r"(category|region|state|segment|channel|city|payment_type|country|department|product|delivery_status|status)",
        re.IGNORECASE,
    )
    rich_categorical_cols.sort(key=lambda c: (0 if cat_priority.search(c) else 1, c.lower()))
    binary_categorical_cols.sort(key=lambda c: (0 if cat_priority.search(c) else 1, c.lower()))

    return {
        "date_cols": date_cols,
        "primary_date": primary_date,
        "additive_cols": additive_cols,
        "rate_or_score_cols": rate_or_score_cols,
        "numeric_cols": additive_cols + rate_or_score_cols,
        "rich_categorical_cols": rich_categorical_cols,
        "binary_categorical_cols": binary_categorical_cols,
        "categorical_cols": rich_categorical_cols + binary_categorical_cols,
    }


def _pandas_to_tmdl_and_m(series: pd.Series, is_date: bool) -> tuple[str, str, str | None, str]:
    if is_date:
        return "dateTime", "type datetime", "Short Date", "none"
    if pd.api.types.is_bool_dtype(series):
        return "boolean", "type logical", None, "none"
    if pd.api.types.is_integer_dtype(series):
        return "int64", "Int64.Type", "#,0", "sum"
    if pd.api.types.is_float_dtype(series):
        return "double", "type number", "#,0.00", "sum"
    return "string", "type text", None, "none"


def _build_auto_measures(
    table_name: str,
    additive_cols: list[str],
    rate_or_score_cols: list[str],
) -> list[dict[str, str]]:
    """Build domain-accurate auto DAX measures (true COGS only for Gross Margin %!)."""
    tq = _tmdl_quote(table_name)
    measures: list[dict[str, str]] = []
    primary_metric = additive_cols[0] if additive_cols else None

    if primary_metric:
        measures.append({
            "name": f"Total {_human_label(primary_metric)}",
            "expression": f"SUM({tq}[{primary_metric}])",
            "format": "#,0.00",
            "icon": "revenue",
        })

    measures.append({
        "name": "Total Records",
        "expression": f"COUNTROWS({tq})",
        "format": "#,0",
        "icon": "orders",
    })

    rev_col = next(
        (c for c in additive_cols if re.search(r"(net_revenue|revenue|sales|gross_amount|payment|price|gmv)", c, re.I)),
        None,
    )
    # Only compute Gross Margin % from TRUE cost-of-goods columns (NEVER freight!)
    true_cogs_col = next(
        (c for c in additive_cols if re.search(r"(^cogs$|cost_of_goods|product_cost|unit_cost|total_cost)", c, re.I) and c != rev_col),
        None,
    )
    freight_col = next(
        (c for c in additive_cols if re.search(r"freight|shipping", c, re.I) and c != rev_col),
        None,
    )

    if rev_col and true_cogs_col:
        measures.append({
            "name": "Gross Margin %",
            "expression": (
                f"VAR _Rev = SUM({tq}[{rev_col}]) "
                f"VAR _Cost = SUM({tq}[{true_cogs_col}]) "
                f"RETURN DIVIDE(_Rev - _Cost, _Rev, 0)"
            ),
            "format": "0.0%",
            "icon": "trend",
        })
    elif rev_col and freight_col:
        measures.append({
            "name": "Freight % of Revenue",
            "expression": f"DIVIDE(SUM({tq}[{freight_col}]), SUM({tq}[{rev_col}]), 0)",
            "format": "0.0%",
            "icon": "alert",
        })

    if primary_metric:
        measures.append({
            "name": f"Avg {_human_label(primary_metric)}",
            "expression": f"AVERAGE({tq}[{primary_metric}])",
            "format": "#,0.00",
            "icon": "trend",
        })

    for col in additive_cols[1:3]:
        fmt = "#,0" if INT_COUNT_RE.search(col) else "#,0.00"
        measures.append({
            "name": f"Total {_human_label(col)}",
            "expression": f"SUM({tq}[{col}])",
            "format": fmt,
            "icon": "orders" if INT_COUNT_RE.search(col) else "revenue",
        })

    for col in rate_or_score_cols[:2]:
        is_rate_or_flag = bool(re.search(r"(^is_|^has_|rate$|ratio$|share$)", col, re.I))
        measures.append({
            "name": f"Avg {_human_label(col)}",
            "expression": f"AVERAGE({tq}[{col}])",
            "format": "0.0%" if is_rate_or_flag else "0.00",
            "icon": "alert" if re.search(r"(late|churn|risk|delay|refund)", col, re.I) else "check",
        })

    return measures


def _merge_measures(
    auto_measures: list[dict[str, str]],
    spec_measures: list[dict[str, Any]] | None,
    include_auto_with_spec: bool = False,
) -> list[dict[str, str]]:
    """When curated spec measures are provided, emit ONLY those (no noisy boilerplate auto-measures)."""
    if not spec_measures:
        return auto_measures
    merged: list[dict[str, str]] = []
    seen: set[str] = set()
    for m in spec_measures:
        name = str(m["name"]).strip()
        if name and name not in seen:
            merged.append({
                "name": name,
                "expression": str(m["expression"]).strip(),
                "format": str(m.get("format", "#,0.00")),
                "icon": str(m.get("icon", "revenue")),
            })
            seen.add(name)
    if include_auto_with_spec:
        for m in auto_measures:
            if m["name"] not in seen:
                merged.append(m)
                seen.add(m["name"])
    return merged


def _pascal_table_name(stem: str) -> str:
    """Convert 'dim_customers' -> 'DimCustomers', 'fact_billing' -> 'FactBilling'."""
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", stem) if p]
    return "".join(p[:1].upper() + p[1:] for p in parts) or "DimTable"


def _find_join_key(fact_df: pd.DataFrame, dim_df: pd.DataFrame) -> tuple[str, str] | None:
    """Detect a clean 1-to-Many join key between fact_df and dim_df (preferring unique *_id / *_key cols)."""
    fact_lookup = {str(c).lower(): str(c) for c in fact_df.columns}
    candidates: list[tuple[int, str, str]] = []
    for dcol in dim_df.columns:
        dcol_str = str(dcol)
        dlow = dcol_str.lower()
        if dlow not in fact_lookup:
            continue
        series = dim_df[dcol].dropna()
        if len(series) == 0 or series.nunique() != len(series):
            continue  # Dimension join column must be unique for 1-to-Many
        is_key_name = bool(re.search(r"(^id$|_id$|_key$|customerid|orderid|productid|sellerid|accountid)", dlow))
        candidates.append((0 if is_key_name else 1, fact_lookup[dlow], dcol_str))
    if not candidates:
        return None
    candidates.sort(key=lambda t: (t[0], t[2].lower()))
    return candidates[0][1], candidates[0][2]


def _render_dim_table_tmdl(
    table_name: str,
    df: pd.DataFrame,
    csv_abs_path: Path,
    date_cols: list[str],
    key_col: str | None = None,
) -> str:
    """Render a standalone Dimension table TMDL loaded via the portable DataFolderPath parameter."""
    lines: list[str] = [
        f"table {_tmdl_quote(table_name)}",
        f"\tlineageTag: {_new_guid()}",
        "",
    ]
    m_type_pairs: list[str] = []
    for col in df.columns:
        col_str = str(col)
        is_date = col_str in date_cols
        tmdl_type, m_type, fmt, summarize = _pandas_to_tmdl_and_m(df[col], is_date)
        m_type_pairs.append(f'{{"{_m_escape(col_str)}", {m_type}}}')

        lines.append(f"\tcolumn {_tmdl_quote(col_str)}")
        lines.append(f"\t\tdataType: {tmdl_type}")
        if key_col and col_str == key_col:
            lines.append("\t\tisKey")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tlineageTag: {_new_guid()}")
        lines.append(f"\t\tsummarizeBy: {summarize}")
        lines.append(f"\t\tsourceColumn: {col_str}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")

    csv_filename = _m_escape(csv_abs_path.name)
    col_count = len(df.columns)
    type_list = ", ".join(m_type_pairs)
    lines.extend([
        f"\tpartition {_tmdl_quote(table_name)} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t\tFilePath = Text.TrimEnd(DataFolderPath, {{"\\", "/"}}) & "\\" & "{csv_filename}",',
        f'\t\t\t\t\tSource = Csv.Document(File.Contents(FilePath), [Delimiter=",", Columns={col_count}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '\t\t\t\t\t#"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'\t\t\t\t\t#"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{type_list}}})',
        "\t\t\t\tin",
        '\t\t\t\t\t#"Changed Type"',
        "",
        "\t\tannotation PBI_NavigationStepName = Navigation",
        "",
        "\t\tannotation PBI_ResultType = Table",
        "",
    ])
    return "\n".join(lines)


def _render_expressions_tmdl(data_folder_default: str) -> str:
    """Generate TMDL Power Query Parameter so .pbip refreshes cleanly on any machine."""
    escaped = _m_escape(data_folder_default)
    return "\n".join([
        f'expression DataFolderPath = "{escaped}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {_new_guid()}",
        "",
        "\tannotation PBI_NavigationStepName = Navigation",
        "",
        "\tannotation PBI_ResultType = Text",
        "",
    ])


def _render_fact_tmdl(
    table_name: str,
    df: pd.DataFrame,
    csv_abs_path: Path,
    date_cols: list[str],
    measures: list[dict[str, str]],
) -> str:
    lines: list[str] = [
        f"table {_tmdl_quote(table_name)}",
        f"\tlineageTag: {_new_guid()}",
        "",
    ]

    for m in measures:
        lines.append(f"\tmeasure {_tmdl_quote(m['name'])} = {m['expression']}")
        lines.append(f"\t\tformatString: {m['format']}")
        lines.append(f"\t\tlineageTag: {_new_guid()}")
        lines.append("")

    m_type_pairs: list[str] = []
    for col in df.columns:
        col_str = str(col)
        is_date = col_str in date_cols
        tmdl_type, m_type, fmt, summarize = _pandas_to_tmdl_and_m(df[col], is_date)
        m_type_pairs.append(f'{{"{_m_escape(col_str)}", {m_type}}}')

        lines.append(f"\tcolumn {_tmdl_quote(col_str)}")
        lines.append(f"\t\tdataType: {tmdl_type}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tlineageTag: {_new_guid()}")
        lines.append(f"\t\tsummarizeBy: {summarize}")
        lines.append(f"\t\tsourceColumn: {col_str}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")

    csv_filename = _m_escape(csv_abs_path.name)
    col_count = len(df.columns)
    type_list = ", ".join(m_type_pairs)

    lines.extend([
        f"\tpartition {_tmdl_quote(table_name)} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t\tFilePath = Text.TrimEnd(DataFolderPath, {{"\\", "/"}}) & "\\" & "{csv_filename}",',
        f'\t\t\t\t\tSource = Csv.Document(File.Contents(FilePath), [Delimiter=",", Columns={col_count}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '\t\t\t\t\t#"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'\t\t\t\t\t#"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{type_list}}})',
        "\t\t\t\tin",
        '\t\t\t\t\t#"Changed Type"',
        "",
        "\t\tannotation PBI_NavigationStepName = Navigation",
        "",
        "\t\tannotation PBI_ResultType = Table",
        "",
    ])
    return "\n".join(lines)


def _render_dim_date_tmdl(fact_table: str, date_col: str) -> str:
    """Multi-year safe DimDate using YearMonthSort = YEAR([Date]) * 100 + MONTH([Date])."""
    tq = _tmdl_quote(fact_table)
    return "\n".join([
        "table DimDate",
        f"\tlineageTag: {_new_guid()}",
        "\tdataCategory: Time",
        "",
        "\tcolumn Date",
        "\t\tdataType: dateTime",
        "\t\tisKey",
        "\t\tformatString: Short Date",
        f"\t\tlineageTag: {_new_guid()}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [Date]",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tcolumn Year",
        "\t\tdataType: int64",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {_new_guid()}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [Year]",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tcolumn MonthNumber",
        "\t\tdataType: int64",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {_new_guid()}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [MonthNumber]",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tcolumn YearMonthSort",
        "\t\tdataType: int64",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {_new_guid()}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [YearMonthSort]",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tcolumn YearMonth",
        "\t\tdataType: string",
        f"\t\tlineageTag: {_new_guid()}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [YearMonth]",
        "\t\tsortByColumn: YearMonthSort",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tpartition DimDate = calculated",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tADDCOLUMNS(",
        f"\t\t\t\t\tCALENDAR(DATE(YEAR(MIN({tq}[{date_col}])), 1, 1), DATE(YEAR(MAX({tq}[{date_col}])), 12, 31)),",
        '\t\t\t\t\t"Year", YEAR([Date]),',
        '\t\t\t\t\t"MonthNumber", MONTH([Date]),',
        '\t\t\t\t\t"YearMonthSort", YEAR([Date]) * 100 + MONTH([Date]),',
        '\t\t\t\t\t"YearMonth", FORMAT([Date], "YYYY-MM")',
        "\t\t\t\t)",
        "",
    ])


def _build_custom_theme(theme_name: str, palette: dict[str, Any], has_wallpaper: bool) -> dict[str, Any]:
    """Executive theme JSON. When PNG wallpaper is embedded, visuals stay transparent inside PNG card slots."""
    return {
        "name": theme_name,
        "dataColors": palette["data_colors"],
        "background": palette["canvas_bg"],
        "foreground": palette["title_text"],
        "tableAccent": palette["accent"],
        "textClasses": {
            "callout": {"fontSize": 24, "fontFace": "Segoe UI Bold", "color": palette["kpi_value"]},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": palette["title_text"]},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": palette["title_text"]},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": palette["muted_text"]},
        },
        "visualStyles": {
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": palette["canvas_bg"]}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": palette["outspace_bg"]}}, "transparency": 0}],
                }
            },
            "*": {
                "*": {
                    "background": [
                        {
                            "show": not has_wallpaper,
                            "color": {"solid": {"color": palette["card_bg"]}},
                            "transparency": 100 if has_wallpaper else 0,
                        }
                    ],
                    "border": [
                        {
                            "show": not has_wallpaper,
                            "color": {"solid": {"color": palette["card_border"]}},
                            "radius": 10,
                        }
                    ],
                    "dropShadow": [{"show": False}],
                    "title": [
                        {
                            "show": True,
                            "fontColor": {"solid": {"color": palette["title_text"]}},
                            "fontFamily": "Segoe UI Semibold",
                            "fontSize": 11,
                        }
                    ],
                }
            },
            "card": {
                "*": {
                    "labels": [
                        {
                            "color": {"solid": {"color": palette["kpi_value"]}},
                            "fontSize": 24,
                            "fontFamily": "Segoe UI Bold",
                        }
                    ],
                    "categoryLabels": [
                        {
                            "show": True,
                            "color": {"solid": {"color": palette["muted_text"]}},
                            "fontSize": 9,
                            "fontFamily": "Segoe UI",
                        }
                    ],
                }
            },
            "clusteredBarChart": {
                "*": {"labels": [{"show": True, "color": {"solid": {"color": palette["title_text"]}}, "fontSize": 9}]}
            },
            "clusteredColumnChart": {
                "*": {"labels": [{"show": True, "color": {"solid": {"color": palette["title_text"]}}, "fontSize": 9}]}
            },
            "lineClusteredColumnComboChart": {
                "*": {
                    "lineStyles": [{"strokeWidth": 3, "lineStyle": "solid"}],
                    "labels": [{"show": False}],
                    "legend": [{"show": True, "position": "Top"}],
                }
            },
            "scatterChart": {
                "*": {
                    "categoryLabels": [{"show": True, "color": {"solid": {"color": palette["title_text"]}}, "fontSize": 9}],
                }
            },
            "treemap": {
                "*": {
                    "labels": [{"show": True}],
                    "dataPoint": [{"show": True}],
                }
            },
            "donutChart": {
                "*": {
                    "labels": [{"show": True, "labelStyle": "Both"}],
                    "legend": [{"show": True, "position": "Right"}],
                }
            },
            "slicer": {
                "*": {
                    "data": [{"mode": "Basic"}],
                    "general": [{"orientation": "horizontal"}],
                }
            },
        },
    }


# =====================================================================
# Layout Slot Engine (Right of 192px Sidebar: x=212..1252, w=1040)
# =====================================================================

def _assign_page_slots(layout_name: str, visuals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Assign pixel-perfect 1280x720 slots to each visual on a page (aligned with Retina PNG)."""
    x0 = SIDEBAR_W + 20  # 212
    total_w = 1040       # 212..1252
    gap = 16
    half_w = (total_w - gap) // 2  # 512

    cards = [v for v in visuals if v.get("type") == "card"]
    slicers = [v for v in visuals if v.get("type") == "slicer"]
    charts = [v for v in visuals if v.get("type") not in {"card", "slicer"}]

    assigned: list[dict[str, Any]] = []

    if layout_name == "top2_bottom1" or (layout_name != "2x2" and not cards and len(charts) == 3 and not slicers):
        # Top 2 charts + Bottom full-width Matrix/Table
        coords = [
            (x0, 92, half_w, 296),
            (x0 + half_w + gap, 92, half_w, 296),
            (x0, 404, total_w, 298),
        ]
        for idx, v in enumerate(charts[:3]):
            cx, cy, cw, ch = coords[idx]
            assigned.append({**v, "x": cx, "y": cy, "width": cw, "height": ch, "kind": v["type"]})
        return assigned

    if layout_name == "2x2" or (not cards and len(charts) >= 4 and not slicers):
        # 2x2 Analytical Grid (y=92..392, y=408..704)
        coords = [
            (x0, 92, half_w, 296),
            (x0 + half_w + gap, 92, half_w, 296),
            (x0, 404, half_w, 298),
            (x0 + half_w + gap, 404, half_w, 298),
        ]
        for idx, v in enumerate(charts[:4]):
            cx, cy, cw, ch = coords[idx]
            assigned.append({**v, "x": cx, "y": cy, "width": cw, "height": ch, "kind": v["type"]})
        return assigned

    # Default Executive SaaS Grid: optional top KPI cards + main charts + optional bottom slicer(s)
    curr_y = 92
    if cards:
        n_cards = min(len(cards), 4)
        card_w = (total_w - gap * (n_cards - 1)) // n_cards
        card_h = 104
        for idx, c in enumerate(cards[:n_cards]):
            assigned.append({
                **c,
                "x": x0 + idx * (card_w + gap),
                "y": curr_y,
                "width": card_w,
                "height": card_h,
                "kind": "card",
            })
        curr_y += card_h + gap  # 212

    slicer_h = 116 if slicers else 0
    chart_area_h = (702 - curr_y) - (slicer_h + gap if slicers else 0)

    if len(charts) == 1:
        assigned.append({**charts[0], "x": x0, "y": curr_y, "width": total_w, "height": chart_area_h, "kind": charts[0]["type"]})
    elif len(charts) == 2:
        assigned.append({**charts[0], "x": x0, "y": curr_y, "width": half_w, "height": chart_area_h, "kind": charts[0]["type"]})
        assigned.append({**charts[1], "x": x0 + half_w + gap, "y": curr_y, "width": half_w, "height": chart_area_h, "kind": charts[1]["type"]})
    elif len(charts) >= 3:
        top_h = (chart_area_h - gap) // 2
        bot_h = chart_area_h - gap - top_h
        assigned.append({**charts[0], "x": x0, "y": curr_y, "width": half_w, "height": top_h, "kind": charts[0]["type"]})
        assigned.append({**charts[1], "x": x0 + half_w + gap, "y": curr_y, "width": half_w, "height": top_h, "kind": charts[1]["type"]})
        if len(charts) == 3:
            assigned.append({**charts[2], "x": x0, "y": curr_y + top_h + gap, "width": total_w, "height": bot_h, "kind": charts[2]["type"]})
        else:
            assigned.append({**charts[2], "x": x0, "y": curr_y + top_h + gap, "width": half_w, "height": bot_h, "kind": charts[2]["type"]})
            assigned.append({**charts[3], "x": x0 + half_w + gap, "y": curr_y + top_h + gap, "width": half_w, "height": bot_h, "kind": charts[3]["type"]})

    if slicers:
        sy = 702 - slicer_h
        n_s = min(len(slicers), 2)
        sw = (total_w - gap * (n_s - 1)) // n_s
        for idx, sl in enumerate(slicers[:n_s]):
            assigned.append({
                **sl,
                "x": x0 + idx * (sw + gap),
                "y": sy,
                "width": sw,
                "height": slicer_h,
                "kind": "slicer",
            })

    return assigned


# =====================================================================
# PBIR-Legacy Visual Builders (Zero Preview Flags Needed!)
# =====================================================================

def _vc_shell(
    name: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    single_visual: dict[str, Any],
    filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    config_obj = {
        "name": name,
        "layouts": [
            {
                "id": 0,
                "position": {
                    "x": float(x),
                    "y": float(y),
                    "z": float(z * 1000),
                    "width": float(width),
                    "height": float(height),
                    "tabOrder": z,
                },
            }
        ],
        "singleVisual": single_visual,
    }
    return {
        "x": float(x),
        "y": float(y),
        "z": float(z * 1000),
        "width": float(width),
        "height": float(height),
        "tabOrder": z,
        "filters": json.dumps(filters or []),
        "config": json.dumps(config_obj),
    }


def _vc_objects(title: str, palette: dict[str, Any], has_wallpaper: bool, show_title: bool = True) -> dict[str, Any]:
    objs: dict[str, Any] = {
        "background": [
            {
                "properties": {
                    "show": _pbi_lit_bool(not has_wallpaper),
                    "color": _pbi_solid_color(palette["card_bg"]),
                    "transparency": _pbi_lit_num(100 if has_wallpaper else 0, "D"),
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": _pbi_lit_bool(not has_wallpaper),
                    "color": _pbi_solid_color(palette["card_border"]),
                    "radius": _pbi_lit_num(10, "D"),
                }
            }
        ],
        "dropShadow": [{"properties": {"show": _pbi_lit_bool(False)}}],
        "title": [
            {
                "properties": {
                    "show": _pbi_lit_bool(show_title),
                    "text": _pbi_lit_str(title),
                    "fontColor": _pbi_solid_color(palette["title_text"]),
                    "fontSize": _pbi_lit_num(11, "D"),
                }
            }
        ],
    }
    return objs


def _make_top_n_filter(entity: str, col: str, meas_entity: str, measure_name: str, top_n: int) -> dict[str, Any]:
    """Power BI Top-N visual-level filter on a categorical axis."""
    return {
        "name": f"topn_{_new_guid()[:8]}",
        "expression": {
            "Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": col,
            }
        },
        "filter": {
            "Version": 2,
            "From": [
                {"Name": "c", "Entity": entity, "Type": 0},
                *([] if entity == meas_entity else [{"Name": "m", "Entity": meas_entity, "Type": 0}]),
            ],
            "Where": [
                {
                    "Condition": {
                        "Top": {
                            "Count": int(top_n),
                            "Expression": {
                                "Measure": {
                                    "Expression": {"SourceRef": {"Source": "c" if entity == meas_entity else "m"}},
                                    "Property": measure_name,
                                }
                            },
                            "OrderBy": [
                                {
                                    "Direction": 2,
                                    "Expression": {
                                        "Measure": {
                                            "Expression": {"SourceRef": {"Source": "c" if entity == meas_entity else "m"}},
                                            "Property": measure_name,
                                        }
                                    },
                                }
                            ],
                        }
                    }
                }
            ],
        },
        "type": "TopN",
        "howCreated": 0,
    }


def _build_sidebar_nav_button(
    name: str,
    rect: dict[str, Any],
    target_section_id: str,
    z: int,
) -> dict[str, Any]:
    """Transparent clickable PageNavigation actionButton overlaid on a sidebar nav pill."""
    single_visual = {
        "visualType": "actionButton",
        "drillFilterOtherVisuals": True,
        "objects": {
            "icon": [{"properties": {"shapeType": _pbi_lit_str("blank")}}],
            "outline": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "fill": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "text": [{"properties": {"show": _pbi_lit_bool(False)}}],
        },
        "vcObjects": {
            "background": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "border": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "dropShadow": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "title": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "visualHeader": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "visualLink": [
                {
                    "properties": {
                        "show": _pbi_lit_bool(True),
                        "type": _pbi_lit_str("PageNavigation"),
                        "navigationSection": _pbi_lit_str(target_section_id),
                    }
                }
            ],
        },
        "howCreated": "InsertVisualButton",
    }
    return _vc_shell(name, rect["x"], rect["y"], rect["width"], rect["height"], z, single_visual)


def _build_visual_from_slot(
    slot: dict[str, Any],
    idx: int,
    safe_table: str,
    palette: dict[str, Any],
    has_wallpaper: bool,
) -> dict[str, Any]:
    vtype = slot["type"]
    x, y, w, h = slot["x"], slot["y"], slot["width"], slot["height"]
    z = 20 + idx
    vname = f"{vtype}_{idx + 1}"

    # Inset padding inside the PNG card slot so charts breathe cleanly inside the rounded frame
    pad_x = 12 if has_wallpaper else 0
    pad_y = 10 if has_wallpaper else 0

    if vtype == "card":
        meas = slot["measure"]
        # Leave space on the right for the KPI icon badge drawn on the PNG wallpaper
        inner_w = max(100, w - (54 if has_wallpaper else 0))
        single_visual = {
            "visualType": "card",
            "projections": {"Values": [{"queryRef": f"{safe_table}.{meas}"}]},
            "prototypeQuery": {
                "Version": 2,
                "From": [{"Name": "f", "Entity": safe_table, "Type": 0}],
                "Select": [
                    {
                        "Measure": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": meas},
                        "Name": f"{safe_table}.{meas}",
                        "NativeReferenceName": meas,
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
            "objects": {
                "labels": [{"properties": {"color": _pbi_solid_color(palette["kpi_value"]), "fontSize": _pbi_lit_num(24, "D")}}],
                "categoryLabels": [{"properties": {"show": _pbi_lit_bool(True), "color": _pbi_solid_color(palette["muted_text"]), "fontSize": _pbi_lit_num(9, "D")}}],
            },
            "vcObjects": _vc_objects(meas, palette, has_wallpaper, show_title=False),
        }
        return _vc_shell(vname, x + (10 if has_wallpaper else 0), y + (10 if has_wallpaper else 0), inner_w, h - (14 if has_wallpaper else 0), z, single_visual)

    if vtype == "combo":
        cat_ent, cat_col = _parse_entity_col(slot["category"], safe_table)
        col_meas = slot["column_measure"]
        line_meas = slot["line_measure"]
        title = slot.get("title") or f"{col_meas} & {line_meas} by {_human_label(cat_col)}"
        same = cat_ent == safe_table
        from_clause = [{"Name": "c", "Entity": cat_ent, "Type": 0}]
        m_alias = "c"
        if not same:
            from_clause.append({"Name": "m", "Entity": safe_table, "Type": 0})
            m_alias = "m"

        cat_expr = {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": cat_col}}
        col_m_expr = {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": col_meas}}
        line_m_expr = {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": line_meas}}

        is_time = cat_ent == "DimDate"
        single_visual = {
            "visualType": "lineClusteredColumnComboChart",
            "projections": {
                "Category": [{"queryRef": f"{cat_ent}.{cat_col}", "active": True}],
                "Y": [{"queryRef": f"{safe_table}.{col_meas}"}],
                "Y2": [{"queryRef": f"{safe_table}.{line_meas}"}],
            },
            "prototypeQuery": {
                "Version": 2,
                "From": from_clause,
                "Select": [
                    {**cat_expr, "Name": f"{cat_ent}.{cat_col}", "NativeReferenceName": _human_label(cat_col)},
                    {**col_m_expr, "Name": f"{safe_table}.{col_meas}", "NativeReferenceName": col_meas},
                    {**line_m_expr, "Name": f"{safe_table}.{line_meas}", "NativeReferenceName": line_meas},
                ],
                "OrderBy": [{"Direction": 1 if is_time else 2, "Expression": cat_expr if is_time else col_m_expr}],
            },
            "drillFilterOtherVisuals": True,
            "hasDefaultSort": True,
            "objects": {
                "lineStyles": [{"properties": {"strokeWidth": _pbi_lit_num(3, "D")}}],
                "legend": [{"properties": {"show": _pbi_lit_bool(True)}}],
            },
            "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
        }
        return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual)

    if vtype == "scatter":
        det_ent, det_col = _parse_entity_col(slot["details"], safe_table)
        x_meas = slot["x_measure"]
        y_meas = slot["y_measure"]
        size_meas = slot.get("size_measure")
        title = slot.get("title") or f"{x_meas} vs {y_meas} by {_human_label(det_col)}"
        same = det_ent == safe_table
        from_clause = [{"Name": "c", "Entity": det_ent, "Type": 0}]
        m_alias = "c" if same else "m"
        if not same:
            from_clause.append({"Name": "m", "Entity": safe_table, "Type": 0})

        projections: dict[str, Any] = {
            "Category": [{"queryRef": f"{det_ent}.{det_col}", "active": True}],
            "X": [{"queryRef": f"{safe_table}.{x_meas}"}],
            "Y": [{"queryRef": f"{safe_table}.{y_meas}"}],
        }
        selects: list[dict[str, Any]] = [
            {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": det_col}, "Name": f"{det_ent}.{det_col}", "NativeReferenceName": _human_label(det_col)},
            {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": x_meas}, "Name": f"{safe_table}.{x_meas}", "NativeReferenceName": x_meas},
            {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": y_meas}, "Name": f"{safe_table}.{y_meas}", "NativeReferenceName": y_meas},
        ]
        if size_meas:
            projections["Size"] = [{"queryRef": f"{safe_table}.{size_meas}"}]
            selects.append({"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": size_meas}, "Name": f"{safe_table}.{size_meas}", "NativeReferenceName": size_meas})

        single_visual = {
            "visualType": "scatterChart",
            "projections": projections,
            "prototypeQuery": {"Version": 2, "From": from_clause, "Select": selects},
            "drillFilterOtherVisuals": True,
            "objects": {"categoryLabels": [{"properties": {"show": _pbi_lit_bool(True)}}]},
            "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
        }
        return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual)

    if vtype == "treemap":
        cat_ent, cat_col = _parse_entity_col(slot["category"], safe_table)
        meas = slot["measure"]
        title = slot.get("title") or f"{meas} Share by {_human_label(cat_col)}"
        same = cat_ent == safe_table
        from_clause = [{"Name": "c", "Entity": cat_ent, "Type": 0}]
        m_alias = "c" if same else "m"
        if not same:
            from_clause.append({"Name": "m", "Entity": safe_table, "Type": 0})
        meas_expr = {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": meas}}
        single_visual = {
            "visualType": "treemap",
            "projections": {
                "Group": [{"queryRef": f"{cat_ent}.{cat_col}", "active": True}],
                "Values": [{"queryRef": f"{safe_table}.{meas}"}],
            },
            "prototypeQuery": {
                "Version": 2,
                "From": from_clause,
                "Select": [
                    {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": cat_col}, "Name": f"{cat_ent}.{cat_col}", "NativeReferenceName": _human_label(cat_col)},
                    {**meas_expr, "Name": f"{safe_table}.{meas}", "NativeReferenceName": meas},
                ],
                "OrderBy": [{"Direction": 2, "Expression": meas_expr}],
            },
            "drillFilterOtherVisuals": True,
            "objects": {"labels": [{"properties": {"show": _pbi_lit_bool(True)}}]},
            "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
        }
        return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual)

    if vtype in {"matrix", "table"}:
        dim_ent, dim_col = _parse_entity_col(slot.get("rows") or slot.get("category", ""), safe_table)
        meas_list: list[str] = list(slot.get("measures") or [])
        title = slot.get("title") or f"Performance Matrix by {_human_label(dim_col)}"
        same = dim_ent == safe_table
        from_clause = [{"Name": "t", "Entity": dim_ent, "Type": 0}]
        m_alias = "t" if same else "m"
        if not same:
            from_clause.append({"Name": "m", "Entity": safe_table, "Type": 0})

        selects = [
            {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": dim_col}, "Name": f"{dim_ent}.{dim_col}", "NativeReferenceName": _human_label(dim_col)}
        ]
        for m in meas_list:
            selects.append({"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": m}, "Name": f"{safe_table}.{m}", "NativeReferenceName": m})

        proto: dict[str, Any] = {"Version": 2, "From": from_clause, "Select": selects}
        if meas_list:
            proto["OrderBy"] = [{"Direction": 2, "Expression": {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": meas_list[0]}}}]

        if vtype == "matrix":
            projections = {
                "Rows": [{"queryRef": f"{dim_ent}.{dim_col}", "active": True}],
                "Values": [{"queryRef": f"{safe_table}.{m}"} for m in meas_list],
            }
            pbi_type = "pivotTable"
        else:
            projections = {
                "Values": [{"queryRef": f"{dim_ent}.{dim_col}"}] + [{"queryRef": f"{safe_table}.{m}"} for m in meas_list]
            }
            pbi_type = "tableEx"

        single_visual = {
            "visualType": pbi_type,
            "projections": projections,
            "prototypeQuery": proto,
            "drillFilterOtherVisuals": True,
            "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
        }
        return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual)

    if vtype == "slicer":
        col_ent, col_name = _parse_entity_col(slot["column"], safe_table)
        title = slot.get("title") or f"Filter by {_human_label(col_name)}"
        single_visual = {
            "visualType": "slicer",
            "projections": {"Values": [{"queryRef": f"{col_ent}.{col_name}", "active": True}]},
            "prototypeQuery": {
                "Version": 2,
                "From": [{"Name": "s", "Entity": col_ent, "Type": 0}],
                "Select": [
                    {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": col_name}, "Name": f"{col_ent}.{col_name}", "NativeReferenceName": _human_label(col_name)}
                ],
            },
            "drillFilterOtherVisuals": True,
            "objects": {
                "data": [{"properties": {"mode": _pbi_lit_str("Basic")}}],
                "general": [{"properties": {"orientation": _pbi_lit_num(1, "D")}}],
            },
            "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
        }
        return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual)

    # Standard 1-category x 1-measure charts: bar, column, area, line, donut
    type_map = {
        "bar": "clusteredBarChart",
        "column": "clusteredColumnChart",
        "area": "areaChart",
        "line": "lineChart",
        "donut": "donutChart",
    }
    pbi_vtype = type_map.get(vtype, "clusteredBarChart")
    cat_ent, cat_col = _parse_entity_col(slot["category"], safe_table)
    meas = slot["measure"]
    title = slot.get("title") or f"{meas} by {_human_label(cat_col)}"
    same = cat_ent == safe_table
    from_clause = [{"Name": "c", "Entity": cat_ent, "Type": 0}]
    m_alias = "c" if same else "m"
    if not same:
        from_clause.append({"Name": "m", "Entity": safe_table, "Type": 0})

    cat_expr = {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": cat_col}}
    meas_expr = {"Measure": {"Expression": {"SourceRef": {"Source": m_alias}}, "Property": meas}}
    is_time = cat_ent == "DimDate" or vtype in {"area", "line"}

    objects: dict[str, Any] = {}
    if pbi_vtype in {"clusteredBarChart", "clusteredColumnChart", "donutChart"}:
        objects["labels"] = [{"properties": {"show": _pbi_lit_bool(True)}}]
    elif pbi_vtype in {"lineChart", "areaChart"}:
        objects["lineStyles"] = [{"properties": {"strokeWidth": _pbi_lit_num(3, "D")}}]

    v_filters: list[dict[str, Any]] = []
    if slot.get("top_n"):
        v_filters.append(_make_top_n_filter(cat_ent, cat_col, safe_table, meas, int(slot["top_n"])))

    single_visual = {
        "visualType": pbi_vtype,
        "projections": {
            "Category": [{"queryRef": f"{cat_ent}.{cat_col}", "active": True}],
            "Y": [{"queryRef": f"{safe_table}.{meas}"}],
        },
        "prototypeQuery": {
            "Version": 2,
            "From": from_clause,
            "Select": [
                {**cat_expr, "Name": f"{cat_ent}.{cat_col}", "NativeReferenceName": _human_label(cat_col)},
                {**meas_expr, "Name": f"{safe_table}.{meas}", "NativeReferenceName": meas},
            ],
            "OrderBy": [{"Direction": 1 if is_time else 2, "Expression": cat_expr if is_time else meas_expr}],
        },
        "drillFilterOtherVisuals": True,
        "hasDefaultSort": True,
        "objects": objects,
        "vcObjects": _vc_objects(title, palette, has_wallpaper, show_title=True),
    }
    return _vc_shell(vname, x + pad_x, y + pad_y, w - 2 * pad_x, h - 2 * pad_y, z, single_visual, filters=v_filters)


def _build_default_pages_spec(
    roles: dict[str, Any],
    measures: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """Smart cardinality-aware 2-page executive blueprint when no --spec is provided."""
    has_date = roles["primary_date"] is not None
    rich_cats = roles["rich_categorical_cols"]
    binary_cats = roles["binary_categorical_cols"]
    all_cats = roles["categorical_cols"]

    primary_kpi = measures[0]["name"]
    secondary_kpi = measures[2]["name"] if len(measures) > 2 else (measures[1]["name"] if len(measures) > 1 else primary_kpi)
    third_kpi = measures[3]["name"] if len(measures) > 3 else secondary_kpi

    # Page 1: Executive Overview
    p1_visuals: list[dict[str, Any]] = [
        {"type": "card", "measure": m["name"], "icon": m.get("icon", "revenue")}
        for m in measures[:4]
    ]

    if has_date:
        # Use Combo Chart if we have a rate/margin secondary metric, else smooth Area Chart
        rate_measure = next(
            (m["name"] for m in measures if "%" in m["format"] or "Avg " in m["name"]),
            None,
        )
        if rate_measure and rate_measure != primary_kpi:
            p1_visuals.append({
                "type": "combo",
                "title": f"Monthly {primary_kpi} & {rate_measure}",
                "category": "DimDate.YearMonth",
                "column_measure": primary_kpi,
                "line_measure": rate_measure,
            })
        else:
            p1_visuals.append({
                "type": "area",
                "title": f"Monthly {primary_kpi} Trend",
                "category": "DimDate.YearMonth",
                "measure": primary_kpi,
            })

    # Prefer rich_cats (3..100 distinct values) for main Bar Chart — NEVER 2-value binary col if a rich col exists!
    bar_cat = rich_cats[0] if rich_cats else (all_cats[0] if all_cats else None)
    if bar_cat:
        p1_visuals.append({
            "type": "bar",
            "title": f"Top 10 {_human_label(bar_cat)} by {primary_kpi}",
            "category": bar_cat,
            "measure": primary_kpi,
            "top_n": 10,
        })

    # Slicer prefers a distinct secondary/binary column
    slicer_cat = (
        rich_cats[1] if len(rich_cats) > 1
        else (binary_cats[0] if binary_cats else bar_cat)
    )
    if slicer_cat:
        p1_visuals.append({
            "type": "slicer",
            "title": f"Filter by {_human_label(slicer_cat)}",
            "column": slicer_cat,
        })

    pages: list[dict[str, Any]] = [
        {"name": "Executive Overview", "layout": "kpis_2charts_slicer", "visuals": p1_visuals}
    ]

    # Page 2: Portfolio & Breakdown
    if bar_cat:
        p2_visuals: list[dict[str, Any]] = []
        mix_cat = rich_cats[1] if len(rich_cats) > 1 else (binary_cats[0] if binary_cats else bar_cat)

        if len(measures) >= 3:
            p2_visuals.append({
                "type": "scatter",
                "title": f"{_human_label(bar_cat)} Portfolio: {primary_kpi} vs {third_kpi}",
                "details": bar_cat,
                "x_measure": primary_kpi,
                "y_measure": third_kpi,
                "size_measure": measures[1]["name"],
            })
        else:
            p2_visuals.append({
                "type": "donut",
                "title": f"{primary_kpi} Share by {_human_label(mix_cat)}",
                "category": mix_cat,
                "measure": primary_kpi,
            })

        p2_visuals.append({
            "type": "treemap" if mix_cat in rich_cats else "donut",
            "title": f"{primary_kpi} Mix by {_human_label(mix_cat)}",
            "category": mix_cat,
            "measure": primary_kpi,
        })

        p2_visuals.append({
            "type": "matrix",
            "title": f"{_human_label(bar_cat)} Performance Matrix",
            "rows": bar_cat,
            "measures": [m["name"] for m in measures[:4]],
        })

        pages.append({
            "name": "Portfolio & Breakdown",
            "layout": "top2_bottom1",
            "visuals": p2_visuals,
        })

    return pages


def _write_legacy_report(
    rep_dir: Path,
    safe_project: str,
    safe_table: str,
    company_label: str,
    title: str,
    subtitle: str,
    palette_name: str,
    palette: dict[str, Any],
    pages_spec: list[dict[str, Any]],
) -> tuple[list[str], list[str], list[str]]:
    """Write universally compatible PBIR-Legacy report.json + 2x Retina PNG SaaS wallpapers + clickable nav."""
    reg_dir = rep_dir / "StaticResources" / "RegisteredResources"
    reg_dir.mkdir(parents=True, exist_ok=True)

    (rep_dir / "definition.pbir").write_text(
        json.dumps(
            {
                "version": "1.0",
                "datasetReference": {"byPath": {"path": f"../{safe_project}.SemanticModel"}},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    page_display_names = [str(p.get("name", f"Page {i + 1}")) for i, p in enumerate(pages_spec)]
    page_ids = [_safe_identifier(n) + (f"_{i}" if i > 0 else "") for i, n in enumerate(page_display_names)]
    nav_rects = sidebar_nav_rects(page_display_names)

    registered_items: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    visuals_summary: list[str] = []
    wallpapers_created: list[str] = []

    for p_idx, page_def in enumerate(pages_spec):
        p_id = page_ids[p_idx]
        p_name = page_display_names[p_idx]
        slots = _assign_page_slots(str(page_def.get("layout", "kpis_2charts_slicer")), list(page_def.get("visuals", [])))

        bg_filename = f"bg_page_{p_idx}.png"
        has_wallpaper = render_page_wallpaper(
            output_png=reg_dir / bg_filename,
            palette=palette,
            company_label=company_label,
            title=title,
            subtitle=subtitle,
            page_names=page_display_names,
            active_page_idx=p_idx,
            slots=slots,
        )
        if has_wallpaper:
            wallpapers_created.append(bg_filename)
            registered_items.append({"name": bg_filename, "path": bg_filename, "type": 100})

        vc_list: list[dict[str, Any]] = []

        # Clickable transparent sidebar navigation buttons for switching pages
        if has_wallpaper and len(page_ids) > 1:
            for nav_r in nav_rects:
                t_idx = nav_r["index"]
                if t_idx == p_idx:
                    continue
                vc_list.append(
                    _build_sidebar_nav_button(
                        name=f"nav_btn_{p_idx}_to_{t_idx}",
                        rect=nav_r,
                        target_section_id=page_ids[t_idx],
                        z=5 + t_idx,
                    )
                )

        for v_idx, slot in enumerate(slots):
            vc_list.append(_build_visual_from_slot(slot, v_idx, safe_table, palette, has_wallpaper))
            visuals_summary.append(f"{p_name}:{slot['type']}:{slot.get('title') or slot.get('measure') or slot.get('column', '')}")

        if has_wallpaper:
            page_config = {
                "objects": {
                    "background": [
                        {
                            "properties": {
                                "image": {
                                    "image": {
                                        "name": _pbi_lit_str(bg_filename),
                                        "url": {
                                            "expr": {
                                                "ResourcePackageItem": {
                                                    "PackageName": "RegisteredResources",
                                                    "PackageType": 1,
                                                    "ItemName": bg_filename,
                                                }
                                            }
                                        },
                                        "scaling": _pbi_lit_str("Fit"),
                                    }
                                },
                                "transparency": _pbi_lit_num(0, "D"),
                            }
                        }
                    ]
                }
            }
        else:
            page_config = {
                "objects": {
                    "background": [
                        {
                            "properties": {
                                "color": _pbi_solid_color(palette["canvas_bg"]),
                                "transparency": _pbi_lit_num(0, "D"),
                            }
                        }
                    ]
                }
            }

        sections.append({
            "id": p_idx,
            "name": p_id,
            "displayName": p_name,
            "displayOption": 1,
            "width": 1280,
            "height": 720,
            "ordinal": p_idx,
            "filters": "[]",
            "config": json.dumps(page_config),
            "visualContainers": vc_list,
        })

    theme_filename = "ExecutiveTheme.json"
    theme_json = _build_custom_theme(f"{safe_project}_{palette_name}", palette, has_wallpaper=bool(wallpapers_created))
    (reg_dir / theme_filename).write_text(json.dumps(theme_json, indent=2), encoding="utf-8")
    registered_items.insert(0, {"name": theme_filename, "path": theme_filename, "type": 202})

    report_config = {
        "version": "5.55",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU06", "version": "5.55", "type": 2},
            "customTheme": {"name": theme_filename, "version": "5.55", "type": 2},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
        },
    }

    report_payload = {
        "id": 0,
        "config": json.dumps(report_config),
        "layoutOptimization": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": [{"name": "CY24SU06", "path": "BaseThemes/CY24SU06.json", "type": 202}],
                    "name": "SharedResources",
                    "type": 2,
                }
            },
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": registered_items,
                    "name": "RegisteredResources",
                    "type": 1,
                }
            },
        ],
        "sections": sections,
    }

    (rep_dir / "report.json").write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
    return page_display_names, visuals_summary, wallpapers_created


def _write_pbir_report(
    rep_dir: Path,
    safe_project: str,
    safe_table: str,
    roles: dict[str, Any],
    measures: list[dict[str, str]],
) -> tuple[list[str], list[str]]:
    """Optional modern PBIR folder format (--format pbir)."""
    rep_def = rep_dir / "definition"
    page_id = "ExecutiveOverview"
    page_dir = rep_def / "pages" / page_id
    visuals_dir = page_dir / "visuals"
    visuals_dir.mkdir(parents=True, exist_ok=True)

    (rep_dir / "definition.pbir").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                "version": "4.0",
                "datasetReference": {"byPath": {"path": f"../{safe_project}.SemanticModel"}},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (rep_def / "version.json").write_text(
        json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "1.0.0"}, indent=2),
        encoding="utf-8",
    )
    (rep_def / "report.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/1.0.0/schema.json",
                "themeCollection": {"baseTheme": {"name": "CY24SU06", "reportVersionAtImport": "5.55", "type": "SharedResources"}},
                "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY24SU06", "path": "BaseThemes/CY24SU06.json", "type": "BaseTheme"}]}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (rep_def / "pages" / "pages.json").write_text(
        json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": [page_id], "activePageName": page_id}, indent=2),
        encoding="utf-8",
    )
    (page_dir / "page.json").write_text(
        json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.0.0/schema.json", "name": page_id, "displayName": "Executive Overview", "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2),
        encoding="utf-8",
    )

    visuals_summary: list[str] = []
    for idx, m in enumerate(measures[:4]):
        vid = f"kpi_card_{idx + 1}"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / "visual.json").write_text(
            json.dumps(
                {
                    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.0.0/schema.json",
                    "name": vid,
                    "position": {"x": 20 + idx * 310, "y": 20, "z": idx, "height": 130, "width": 290},
                    "visual": {
                        "visualType": "card",
                        "query": {
                            "queryState": {
                                "Values": {
                                    "projections": [
                                        {
                                            "field": {"Measure": {"Expression": {"SourceRef": {"Entity": safe_table}}, "Property": m["name"]}},
                                            "queryRef": f"{safe_table}.{m['name']}",
                                            "nativeQueryRef": m["name"],
                                        }
                                    ]
                                }
                            }
                        },
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        visuals_summary.append(f"card:{m['name']}")

    return ["Executive Overview"], visuals_summary


def generate_pbip_project(
    csv_path: str,
    output_dir: str,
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
) -> dict[str, Any]:
    """Generate a SaaS-grade Power BI Desktop Project (.pbip + TMDL + Retina PNG Wallpaper)."""
    src = Path(csv_path)
    if not src.exists():
        return {"error": f"CSV file not found: {csv_path}"}

    df = pd.read_csv(src, nrows=5000)
    if df.empty or len(df.columns) == 0:
        return {"error": f"CSV file has no columns or rows: {csv_path}"}

    spec: dict[str, Any] = {}
    if spec_path:
        sp = Path(spec_path)
        if not sp.exists():
            return {"error": f"Spec JSON not found: {spec_path}"}
        spec = json.loads(sp.read_text(encoding="utf-8"))

    eff_company = company or str(spec.get("company", ""))
    eff_title = title or str(spec.get("title", ""))
    eff_subtitle = str(spec.get("subtitle", subtitle)) if spec.get("subtitle") else subtitle
    palette_key = (str(spec.get("palette", palette)) or "corporate").lower().strip()
    if palette_key not in PALETTES:
        palette_key = "corporate"

    palette_cfg = {**PALETTES[palette_key], "data_colors": list(PALETTES[palette_key]["data_colors"])}
    eff_header = header_color or str(spec.get("header_color", ""))
    eff_accent = accent_color or str(spec.get("accent_color", ""))
    if eff_header.startswith("#"):
        palette_cfg["header_bg"] = eff_header
    if eff_accent.startswith("#"):
        palette_cfg["accent"] = eff_accent
        palette_cfg["data_colors"][0] = eff_accent

    fmt = report_format.lower().strip()
    if fmt not in {"legacy", "pbir"}:
        fmt = "legacy"

    safe_project = _safe_identifier(project_name)
    safe_table = _safe_identifier(str(spec.get("table_name", table_name)))
    display_title = eff_title.strip() or (
        f"{eff_company.strip()} — Executive Analytics Dashboard"
        if eff_company.strip()
        else _human_label(safe_project)
    )
    company_short = eff_company.strip() or _human_label(safe_project).split()[0]

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    roles = _detect_schema_roles(df)
    auto_measures = _build_auto_measures(safe_table, roles["additive_cols"], roles["rate_or_score_cols"])
    measures = _merge_measures(auto_measures, spec.get("measures"))
    has_date = roles["primary_date"] is not None

    # 1. Root .pbip pointer
    pbip_file = out_root / f"{safe_project}.pbip"
    pbip_file.write_text(
        json.dumps(
            {
                "version": "1.0",
                "artifacts": [{"report": {"path": f"{safe_project}.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Semantic Model (TMDL)
    sm_dir = out_root / f"{safe_project}.SemanticModel"
    sm_def = sm_dir / "definition"
    sm_tables = sm_def / "tables"
    sm_cultures = sm_def / "cultures"
    sm_tables.mkdir(parents=True, exist_ok=True)
    sm_cultures.mkdir(parents=True, exist_ok=True)

    (sm_dir / ".platform").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                "metadata": {"type": "SemanticModel", "displayName": safe_project},
                "config": {"version": "2.0", "logicalId": _new_guid()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (sm_dir / "definition.pbism").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.0",
                "settings": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (sm_def / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n", encoding="utf-8")

    # Optional Multi-Table Star Schema Discovery (dim_*.csv in star_schema_dir)
    dim_tables_info: list[dict[str, Any]] = []
    if star_schema_dir:
        sdir = Path(star_schema_dir)
        if not sdir.exists():
            return {"error": f"Star schema directory not found: {star_schema_dir}"}
        for dim_csv in sorted(sdir.glob("dim_*.csv")):
            if dim_csv.resolve() == src.resolve():
                continue
            dim_df = pd.read_csv(dim_csv, nrows=5000)
            if dim_df.empty or len(dim_df.columns) == 0:
                continue
            dname = _pascal_table_name(dim_csv.stem)
            if dname.lower() in {safe_table.lower(), "dimdate"}:
                continue
            join_pair = _find_join_key(df, dim_df)
            dim_tables_info.append({
                "name": dname,
                "csv_path": dim_csv,
                "df": dim_df,
                "date_cols": _infer_date_columns(dim_df),
                "join_pair": join_pair,
            })

    query_order = ["DataFolderPath", safe_table] + [d["name"] for d in dim_tables_info]
    query_order_json = json.dumps(query_order)

    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f"\tannotation PBI_QueryOrder = {query_order_json}",
        "",
        f"ref table {_tmdl_quote(safe_table)}",
    ]
    for dinfo in dim_tables_info:
        model_lines.append(f"ref table {_tmdl_quote(dinfo['name'])}")
    if has_date:
        model_lines.append("ref table DimDate")
    model_lines.append("ref cultureInfo en-US")
    model_lines.append("")
    (sm_def / "model.tmdl").write_text("\n".join(model_lines), encoding="utf-8")
    (sm_cultures / "en-US.tmdl").write_text("cultureInfo en-US\n", encoding="utf-8")

    # Portable Power Query parameter (never leaks personal F:\... paths by default!)
    if data_folder:
        eff_data_folder = data_folder
    elif use_local_path:
        eff_data_folder = str(src.resolve().parent)
    else:
        eff_data_folder = r"C:\path\to\your\data"
    (sm_def / "expressions.tmdl").write_text(_render_expressions_tmdl(eff_data_folder), encoding="utf-8")

    (sm_tables / f"{safe_table}.tmdl").write_text(
        _render_fact_tmdl(safe_table, df, src, roles["date_cols"], measures),
        encoding="utf-8",
    )

    rel_blocks: list[str] = []
    relationships_created: list[str] = []

    for dinfo in dim_tables_info:
        key_col = dinfo["join_pair"][1] if dinfo["join_pair"] else None
        (sm_tables / f"{dinfo['name']}.tmdl").write_text(
            _render_dim_table_tmdl(
                table_name=dinfo["name"],
                df=dinfo["df"],
                csv_abs_path=dinfo["csv_path"],
                date_cols=dinfo["date_cols"],
                key_col=key_col,
            ),
            encoding="utf-8",
        )
        if dinfo["join_pair"]:
            f_col, d_col = dinfo["join_pair"]
            rel_blocks.append(
                "\n".join([
                    f"relationship {_new_guid()}",
                    f"\tfromColumn: {_tmdl_quote(safe_table)}.{_tmdl_quote(f_col)}",
                    f"\ttoColumn: {_tmdl_quote(dinfo['name'])}.{_tmdl_quote(d_col)}",
                    "\tcrossFilteringBehavior: oneDirection",
                ])
            )
            relationships_created.append(f"{safe_table}.{f_col} -> {dinfo['name']}.{d_col}")

    if has_date:
        date_col = roles["primary_date"]
        (sm_tables / "DimDate.tmdl").write_text(_render_dim_date_tmdl(safe_table, date_col), encoding="utf-8")
        rel_blocks.append(
            "\n".join([
                f"relationship {_new_guid()}",
                f"\tfromColumn: {_tmdl_quote(safe_table)}.{_tmdl_quote(date_col)}",
                "\ttoColumn: DimDate.Date",
                "\tcrossFilteringBehavior: oneDirection",
            ])
        )
        relationships_created.append(f"{safe_table}.{date_col} -> DimDate.Date")

    if rel_blocks:
        (sm_def / "relationships.tmdl").write_text("\n\n".join(rel_blocks) + "\n", encoding="utf-8")

    # 3. Report (.Report/)
    rep_dir = out_root / f"{safe_project}.Report"
    rep_dir.mkdir(parents=True, exist_ok=True)

    (rep_dir / ".platform").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                "metadata": {"type": "Report", "displayName": safe_project},
                "config": {"version": "2.0", "logicalId": _new_guid()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    wallpapers: list[str] = []
    if fmt == "legacy":
        pages_spec = spec.get("pages") or _build_default_pages_spec(roles, measures)
        pages_created, visuals_created, wallpapers = _write_legacy_report(
            rep_dir=rep_dir,
            safe_project=safe_project,
            safe_table=safe_table,
            company_label=company_short,
            title=display_title,
            subtitle=eff_subtitle,
            palette_name=palette_key,
            palette=palette_cfg,
            pages_spec=pages_spec,
        )
    else:
        pages_created, visuals_created = _write_pbir_report(
            rep_dir=rep_dir,
            safe_project=safe_project,
            safe_table=safe_table,
            roles=roles,
            measures=measures,
        )

    guide_path = out_root / "HOW_TO_OPEN_IN_POWER_BI.md"
    guide_path.write_text(
        f"# How to Open `{safe_project}.pbip` in Power BI Desktop\n\n"
        f"1. Double-click **`{safe_project}.pbip`** to open directly in **Power BI Desktop** (no preview flags needed!).\n"
        f"2. *(First time on a new machine)* Go to **Home → Transform data → Edit parameters** and set **`DataFolderPath`** to the local folder containing **`{src.name}`**, then click **OK**.\n"
        f"3. Click **Refresh** on the Home ribbon to load `{src.name}` into the semantic model.\n"
        f"4. Use the **left SaaS navigation sidebar** (Ctrl+Click in Desktop, single click in Service) to switch across **{'**, **'.join(pages_created)}**.\n"
        f"5. *(Optional)* Use **File → Save As** to export a single-file `.pbix` for sharing.\n",
        encoding="utf-8",
    )

    all_tables = [safe_table] + [d["name"] for d in dim_tables_info] + (["DimDate"] if has_date else [])

    return {
        "status": "success",
        "format": fmt,
        "palette": palette_key,
        "title": display_title,
        "data_folder_parameter": eff_data_folder,
        "pbip_file": str(pbip_file.resolve()),
        "semantic_model_dir": str(sm_dir.resolve()),
        "report_dir": str(rep_dir.resolve()),
        "guide_file": str(guide_path.resolve()),
        "wallpapers": wallpapers,
        "tables": all_tables,
        "relationships": relationships_created,
        "measures": [m["name"] for m in measures],
        "pages": pages_created,
        "visuals": visuals_created,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a SaaS-grade Power BI Desktop Project (.pbip) from a cleaned CSV or Star Schema folder."
    )
    parser.add_argument("--csv", required=True, help="Path to the main fact CSV dataset")
    parser.add_argument("--output", default="analysis/powerbi", help="Output folder for the .pbip project")
    parser.add_argument("--name", default="Executive_Dashboard", help="Power BI project display name")
    parser.add_argument("--table", default="FactData", help="Fact table name inside the semantic model")
    parser.add_argument("--spec", default="", help="Optional dashboard_spec.json blueprint for custom storytelling")
    parser.add_argument("--star-schema-dir", default="", help="Optional folder containing dim_*.csv tables to auto-load and relate (1-to-Many)")
    parser.add_argument("--company", default="", help="Company or brand name for the sidebar & header")
    parser.add_argument("--title", default="", help="Custom dashboard header title")
    parser.add_argument("--subtitle", default="Commercial Performance, Category Mix & Trend Intelligence", help="Header subtitle")
    parser.add_argument("--palette", choices=sorted(PALETTES.keys()), default="corporate", help="Industry color palette")
    parser.add_argument("--header-color", default="", help="Optional custom brand hex for sidebar/header (e.g. #111827)")
    parser.add_argument("--accent-color", default="", help="Optional custom brand hex for primary accent (e.g. #E11D48)")
    parser.add_argument("--data-folder", default="", help="Default value for Power Query DataFolderPath parameter")
    parser.add_argument(
        "--use-local-path",
        action="store_true",
        help="Pre-fill DataFolderPath with the local CSV parent folder (omit when publishing to GitHub)",
    )
    parser.add_argument("--format", dest="report_format", choices=["legacy", "pbir"], default="legacy", help="Report format")
    args = parser.parse_args()

    result = generate_pbip_project(
        csv_path=args.csv,
        output_dir=args.output,
        project_name=args.name,
        table_name=args.table,
        company=args.company,
        title=args.title,
        subtitle=args.subtitle,
        palette=args.palette,
        header_color=args.header_color,
        accent_color=args.accent_color,
        spec_path=args.spec,
        star_schema_dir=args.star_schema_dir,
        data_folder=args.data_folder,
        use_local_path=args.use_local_path,
        report_format=args.report_format,
    )
    if "error" in result:
        print(f"[ERROR] {result['error']}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
