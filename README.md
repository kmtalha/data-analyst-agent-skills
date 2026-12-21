<p align="center">
  <img src="assets/banner.jpg" alt="Data Analyst Agent Skills — Multi-Agent Analytics Suite & Local MCP Server" width="100%" />
</p>

<h1 align="center">Data Analyst Agent Skills — Multi-Agent Analytics Suite & Local MCP Server</h1>

<p align="center">
  An open-source <strong>6-Skill Multi-Agent Data Analysis Suite + Local Model Context Protocol (MCP) Server</strong> built for <strong>Google Antigravity</strong>, <strong>Claude Code</strong>, <strong>Cursor</strong>, <strong>GitHub Copilot</strong>, <strong>OpenAI Codex</strong>, and open <code>SKILL.md</code> agent runners.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-10B981.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Skills-6%20Modular%20Agents-22D3EE.svg" alt="6 Modular Agent Skills" />
  <img src="https://img.shields.io/badge/MCP%20Tools-5%20Local%20Tools-6366F1.svg" alt="5 Local MCP Tools" />
  <img src="https://img.shields.io/badge/Tests-38%20Passing-10B981.svg" alt="38 Passing Tests" />
</p>

Turn any AI coding agent into a **deterministic, zero-hallucination senior data analyst** — profile CSV, Parquet, JSON, and multi-sheet Excel (`.xlsx`) datasets via single-pass **DuckDB `SUMMARIZE`**, automatically **salted SHA-256 mask PII** before reading rows, enforce a **Semantic Layer (`metrics.yaml`)** and **3 Human-in-the-Loop (HITL) Gates**, run code-verified **Descriptive / Diagnostic / Inferential / Predictive** analytics, generate **high-DPI charts, formula-driven Excel workbooks, read-only SQL, and Power BI Star Schema + DAX + Mobile Layouts**, deliver **Dual Output (Zero-Code Executive Report + Reproducible Technical Pack)**, and cross-check every reported number & scan for raw PII leaks through an independent **Critic / Auditor Agent**.

---

## Table of Contents

