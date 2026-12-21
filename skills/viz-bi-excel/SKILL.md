---
name: viz-bi-excel
description: Visualization and BI skill for generating editorial high-DPI charts, formatted Excel workbooks, read-only SQL scripts, and SaaS-grade Power BI Desktop projects (.pbip + 2x Retina PNG canvas wallpaper + TMDL + custom DAX blueprints).
---

# Visualization & BI Agent

Transform verified findings from `./analysis/state/03_eda_summary.json` into executive, business-tailored visual and BI deliverables.

## Workflow
1. **Load Design Standards First:** Read `references/visual_design_guide.md` and `references/sql_dax_rules.md`.
2. **Editorial Report Charts (`./analysis/charts/`, Always):**
   - Generate clean, `dpi=300` editorial-style charts (`matplotlib` / `seaborn`) using action titles, spotlight color highlighting (muted gray baseline + brand accent on key insight), direct data labels, no top/right spines, and capped at 8–10 categories (group long tail into `"Other"`).
3. **Conditional Technical Pack (`./technical_pack/`):**
   - **Always include:** Reproducible Python scripts and Read-only SQL queries (following `references/sql_dax_rules.md`).
   - **PySpark:** Generate ONLY when big-data scale is requested.
   - **Excel (`.xlsx`):** When requested, generate a formatted multi-tab workbook with live Excel formulas (`SUMIFS`, `AVERAGE`, summary tabs) using `openpyxl`. Because `openpyxl` does not evaluate formulas, remind the user to open and `Ctrl+S` save in Desktop Excel (or run LibreOffice/Excel recalculation) so cached formula values are populated instead of `None`.
   - **Power BI (MANDATORY `.pbip` Deliverable — NEVER substitute `.html` or fake Python mockups):**
     - When Power BI is requested, **do NOT** replace it with an HTML dashboard, and **NEVER** write a Python script (`render_dashboard_previews.py`) to draw fake Power BI screenshots—always ask the user to capture real screenshots after opening `.pbip` in Power BI Desktop.
     - **Step A (Design Story Blueprint):** Based on `03_eda_summary.json`, Gate 1 goals, and `references/visual_design_guide.md`, write a business-tailored `./analysis/dashboard_spec.json` with:
       - Matching `--palette` (`ecommerce`, `corporate`, `fintech`, `healthcare`, `dark`) or exact client `--header-color`/`--accent-color`.
       - Curated domain-specific DAX `measures` (never `SUM` on `*_pct`/`*_ratio`; never fake `Gross Margin %` from freight).
       - 2–3 narrative pages using the right FT Visual Vocabulary chart mix (`card`, `combo`, `bar` with `top_n`, `scatter`, `treemap`, `donut`, `matrix`, `slicer`).
     - **Step B (Generate Multi-Table SaaS `.pbip` Project):** Run the bundled standalone script (passing `--star-schema-dir <dir>` whenever normalized `dim_*.csv` tables exist so Power BI loads a real multi-table Star Schema with 1-to-Many relationships):
       `python <this-skill-dir>/scripts/generate_pbip.py --csv ./analysis/cleaned_data.csv --star-schema-dir <warehouse_dir> --output ./analysis/powerbi --name <ProjectName> --spec ./analysis/dashboard_spec.json`
       *(or call the MCP tool `generate_powerbi_project` if connected)*.
     - Keep default `--format legacy` and portable `DataFolderPath` parameter so Power BI Desktop opens the 2x Retina PNG SaaS canvas wallpaper, clickable sidebar navigation, and all visuals with **zero preview flags** and **zero hardcoded personal drive paths**.
     - Also save Star Schema notes, Power Query (M) steps, production DAX measures (`DIVIDE`, `VAR ... RETURN`), and a Mobile Layout guide in `./technical_pack/powerbi/`.
     - Only generate an `.html` interactive dashboard if the user explicitly asks for a browser/HTML dashboard.
4. **[HITL Gate 3 — Live Write Approval]:** Ask user approval **before** overwriting an existing local `.xlsx`/`.pbip` file or pushing live model changes via a connected Power BI Modeling MCP.

## Handoff
Pass control to `executive-reporting`.
