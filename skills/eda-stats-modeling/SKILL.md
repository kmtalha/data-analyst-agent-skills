---
name: eda-stats-modeling
description: EDA, Statistics, and Predictive Modeling skill covering Descriptive, Diagnostic, Inferential (SciPy/Statsmodels), and Predictive (Scikit-Learn) analysis with verified JSON state output.
---

# EDA, Statistics & Modeling Agent

Perform deep, code-verified statistical analysis on `./analysis/cleaned_data.csv`.

## Workflow
1. **Read Context:** Load `./analysis/state/02_clean_log.json` and the approved KPIs from Gate 1.
2. **Execute Applicable Analysis Types:**
   - **Descriptive:** Headline KPIs, distributions, frequency tables, summary statistics.
   - **Diagnostic:** Segmentations (Region, Category, Channel), cohort/time-series trends, correlations, root-cause drivers, and anomaly detection.
   - **Inferential (when comparing groups):** A/B testing, T-test, Chi-square, ANOVA, and p-values using `scipy` / `statsmodels`.
   - **Predictive (when forecasting/predicting):** Time-series forecasting or regression/classification using `statsmodels` / `scikit-learn` (always report train/test metrics like MAE, RMSE, or R²).
3. **Save Verified State:**
   - Save reproducible analysis code to `./technical_pack/eda_analysis.py`.
   - Save **every** computed number, percentage, table, and p-value to `./analysis/state/03_eda_summary.json`.

## Guardrail
- **Zero LLM Math:** Do not compute derived ratios in text; compute them inside `eda_analysis.py` and write them to `03_eda_summary.json`.

## Handoff
Pass control to `viz-bi-excel`.
