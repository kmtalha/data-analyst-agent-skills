"""
Self-contained Power BI Project (.pbip + TMDL + PBIR) Generator.
Bundled directly inside skills/viz-bi-excel/scripts/ so 1-line `npx skills add` works standalone.

Usage:
  python skills/viz-bi-excel/scripts/generate_pbip.py --csv analysis/cleaned_data.csv --output analysis/powerbi --name Executive_Dashboard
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


def _new_guid() -> str:
    return str(uuid.uuid4())


def _safe_identifier(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_")
    return cleaned or "Dashboard"


def _tmdl_quote(name: str) -> str:
    """Quote a TMDL identifier with single quotes if it contains spaces or special characters."""
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        return name
    escaped = name.replace("'", "''")
    return f"'{escaped}'"


def _m_escape(text: str) -> str:
    return text.replace('"', '""')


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


def _detect_schema_roles(df: pd.DataFrame) -> dict[str, Any]:
    date_cols = _infer_date_columns(df)
    primary_date = date_cols[0] if date_cols else None

    numeric_cols: list[str] = []
    categorical_cols: list[str] = []

    for col in df.columns:
        col_str = str(col)
        if col_str in date_cols:
            continue
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            continue
        if pd.api.types.is_numeric_dtype(series):
            if re.search(r"(^id$|_id$|zip|postal|code$)", col_str, re.IGNORECASE):
                continue
            numeric_cols.append(col_str)
        else:
            nunique = int(series.nunique(dropna=True))
            sample_vals = series.dropna().astype(str).head(10)
            is_masked = len(sample_vals) > 0 and sample_vals.str.startswith("MASKED_").mean() > 0.5
            is_id = bool(re.search(r"(^id$|_id$|email|phone|name$)", col_str, re.IGNORECASE))
            if not is_masked and not is_id and 2 <= nunique <= 50:
                categorical_cols.append(col_str)

    kpi_priority = re.compile(
        r"(net_revenue|revenue|sales|payment|gross_amount|amount|price|profit|margin|cogs|cost|freight|qty|quantity|score)",
        re.IGNORECASE,
    )
    numeric_cols.sort(key=lambda c: (0 if kpi_priority.search(c) else 1, c.lower()))

    cat_priority = re.compile(
        r"(region|state|city|category|segment|channel|status|payment_type|country|department|product)",
        re.IGNORECASE,
    )
    categorical_cols.sort(key=lambda c: (0 if cat_priority.search(c) else 1, c.lower()))

    return {
        "date_cols": date_cols,
        "primary_date": primary_date,
        "numeric_cols": numeric_cols,
        "categorical_cols": categorical_cols,
    }


def _pandas_to_tmdl_and_m(series: pd.Series, is_date: bool) -> tuple[str, str, str | None, str]:
    """Return (tmdl_dataType, m_type, formatString, summarizeBy)."""
    if is_date:
        return "dateTime", "type datetime", "Short Date", "none"
    if pd.api.types.is_bool_dtype(series):
        return "boolean", "type logical", None, "none"
    if pd.api.types.is_integer_dtype(series):
        return "int64", "Int64.Type", "#,0", "sum"
    if pd.api.types.is_float_dtype(series):
        return "double", "type number", "#,0.00", "sum"
    return "string", "type text", None, "none"


def _build_measures(table_name: str, numeric_cols: list[str]) -> list[dict[str, str]]:
    tq = _tmdl_quote(table_name)
    measures: list[dict[str, str]] = [
        {
            "name": "Total Records",
            "expression": f"COUNTROWS({tq})",
            "format": "#,0",
        }
    ]

    primary_metric = numeric_cols[0] if numeric_cols else None
    secondary_metric = numeric_cols[1] if len(numeric_cols) > 1 else None

    for col in numeric_cols[:3]:
        label = col.replace("_", " ").title()
        measures.append(
            {
                "name": f"Total {label}",
                "expression": f"SUM({tq}[{col}])",
                "format": "#,0.00",
            }
        )

    if primary_metric:
        label = primary_metric.replace("_", " ").title()
        measures.append(
            {
                "name": f"Avg {label}",
                "expression": f"AVERAGE({tq}[{primary_metric}])",
                "format": "#,0.00",
            }
        )

    rev_col = next((c for c in numeric_cols if re.search(r"(net_revenue|revenue|sales|gross_amount|payment)", c, re.I)), None)
    cost_col = next((c for c in numeric_cols if re.search(r"(cogs|cost|freight)", c, re.I) and c != rev_col), None)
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
    elif primary_metric and secondary_metric:
        p_label = primary_metric.replace("_", " ").title()
        s_label = secondary_metric.replace("_", " ").title()
        measures.append(
            {
                "name": f"{s_label} to {p_label} Ratio",
                "expression": f"DIVIDE(SUM({tq}[{secondary_metric}]), SUM({tq}[{primary_metric}]), 0)",
                "format": "0.0%",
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
            "\tcolumn YearMonth",
            "\t\tdataType: string",
            f"\t\tlineageTag: {_new_guid()}",
            "\t\tsummarizeBy: none",
            "\t\tisNameInferred",
            "\t\tsourceColumn: [YearMonth]",
            "\t\tsortByColumn: MonthNumber",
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
            '\t\t\t\t\t"YearMonth", FORMAT([Date], "YYYY-MM")',
            "\t\t\t\t)",
            "",
        ]
    )


def _visual_card(name: str, x: int, y: int, width: int, height: int, z: int, entity: str, measure_name: str) -> dict[str, Any]:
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


def _visual_bar_or_line(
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
                                "nativeQueryRef": cat_col,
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


def _visual_slicer(name: str, x: int, y: int, width: int, height: int, z: int, entity: str, col: str) -> dict[str, Any]:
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
                                "nativeQueryRef": col,
                                "active": True,
                            }
                        ]
                    }
                }
            },
        },
    }


def generate_pbip_project(
    csv_path: str,
    output_dir: str,
    project_name: str = "Executive_Dashboard",
    table_name: str = "FactData",
) -> dict[str, Any]:
    """Generate a complete Power BI Desktop Project (.pbip + TMDL + PBIR) from a cleaned CSV."""
    src = Path(csv_path)
    if not src.exists():
        return {"error": f"CSV file not found: {csv_path}"}

    df = pd.read_csv(src, nrows=5000)
    if df.empty or len(df.columns) == 0:
        return {"error": f"CSV file has no columns or rows: {csv_path}"}

    safe_project = _safe_identifier(project_name)
    safe_table = _safe_identifier(table_name)
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    roles = _detect_schema_roles(df)
    measures = _build_measures(safe_table, roles["numeric_cols"])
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

    # 3. Report (PBIR)
    rep_dir = out_root / f"{safe_project}.Report"
    rep_def = rep_dir / "definition"
    page_id = "ExecutiveOverview"
    page_dir = rep_def / "pages" / page_id
    visuals_dir = page_dir / "visuals"
    visuals_dir.mkdir(parents=True, exist_ok=True)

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
                    "baseTheme": {
                        "name": "CY24SU06",
                        "reportVersionAtImport": "5.55",
                        "type": "SharedResources",
                    }
                },
                "resourcePackages": [
                    {
                        "name": "SharedResources",
                        "type": "SharedResources",
                        "items": [
                            {
                                "name": "CY24SU06",
                                "path": "BaseThemes/CY24SU06.json",
                                "type": "BaseTheme",
                            }
                        ],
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

    visuals_created: list[str] = []
    primary_kpi = measures[1]["name"] if len(measures) > 1 else measures[0]["name"]

    card_measures = measures[:4]
    card_w = 290
    gap = 20
    for idx, m in enumerate(card_measures):
        vid = f"kpi_card_{idx + 1}"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        payload = _visual_card(
            name=vid,
            x=20 + idx * (card_w + gap),
            y=20,
            width=card_w,
            height=130,
            z=idx,
            entity=safe_table,
            measure_name=m["name"],
        )
        (vdir / "visual.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        visuals_created.append(f"card:{m['name']}")

    z_idx = len(card_measures)

    if has_date:
        vid = "trend_line_chart"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        payload = _visual_bar_or_line(
            name=vid,
            visual_type="lineChart",
            x=20,
            y=170,
            width=610,
            height=340,
            z=z_idx,
            cat_entity="DimDate",
            cat_col="YearMonth",
            meas_entity=safe_table,
            measure_name=primary_kpi,
        )
        (vdir / "visual.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        visuals_created.append(f"lineChart:DimDate.YearMonth x {primary_kpi}")
        z_idx += 1

    if roles["categorical_cols"]:
        top_cat = roles["categorical_cols"][0]
        vid = "category_bar_chart"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        bar_x = 650 if has_date else 20
        bar_w = 610 if has_date else 880
        payload = _visual_bar_or_line(
            name=vid,
            visual_type="clusteredBarChart",
            x=bar_x,
            y=170,
            width=bar_w,
            height=340,
            z=z_idx,
            cat_entity=safe_table,
            cat_col=top_cat,
            meas_entity=safe_table,
            measure_name=primary_kpi,
        )
        (vdir / "visual.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        visuals_created.append(f"clusteredBarChart:{top_cat} x {primary_kpi}")
        z_idx += 1

        slicer_col = roles["categorical_cols"][1] if len(roles["categorical_cols"]) > 1 else top_cat
        vid = "filter_slicer"
        vdir = visuals_dir / vid
        vdir.mkdir(parents=True, exist_ok=True)
        payload = _visual_slicer(
            name=vid,
            x=20,
            y=530,
            width=1240,
            height=165,
            z=z_idx,
            entity=safe_table,
            col=slicer_col,
        )
        (vdir / "visual.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        visuals_created.append(f"slicer:{slicer_col}")

    guide_path = out_root / "HOW_TO_OPEN_IN_POWER_BI.md"
    guide_path.write_text(
        f"# How to Open `{safe_project}.pbip` in Power BI Desktop\n\n"
        f"1. Open **Power BI Desktop** (2024 or newer).\n"
        f"2. *(First time only on older builds)* Go to **File → Options and settings → Options → Preview features** and enable:\n"
        f"   - **Power BI project (.pbip) save option**\n"
        f"   - **Store semantic model using TMDL format**\n"
        f"   - **Store reports using enhanced metadata format (PBIR)**\n"
        f"   Then restart Power BI Desktop.\n"
        f"3. Double-click **`{safe_project}.pbip`** (or use **File → Open report → Browse** and select `{safe_project}.pbip`).\n"
        f"4. Click **Refresh** on the Home ribbon to load `{src.name}` into the semantic model.\n"
        f"5. *(Optional)* Use **File → Save As** to export a single-file `.pbix` for sharing.\n",
        encoding="utf-8",
    )

    return {
        "status": "success",
        "pbip_file": str(pbip_file.resolve()),
        "semantic_model_dir": str(sm_dir.resolve()),
        "report_dir": str(rep_dir.resolve()),
        "guide_file": str(guide_path.resolve()),
        "tables": [safe_table, "DimDate"] if has_date else [safe_table],
        "measures": [m["name"] for m in measures],
        "visuals": visuals_created,
    }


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
