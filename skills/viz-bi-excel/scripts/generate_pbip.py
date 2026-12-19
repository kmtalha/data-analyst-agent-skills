"""
Self-contained Executive Power BI Project (.pbip + TMDL + PBIR-Legacy / PBIR) Generator.
Bundled directly inside skills/viz-bi-excel/scripts/ so 1-line `npx skills add` works standalone.

Key features:
  - Generates PBIR-Legacy (report.json) by default so EVERY Power BI Desktop build opens all
    pages & visuals immediately with ZERO preview flags enabled (--format pbir optional).
  - Multi-year safe DimDate using YearMonthSort = YEAR([Date]) * 100 + MONTH([Date]).
  - Tiered KPI ranking (Revenue/Sales first) that never wraps *_pct/*_ratio/*_rate in SUM().
  - Executive visual polish: company-branded header banner, industry color palettes
    (corporate, ecommerce, fintech, healthcare, dark), custom Power BI theme JSON,
    rounded cards with soft shadows, data labels, descending-sorted bar charts, and 2 pages.

Usage:
  python skills/viz-bi-excel/scripts/generate_pbip.py \
      --csv analysis/cleaned_data.csv \
      --output analysis/powerbi \
      --name Olist_Dashboard \
      --company "Olist" \
      --subtitle "Commercial Revenue, Delivery & Category Intelligence" \
      --palette ecommerce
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
    r"(_pct$|_percent$|_ratio$|_rate$|_share$|_index$|_score$|_rating$|_avg$|_mean$|percentage|ratio|rate$)",
    re.IGNORECASE,
)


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
    """Tiered KPI priority ranking (fixes alphabetical tie-break bug)."""
    c = col_name.lower()
    if NON_ADDITIVE_RE.search(c):
        return (4, c)
    if re.search(r"(net_revenue|total_revenue|revenue|net_sales|sales|gross_amount|gmv|turnover)", c):
        return (0, c)
    if re.search(r"(net_profit|gross_profit|profit|payment_value|payment|price|amount|aov|margin_value)", c):
        return (1, c)
    if re.search(r"(cogs|cost|freight|expense|discount|refund)", c):
        return (2, c)
    if re.search(r"(qty|quantity|units|items|orders|volume)", c):
        return (3, c)
    return (5, c)


def _detect_schema_roles(df: pd.DataFrame) -> dict[str, Any]:
    date_cols = _infer_date_columns(df)
    primary_date = date_cols[0] if date_cols else None

    additive_cols: list[str] = []
    rate_or_score_cols: list[str] = []
    categorical_cols: list[str] = []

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
            if not is_masked and not is_id and 2 <= nunique <= 50:
                categorical_cols.append(col_str)

    additive_cols.sort(key=_kpi_tier)
    rate_or_score_cols.sort(key=lambda c: (0 if re.search(r"(score|rating|margin|late|return)", c, re.I) else 1, c.lower()))

    cat_priority = re.compile(
        r"(category|region|state|segment|channel|city|status|payment_type|country|department|product|delivery)",
        re.IGNORECASE,
    )
    categorical_cols.sort(key=lambda c: (0 if cat_priority.search(c) else 1, c.lower()))

    return {
        "date_cols": date_cols,
        "primary_date": primary_date,
        "additive_cols": additive_cols,
        "rate_or_score_cols": rate_or_score_cols,
        "numeric_cols": additive_cols + rate_or_score_cols,
        "categorical_cols": categorical_cols,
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


def _build_measures(
    table_name: str,
    additive_cols: list[str],
    rate_or_score_cols: list[str],
) -> list[dict[str, str]]:
    """Build clean production DAX measures — additive SUMs first, non-additive AVERAGES safely separated."""
    tq = _tmdl_quote(table_name)
    measures: list[dict[str, str]] = []

    primary_metric = additive_cols[0] if additive_cols else None

    # 1. Primary Revenue/Sales KPI first (so KPI Card 1 & main charts highlight the #1 metric!)
    if primary_metric:
        measures.append(
            {
                "name": f"Total {_human_label(primary_metric)}",
                "expression": f"SUM({tq}[{primary_metric}])",
                "format": "#,0.00",
            }
        )

    # 2. Record / Order volume KPI
    measures.append(
        {
            "name": "Total Records",
            "expression": f"COUNTROWS({tq})",
            "format": "#,0",
        }
    )

    # 3. Gross Margin % (strictly matching additive rev_col & additive cost_col — NEVER *_pct/*_ratio!)
    rev_col = next(
        (c for c in additive_cols if re.search(r"(net_revenue|revenue|sales|gross_amount|payment|price)", c, re.I)),
        None,
    )
    cost_col = next(
        (c for c in additive_cols if re.search(r"(cogs|cost|freight|expense)", c, re.I) and c != rev_col),
        None,
    )
    if rev_col and cost_col:
        measures.append(
            {
                "name": "Gross Margin %",
                "expression": (
                    f"VAR _Rev = SUM({tq}[{rev_col}]) "
                    f"VAR _Cost = SUM({tq}[{cost_col}]) "
                    f"RETURN DIVIDE(_Rev - _Cost, _Rev, 0)"
                ),
                "format": "0.0%",
            }
        )

    # 4. Average of primary additive KPI (e.g. Average Order Value / Avg Net Revenue)
    if primary_metric:
        measures.append(
            {
                "name": f"Avg {_human_label(primary_metric)}",
                "expression": f"AVERAGE({tq}[{primary_metric}])",
                "format": "#,0.00",
            }
        )

    # 5. Up to 2 additional additive totals
    for col in additive_cols[1:3]:
        measures.append(
            {
                "name": f"Total {_human_label(col)}",
                "expression": f"SUM({tq}[{col}])",
                "format": "#,0.00",
            }
        )

    # 6. Non-additive rate/score/ratio columns use AVERAGE (never SUM!)
    for col in rate_or_score_cols[:2]:
        is_pct_name = bool(re.search(r"(pct|percent|rate|ratio|share)", col, re.I))
        measures.append(
            {
                "name": f"Avg {_human_label(col)}",
                "expression": f"AVERAGE({tq}[{col}])",
                "format": "0.00" if not is_pct_name else "0.00",
            }
        )

    return measures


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

    csv_path_str = _m_escape(str(csv_abs_path.resolve()))
    col_count = len(df.columns)
    type_list = ", ".join(m_type_pairs)

    lines.extend(
        [
            f"\tpartition {_tmdl_quote(table_name)} = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\t\tlet",
            f'\t\t\t\t\tSource = Csv.Document(File.Contents("{csv_path_str}"), [Delimiter=",", Columns={col_count}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '\t\t\t\t\t#"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
            f'\t\t\t\t\t#"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{type_list}}})',
            "\t\t\t\tin",
            '\t\t\t\t\t#"Changed Type"',
            "",
            "\t\tannotation PBI_NavigationStepName = Navigation",
            "",
            "\t\tannotation PBI_ResultType = Table",
            "",
        ]
    )
    return "\n".join(lines)


def _render_dim_date_tmdl(fact_table: str, date_col: str) -> str:
    """Multi-year safe DimDate using YearMonthSort = YEAR([Date]) * 100 + MONTH([Date])."""
    tq = _tmdl_quote(fact_table)
    return "\n".join(
        [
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
        ]
    )


def _build_custom_theme(theme_name: str, palette: dict[str, Any]) -> dict[str, Any]:
    """Build a polished Power BI Custom Theme JSON for executive visual consistency."""
    return {
        "name": theme_name,
        "dataColors": palette["data_colors"],
        "background": palette["canvas_bg"],
        "foreground": palette["title_text"],
        "tableAccent": palette["accent"],
        "textClasses": {
            "callout": {
                "fontSize": 26,
                "fontFace": "Segoe UI Bold",
                "color": palette["kpi_value"],
            },
            "title": {
                "fontSize": 12,
                "fontFace": "Segoe UI Semibold",
                "color": palette["title_text"],
            },
            "header": {
                "fontSize": 11,
                "fontFace": "Segoe UI Semibold",
                "color": palette["title_text"],
            },
            "label": {
                "fontSize": 10,
                "fontFace": "Segoe UI",
                "color": palette["muted_text"],
            },
        },
        "visualStyles": {
            "page": {
                "*": {
                    "background": [
                        {"color": {"solid": {"color": palette["canvas_bg"]}}, "transparency": 0}
                    ],
                    "outspace": [
                        {"color": {"solid": {"color": palette["outspace_bg"]}}, "transparency": 0}
                    ],
                }
            },
            "*": {
                "*": {
                    "background": [
                        {"show": True, "color": {"solid": {"color": palette["card_bg"]}}, "transparency": 0}
                    ],
                    "border": [
                        {"show": True, "color": {"solid": {"color": palette["card_border"]}}, "radius": 10}
                    ],
                    "dropShadow": [
                        {
                            "show": True,
                            "color": {"solid": {"color": "#0F172A"}},
                            "transparency": 88,
                            "blur": 12,
                            "angle": 90,
                            "distance": 4,
                            "position": "Outer",
                            "preset": "BottomRight",
                        }
                    ],
                    "title": [
                        {
                            "show": True,
                            "fontColor": {"solid": {"color": palette["title_text"]}},
                            "fontFamily": "Segoe UI Semibold",
                            "fontSize": 12,
                        }
                    ],
                    "visualHeader": [{"show": True}],
                }
            },
            "card": {
                "*": {
                    "labels": [
                        {
                            "color": {"solid": {"color": palette["kpi_value"]}},
                            "fontSize": 26,
                            "fontFamily": "Segoe UI Bold",
                        }
                    ],
                    "categoryLabels": [
                        {
                            "show": True,
                            "color": {"solid": {"color": palette["muted_text"]}},
                            "fontSize": 10,
                            "fontFamily": "Segoe UI",
                        }
                    ],
                }
            },
            "clusteredBarChart": {
                "*": {
                    "labels": [
                        {"show": True, "color": {"solid": {"color": palette["title_text"]}}, "fontSize": 9}
                    ],
                }
            },
            "clusteredColumnChart": {
                "*": {
                    "labels": [
                        {"show": True, "color": {"solid": {"color": palette["title_text"]}}, "fontSize": 9}
                    ],
                }
            },
            "lineChart": {
                "*": {
                    "lineStyles": [{"strokeWidth": 3, "lineStyle": "solid"}],
                    "dataPoint": [{"show": True}],
                }
            },
            "areaChart": {
                "*": {
                    "lineStyles": [{"strokeWidth": 3, "lineStyle": "solid"}],
                    "labels": [{"show": False}],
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
# PBIR-Legacy Visual Container Builders (Zero Preview Flags Needed!)
# =====================================================================

def _legacy_vc_base(
    name: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    single_visual: dict[str, Any],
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
        "filters": "[]",
        "config": json.dumps(config_obj),
    }


def _legacy_vc_objects_card(title: str, palette: dict[str, Any], bg: str | None = None, show_title: bool = True) -> dict[str, Any]:
    return {
        "background": [
            {
                "properties": {
                    "show": _pbi_lit_bool(True),
                    "color": _pbi_solid_color(bg or palette["card_bg"]),
                    "transparency": _pbi_lit_num(0, "D"),
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": _pbi_lit_bool(True),
                    "color": _pbi_solid_color(palette["card_border"]),
                    "radius": _pbi_lit_num(10, "D"),
                }
            }
        ],
        "dropShadow": [
            {
                "properties": {
                    "show": _pbi_lit_bool(True),
                    "color": _pbi_solid_color("#0F172A"),
                    "transparency": _pbi_lit_num(88, "D"),
                    "blur": _pbi_lit_num(10, "D"),
                }
            }
        ],
        "title": [
            {
                "properties": {
                    "show": _pbi_lit_bool(show_title),
                    "text": _pbi_lit_str(title),
                    "fontColor": _pbi_solid_color(palette["title_text"]),
                    "fontSize": _pbi_lit_num(12, "D"),
                }
            }
        ],
    }


def _legacy_header_banner(
    title: str,
    subtitle: str,
    page_badge: str,
    palette: dict[str, Any],
    z_start: int,
) -> list[dict[str, Any]]:
    """Create a full-width branded executive header bar + 4px accent divider strip."""
    header_visual = {
        "visualType": "textbox",
        "drillFilterOtherVisuals": True,
        "objects": {
            "general": [
                {
                    "properties": {
                        "paragraphs": [
                            {
                                "textRuns": [
                                    {
                                        "value": title,
                                        "textStyle": {
                                            "fontFamily": "Segoe UI",
                                            "fontSize": "18pt",
                                            "fontWeight": "bold",
                                            "color": palette["header_text"],
                                        },
                                    }
                                ],
                                "horizontalTextAlignment": "left",
                            },
                            {
                                "textRuns": [
                                    {
                                        "value": f"{subtitle}   •   {page_badge}",
                                        "textStyle": {
                                            "fontFamily": "Segoe UI",
                                            "fontSize": "10pt",
                                            "color": palette["header_sub"],
                                        },
                                    }
                                ],
                                "horizontalTextAlignment": "left",
                            },
                        ]
                    }
                }
            ]
        },
        "vcObjects": {
            "background": [
                {
                    "properties": {
                        "show": _pbi_lit_bool(True),
                        "color": _pbi_solid_color(palette["header_bg"]),
                        "transparency": _pbi_lit_num(0, "D"),
                    }
                }
            ],
            "border": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "dropShadow": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "title": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "padding": [
                {
                    "properties": {
                        "left": _pbi_lit_num(20, "D"),
                        "top": _pbi_lit_num(10, "D"),
                    }
                }
            ],
        },
    }

    accent_strip = {
        "visualType": "textbox",
        "drillFilterOtherVisuals": True,
        "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": ""}]}]}}]},
        "vcObjects": {
            "background": [
                {
                    "properties": {
                        "show": _pbi_lit_bool(True),
                        "color": _pbi_solid_color(palette["accent"]),
                        "transparency": _pbi_lit_num(0, "D"),
                    }
                }
            ],
            "border": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "dropShadow": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "title": [{"properties": {"show": _pbi_lit_bool(False)}}],
        },
    }

    return [
        _legacy_vc_base(f"header_banner_{z_start}", 0, 0, 1280, 72, z_start, header_visual),
        _legacy_vc_base(f"header_accent_{z_start}", 0, 72, 1280, 4, z_start + 1, accent_strip),
    ]


def _legacy_kpi_card(
    name: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    entity: str,
    measure_name: str,
    palette: dict[str, Any],
    accent_color: str,
) -> list[dict[str, Any]]:
    """Styled KPI card with subtle top accent stripe, rounded corners, and bold value."""
    single_visual = {
        "visualType": "card",
        "projections": {"Values": [{"queryRef": f"{entity}.{measure_name}"}]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": entity, "Type": 0}],
            "Select": [
                {
                    "Measure": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": measure_name},
                    "Name": f"{entity}.{measure_name}",
                    "NativeReferenceName": measure_name,
                }
            ],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "labels": [
                {
                    "properties": {
                        "color": _pbi_solid_color(palette["kpi_value"]),
                        "fontSize": _pbi_lit_num(26, "D"),
                    }
                }
            ],
            "categoryLabels": [
                {
                    "properties": {
                        "show": _pbi_lit_bool(True),
                        "color": _pbi_solid_color(palette["muted_text"]),
                        "fontSize": _pbi_lit_num(10, "D"),
                    }
                }
            ],
        },
        "vcObjects": _legacy_vc_objects_card(measure_name, palette, show_title=False),
    }

    # Crisp 4px accent bar at the top edge of each KPI card
    top_bar = {
        "visualType": "textbox",
        "drillFilterOtherVisuals": True,
        "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": ""}]}]}}]},
        "vcObjects": {
            "background": [
                {
                    "properties": {
                        "show": _pbi_lit_bool(True),
                        "color": _pbi_solid_color(accent_color),
                        "transparency": _pbi_lit_num(0, "D"),
                    }
                }
            ],
            "border": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "dropShadow": [{"properties": {"show": _pbi_lit_bool(False)}}],
            "title": [{"properties": {"show": _pbi_lit_bool(False)}}],
        },
    }

    return [
        _legacy_vc_base(name, x, y, width, height, z, single_visual),
        _legacy_vc_base(f"{name}_accent", x + 12, y + 4, width - 24, 4, z + 100, top_bar),
    ]


def _legacy_chart(
    name: str,
    visual_type: str,
    title: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    cat_entity: str,
    cat_col: str,
    meas_entity: str,
    measure_name: str,
    palette: dict[str, Any],
    sort_desc_by_measure: bool = True,
) -> dict[str, Any]:
    same_entity = cat_entity == meas_entity
    from_clause = [{"Name": "c", "Entity": cat_entity, "Type": 0}]
    meas_alias = "c"
    if not same_entity:
        from_clause.append({"Name": "m", "Entity": meas_entity, "Type": 0})
        meas_alias = "m"

    measure_expr = {"Measure": {"Expression": {"SourceRef": {"Source": meas_alias}}, "Property": measure_name}}
    cat_expr = {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": cat_col}}

    proto: dict[str, Any] = {
        "Version": 2,
        "From": from_clause,
        "Select": [
            {**cat_expr, "Name": f"{cat_entity}.{cat_col}", "NativeReferenceName": _human_label(cat_col)},
            {**measure_expr, "Name": f"{meas_entity}.{measure_name}", "NativeReferenceName": measure_name},
        ],
    }

    if sort_desc_by_measure:
        proto["OrderBy"] = [{"Direction": 2, "Expression": measure_expr}]
    else:
        proto["OrderBy"] = [{"Direction": 1, "Expression": cat_expr}]

    objects: dict[str, Any] = {}
    if visual_type in {"clusteredBarChart", "clusteredColumnChart"}:
        objects["labels"] = [{"properties": {"show": _pbi_lit_bool(True)}}]
    elif visual_type in {"lineChart", "areaChart"}:
        objects["lineStyles"] = [{"properties": {"strokeWidth": _pbi_lit_num(3, "D")}}]
    elif visual_type == "donutChart":
        objects["labels"] = [{"properties": {"show": _pbi_lit_bool(True)}}]

    single_visual = {
        "visualType": visual_type,
        "projections": {
            "Category": [{"queryRef": f"{cat_entity}.{cat_col}", "active": True}],
            "Y": [{"queryRef": f"{meas_entity}.{measure_name}"}],
        },
        "prototypeQuery": proto,
        "drillFilterOtherVisuals": True,
        "hasDefaultSort": True,
        "objects": objects,
        "vcObjects": _legacy_vc_objects_card(title, palette, show_title=True),
    }
    return _legacy_vc_base(name, x, y, width, height, z, single_visual)


def _legacy_slicer(
    name: str,
    title: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    entity: str,
    col: str,
    palette: dict[str, Any],
) -> dict[str, Any]:
    single_visual = {
        "visualType": "slicer",
        "projections": {"Values": [{"queryRef": f"{entity}.{col}", "active": True}]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Select": [
                {
                    "Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": col},
                    "Name": f"{entity}.{col}",
                    "NativeReferenceName": _human_label(col),
                }
            ],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "data": [{"properties": {"mode": _pbi_lit_str("Basic")}}],
            "general": [{"properties": {"orientation": _pbi_lit_num(1, "D")}}],
        },
        "vcObjects": _legacy_vc_objects_card(title, palette, show_title=True),
    }
    return _legacy_vc_base(name, x, y, width, height, z, single_visual)


def _legacy_summary_table(
    name: str,
    title: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    entity: str,
    dim_col: str,
    measure_names: list[str],
    palette: dict[str, Any],
) -> dict[str, Any]:
    projections = [{"queryRef": f"{entity}.{dim_col}"}] + [
        {"queryRef": f"{entity}.{m}"} for m in measure_names
    ]
    selects: list[dict[str, Any]] = [
        {
            "Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": dim_col},
            "Name": f"{entity}.{dim_col}",
            "NativeReferenceName": _human_label(dim_col),
        }
    ]
    for m in measure_names:
        selects.append(
            {
                "Measure": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": m},
                "Name": f"{entity}.{m}",
                "NativeReferenceName": m,
            }
        )

    proto: dict[str, Any] = {
        "Version": 2,
        "From": [{"Name": "t", "Entity": entity, "Type": 0}],
        "Select": selects,
    }
    if measure_names:
        proto["OrderBy"] = [
            {
                "Direction": 2,
                "Expression": {
                    "Measure": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": measure_names[0]}
                },
            }
        ]

    single_visual = {
        "visualType": "tableEx",
        "projections": {"Values": projections},
        "prototypeQuery": proto,
        "drillFilterOtherVisuals": True,
        "vcObjects": _legacy_vc_objects_card(title, palette, show_title=True),
    }
    return _legacy_vc_base(name, x, y, width, height, z, single_visual)


# =====================================================================
# Optional Modern PBIR Builders (--format pbir)
# =====================================================================

def _pbir_visual_card(name: str, x: int, y: int, width: int, height: int, z: int, entity: str, measure_name: str) -> dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": height, "width": width},
        "visual": {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": {
                                    "Measure": {
                                        "Expression": {"SourceRef": {"Entity": entity}},
                                        "Property": measure_name,
                                    }
                                },
                                "queryRef": f"{entity}.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    }
                }
            },
        },
    }


def _pbir_visual_chart(
    name: str,
    visual_type: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z: int,
    cat_entity: str,
    cat_col: str,
    meas_entity: str,
    measure_name: str,
) -> dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": height, "width": width},
        "visual": {
            "visualType": visual_type,
            "query": {
                "queryState": {
                    "Category": {
                        "projections": [
                            {
                                "field": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": cat_entity}},
                                        "Property": cat_col,
                                    }
                                },
                                "queryRef": f"{cat_entity}.{cat_col}",
                                "nativeQueryRef": _human_label(cat_col),
                                "active": True,
                            }
                        ]
                    },
                    "Y": {
                        "projections": [
                            {
                                "field": {
                                    "Measure": {
                                        "Expression": {"SourceRef": {"Entity": meas_entity}},
                                        "Property": measure_name,
                                    }
                                },
                                "queryRef": f"{meas_entity}.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    },
                }
            },
        },
    }


def _pbir_visual_slicer(name: str, x: int, y: int, width: int, height: int, z: int, entity: str, col: str) -> dict[str, Any]:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": height, "width": width},
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": entity}},
                                        "Property": col,
                                    }
                                },
                                "queryRef": f"{entity}.{col}",
                                "nativeQueryRef": _human_label(col),
                                "active": True,
                            }
                        ]
                    }
                }
            },
        },
    }


def _write_legacy_report(
    rep_dir: Path,
    safe_project: str,
    safe_table: str,
    title: str,
    subtitle: str,
    palette_name: str,
    palette: dict[str, Any],
    roles: dict[str, Any],
    measures: list[dict[str, str]],
) -> tuple[list[str], list[str]]:
    """Write universally compatible PBIR-Legacy report.json + custom executive theme."""
    reg_dir = rep_dir / "StaticResources" / "RegisteredResources"
    reg_dir.mkdir(parents=True, exist_ok=True)

    theme_filename = "ExecutiveTheme.json"
    theme_json = _build_custom_theme(f"{safe_project}_{palette_name}", palette)
    (reg_dir / theme_filename).write_text(json.dumps(theme_json, indent=2), encoding="utf-8")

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

    has_date = roles["primary_date"] is not None
    primary_kpi = measures[0]["name"]
    secondary_kpi = measures[2]["name"] if len(measures) > 2 else (measures[1]["name"] if len(measures) > 1 else primary_kpi)
    colors = palette["data_colors"]

    # --- Page 1: Executive Overview ---
    p1_visuals: list[dict[str, Any]] = []
    visuals_summary: list[str] = []
    pages_summary: list[str] = ["Executive Overview"]

    p1_visuals.extend(_legacy_header_banner(title, subtitle, "Executive Overview", palette, z_start=0))
    visuals_summary.append("headerBanner:Executive Overview")

    card_measures = measures[:4]
    card_w = 295
    gap = 20
    z = 10
    for idx, m in enumerate(card_measures):
        accent = colors[idx % len(colors)]
        p1_visuals.extend(
            _legacy_kpi_card(
                name=f"kpi_card_{idx + 1}",
                x=20 + idx * (card_w + gap),
                y=92,
                width=card_w,
                height=112,
                z=z,
                entity=safe_table,
                measure_name=m["name"],
                palette=palette,
                accent_color=accent,
            )
        )
        visuals_summary.append(f"card:{m['name']}")
        z += 2

    if has_date:
        p1_visuals.append(
            _legacy_chart(
                name="trend_area_chart",
                visual_type="areaChart",
                title=f"Monthly {primary_kpi} Trend",
                x=20,
                y=220,
                width=610,
                height=345,
                z=z,
                cat_entity="DimDate",
                cat_col="YearMonth",
                meas_entity=safe_table,
                measure_name=primary_kpi,
                palette=palette,
                sort_desc_by_measure=False,
            )
        )
        visuals_summary.append(f"areaChart:DimDate.YearMonth x {primary_kpi}")
        z += 1

    if roles["categorical_cols"]:
        top_cat = roles["categorical_cols"][0]
        bar_x = 650 if has_date else 20
        bar_w = 610 if has_date else 1240
        p1_visuals.append(
            _legacy_chart(
                name="category_bar_chart",
                visual_type="clusteredBarChart",
                title=f"{primary_kpi} by {_human_label(top_cat)} (Ranked)",
                x=bar_x,
                y=220,
                width=bar_w,
                height=345,
                z=z,
                cat_entity=safe_table,
                cat_col=top_cat,
                meas_entity=safe_table,
                measure_name=primary_kpi,
                palette=palette,
                sort_desc_by_measure=True,
            )
        )
        visuals_summary.append(f"clusteredBarChart:{top_cat} x {primary_kpi} (DESC)")
        z += 1

        slicer_col = roles["categorical_cols"][1] if len(roles["categorical_cols"]) > 1 else top_cat
        p1_visuals.append(
            _legacy_slicer(
                name="filter_slicer",
                title=f"Filter by {_human_label(slicer_col)}",
                x=20,
                y=580,
                width=1240,
                height=122,
                z=z,
                entity=safe_table,
                col=slicer_col,
                palette=palette,
            )
        )
        visuals_summary.append(f"slicer:{slicer_col}")
        z += 1

    page_bg_config = {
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

    sections: list[dict[str, Any]] = [
        {
            "id": 0,
            "name": "ExecutiveOverview",
            "displayName": "Executive Overview",
            "displayOption": 1,
            "width": 1280,
            "height": 720,
            "ordinal": 0,
            "filters": "[]",
            "config": json.dumps(page_bg_config),
            "visualContainers": p1_visuals,
        }
    ]

    # --- Page 2: Deep-Dive Breakdown (auto-built when categories exist) ---
    if roles["categorical_cols"]:
        p2_visuals: list[dict[str, Any]] = []
        pages_summary.append("Deep-Dive Breakdown")
        p2_visuals.extend(_legacy_header_banner(title, subtitle, "Deep-Dive Breakdown", palette, z_start=0))

        cat_primary = roles["categorical_cols"][0]
        cat_secondary = roles["categorical_cols"][1] if len(roles["categorical_cols"]) > 1 else cat_primary

        p2_visuals.append(
            _legacy_chart(
                name="mix_donut_chart",
                visual_type="donutChart",
                title=f"{primary_kpi} Share by {_human_label(cat_secondary)}",
                x=20,
                y=92,
                width=610,
                height=295,
                z=10,
                cat_entity=safe_table,
                cat_col=cat_secondary,
                meas_entity=safe_table,
                measure_name=primary_kpi,
                palette=palette,
                sort_desc_by_measure=True,
            )
        )
        visuals_summary.append(f"donutChart:{cat_secondary} x {primary_kpi}")

        p2_visuals.append(
            _legacy_chart(
                name="secondary_col_chart",
                visual_type="clusteredColumnChart",
                title=f"{secondary_kpi} by {_human_label(cat_primary)}",
                x=650,
                y=92,
                width=610,
                height=295,
                z=11,
                cat_entity=safe_table,
                cat_col=cat_primary,
                meas_entity=safe_table,
                measure_name=secondary_kpi,
                palette=palette,
                sort_desc_by_measure=True,
            )
        )
        visuals_summary.append(f"clusteredColumnChart:{cat_primary} x {secondary_kpi}")

        table_measures = [m["name"] for m in measures[:4]]
        p2_visuals.append(
            _legacy_summary_table(
                name="executive_detail_table",
                title=f"Performance Matrix by {_human_label(cat_primary)}",
                x=20,
                y=402,
                width=1240,
                height=300,
                z=12,
                entity=safe_table,
                dim_col=cat_primary,
                measure_names=table_measures,
                palette=palette,
            )
        )
        visuals_summary.append(f"tableEx:{cat_primary}")

        sections.append(
            {
                "id": 1,
                "name": "DeepDiveBreakdown",
                "displayName": "Deep-Dive Breakdown",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
                "ordinal": 1,
                "filters": "[]",
                "config": json.dumps(page_bg_config),
                "visualContainers": p2_visuals,
            }
        )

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
                    "items": [{"name": theme_filename, "path": theme_filename, "type": 202}],
                    "name": "RegisteredResources",
                    "type": 1,
                }
            },
        ],
        "sections": sections,
    }

    (rep_dir / "report.json").write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
    return pages_summary, visuals_summary


def _write_pbir_report(
    rep_dir: Path,
    safe_project: str,
    safe_table: str,
    roles: dict[str, Any],
    measures: list[dict[str, str]],
) -> tuple[list[str], list[str]]:
    """Write optional modern PBIR folder format (--format pbir)."""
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
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
                "version": "1.0.0",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (rep_def / "report.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/1.0.0/schema.json",
                "themeCollection": {
                    "baseTheme": {"name": "CY24SU06", "reportVersionAtImport": "5.55", "type": "SharedResources"}
                },
                "resourcePackages": [
                    {
                        "name": "SharedResources",
                        "type": "SharedResources",
                        "items": [{"name": "CY24SU06", "path": "BaseThemes/CY24SU06.json", "type": "BaseTheme"}],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (rep_def / "pages" / "pages.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
                "pageOrder": [page_id],
                "activePageName": page_id,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (page_dir / "page.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.0.0/schema.json",
                "name": page_id,
                "displayName": "Executive Overview",
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    has_date = roles["primary_date"] is not None
    primary_kpi = measures[0]["name"]
    visuals_summary: list[str] = []

    card_measures = measures[:4]
    for idx, m in enumerate(card_measures):
        vid = f"kpi_card_{idx + 1}"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / "visual.json").write_text(
            json.dumps(_pbir_visual_card(vid, 20 + idx * 310, 20, 290, 130, idx, safe_table, m["name"]), indent=2),
            encoding="utf-8",
        )
        visuals_summary.append(f"card:{m['name']}")

    z_idx = len(card_measures)
    if has_date:
        vid = "trend_area_chart"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / "visual.json").write_text(
            json.dumps(_pbir_visual_chart(vid, "areaChart", 20, 170, 610, 340, z_idx, "DimDate", "YearMonth", safe_table, primary_kpi), indent=2),
            encoding="utf-8",
        )
        visuals_summary.append(f"areaChart:DimDate.YearMonth x {primary_kpi}")
        z_idx += 1

    if roles["categorical_cols"]:
        top_cat = roles["categorical_cols"][0]
        vid = "category_bar_chart"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / "visual.json").write_text(
            json.dumps(_pbir_visual_chart(vid, "clusteredBarChart", 650 if has_date else 20, 170, 610 if has_date else 1240, 340, z_idx, safe_table, top_cat, safe_table, primary_kpi), indent=2),
            encoding="utf-8",
        )
        visuals_summary.append(f"clusteredBarChart:{top_cat} x {primary_kpi}")
        z_idx += 1

        slicer_col = roles["categorical_cols"][1] if len(roles["categorical_cols"]) > 1 else top_cat
        vid = "filter_slicer"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / "visual.json").write_text(
            json.dumps(_pbir_visual_slicer(vid, 20, 530, 1240, 165, z_idx, safe_table, slicer_col), indent=2),
            encoding="utf-8",
        )
        visuals_summary.append(f"slicer:{slicer_col}")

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
    report_format: str = "legacy",
) -> dict[str, Any]:
    """Generate a polished Power BI Desktop Project (.pbip + TMDL + PBIR-Legacy/PBIR) from a cleaned CSV."""
    src = Path(csv_path)
    if not src.exists():
        return {"error": f"CSV file not found: {csv_path}"}

    df = pd.read_csv(src, nrows=5000)
    if df.empty or len(df.columns) == 0:
        return {"error": f"CSV file has no columns or rows: {csv_path}"}

    palette_key = palette.lower().strip()
    if palette_key not in PALETTES:
        palette_key = "corporate"
    palette_cfg = PALETTES[palette_key]

    fmt = report_format.lower().strip()
    if fmt not in {"legacy", "pbir"}:
        fmt = "legacy"

    safe_project = _safe_identifier(project_name)
    safe_table = _safe_identifier(table_name)
    display_title = title.strip() or (
        f"{company.strip()} — Executive Analytics Dashboard"
        if company.strip()
        else f"{_human_label(safe_project)}"
    )

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    roles = _detect_schema_roles(df)
    measures = _build_measures(safe_table, roles["additive_cols"], roles["rate_or_score_cols"])
    has_date = roles["primary_date"] is not None

    # 1. Root .pbip pointer
    pbip_file = out_root / f"{safe_project}.pbip"
    pbip_payload = {
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{safe_project}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    }
    pbip_file.write_text(json.dumps(pbip_payload, indent=2), encoding="utf-8")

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

    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f'\tannotation PBI_QueryOrder = ["{safe_table}"]',
        "",
        f"ref table {_tmdl_quote(safe_table)}",
    ]
    if has_date:
        model_lines.append("ref table DimDate")
    model_lines.append("ref cultureInfo en-US")
    model_lines.append("")
    (sm_def / "model.tmdl").write_text("\n".join(model_lines), encoding="utf-8")
    (sm_cultures / "en-US.tmdl").write_text("cultureInfo en-US\n", encoding="utf-8")

    (sm_tables / f"{safe_table}.tmdl").write_text(
        _render_fact_tmdl(safe_table, df, src, roles["date_cols"], measures),
        encoding="utf-8",
    )

    if has_date:
        date_col = roles["primary_date"]
        (sm_tables / "DimDate.tmdl").write_text(_render_dim_date_tmdl(safe_table, date_col), encoding="utf-8")
        rel_tmdl = "\n".join(
            [
                f"relationship {_new_guid()}",
                f"\tfromColumn: {_tmdl_quote(safe_table)}.{_tmdl_quote(date_col)}",
                "\ttoColumn: DimDate.Date",
                "\tcrossFilteringBehavior: oneDirection",
                "",
            ]
        )
        (sm_def / "relationships.tmdl").write_text(rel_tmdl, encoding="utf-8")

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

    if fmt == "legacy":
        pages_created, visuals_created = _write_legacy_report(
            rep_dir=rep_dir,
            safe_project=safe_project,
            safe_table=safe_table,
            title=display_title,
            subtitle=subtitle,
            palette_name=palette_key,
            palette=palette_cfg,
            roles=roles,
            measures=measures,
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
        f"1. Double-click **`{safe_project}.pbip`** to open directly in **Power BI Desktop** (no preview toggles required for default `legacy` format!).\n"
        f"2. Click **Refresh** on the Home ribbon to load `{src.name}` into the semantic model.\n"
        f"3. Explore both pages (**{'**, **'.join(pages_created)}**) with the custom `{palette_key}` executive theme.\n"
        f"4. *(Optional)* Use **File → Save As** to export a single-file `.pbix` for sharing.\n",
        encoding="utf-8",
    )

    return {
        "status": "success",
        "format": fmt,
        "palette": palette_key,
        "title": display_title,
        "pbip_file": str(pbip_file.resolve()),
        "semantic_model_dir": str(sm_dir.resolve()),
        "report_dir": str(rep_dir.resolve()),
        "guide_file": str(guide_path.resolve()),
        "tables": [safe_table, "DimDate"] if has_date else [safe_table],
        "measures": [m["name"] for m in measures],
        "pages": pages_created,
        "visuals": visuals_created,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a polished Power BI Desktop Project (.pbip) from a cleaned CSV."
    )
    parser.add_argument("--csv", required=True, help="Path to the cleaned CSV dataset")
    parser.add_argument("--output", default="analysis/powerbi", help="Output folder for the .pbip project")
    parser.add_argument("--name", default="Executive_Dashboard", help="Power BI project display name")
    parser.add_argument("--table", default="FactData", help="Fact table name inside the semantic model")
    parser.add_argument("--company", default="", help="Company or brand name for the executive header banner")
    parser.add_argument("--title", default="", help="Custom dashboard header title (overrides company default)")
    parser.add_argument(
        "--subtitle",
        default="Commercial Performance, Category Mix & Trend Intelligence",
        help="Subtitle displayed beneath the header title",
    )
    parser.add_argument(
        "--palette",
        choices=sorted(PALETTES.keys()),
        default="corporate",
        help="Executive color palette matching the company/domain",
    )
    parser.add_argument(
        "--format",
        dest="report_format",
        choices=["legacy", "pbir"],
        default="legacy",
        help="Report format: 'legacy' (default, zero preview flags) or 'pbir'",
    )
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
        report_format=args.report_format,
    )
    if "error" in result:
        print(f"[ERROR] {result['error']}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
