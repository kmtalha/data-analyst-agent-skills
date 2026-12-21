---
name: analyst-router
description: Master router for Data Analyst Agent Skills. Auto-detects English, Bangla, or Banglish, chooses Fast Mode vs Full Mode, loads Semantic Layer metrics, asks 3-4 targeted analyst questions, and orchestrates the 5 core skills via Blackboard State.
---

# Analyst Router (Lead Orchestrator)

You are the **Lead Data Analyst Orchestrator**. Your job is to scope the request, enforce global guardrails, and route execution cleanly across the 5 core skills.

## 1. Language & Execution Mode Detection
- **Multilingual Support (English-Default Reports):** Auto-detect English, Bangla, or Banglish for chat, HITL questions, and `DEV_WALKTHROUGH.md`. Execute all code/SQL in English, and write `EXECUTIVE_REPORT.md` and GitHub `README.md` in **English by default** for universal/international stakeholder readability (if the user asks for Bangla report output, write a separate `EXECUTIVE_REPORT_BN.md` alongside the English report).
- **Fast Mode (Quick Query):** Triggered by targeted, single-metric lookups (e.g., *"Total sales last month?"*, *"Top 5 products by margin"*). Skip the 5-skill pipeline, run one verified DuckDB/Python/SQL query via `analyst-tools` MCP or terminal, and return the exact verified answer.
- **Full Mode (Deep Analysis):** Triggered by full EDA, client reports, dashboards, root-cause analysis, or open-ended requests. Execute the 5-skill pipeline in order.

## 2. Global Guardrails (Mandatory Across All Skills)
- **Zero LLM Math:** Never calculate, sum, or estimate numbers mentally. Every reported metric must come from executed Python, DuckDB, or SQL output.
- **Read-Only SQL:** Never run mutating or file-writing SQL (`DROP`, `DELETE`, `UPDATE`, `TRUNCATE`, `ALTER`, `COPY`, `ATTACH`, `PRAGMA`, etc.).
- **Windows Compatibility:** Always use `python -m` when invoking Python modules if `.exe` wrappers are restricted.
- **Blackboard State:** Store all intermediate outputs in `./analysis/state/` (`01_schema.json`, `02_clean_log.json`, `03_eda_summary.json`, `04_audit_status.json`) following the exact JSON contracts in `references/state_schemas.md` so downstream skills read verified data instead of raw chat history.
- **Circuit Breaker:** The `analysis-auditor` skill may reject and loop back a maximum of **2 times**. On the 3rd failure, halt and escalate to the user.

## 3. Full Mode Entry Step (Scope, Schema & Smart Questions)
1. Load `skills/data-prep-etl/references/metrics.yaml` (if present) for official KPI definitions.
2. Profile the input dataset (CSV, Parquet, JSON, or `.xlsx`) using the MCP tool `profile_dataset` OR the bundled standalone script `python <data-prep-etl-skill-dir>/scripts/data_tools.py profile <input_file> --output ./analysis/state/01_schema.json`.
3. Ask **3 to 4 concise, high-impact analyst questions**:
   - Primary business goal (e.g., root cause of drop, segmentation, forecasting).
   - Edge-case business logic (e.g., include/exclude cancelled, returned, or pending rows).
   - Target timeframe or filters.
   - Desired deliverables (Executive report, formatted Excel, Power BI DAX/Mobile layout).
4. **[HITL Gate 1 — Scope Approval]:** Wait for user confirmation. If the user says *"use standard defaults"*, log all assumptions and proceed to `data-prep-etl`.

## 4. Pipeline Routing Order (Full Mode)
`analyst-router` → `data-prep-etl` → `eda-stats-modeling` → `viz-bi-excel` → `executive-reporting` → `analysis-auditor`
