# Data Analyst Agent Skills — Multi-Agent Skills Suite & MCP Server (`data-analyst-agent-skills`)

**Data Analyst Agent Skills** is an open-source **Multi-Agent Data Analysis Skills Suite + Local Model Context Protocol (MCP) Server** for Google Antigravity, Claude Code, Cursor, and OpenAI Codex.

It combines a **1 Router + 5 Core Skills + 1 Lean MCP Server** architecture with enterprise guardrails: **Fast/Full Modes**, **3 Human-in-the-Loop (HITL) Gates**, **Semantic Layer (`metrics.yaml`)**, **Blackboard State (`./analysis/state/*.json`)**, **Single-Pass DuckDB & Excel Profiling**, **Salted Automatic PII Masking**, **Zero LLM Math**, **Circuit Breaker (Max 2 Retries)**, **Dual Output (Executive + Technical Pack)**, and an **Executable Audit Log + PII Leak Scanner**.

---

## Quick Setup (1-Command MCP & Skills Setup)

```bash
# Google Antigravity (default) — registers MCP server + installs all 6 skills
python scripts/setup_mcp.py --install-skills

# Claude Desktop, Cursor, or all installed clients
python scripts/setup_mcp.py --client claude --install-skills
python scripts/setup_mcp.py --client cursor --install-skills
python scripts/setup_mcp.py --client all --install-skills
```

---

## Skills Catalog (1 Router + 5 Core Skills)

| Layer | Skill | Purpose |
|---|---|---|
| **Router** | `analyst-router` | Detects English/Bangla/Banglish, switches Fast Mode vs Full Mode, enforces Blackboard State schemas, asks 3–4 smart analyst questions, enforces HITL Gate 1 |
| **Core 1** | `data-prep-etl` | Automatic salted PII masking, DuckDB/Excel schema profiling, reproducible cleaning, Semantic Layer (`metrics.yaml`), HITL Gate 2 |
| **Core 2** | `eda-stats-modeling` | Descriptive, Diagnostic, Inferential (A/B, T-test, Chi-square), and Predictive (Forecasting/Regression) analysis |
| **Core 3** | `viz-bi-excel` | High-DPI charts, formatted Excel (`.xlsx`), Read-only SQL, Power BI Star Schema, DAX, Power Query (M), Mobile Layout, HITL Gate 3 |
| **Core 4** | `executive-reporting` | Dual Output: Zero-code `EXECUTIVE_REPORT.md` for management + `./technical_pack/` for dev/BI teams |
| **Core 5** | `analysis-auditor` | Independent Critic Agent that cross-checks every number & scans for PII leaks via `audit_report.py` (Circuit Breaker: max 2 retries) and writes `AUDIT_LOG.md` |

---

## Local MCP Tools (`mcp-server/analyst_mcp.py`)

- `profile_dataset` — Single-pass schema, row count, null %, distinct count, and summary stats via **DuckDB `SUMMARIZE`** (CSV/Parquet/JSON) + multi-sheet **Excel (`.xlsx`/`.xls`)** support.
- `mask_pii_csv` — Preserves leading zeros, auto-detects and salted SHA-256 hashes PII columns (email, phone, NID, SSN, name, DOB, bank/account numbers), and refuses destructive in-place overwrites by default.
- `run_readonly_sql` — Executes strictly allowlisted, single-statement read-only SQL queries via DuckDB (blocks `DELETE`, `DROP`, `COPY`, `ATTACH`, `PRAGMA`, and multi-statement injection).
- `audit_report_numbers` — Sign- and rounding-aware numeric cross-check of `EXECUTIVE_REPORT.md` against `03_eda_summary.json` plus automated raw PII leak scanning.

---

## CLI Utilities, Sample Data & Tests

```bash
# Validate all SKILL.md YAML frontmatter files
python scripts/validate_skills.py

# Audit an Executive Report against its verified EDA summary JSON (numbers + PII leaks)
python scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json

# Run automated unit tests (uses sample_data/sample_sales.csv)
python -m pytest -v
```

---

## License

MIT License — see `LICENSE`.
