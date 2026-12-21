# Data Analyst Agent Skills — Complete Skills Catalog & Quick-Start Guide

This catalog documents all **6 modular agent skills**, their bundled standalone scripts & reference contracts, and all **5 local MCP tools** included in `kmtalha/data-analyst-agent-skills`.

---

## Quick Install

```bash
# 1-Line Skills Install — Everything Included (Antigravity, Claude Code, Cursor, Copilot)
npx skills add kmtalha/data-analyst-agent-skills -y
```

```powershell
# Full 1-Line Windows Install (Skills + Local DuckDB/Excel MCP Server)
irm https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.ps1 | iex
```

```bash
# Full 1-Line macOS / Linux Install (Skills + Local DuckDB/Excel MCP Server)
curl -fsSL https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.sh | bash
```

---

## 1. Router Layer

### `analyst-router`
- **File:** [`skills/analyst-router/SKILL.md`](skills/analyst-router/SKILL.md)
- **References:** [`skills/analyst-router/references/state_schemas.md`](skills/analyst-router/references/state_schemas.md)
- **Trigger When:** Starting any data analysis request (quick lookup or full project).
- **Capabilities:**
  - Auto-detects English, Bangla, or Banglish for chat & walkthroughs while defaulting `EXECUTIVE_REPORT.md` & GitHub `README.md` to English.
  - Routes targeted single-metric queries to **Fast Mode** and complex projects to **Full Mode**.
  - Profiles datasets into `./analysis/state/01_schema.json` and asks 3–4 targeted scoping questions (**HITL Gate 1**).

---

## 2. Core Pipeline Skills

### `data-prep-etl`
- **File:** [`skills/data-prep-etl/SKILL.md`](skills/data-prep-etl/SKILL.md)
- **Bundled Script:** [`skills/data-prep-etl/scripts/data_tools.py`](skills/data-prep-etl/scripts/data_tools.py)
- **References:** [`skills/data-prep-etl/references/metrics.yaml`](skills/data-prep-etl/references/metrics.yaml)
- **Trigger When:** Raw CSV, Parquet, JSON, or Excel datasets need PII protection, cleaning, deduplication, or KPI feature engineering.
- **Outputs:** `./analysis/cleaned_data.csv`, `./technical_pack/clean_data.py`, `./analysis/state/02_clean_log.json`.
- **Guardrail:** **HITL Gate 2** pauses for approval if cleaning drops >5% of rows or removes major outliers.

### `eda-stats-modeling`
- **File:** [`skills/eda-stats-modeling/SKILL.md`](skills/eda-stats-modeling/SKILL.md)
- **References:** [`skills/eda-stats-modeling/references/stats_rigor_checklist.md`](skills/eda-stats-modeling/references/stats_rigor_checklist.md)
- **Trigger When:** Running statistician-grade Descriptive, Diagnostic, Inferential (non-parametric, 95% CIs, HC3 multivariate confounding, VIF, right-censoring), or Predictive (temporal split, baseline comparison, PR-curve threshold tuning, permutation importance) analytics.
- **Outputs:** Modular `./technical_pack/eda_analysis.py`, `./tests/test_pipeline.py`, `./analysis/state/03_eda_summary.json`.
- **Guardrail:** **Zero LLM Math** + explicit pre-event vs. post-event feature-timing framing.

### `viz-bi-excel`
- **File:** [`skills/viz-bi-excel/SKILL.md`](skills/viz-bi-excel/SKILL.md)
- **Bundled Scripts:** [`skills/viz-bi-excel/scripts/generate_pbip.py`](skills/viz-bi-excel/scripts/generate_pbip.py), [`skills/viz-bi-excel/scripts/canvas_designer.py`](skills/viz-bi-excel/scripts/canvas_designer.py)
- **References:** [`skills/viz-bi-excel/references/visual_design_guide.md`](skills/viz-bi-excel/references/visual_design_guide.md), [`skills/viz-bi-excel/references/sql_dax_rules.md`](skills/viz-bi-excel/references/sql_dax_rules.md)
- **Trigger When:** Creating editorial `dpi=300` charts, formula-driven Excel workbooks, read-only SQL scripts, or SaaS-grade Power BI Desktop `.pbip` projects (2x Retina PNG wallpaper + portable `DataFolderPath` parameter + `--spec` blueprints + clickable sidebar nav).
- **Outputs:** `./analysis/charts/*.png`, `./analysis/powerbi/*.pbip`, `./technical_pack/` deliverables.
- **Guardrail:** Never substitutes `.html` when Power BI is requested; **HITL Gate 3** asks approval before overwriting existing files.

### `executive-reporting`
- **File:** [`skills/executive-reporting/SKILL.md`](skills/executive-reporting/SKILL.md)
- **Trigger When:** Turning verified technical results into stakeholder-ready reports and GitHub portfolio packages.
- **Outputs:**
  - `./analysis/EXECUTIVE_REPORT.md` (zero-code English-default management pack + optional `EXECUTIVE_REPORT_BN.md`)
  - `./technical_pack/README.md` (reproducible developer & BI handoff index)

### `analysis-auditor`
- **File:** [`skills/analysis-auditor/SKILL.md`](skills/analysis-auditor/SKILL.md)
- **Bundled Script:** [`skills/analysis-auditor/scripts/audit_report.py`](skills/analysis-auditor/scripts/audit_report.py)
- **Tests:** [`skills/analysis-auditor/tests/golden_eval.md`](skills/analysis-auditor/tests/golden_eval.md)
- **Trigger When:** Final pre-delivery QA gate on any Full Mode analysis.
- **Outputs:** `./analysis/state/04_audit_status.json`, `./analysis/AUDIT_LOG.md`.
- **Guardrail:** Verifies report numbers, PII leaks, chart-script reproducibility, README chart counts, and portable Power BI paths with a **Circuit Breaker (max 2 retries)**.

---

## 3. Local MCP Tools (`mcp-server/analyst_mcp.py`)

| Tool | Engine | What It Does |
|---|---|---|
| `profile_dataset` | DuckDB `SUMMARIZE` / Pandas Excel | Single-pass profiling of CSV, Parquet, JSON, and multi-sheet `.xlsx`/`.xls` files |
| `mask_pii_csv` | Pandas + Salted SHA-256 | Preserves leading zeros, auto-detects & hashes PII columns, blocks in-place overwrites |
| `run_readonly_sql` | DuckDB (Strict Allowlist) | Executes single-statement read-only SQL while blocking mutations, file writes & injections |
| `audit_report_numbers` | Pure Python Stdlib | Verifies numbers, scans for PII leaks, and audits chart scripts, README counts & Power BI paths |
| `generate_powerbi_project` | TMDL + PBIR-Legacy + Pillow | Builds a portable SaaS Power BI `.pbip` with `DataFolderPath` parameter, 2x Retina PNG wallpaper, `DimDate`, DAX & Combo/Scatter/Treemap/Matrix visuals |
