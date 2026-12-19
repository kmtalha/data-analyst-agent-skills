# Data Analyst Agent Skills — Complete Skills Catalog & Quick-Start Guide

This catalog documents all **6 modular agent skills**, their reference contracts, and the **4 local MCP tools** included in `kmtalha/data-analyst-agent-skills`.

---

## Quick Install

```bash
# 1-Line Skills Install (Antigravity, Claude Code, Cursor, Copilot)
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
  - Auto-detects English, Bangla, or Banglish (keeps code/SQL in English, responds in the user's language).
  - Routes targeted single-metric queries to **Fast Mode** and complex projects to **Full Mode**.
  - Profiles datasets into `./analysis/state/01_schema.json` and asks 3–4 targeted scoping questions (**HITL Gate 1**).

---

## 2. Core Pipeline Skills

### `data-prep-etl`
- **File:** [`skills/data-prep-etl/SKILL.md`](skills/data-prep-etl/SKILL.md)
- **References:** [`skills/data-prep-etl/references/metrics.yaml`](skills/data-prep-etl/references/metrics.yaml)
- **Trigger When:** Raw CSV, Parquet, JSON, or Excel datasets need PII protection, cleaning, deduplication, or KPI feature engineering.
- **Outputs:** `./analysis/cleaned_data.csv`, `./technical_pack/clean_data.py`, `./analysis/state/02_clean_log.json`.
- **Guardrail:** **HITL Gate 2** pauses for approval if cleaning drops >5% of rows or removes major outliers.

### `eda-stats-modeling`
- **File:** [`skills/eda-stats-modeling/SKILL.md`](skills/eda-stats-modeling/SKILL.md)
- **Trigger When:** Running Descriptive, Diagnostic, Inferential (A/B test, T-test, Chi-square, ANOVA), or Predictive (Forecasting/Regression) analytics.
- **Outputs:** `./technical_pack/eda_analysis.py`, `./analysis/state/03_eda_summary.json`.
- **Guardrail:** **Zero LLM Math** — all metrics and ratios must be computed in Python and persisted to JSON.

### `viz-bi-excel`
- **File:** [`skills/viz-bi-excel/SKILL.md`](skills/viz-bi-excel/SKILL.md)
- **References:** [`skills/viz-bi-excel/references/sql_dax_rules.md`](skills/viz-bi-excel/references/sql_dax_rules.md)
- **Trigger When:** Creating high-DPI charts, multi-tab formula-driven Excel workbooks, read-only SQL scripts, or Power BI Star Schema + DAX + Power Query (M) + Mobile Layouts.
- **Outputs:** `./analysis/charts/*.png`, `./technical_pack/` deliverables.
- **Guardrail:** **HITL Gate 3** asks approval before overwriting existing `.xlsx` files or pushing Power BI model changes.

### `executive-reporting`
- **File:** [`skills/executive-reporting/SKILL.md`](skills/executive-reporting/SKILL.md)
- **Trigger When:** Turning verified technical results into stakeholder-ready reports.
- **Outputs:**
  - `./analysis/EXECUTIVE_REPORT.md` (zero-code management pack with 3–5 concrete recommendations)
  - `./technical_pack/README.md` (reproducible developer & BI handoff index)

### `analysis-auditor`
- **File:** [`skills/analysis-auditor/SKILL.md`](skills/analysis-auditor/SKILL.md)
- **Tests:** [`skills/analysis-auditor/tests/golden_eval.md`](skills/analysis-auditor/tests/golden_eval.md)
- **Trigger When:** Final pre-delivery QA gate on any Full Mode analysis.
- **Outputs:** `./analysis/state/04_audit_status.json`, `./analysis/AUDIT_LOG.md`.
- **Guardrail:** Runs `scripts/audit_report.py` for sign/rounding-aware numeric checks + PII leak scanning, enforcing a **Circuit Breaker (max 2 retries)**.

---

## 3. Local MCP Tools (`mcp-server/analyst_mcp.py`)

| Tool | Engine | What It Does |
|---|---|---|
| `profile_dataset` | DuckDB `SUMMARIZE` / Pandas Excel | Single-pass profiling of CSV, Parquet, JSON, and multi-sheet `.xlsx`/`.xls` files |
| `mask_pii_csv` | Pandas + Salted SHA-256 | Preserves leading zeros, auto-detects & hashes PII columns, blocks in-place overwrites |
| `run_readonly_sql` | DuckDB (Strict Allowlist) | Executes single-statement read-only SQL while blocking mutations, file writes & injections |
| `audit_report_numbers` | Pure Python Stdlib | Verifies numbers (sign & rounding aware) against `03_eda_summary.json` and scans for PII leaks |
| `generate_powerbi_project` | TMDL + PBIR Generator | Builds a real double-clickable Power BI Desktop Project (`.pbip`) with M query, `DimDate`, DAX & visuals |
