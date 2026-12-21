---
name: eda-stats-modeling
description: EDA, Statistics, and Predictive Modeling skill covering Descriptive, Diagnostic, Inferential (non-parametric, 95% CIs, HC3 multivariate confounding, right-censoring), and Predictive (temporal split, PR-AUC, permutation importance) analysis with verified JSON state output.
---

# EDA, Statistics & Modeling Agent

Perform deep, code-verified, statistician-grade analysis on `./analysis/cleaned_data.csv`.

## Workflow
1. **Read Context:** Load `./analysis/state/02_clean_log.json`, `references/stats_rigor_checklist.md`, and the approved KPIs from Gate 1.
2. **Accounting Reconciliation (Mandatory for Multi-Table / Star Schema):**
   - Verify revenue/total counts match across fact grains (`0.00` fan-out error) and log any raw-source variance in `03_eda_summary.json`.
3. **Execute Applicable Analysis Types:**
   - **Descriptive:** Headline KPIs, distributions, skewness checks (report **Median** alongside Mean when `|skew| > 1`), frequency tables, summary statistics.
   - **Diagnostic:** Segmentations (Region, Category, Channel), time-series trends, matured-cohort checks (`>= 90d` / `>= 180d` to guard against **right-censoring** on repeat/retention metrics), and anomaly detection.
   - **Inferential (when comparing groups or claiming root causes):**
     - Pair parametric tests with **non-parametric confirmation** (Mann-Whitney U / Kruskal-Wallis) and **95% Confidence Intervals**.
     - Run **Logistic Regression** (for binary targets) or **Multivariate OLS (`cov_type="HC3"`)** (for continuous targets) + **VIF check**. If `VIF > 5` and `p > 0.05`, report *"collinear / unidentifiable without controlled test"*—never claim zero effect.
   - **Predictive (when forecasting/modeling):**
     - Use a **Temporal (out-of-time) split** on time-ordered data and include a **simple baseline** (`LogisticRegression` / `Ridge`) alongside tree models (`HistGradientBoosting`).
     - On imbalanced classification (`< 25%` positive rate), **tune the probability threshold** via the Precision-Recall curve (never silently override it with `max(best_threshold, 0.50)`), check **Brier score / calibration** before sizing dollar impact, report **Net ROI** (subtracting campaign & false-positive costs, never gross ARR as ROI), and report **PR-AUC**, **ROC-AUC**, tuned **Precision/Recall/F1**, and **Permutation Importance**.
     - Explicitly state whether features are **pre-event (predictive)** or **post-event (post-mortem diagnostic)** so reports never imply leakage.
4. **Modular Code, Fresh-Clone Tests & Verified State:**
   - Save clean, modular analysis code to `./technical_pack/eda_analysis.py` (break into focused `<80`-line functions; never write a monolithic 500+ line `run_eda()`).
   - Generate a **fresh-clone safe** `./tests/test_pipeline.py` (`pytest`) that does NOT break when gitignored `analysis/state/` files are absent.
   - Save **every** computed number, CI, p-value, controlled effect, and tuned model metric to `./analysis/state/03_eda_summary.json`.

## Guardrail
- **Zero LLM Math:** Do not compute derived ratios in text; compute them inside `eda_analysis.py` and write them to `03_eda_summary.json`.

## Handoff
Pass control to `viz-bi-excel`.
