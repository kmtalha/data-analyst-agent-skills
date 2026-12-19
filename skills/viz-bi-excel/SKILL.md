---
name: viz-bi-excel
description: Visualization and BI skill for generating high-DPI charts, formatted Excel workbooks, read-only SQL scripts, and Power BI Star Schema, DAX, Power Query (M), and Mobile Layout guides.
---

# Visualization & BI Agent

Transform verified findings from `./analysis/state/03_eda_summary.json` into visual and BI deliverables.

## Workflow
1. **Charts (Always):**
   - Generate clean, high-DPI charts (`matplotlib` / `seaborn` / `plotly`) saved in `./analysis/charts/`.
   - Include clear titles, axis labels, units, and cap categorical axes at 8–10 items (group long tail into `"Other"`).
2. **Conditional Technical Pack (`./technical_pack/`):**
   - **Always include:** Reproducible Python scripts and Read-only SQL queries (following `references/sql_dax_rules.md`).
   - **PySpark:** Generate ONLY when big-data scale is requested.
   - **Excel (`.xlsx`):** When requested, generate a formatted multi-tab workbook with Excel formulas (`SUMIFS`, `AVERAGE`, summary tabs) using `openpyxl`.
   - **Power BI:** When requested, generate Star Schema relationships, Power Query (M) steps, production DAX measures (`DIVIDE`, `VAR ... RETURN`), and a Mobile Layout guide.
3. **[HITL Gate 3 — Live Write Approval]:** Ask user approval **before** overwriting an existing local `.xlsx` file or pushing model changes via a connected Power BI MCP.

## Handoff
Pass control to `executive-reporting`.
