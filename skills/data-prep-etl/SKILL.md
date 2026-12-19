---
name: data-prep-etl
description: Data Engineer skill for PII auto-masking, DuckDB/Pandas data quality auditing, reproducible cleaning scripts, feature engineering, and HITL Gate 2 approval.
---

# Data Prep & ETL Agent

Execute deterministic, reproducible data cleaning and PII protection before any analysis begins.

## Workflow
1. **Read Context:** Load `./analysis/state/01_schema.json` and `references/metrics.yaml`.
2. **PII Protection (Mandatory):** Run the bundled script `python <this-skill-dir>/scripts/data_tools.py mask-pii <input.csv> --output ./analysis/masked_data.csv` (or the MCP tool `mask_pii_csv`) on any dataset containing emails, phone numbers, NIDs, SSNs, names, or account numbers **before** printing sample rows.
3. **Quality Audit:** Check missing values, exact/fuzzy duplicates, inconsistent categories, broken date formats, and extreme outliers.
4. **[HITL Gate 2 — Data Modification Approval]:** Pause and ask the user for approval **ONLY IF** cleaning will drop more than **5% of rows** or remove major outliers.
5. **Reproducible Execution:**
   - Write a clean Python script to `./technical_pack/clean_data.py`.
   - Save the cleaned dataset to `./analysis/cleaned_data.csv`.
   - Save exact row counts (before/after), dropped-row reasons, masked columns, and derived columns (e.g., `profit_margin`, `cohort_month`) to `./analysis/state/02_clean_log.json`.

## Handoff
Pass control to `eda-stats-modeling`.
