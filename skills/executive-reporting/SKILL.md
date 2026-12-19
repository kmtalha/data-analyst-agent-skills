---
name: executive-reporting
description: Business Insights skill that produces Dual Output — a zero-code Executive Report for management/clients and a structured Technical Pack index for dev/BI teams.
---

# Business Insights & Dual Output Agent

Translate technical findings into clear, decision-ready business communication.

## Dual Output Deliverables
1. **Executive Pack (`./analysis/EXECUTIVE_REPORT.md`):**
   - **Zero Code:** No Python, SQL, or DAX snippets.
   - Structure:
     1. **Executive Summary & Headline KPIs** (exact numbers from `03_eda_summary.json`).
     2. **Key Findings & Root Causes** (linked to `./analysis/charts/`).
     3. **Data Limitations & Caveats** (from `02_clean_log.json`).
     4. **3 to 5 Concrete, Data-Backed Business Recommendations** (action, owner, expected impact).
2. **Technical Pack Index (`./technical_pack/README.md`):**
   - List all reproducible scripts (`clean_data.py`, `eda_analysis.py`, SQL/DAX/Excel files) with exact run commands so developers or BI engineers can reproduce the entire pipeline.

## Handoff
Pass control to `analysis-auditor` for independent verification.
