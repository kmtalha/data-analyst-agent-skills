---
name: executive-reporting
description: Business Insights skill that produces Dual Output — a zero-code Executive Report for management/clients and a structured Technical Pack index for dev/BI teams.
---

# Business Insights & Dual Output Agent

Translate technical findings into clear, decision-ready business communication.

## Dual Output Deliverables
1. **Executive Pack (`./analysis/EXECUTIVE_REPORT.md`):**
   - **Zero Code & English-Default:** No Python, SQL, or DAX snippets. Write in **English by default** so international stakeholders and hiring managers can read it seamlessly (create a separate `./analysis/EXECUTIVE_REPORT_BN.md` if the user also wants a Bangla version).
   - Structure:
     1. **Executive Summary & Headline KPIs** (exact numbers from `03_eda_summary.json`).
     2. **Key Findings & Root Causes** (linked to every chart in `./analysis/charts/` or `./images/`).
     3. **Data Limitations, Feature Timing & Caveats** (from `02_clean_log.json`, including right-censoring and whether any ML model is pre-event predictive vs. post-event diagnostic).
     4. **3 to 5 Concrete, Data-Backed Business Recommendations** (action, owner, expected impact).
2. **Technical Pack Index (`./technical_pack/README.md`) & Portfolio Hygiene:**
   - List all reproducible scripts (`clean_data.py`, `eda_analysis.py`, `generate_charts.py`, `tests/test_pipeline.py`, SQL/DAX/Power BI `.pbip` files) with exact run commands.
   - If generating a public GitHub `README.md`, ensure every image file in `images/` is embedded, all chart counts match the exact file count, `.agents/` / `analysis/state/` / large raw CSVs are excluded via `.gitignore`, and suggest relevant GitHub repository `topics`.

## Handoff
Pass control to `analysis-auditor` for independent verification.
