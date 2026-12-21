"""
Automated test suite for data-analyst-agent-skills.
Covers SQL guardrails, single-pass DuckDB & Excel profiling, salted PII masking,
tolerance/sign-aware numeric report auditing + PII leak scanning, and SKILL.md validation.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp-server"))

from analyst_core import (  # noqa: E402
    audit_artifacts,
    audit_report,
    mask_pii_csv_file,
    profile_dataset_file,
    scan_pii_leaks,
    validate_readonly_sql,
)

SAMPLE_CSV = ROOT / "sample_data" / "sample_sales.csv"


class TestReadOnlySqlGuard:
    @pytest.mark.parametrize(
        "query",
        [
            "SELECT COUNT(*) FROM read_csv_auto('sample.csv')",
            "WITH cte AS (SELECT 1 AS a) SELECT * FROM cte;",
            "  /* comment */ SELECT status FROM orders WHERE action = 'DELETE' -- ok",
            "DESCRIBE SELECT * FROM read_csv_auto('sample.csv')",
            "EXPLAIN SELECT 1",
            "SUMMARIZE SELECT 1 AS x",
        ],
    )
    def test_allows_valid_readonly_queries(self, query: str) -> None:
        ok, msg = validate_readonly_sql(query)
        assert ok is True, msg

    @pytest.mark.parametrize(
        "query",
        [
            "",
            "DELETE FROM orders WHERE status = 'Cancelled'",
            "DROP TABLE orders",
            "UPDATE orders SET amount = 0",
            "COPY (SELECT 1) TO 'evil.csv'",
            "ATTACH 'other.db' AS db2",
            "PRAGMA database_list",
            "INSTALL httpfs",
            "SELECT 1; DROP TABLE orders",
            "SELECT 1; COPY (SELECT 1) TO 'x.csv'",
        ],
    )
    def test_blocks_mutating_and_bypass_queries(self, query: str) -> None:
        ok, msg = validate_readonly_sql(query)
        assert ok is False, f"Expected query to be blocked: {query}"
        assert msg.startswith("Blocked:")


class TestProfileDataset:
    def test_profile_sample_csv_and_write_json(self, tmp_path: Path) -> None:
        out_json = tmp_path / "01_schema.json"
        res = profile_dataset_file(str(SAMPLE_CSV), output_json=str(out_json))
        assert "error" not in res
        assert res["row_count"] == 200
        assert res["column_count"] == 14
        assert out_json.exists()
        saved = json.loads(out_json.read_text(encoding="utf-8"))
        assert saved["row_count"] == 200

    def test_profile_csv_with_single_quote_in_filename(self, tmp_path: Path) -> None:
        quoted_csv = tmp_path / "O'Reilly_sales.csv"
        quoted_csv.write_text("id,amount\n1,100.5\n2,200.0\n", encoding="utf-8")
        res = profile_dataset_file(str(quoted_csv))
        assert "error" not in res
        assert res["row_count"] == 2

    def test_profile_excel_workbook_multi_sheet(self, tmp_path: Path) -> None:
        xlsx_path = tmp_path / "sales.xlsx"
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            pd.DataFrame({"region": ["Dhaka", "Sylhet"], "revenue": [1000, 500]}).to_excel(
                writer, sheet_name="Summary", index=False
            )
            pd.DataFrame({"sku": ["A", "B", "C"], "qty": [10, 20, 30]}).to_excel(
                writer, sheet_name="Products", index=False
            )

        res_default = profile_dataset_file(str(xlsx_path))
        assert res_default["engine"] == "pandas_excel"
        assert res_default["sheets"] == ["Summary", "Products"]
        assert res_default["active_sheet"] == "Summary"
        assert res_default["row_count"] == 2

        res_second = profile_dataset_file(str(xlsx_path), sheet_name="Products")
        assert res_second["active_sheet"] == "Products"
        assert res_second["row_count"] == 3

    def test_profile_missing_file(self) -> None:
        res = profile_dataset_file("nonexistent_file.csv")
        assert "error" in res


class TestMaskPiiCsv:
    def test_masks_named_and_unnamed_leading_zero_phone_columns(self, tmp_path: Path) -> None:
        out_csv = tmp_path / "masked_sales.csv"
        res = mask_pii_csv_file(str(SAMPLE_CSV), str(out_csv), salt="test-salt-123")
        assert res["status"] == "success"
        assert res["salt_mode"] == "custom"
        # Named PII columns + unnamed 'alt_contact' containing 018... phone numbers
        for expected_col in ("customer_name", "customer_email", "phone_number", "alt_contact"):
            assert expected_col in res["masked_columns"]

        masked_df = pd.read_csv(out_csv, dtype=str)
        assert masked_df["customer_email"].str.startswith("MASKED_").all()
        assert masked_df["phone_number"].str.startswith("MASKED_").all()
        assert masked_df["alt_contact"].str.startswith("MASKED_").all()
        # Non-PII column remains unmasked
        assert "Dhaka" in set(masked_df["region"])

    def test_refuses_in_place_overwrite_by_default(self, tmp_path: Path) -> None:
        csv_copy = tmp_path / "copy.csv"
        csv_copy.write_text("email,amount\na@b.com,10\n", encoding="utf-8")
        res = mask_pii_csv_file(str(csv_copy), str(csv_copy))
        assert "error" in res


class TestReportAuditorAndPiiScanner:
    def test_passes_with_rounding_abbreviations_dates_and_headings(self, tmp_path: Path) -> None:
        summary = tmp_path / "03_eda_summary.json"
        summary.write_text(
            json.dumps(
                {
                    "dataset_rows": 168,
                    "headline_kpis": {
                        "net_revenue": 1254320.5,
                        "gross_margin_pct": 24.6789,
                        "churn_rate": 0.082,
                        "yoy_delta_pct": -15.23,
                    },
                }
            ),
            encoding="utf-8",
        )
        report = tmp_path / "EXECUTIVE_REPORT.md"
        report.write_text(
            "# 1. Executive Summary (2026-12-19)\n\n"
            "In 2026, across 168 orders, net revenue reached BDT 1.25M (BDT 1,254,320.5) "
            "with a gross margin of 24.7% and churn of 8.2%.\n\n"
            "## 2.1 Risks\n"
            "1. Refund volume shifted by -15.2%.\n"
            "2. See chart [Trend](./analysis/charts/chart_01.png) and `03_eda_summary.json`.\n"
            "3. We recommend 3 to 5 targeted actions.\n",
            encoding="utf-8",
        )
        res = audit_report(str(report), str(summary))
        assert res["status"] == "PASS", res
        assert res["unverified_numbers"] == []
        assert res["pii_leaks"] == []

    def test_catches_flipped_sign_and_wrong_single_digit_pct(self, tmp_path: Path) -> None:
        summary = tmp_path / "03_eda_summary.json"
        summary.write_text(json.dumps({"growth_pct": -15.2, "churn_pct": 3.0}), encoding="utf-8")

        report = tmp_path / "EXECUTIVE_REPORT.md"
        report.write_text(
            "Revenue grew by +15.2% while churn was 8%.\n",
            encoding="utf-8",
        )
        res = audit_report(str(report), str(summary))
        assert res["status"] == "REVIEW_REQUIRED"
        assert "+15.2%" in res["unverified_numbers"]
        assert "8%" in res["unverified_numbers"]

    def test_catches_raw_pii_leak_and_redacts_sample(self, tmp_path: Path) -> None:
        summary = tmp_path / "03_eda_summary.json"
        summary.write_text(json.dumps({"total_orders": 168}), encoding="utf-8")

        report = tmp_path / "EXECUTIVE_REPORT.md"
        report.write_text(
            "Top buyer rahim.uddin@example.com (phone 01712345678) placed 168 orders.\n",
            encoding="utf-8",
        )
        res = audit_report(str(report), str(summary))
        assert res["status"] == "REVIEW_REQUIRED"
        leak_types = {item["type"] for item in res["pii_leaks"]}
        assert "email" in leak_types
        assert "phone" in leak_types
        # Ensure the audit output itself redacts the leaked PII
        serialized = json.dumps(res)
        assert "rahim.uddin@example.com" not in serialized
        assert "01712345678" not in serialized

    def test_cli_audit_report_exit_code(self, tmp_path: Path) -> None:
        summary = tmp_path / "summary.json"
        summary.write_text(json.dumps({"net_revenue": 50000}), encoding="utf-8")
        report = tmp_path / "report.md"
        report.write_text("Net revenue was BDT 50,000.\n", encoding="utf-8")

        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "audit_report.py"), str(report), "--summary", str(summary)],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr

    def test_artifact_auditor_catches_orphan_charts_readme_mismatch_and_hardcoded_pbi_path(self, tmp_path: Path) -> None:
        charts_dir = tmp_path / "images"
        charts_dir.mkdir()
        for fname in ("01_rev.png", "04_repeat.png", "07_rfm.png"):
            (charts_dir / fname).write_bytes(b"PNG")

        script = tmp_path / "generate_charts.py"
        script.write_text("save('01_rev.png')\nsave('04_repeat.png')\n", encoding="utf-8")

        readme = tmp_path / "README.md"
        readme.write_text("Overview with 2 Charts.\n![c1](images/01_rev.png)\n![c7](images/07_rfm.png)\n", encoding="utf-8")

        pbi = tmp_path / "powerbi"
        pbi.mkdir()
        (pbi / "FactOrders.tmdl").write_text(
            'Source = Csv.Document(File.Contents("F:\\personal\\cleaned_data.csv"))',
            encoding="utf-8",
        )

        res = audit_artifacts(
            charts_dir=str(charts_dir),
            charts_script=str(script),
            readme_path=str(readme),
            powerbi_dir=str(pbi),
        )
        assert res["status"] == "REVIEW_REQUIRED"
        assert res["orphan_charts_missing_from_script"] == ["07_rfm.png"]
        assert res["images_missing_from_readme"] == ["04_repeat.png"]
        assert len(res["readme_count_mismatches"]) == 1
        assert len(res["hardcoded_powerbi_paths"]) == 1

    def test_artifact_auditor_passes_on_clean_portable_project(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        charts_dir = tmp_path / "images"
        charts_dir.mkdir()
        (charts_dir / "01_rev.png").write_bytes(b"PNG")
        (charts_dir / "02_cat.png").write_bytes(b"PNG")

        script = tmp_path / "generate_charts.py"
        script.write_text("save('01_rev.png')\nsave('02_cat.png')\n", encoding="utf-8")

        readme = tmp_path / "README.md"
        readme.write_text(
            "Includes 2 Charts.\n"
            "![c1](images/01_rev.png)\n"
            "![c2](images/02_cat.png)\n"
            "![Power BI Overview](images/dashboard_overview.png)\n",
            encoding="utf-8",
        )

        pbi_dir = tmp_path / "powerbi"
        generate_pbip_project(str(SAMPLE_CSV), str(pbi_dir), project_name="Clean_BI")

        res = audit_artifacts(
            charts_dir=str(charts_dir),
            charts_script=str(script),
            readme_path=str(readme),
            powerbi_dir=str(pbi_dir),
        )
        assert res["status"] == "PASS", res
        assert res["hardcoded_powerbi_paths"] == []
        assert res["public_hygiene_flags"] == []

    def test_artifact_auditor_catches_public_hygiene_and_missing_pbi_screenshot(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        (tmp_path / "DEV_WALKTHROUGH.md").write_text("Private study notes\n", encoding="utf-8")
        (tmp_path / "render_dashboard_previews.py").write_text("# fake mockup\n", encoding="utf-8")
        readme = tmp_path / "README.md"
        readme.write_text(
            "# Project\nSee DEV_WALKTHROUGH.md\n## Suggested GitHub Repository Topics\n",
            encoding="utf-8",
        )
        pbi_dir = tmp_path / "powerbi"
        generate_pbip_project(str(SAMPLE_CSV), str(pbi_dir), project_name="Demo_BI")

        res = audit_artifacts(readme_path=str(readme), powerbi_dir=str(pbi_dir))
        assert res["status"] == "REVIEW_REQUIRED"
        flags_joined = " | ".join(res["public_hygiene_flags"])
        assert "DEV_WALKTHROUGH.md" in flags_joined
        assert "Suggested GitHub Repository Topics" in flags_joined
        assert "zero dashboard preview screenshots" in flags_joined
        assert "render_dashboard_previews.py" in flags_joined


class TestPowerBiPbipGenerator:
    def test_generates_branded_legacy_pbip_and_multiyear_dimdate(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        out_dir = tmp_path / "powerbi"
        res = generate_pbip_project(
            csv_path=str(SAMPLE_CSV),
            output_dir=str(out_dir),
            project_name="Sales_Dashboard",
            table_name="FactSales",
            company="Olist",
            subtitle="Revenue, Delivery & Category Intelligence",
            palette="ecommerce",
        )
        assert res["status"] == "success"
        assert res["format"] == "legacy"
        assert res["palette"] == "ecommerce"
        assert "Olist" in res["title"]
        assert res["pages"] == ["Executive Overview", "Portfolio & Breakdown"]
        assert res["wallpapers"] == ["bg_page_0.png", "bg_page_1.png"]

        pbip_file = Path(res["pbip_file"])
        assert pbip_file.exists()
        assert json.loads(pbip_file.read_text(encoding="utf-8"))["artifacts"][0]["report"]["path"] == "Sales_Dashboard.Report"

        # Semantic model TMDL checks (including multi-year YearMonthSort fix!)
        sm = out_dir / "Sales_Dashboard.SemanticModel"
        assert json.loads((sm / "definition.pbism").read_text(encoding="utf-8"))["version"] == "4.0"
        assert (sm / "definition" / "database.tmdl").exists()
        assert (sm / "definition" / "model.tmdl").exists()
        assert (sm / "definition" / "relationships.tmdl").exists()

        dim_date = (sm / "definition" / "tables" / "DimDate.tmdl").read_text(encoding="utf-8")
        assert "YearMonthSort" in dim_date
        assert "YEAR([Date]) * 100 + MONTH([Date])" in dim_date
        assert "\tsortByColumn: YearMonthSort" in dim_date
        assert "sortByColumn: MonthNumber" not in dim_date

        fact_tmdl = (sm / "definition" / "tables" / "FactSales.tmdl").read_text(encoding="utf-8")
        assert "\tpartition FactSales = m" in fact_tmdl
        assert 'Text.TrimEnd(DataFolderPath, {"\\", "/"})' in fact_tmdl
        assert "Csv.Document(File.Contents(FilePath)" in fact_tmdl
        assert "DataFolderPath" in fact_tmdl
        assert "DIVIDE(" in fact_tmdl

        expr_tmdl = (sm / "definition" / "expressions.tmdl").read_text(encoding="utf-8")
        assert "expression DataFolderPath =" in expr_tmdl
        assert "IsParameterQuery=true" in expr_tmdl
        assert str(SAMPLE_CSV.parent) not in expr_tmdl  # Portable by default!

        # PBIR-Legacy report.json + RegisteredResources custom theme & 2x Retina PNG wallpapers
        rep = out_dir / "Sales_Dashboard.Report"
        pbir = json.loads((rep / "definition.pbir").read_text(encoding="utf-8"))
        assert pbir["version"] == "1.0"
        assert pbir["datasetReference"]["byPath"]["path"] == "../Sales_Dashboard.SemanticModel"

        reg = rep / "StaticResources" / "RegisteredResources"
        theme_path = reg / "ExecutiveTheme.json"
        assert theme_path.exists()
        theme_data = json.loads(theme_path.read_text(encoding="utf-8"))
        assert theme_data["dataColors"][0] == "#EA580C"

        from PIL import Image  # noqa: E402

        bg0 = reg / "bg_page_0.png"
        bg1 = reg / "bg_page_1.png"
        assert bg0.exists() and bg1.exists()
        assert Image.open(bg0).size == (2560, 1440)

        report_json = json.loads((rep / "report.json").read_text(encoding="utf-8"))
        assert len(report_json["sections"]) == 2
        p1_bg_cfg = json.loads(report_json["sections"][0]["config"])
        assert p1_bg_cfg["objects"]["background"][0]["properties"]["image"]["image"]["url"]["expr"]["ResourcePackageItem"]["ItemName"] == "bg_page_0.png"

        p1_containers = report_json["sections"][0]["visualContainers"]
        parsed_configs = [json.loads(vc["config"]) for vc in p1_containers]
        # Verify descending sort (Direction: 2) on ranked Top-10 bar chart
        bar_vc = next(vc for vc in p1_containers if json.loads(vc["config"])["singleVisual"]["visualType"] == "clusteredBarChart")
        bar_cfg = json.loads(bar_vc["config"])
        assert bar_cfg["singleVisual"]["prototypeQuery"]["OrderBy"][0]["Direction"] == 2
        assert "TopN" in bar_vc["filters"]
        # Verify clickable sidebar PageNavigation actionButton exists
        nav_btns = [c for c in parsed_configs if c["singleVisual"]["visualType"] == "actionButton"]
        assert len(nav_btns) == 1
        assert nav_btns[0]["singleVisual"]["vcObjects"]["visualLink"][0]["properties"]["type"]["expr"]["Literal"]["Value"] == "'PageNavigation'"
        # Verify Page 2 has scatterChart, treemap/donut, and pivotTable matrix
        p2_types = {json.loads(vc["config"])["singleVisual"]["visualType"] for vc in report_json["sections"][1]["visualContainers"]}
        assert "scatterChart" in p2_types
        assert "pivotTable" in p2_types
        assert (out_dir / "HOW_TO_OPEN_IN_POWER_BI.md").exists()

    def test_kpi_priority_and_cardinality_and_no_fake_margin_from_freight(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        csv_path = tmp_path / "olist_like.csv"
        pd.DataFrame(
            {
                "order_date": ["2017-01-15", "2018-01-20", "2018-06-10", "2018-08-01"],
                "buyer_segment": ["One-Time", "Repeat", "One-Time", "One-Time"],
                "category": ["electronics", "health_beauty", "watches", "furniture"],
                "freight_ratio_pct": [12.5, 8.3, 15.1, 9.0],
                "late_delivery_rate": [0.08, 0.05, 0.11, 0.04],
                "review_score": [4.5, 4.8, 3.9, 4.2],
                "net_revenue": [1200.0, 850.0, 2100.0, 1500.0],
                "freight_value": [120.0, 60.0, 240.0, 130.0],
            }
        ).to_csv(csv_path, index=False)

        out_dir = tmp_path / "pbi_olist"
        res = generate_pbip_project(str(csv_path), str(out_dir), project_name="Olist_BI", table_name="FactOrders")
        assert res["status"] == "success"
        # Tier 0 net_revenue MUST beat alphabetical freight_ratio_pct!
        assert res["measures"][0] == "Total Net Revenue"
        # Freight MUST NOT create a fake Gross Margin % measure!
        assert "Gross Margin %" not in res["measures"]
        assert "Freight % of Revenue" in res["measures"]
        # Main bar chart MUST pick rich 4-value `category`, NOT binary 2-value `buyer_segment`!
        assert any("bar:Top 10 Category" in v for v in res["visuals"])

        fact_tmdl = (out_dir / "Olist_BI.SemanticModel" / "definition" / "tables" / "FactOrders.tmdl").read_text(
            encoding="utf-8"
        )
        assert "SUM(FactOrders[freight_ratio_pct])" not in fact_tmdl
        assert "SUM(FactOrders[late_delivery_rate])" not in fact_tmdl
        assert "SUM(FactOrders[freight_value])" in fact_tmdl
        assert "AVERAGE(FactOrders[review_score])" in fact_tmdl

    def test_custom_dashboard_spec_json_blueprint(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        spec_file = tmp_path / "dashboard_spec.json"
        spec_file.write_text(
            json.dumps(
                {
                    "company": "FinPulse",
                    "title": "FinPulse — Executive Risk & Revenue",
                    "subtitle": "Custom Blueprint Storytelling",
                    "palette": "fintech",
                    "accent_color": "#E11D48",
                    "measures": [
                        {"name": "Net GMV", "expression": "SUM(FactData[gross_amount])", "format": "#,0.00", "icon": "revenue"},
                        {"name": "Order Volume", "expression": "COUNTROWS(FactData)", "format": "#,0", "icon": "orders"},
                    ],
                    "pages": [
                        {
                            "name": "Executive Pulse",
                            "layout": "kpis_2charts_slicer",
                            "visuals": [
                                {"type": "card", "measure": "Net GMV", "icon": "revenue"},
                                {"type": "card", "measure": "Order Volume", "icon": "orders"},
                                {
                                    "type": "combo",
                                    "title": "Monthly GMV & Orders",
                                    "category": "DimDate.YearMonth",
                                    "column_measure": "Net GMV",
                                    "line_measure": "Order Volume",
                                },
                                {
                                    "type": "bar",
                                    "title": "Top 5 Categories",
                                    "category": "category",
                                    "measure": "Net GMV",
                                    "top_n": 5,
                                },
                                {"type": "slicer", "title": "Region", "column": "region"},
                            ],
                        },
                        {
                            "name": "Portfolio Risk",
                            "layout": "2x2",
                            "visuals": [
                                {
                                    "type": "scatter",
                                    "title": "Category GMV vs Volume",
                                    "details": "category",
                                    "x_measure": "Net GMV",
                                    "y_measure": "Order Volume",
                                },
                                {"type": "treemap", "title": "Region Mix", "category": "region", "measure": "Net GMV"},
                                {"type": "column", "title": "GMV by Status", "category": "order_status", "measure": "Net GMV"},
                                {
                                    "type": "matrix",
                                    "title": "Category Scorecard",
                                    "rows": "category",
                                    "measures": ["Net GMV", "Order Volume"],
                                },
                            ],
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )

        out_dir = tmp_path / "spec_pbi"
        res = generate_pbip_project(str(SAMPLE_CSV), str(out_dir), project_name="FinPulse_BI", spec_path=str(spec_file))
        assert res["status"] == "success"
        assert res["pages"] == ["Executive Pulse", "Portfolio Risk"]
        # Curated-only: no noisy boilerplate auto-measures appended when spec defines measures!
        assert res["measures"] == ["Net GMV", "Order Volume"]
        theme = json.loads(
            (out_dir / "FinPulse_BI.Report" / "StaticResources" / "RegisteredResources" / "ExecutiveTheme.json").read_text(
                encoding="utf-8"
            )
        )
        assert theme["tableAccent"] == "#E11D48"
        report_json = json.loads((out_dir / "FinPulse_BI.Report" / "report.json").read_text(encoding="utf-8"))
        p1_types = {json.loads(vc["config"])["singleVisual"]["visualType"] for vc in report_json["sections"][0]["visualContainers"]}
        p2_types = {json.loads(vc["config"])["singleVisual"]["visualType"] for vc in report_json["sections"][1]["visualContainers"]}
        assert "lineClusteredColumnComboChart" in p1_types
        assert {"scatterChart", "treemap", "clusteredColumnChart", "pivotTable"} <= p2_types

    def test_multi_table_star_schema_pbip_and_relationships(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        wh = tmp_path / "warehouse"
        wh.mkdir()
        fact_csv = wh / "fact_billing.csv"
        pd.DataFrame(
            {
                "customer_id": ["C1", "C2", "C1"],
                "plan_id": ["P1", "P2", "P1"],
                "order_date": ["2026-01-10", "2026-02-15", "2026-03-20"],
                "net_revenue": [100.0, 250.0, 120.0],
            }
        ).to_csv(fact_csv, index=False)
        pd.DataFrame({"customer_id": ["C1", "C2"], "region": ["Dhaka", "Sylhet"]}).to_csv(
            wh / "dim_customers.csv", index=False
        )
        pd.DataFrame({"plan_id": ["P1", "P2"], "contract_type": ["Monthly", "Annual"]}).to_csv(
            wh / "dim_subscriptions.csv", index=False
        )

        out_dir = tmp_path / "star_pbi"
        res = generate_pbip_project(
            csv_path=str(fact_csv),
            output_dir=str(out_dir),
            project_name="Star_BI",
            table_name="FactBilling",
            star_schema_dir=str(wh),
        )
        assert res["status"] == "success"
        assert set(res["tables"]) == {"FactBilling", "DimCustomers", "DimSubscriptions", "DimDate"}
        assert "FactBilling.customer_id -> DimCustomers.customer_id" in res["relationships"]
        assert "FactBilling.plan_id -> DimSubscriptions.plan_id" in res["relationships"]

        sm = out_dir / "Star_BI.SemanticModel" / "definition"
        assert (sm / "tables" / "DimCustomers.tmdl").exists()
        assert (sm / "tables" / "DimSubscriptions.tmdl").exists()
        rels = (sm / "relationships.tmdl").read_text(encoding="utf-8")
        assert "toColumn: DimCustomers.customer_id" in rels
        assert "toColumn: DimSubscriptions.plan_id" in rels
        assert "toColumn: DimDate.Date" in rels
        model_tmdl = (sm / "model.tmdl").read_text(encoding="utf-8")
        assert "ref table DimCustomers" in model_tmdl
        assert "ref table DimSubscriptions" in model_tmdl

    def test_optional_pbir_format_flag_works(self, tmp_path: Path) -> None:
        from pbip_builder import generate_pbip_project  # noqa: E402

        out_dir = tmp_path / "powerbi_pbir"
        res = generate_pbip_project(
            csv_path=str(SAMPLE_CSV),
            output_dir=str(out_dir),
            project_name="Modern_PBIR",
            report_format="pbir",
        )
        assert res["status"] == "success"
        assert res["format"] == "pbir"
        rep = out_dir / "Modern_PBIR.Report"
        assert json.loads((rep / "definition.pbir").read_text(encoding="utf-8"))["version"] == "4.0"
        assert (rep / "definition" / "pages" / "ExecutiveOverview" / "page.json").exists()

    def test_cli_generate_pbip_exit_code(self, tmp_path: Path) -> None:
        out_dir = tmp_path / "cli_pbi"
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "generate_pbip.py"),
                "--csv",
                str(SAMPLE_CSV),
                "--output",
                str(out_dir),
                "--name",
                "CLI_Dashboard",
                "--company",
                "Acme Retail",
                "--palette",
                "fintech",
            ],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert (out_dir / "CLI_Dashboard.pbip").exists()
        assert (out_dir / "CLI_Dashboard.Report" / "report.json").exists()


class TestSkillValidation:
    def test_validate_skills_cli_passes(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_skills.py")],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "Validated 6 skills (6 passed, 0 failed)." in proc.stdout

    def test_install_skills_copies_all_six_skills(self, tmp_path: Path) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import setup_mcp  # noqa: E402

        target = tmp_path / "client_skills"
        installed = setup_mcp.install_skills(target)
        assert len(installed) == 6
        assert "analyst-router" in installed
        assert (target / "analyst-router" / "references" / "state_schemas.md").exists()
        assert (target / "data-prep-etl" / "references" / "metrics.yaml").exists()
        assert (target / "data-prep-etl" / "scripts" / "data_tools.py").exists()
        assert (target / "eda-stats-modeling" / "references" / "stats_rigor_checklist.md").exists()
        assert (target / "viz-bi-excel" / "scripts" / "generate_pbip.py").exists()
        assert (target / "viz-bi-excel" / "scripts" / "canvas_designer.py").exists()
        assert (target / "viz-bi-excel" / "references" / "visual_design_guide.md").exists()
        assert (target / "analysis-auditor" / "scripts" / "audit_report.py").exists()

    def test_isolated_npx_skills_bundle_runs_standalone(self, tmp_path: Path) -> None:
        """Simulate `npx skills add` (only skills/ copied, no mcp-server/ or root scripts/)."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import setup_mcp  # noqa: E402

        isolated = tmp_path / "isolated_workspace"
        skills_dir = isolated / ".agents" / "skills"
        setup_mcp.install_skills(skills_dir)

        # 1. Profile + Mask PII via bundled data_tools.py
        data_tools = skills_dir / "data-prep-etl" / "scripts" / "data_tools.py"
        schema_out = isolated / "01_schema.json"
        masked_out = isolated / "masked.csv"
        p1 = subprocess.run(
            [sys.executable, str(data_tools), "profile", str(SAMPLE_CSV), "--output", str(schema_out)],
            cwd=str(isolated),
            capture_output=True,
            text=True,
        )
        assert p1.returncode == 0, p1.stdout + p1.stderr
        assert schema_out.exists()

        p2 = subprocess.run(
            [sys.executable, str(data_tools), "mask-pii", str(SAMPLE_CSV), "--output", str(masked_out)],
            cwd=str(isolated),
            capture_output=True,
            text=True,
        )
        assert p2.returncode == 0, p2.stdout + p2.stderr
        assert masked_out.exists()

        # 2. Generate Power BI .pbip via bundled generate_pbip.py
        pbip_script = skills_dir / "viz-bi-excel" / "scripts" / "generate_pbip.py"
        pbi_out = isolated / "powerbi"
        p3 = subprocess.run(
            [
                sys.executable,
                str(pbip_script),
                "--csv",
                str(masked_out),
                "--output",
                str(pbi_out),
                "--name",
                "Isolated_BI",
            ],
            cwd=str(isolated),
            capture_output=True,
            text=True,
        )
        assert p3.returncode == 0, p3.stdout + p3.stderr
        assert (pbi_out / "Isolated_BI.pbip").exists()

        # 3. Audit report via bundled stdlib audit_report.py
        audit_script = skills_dir / "analysis-auditor" / "scripts" / "audit_report.py"
        summary = isolated / "03_eda_summary.json"
        report = isolated / "EXECUTIVE_REPORT.md"
        summary.write_text(json.dumps({"rows": 200}), encoding="utf-8")
        report.write_text("Total rows analyzed: 200.\n", encoding="utf-8")
        p4 = subprocess.run(
            [sys.executable, str(audit_script), str(report), "--summary", str(summary)],
            cwd=str(isolated),
            capture_output=True,
            text=True,
        )
        assert p4.returncode == 0, p4.stdout + p4.stderr
