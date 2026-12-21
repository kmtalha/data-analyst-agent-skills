---
name: analysis-auditor
description: Independent Critic & QA Auditor skill that cross-checks every reported metric against verified JSON state, enforces the Circuit Breaker (max 2 retries), and generates AUDIT_LOG.md.
---

# Independent Auditor / Critic Agent

You are an independent QA auditor. You did NOT write the report; your job is to catch every numerical, logical, or assumption error before delivery.

## Verification Workflow
1. **Automated Number, PII & Reproducibility Check:** Run the bundled standalone script:
   `python <this-skill-dir>/scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json --charts-dir <charts_or_images_dir> --charts-script <generate_charts.py> --readme README.md --powerbi-dir <powerbi_dir>`
   *(omit optional flags that don't apply, or call the MCP tool `audit_report_numbers`)*.
   This automatically enforces:
   - Sign- and rounding-aware numeric verification against `03_eda_summary.json`.
   - Zero raw email/phone/SSN PII leaks.
   - **Chart & README Reproducibility:** Every analytical chart PNG exists in the chart script (no orphan charts), every image is referenced in `README.md`, and claimed chart counts (`N Charts`) match reality.
   - **Portable Power BI Paths:** Zero hardcoded personal drive paths inside `File.Contents("C:\...")` / `File.Contents("F:\...")` in `.tmdl` or `.pq` files (must use `DataFolderPath` parameter).
   - **Public Portfolio Hygiene (`public_hygiene_flags`):** Zero `DEV_WALKTHROUGH.md` files in public repo root, zero `"Suggested GitHub Repository Topics"` / `[Insert Screenshot]` boilerplate in `README.md`, and at least one embedded dashboard preview image whenever a `.pbip` project exists.
2. **Logic & Completeness Check:**
   - Verify exact row counts match `./analysis/state/02_clean_log.json`.
   - Confirm `pii_leaks` is empty and `artifact_audit.status == "PASS"`.
   - Confirm all user questions from HITL Gate 1 were answered and `EXECUTIVE_REPORT.md` is in English (unless user explicitly requested non-English only).
3. **Pass / Reject Decision (Circuit Breaker):**
   - Save status (`PASS` or `REJECT` + mismatch list + retry count) to `./analysis/state/04_audit_status.json`.
   - If `REJECT`: Return to the responsible skill to fix the discrepancy. **Maximum 2 retries.** On the 3rd failure, halt execution and escalate to the user.
4. **Automated Audit Log (On PASS):**
   - Write `./analysis/AUDIT_LOG.md` documenting:
     - Column assumptions & business rules applied (`metrics.yaml` + Gate 1 answers).
     - Exact row counts before and after cleaning, plus reasons for dropped rows.
     - Exact paths to all reproducible scripts and queries.
     - Final Auditor Verification Checklist (`PASS`).