- [Quick Install (1-Line `npx` & MCP Setup)](#quick-install-1-line-npx--mcp-setup)
- [Why Data Analyst Agent Skills?](#why-data-analyst-agent-skills)
- [Multi-Agent Workflow Architecture](#multi-agent-workflow-architecture)
- [Skills Catalog (6 Modular Agent Skills)](#skills-catalog-6-modular-agent-skills)
- [Example Prompts (Fast Mode, Full EDA, Power BI & Bangla)](#example-prompts-fast-mode-full-eda-power-bi--bangla)
- [Built-In Local MCP Server & Python Automation Toolkit](#built-in-local-mcp-server--python-automation-toolkit)
- [Running Tests](#running-tests)
- [Frequently Asked Questions (FAQ)](#frequently-asked-questions-faq)
- [Repository Structure](#repository-structure)
- [License](#license)

---

## Quick Install (1-Line `npx` & MCP Setup)

### Option 1: 1-Line `npx` Install — Everything Included (Recommended)

Install all **6 modular skills + bundled standalone Python tools** (Power BI `.pbip` generator, CSV/Excel profiler, salted PII masker, and numeric/PII report auditor) directly into Antigravity, Claude Code, Cursor, GitHub Copilot, or Windsurf in **one single line** — **no MCP setup required**:

```bash
npx skills add kmtalha/data-analyst-agent-skills -y
```

*(Install lightweight Python libs if not already installed: `pip install pandas openpyxl duckdb Pillow`)*

### Option 2: Full 1-Line Install (Skills + Local DuckDB/Excel MCP Server + `.venv`)

Want the local **MCP server** (`analyst-tools`) and all 6 skills installed globally in one shot from any folder?

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.ps1 | iex
```

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.sh | bash
```

*(Install for Claude Desktop, Cursor, or all clients at once:)*
```powershell
# Windows (PowerShell)
$env:ANALYST_CLIENT="all"; irm https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.ps1 | iex
```
```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.sh | bash -s -- --client all
```

### Option 3: Full Repository Clone

```bash
git clone https://github.com/kmtalha/data-analyst-agent-skills.git
cd data-analyst-agent-skills
python scripts/setup_mcp.py --install-skills
```

> Google Antigravity automatically detects all 6 skills in `skills/` via [`.agents/skills.json`](.agents/skills.json). In the Antigravity CLI, run `/skills reload`.

---

## Why Data Analyst Agent Skills?

Generic single-prompt AI data analysis silently invents rounded math, leaks customer emails/phone numbers into chat logs, drops rows without telling you, runs unsafe SQL, and dumps raw Python tracebacks into executive reports. **Data Analyst Agent Skills** fixes those failure modes with a **Router → Deterministic ETL → Verified Stats → BI/Viz → Dual Output → Independent Auditor** architecture:

| Capability | Generic Single-Prompt AI | Data Analyst Agent Skills (This Repo) |
|---|---|---|
| **Math Accuracy** | Estimates percentages & totals in LLM text | **Zero LLM Math** — every metric computed in Python/DuckDB, saved to `03_eda_summary.json`, and verified by `audit_report.py` |
| **PII & Data Privacy** | Prints raw customer emails, phone numbers & NIDs | Auto-detects named & unnamed leading-zero PII columns and applies **salted SHA-256 masking** before inspection |
| **SQL Safety** | Can accidentally run `DELETE`, `DROP`, or `COPY TO` | Strict **allowlist, single-statement read-only SQL** guard blocks all mutations, file writes & multi-statement injection |
| **KPI Consistency** | Reinvents "Net Revenue" differently each prompt | Single source of truth via **Semantic Layer (`metrics.yaml`)** + **Blackboard State (`./analysis/state/*.json`)** |
| **Excel & Power BI** | Generic advice or substitutes an `.html` mockup | Multi-sheet `.xlsx` workbooks + **SaaS Power BI Desktop Projects (`.pbip` + TMDL + portable `DataFolderPath` parameter + 2x Retina PNG wallpaper)** |
| **Quality Assurance** | Agent grades its own report | Independent **Critic/Auditor Agent** cross-checks numbers, signs, PII leaks, chart scripts, README counts & hardcoded Power BI paths (**Circuit Breaker: max 2 retries**) |
| **Stakeholder Delivery** | Mixes code snippets into business summaries | **Dual Output**: zero-code `EXECUTIVE_REPORT.md` for management + reproducible `./technical_pack/` for dev/BI teams |

---

## Multi-Agent Workflow Architecture

```mermaid
flowchart LR
    U["User Prompt (EN / Bangla / Banglish)"] --> R["1. analyst-router<br/>Fast vs Full Mode + HITL Gate 1"]
    R -- "Fast Mode" --> Q["Single Verified DuckDB / SQL Query"]
    R -- "Full Mode" --> E["2. data-prep-etl<br/>Salted PII Mask + Clean + HITL Gate 2"]
    E --> S["3. eda-stats-modeling<br/>Descriptive, Diagnostic, Inferential, Predictive"]
    S --> V["4. viz-bi-excel<br/>Charts, Excel .xlsx, SQL, Power BI DAX + Gate 3"]
    V --> X["5. executive-reporting<br/>Dual Output: Executive + Technical Pack"]
    X --> A["6. analysis-auditor<br/>audit_report.py + PII Leak Scan"]
    A -- "REJECT (Max 2 Retries)" --> S
    A -- "PASS" --> D["Verified Delivery + AUDIT_LOG.md"]
```

All inter-skill handoffs flow through versioned **Blackboard State JSON** files (`01_schema.json`, `02_clean_log.json`, `03_eda_summary.json`, `04_audit_status.json`) documented in [`skills/analyst-router/references/state_schemas.md`](skills/analyst-router/references/state_schemas.md).

---

## Skills Catalog (6 Modular Agent Skills)

Every skill lives in [`skills/`](skills/) with progressive-disclosure YAML frontmatter (`SKILL.md` under 50 lines each) for minimal token overhead. See [`SKILLS_CATALOG.md`](SKILLS_CATALOG.md) for full details:

| Layer | Skill | Purpose |
|---|---|---|
| **Router** | [`analyst-router`](skills/analyst-router/SKILL.md) | Detects English/Bangla/Banglish, switches Fast Mode vs. Full Mode, loads `metrics.yaml`, enforces Blackboard State schemas, asks 3–4 smart analyst questions, and runs **HITL Gate 1** |
| **Core 1** | [`data-prep-etl`](skills/data-prep-etl/SKILL.md) | Automatic salted PII masking, DuckDB/Excel quality auditing, reproducible cleaning (`clean_data.py`), Semantic Layer ([`metrics.yaml`](skills/data-prep-etl/references/metrics.yaml)), and **HITL Gate 2** |
| **Core 2** | [`eda-stats-modeling`](skills/eda-stats-modeling/SKILL.md) | Statistician-grade Descriptive, Diagnostic, Inferential (non-parametric, 95% CIs, HC3 confounding, right-censoring) & Predictive (temporal split, PR-AUC, permutation importance) via [`stats_rigor_checklist.md`](skills/eda-stats-modeling/references/stats_rigor_checklist.md) |
| **Core 3** | [`viz-bi-excel`](skills/viz-bi-excel/SKILL.md) | Editorial charts, formula-driven `.xlsx`, Read-only SQL, SaaS Power BI `.pbip` (2x Retina PNG wallpaper + portable `DataFolderPath` + `--spec` blueprints), [`visual_design_guide.md`](skills/viz-bi-excel/references/visual_design_guide.md), [`sql_dax_rules.md`](skills/viz-bi-excel/references/sql_dax_rules.md), and **HITL Gate 3** |
| **Core 4** | [`executive-reporting`](skills/executive-reporting/SKILL.md) | Dual Output: Zero-code English-default `EXECUTIVE_REPORT.md` (+ optional Bangla `EXECUTIVE_REPORT_BN.md`) & reproducible `./technical_pack/README.md` |
| **Core 5** | [`analysis-auditor`](skills/analysis-auditor/SKILL.md) | Independent Critic Agent verifying numbers, PII leaks, chart reproducibility, README counts & portable Power BI paths via `audit_report.py` (Circuit Breaker: max 2 retries), generating `AUDIT_LOG.md` & [`golden_eval.md`](skills/analysis-auditor/tests/golden_eval.md) |

---

## Example Prompts (Fast Mode, Full EDA, Power BI & Bangla)

### Fast Mode (Instant Verified Lookup)
```text
/analyst-router What is the total net revenue, completed order count, and top 3 regions in sample_data/sample_sales.csv?
```

### Full Mode (End-to-End E-Commerce Analysis + Power BI + Excel)
```text
/analyst-router Run a full data analysis on sample_data/sample_sales.csv. Mask all PII first, follow metrics.yaml for Net Revenue and Gross Margin %, diagnose regional performance drops, build high-DPI charts, generate Power BI Star Schema + DAX measures + a formatted Excel workbook, deliver a zero-code Executive Report, and verify every metric with analysis-auditor.
```

### Multilingual (Bangla / Banglish)
```text
/analyst-router sample_data/sample_sales.csv dataset-ta full analyze koro — kon region-e sales komche, profit margin koto, ar management-er jonno Banglay zero-code executive report + Power BI DAX measures baniye dao.
```

### Standalone Audit of an Existing Report
```text
/analysis-auditor Cross-check analysis/EXECUTIVE_REPORT.md against analysis/state/03_eda_summary.json for any unverified numbers, sign flips, or raw PII leaks, and write analysis/AUDIT_LOG.md.
```

---

## Built-In Local MCP Server & Python Automation Toolkit

All 5 deterministic tools run locally with **zero external API keys** via [`mcp-server/analyst_mcp.py`](mcp-server/analyst_mcp.py), [`mcp-server/analyst_core.py`](mcp-server/analyst_core.py), and [`mcp-server/pbip_builder.py`](mcp-server/pbip_builder.py):

1. **`profile_dataset`** — Single-pass **DuckDB `SUMMARIZE`** profiler for CSV, Parquet, and JSON (returns row count, null %, distinct count, `min`, `max`, `avg`, `std`, and quartiles) plus multi-sheet **Excel (`.xlsx` / `.xls`)** profiling.
2. **`mask_pii_csv`** — Reads CSVs as strings so leading-zero phone numbers/NIDs are preserved, auto-detects PII by header name and regex content, applies **salted SHA-256** (`MASKED_<hash>`), and refuses destructive in-place overwrites by default.
3. **`run_readonly_sql`** — Strict allowlist (`SELECT`, `WITH`, `EXPLAIN`, `DESCRIBE`, `SHOW`, `SUMMARIZE`), single-statement DuckDB execution that blocks `DROP`, `DELETE`, `UPDATE`, `COPY`, `ATTACH`, `PRAGMA`, `INSTALL`, and `;` injection.
4. **`audit_report_numbers` / `skills/analysis-auditor/scripts/audit_report.py`** — Sign- and rounding-aware numeric verifier (handles `24.6789` → `24.7%`, `1.25M`, catches flipped signs like `-15.2%` vs. `+15.2%` and wrong single-digit `%`), raw email/phone/SSN leak scanner, plus `--charts-dir`, `--charts-script`, `--readme`, and `--powerbi-dir` checks for orphan charts, README mismatches, and hardcoded local Power BI paths.
5. **`generate_powerbi_project` / `skills/viz-bi-excel/scripts/generate_pbip.py`** — Generates a **SaaS-grade, double-clickable Power BI Desktop Project (`.pbip` + TMDL + portable `DataFolderPath` Power Query parameter + 2x Retina PNG canvas wallpaper + clickable sidebar navigation)** with zero preview flags required. Supports `--spec dashboard_spec.json` blueprints (custom DAX measures, Combo `lineClusteredColumnComboChart`, Scatter Bubble, Treemap, Top-N Ranked Bar, Matrix, Horizontal Slicers), 5 industry palettes (`corporate`, `ecommerce`, `fintech`, `healthcare`, `dark`) + custom brand hex overrides, multi-year `DimDate` (`YearMonthSort`), and FT Visual Vocabulary / IBCS standards ([`visual_design_guide.md`](skills/viz-bi-excel/references/visual_design_guide.md)):

```bash
# Generate a SaaS-grade Power BI Desktop Project (.pbip) with 2x Retina PNG wallpaper
python skills/viz-bi-excel/scripts/generate_pbip.py --csv sample_data/sample_sales.csv --output analysis/powerbi --name Sales_Dashboard --company "Acme Retail" --palette ecommerce

# Audit an Executive Report against verified EDA state
python scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json

# Validate all 6 SKILL.md YAML frontmatter files
python scripts/validate_skills.py
```

---

## Running Tests

Validate all `SKILL.md` frontmatter files and run the full 38-test automated `pytest` suite (tests SQL guardrails, single-pass CSV/Excel profiling, salted leading-zero PII masking, sign/rounding numeric auditing, PII leak redaction, chart/README/Power BI/public-hygiene reproducibility checks, portable `DataFolderPath` + multi-table Star Schema `.pbip` generation, Retina PNG wallpapers, curated `--spec` blueprints, and isolated `npx skills` standalone execution using [`sample_data/sample_sales.csv`](sample_data/sample_sales.csv)):

```bash
python scripts/validate_skills.py
python -m pytest -v
```

---

## Frequently Asked Questions (FAQ)

### How does Data Analyst Agent Skills prevent hallucinated numbers?
Every calculation must run in Python, DuckDB, or SQL and write verified outputs into `./analysis/state/03_eda_summary.json`. Before delivery, [`analysis-auditor`](skills/analysis-auditor/SKILL.md) runs `scripts/audit_report.py` to verify every metric in `EXECUTIVE_REPORT.md` against `03_eda_summary.json`—catching sign flips, mismatched rounding, and unverified numbers automatically.

### Does this work outside Google Antigravity?
Yes. Install all 6 skills into **Claude Code, Cursor, Google Antigravity, GitHub Copilot, or Windsurf** in one line with `npx skills add kmtalha/data-analyst-agent-skills -y`, or run the full MCP + skills installer with `install.ps1` / `install.sh`. All Python CLI scripts also run completely standalone.

### How is customer PII protected during analysis?
`mask_pii_csv` reads CSVs without dropping leading zeros (so phone numbers like `01712345678` are caught even in unnamed columns), hashes PII using salted SHA-256 (`PII_SALT` env var or ephemeral per-run salt), blocks accidental in-place overwrites of raw files, and `audit_report.py` scans final reports to ensure zero raw emails, phone numbers, or SSNs leak.

### Can I customize KPI formulas for my own company or currency?
Yes. Edit [`skills/data-prep-etl/references/metrics.yaml`](skills/data-prep-etl/references/metrics.yaml) to define your own timezone, currency (USD, EUR, BDT, etc.), excluded order statuses, and official KPI formulas. Every downstream skill reads `metrics.yaml` as the single source of truth.

---

## Repository Structure

```text
.
├── .agents/
│   └── skills.json                      # Auto-registers skills/ for Google Antigravity clones
├── assets/
│   ├── banner.jpg                       # GitHub hero & social preview banner
│   └── logo.jpg                         # Square brand icon
├── skills/
│   ├── analyst-router/                  # Layer 1: Multilingual Fast/Full router + HITL Gate 1
│   │   ├── SKILL.md
│   │   └── references/state_schemas.md  # Exact JSON contracts for Blackboard State (01-04)
│   ├── data-prep-etl/                   # Layer 2: Salted PII masking, cleaning & Semantic Layer
│   │   ├── SKILL.md
│   │   ├── scripts/data_tools.py        # Bundled standalone profiler, PII masker & read-only SQL CLI
│   │   └── references/metrics.yaml      # Customizable KPI & business-rule dictionary
│   ├── eda-stats-modeling/              # Layer 2: Statistician-grade EDA, HC3 confounding & temporal ML
│   │   ├── SKILL.md
│   │   └── references/stats_rigor_checklist.md  # 6-layer statistical & ML rigor checklist
│   ├── viz-bi-excel/                    # Layer 2: Editorial charts, Excel .xlsx, SQL & SaaS Power BI .pbip
│   │   ├── SKILL.md
│   │   ├── scripts/generate_pbip.py     # Blueprint-driven Power BI (.pbip + Combo/Scatter/Treemap/Matrix)
│   │   ├── scripts/canvas_designer.py   # 2x Retina (2560x1440) PNG SaaS Canvas Wallpaper generator
│   │   ├── references/visual_design_guide.md  # FT Visual Vocabulary, IBCS & SaaS UI design reference
│   │   └── references/sql_dax_rules.md  # Production SQL & Power BI DAX standards
│   ├── executive-reporting/             # Layer 2: Dual Output (Executive Report + Technical Pack)
│   │   └── SKILL.md
│   └── analysis-auditor/                # Layer 2: Independent Critic Agent + Circuit Breaker
│       ├── SKILL.md
│       ├── scripts/audit_report.py      # Bundled stdlib-only numeric verifier & PII leak scanner
│       └── tests/golden_eval.md         # 5 benchmark evaluation scenarios
├── mcp-server/
│   ├── analyst_core.py                  # Shared deterministic engine (SQL guard, profiler, PII, audit)
│   ├── pbip_builder.py                  # Deterministic Power BI Project (.pbip + TMDL + PBIR) generator
│   ├── analyst_mcp.py                   # Local stdio FastMCP server (5 tools)
│   ├── mcp_config.example.json          # Example MCP client configuration
│   └── requirements.txt                 # Full MCP, DuckDB, stats, viz & test dependencies
├── scripts/
│   ├── setup_mcp.py                     # 1-command .venv + MCP + skills installer
│   ├── validate_skills.py               # SKILL.md YAML frontmatter & config validator
│   ├── audit_report.py                  # CLI numeric verifier & PII leak scanner
│   └── generate_pbip.py                 # CLI Power BI Desktop (.pbip) generator
├── sample_data/
│   └── sample_sales.csv                 # 200-row synthetic e-commerce dataset with PII & edge cases
├── tests/
│   └── test_suite.py                    # 38 automated pytest unit tests
├── install.ps1                          # 1-line Windows PowerShell remote installer
├── install.sh                           # 1-line macOS / Linux Bash remote installer
├── SKILLS_CATALOG.md                    # Visual catalog & quick-start guide
├── GITHUB_SEO_SETUP.md                  # GitHub topics, About metadata & release checklist
├── llms.txt                             # Machine-readable AI discovery index
├── CITATION.cff                         # Citation metadata
├── requirements.txt                     # Root pip install shim (-r mcp-server/requirements.txt)
├── LICENSE                              # MIT License
└── README.md
```

---

## License

MIT License — see [`LICENSE`](LICENSE).
