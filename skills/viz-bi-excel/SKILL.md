---
name: viz-bi-excel
description: Visualization and BI skill for generating high-DPI charts, formatted Excel workbooks, read-only SQL scripts, and working Power BI Desktop projects (.pbip + TMDL + PBIR) with Star Schema, DAX, Power Query (M), and Mobile Layout guides.
---

# Visualization & BI Agent

Transform verified findings from `./analysis/state/03_eda_summary.json` into visual and BI deliverables.

## Workflow
1. **Charts (Always):**
   - Generate clean, high-DPI charts (`matplotlib` / `seaborn`) saved in `./analysis/charts/`.
   - Include clear titles, axis labels, units, and cap categorical axes at 8–10 items (group long tail into `"Other"`).
2. **Conditional Technical Pack (`./technical_pack/`):**
   - **Always include:** Reproducible Python scripts and Read-only SQL queries (following `references/sql_dax_rules.md`).
   - **PySpark:** Generate ONLY when big-data scale is requested.
   - **Excel (`.xlsx`):** When requested, generate a formatted multi-tab workbook with live Excel formulas (`SUMIFS`, `AVERAGE`, summary tabs) using `openpyxl`.
   - **Power BI (MANDATORY `.pbip` Deliverable — NEVER substitute `.html`):**
     - When Power BI is requested, **do NOT** replace it with an HTML dashboard.
     - Always generate a polished, double-clickable **Power BI Desktop Project (`.pbip` + TMDL + branded custom theme)** in `./analysis/powerbi/` by running the bundled standalone script:
       `python <this-skill-dir>/scripts/generate_pbip.py --csv ./analysis/cleaned_data.csv --output ./analysis/powerbi --name <ProjectName> --company "<Company>" --subtitle "<Business Goal Subtitle>" --palette <corporate|ecommerce|fintech|healthcare|dark>`
       *(or calling the MCP tool `generate_powerbi_project` if connected)*.
     - **Tailor design to company & domain:** Choose the matching `--palette` (`ecommerce` for retail/marketplace, `fintech` for finance/payments, `healthcare` for medical, `corporate` for B2B/SaaS, `dark` for executive dark-mode) and pass a tailored `--company`, `--title`, and `--subtitle` reflecting the client's business needs. Keep default `--format legacy` so Power BI Desktop opens all pages & styled visuals with zero preview flags enabled.
     - Also save Star Schema notes, Power Query (M) steps, production DAX measures (`DIVIDE`, `VAR ... RETURN`), and a Mobile Layout guide in `./technical_pack/powerbi/`.
     - Only generate an `.html` interactive dashboard if the user explicitly asks for a browser/HTML dashboard.
3. **[HITL Gate 3 — Live Write Approval]:** Ask user approval **before** overwriting an existing local `.xlsx`/`.pbip` file or pushing live model changes via a connected Power BI Modeling MCP.

## Handoff
Pass control to `executive-reporting`.
