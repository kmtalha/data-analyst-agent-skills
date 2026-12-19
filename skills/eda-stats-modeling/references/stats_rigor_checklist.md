# Senior Statistical Rigor Checklist (`eda-stats-modeling`)

Apply these 6 verification checks on every Full Mode analysis so findings hold up under Principal Data Scientist / Statistician review.

---

## 1. Accounting Reconciliation (Zero Double-Counting)
- Whenever joining multi-grain tables (e.g., `fact_orders`, `fact_order_items`, `fact_payments`), verify total revenue across grains before segmenting.
- Log the exact reconciliation delta (target `0.00`; if source-data rounding/voucher variance exists, log exact `%` gap) in `./analysis/state/03_eda_summary.json`.
- Compute item/category-level metrics at item grain to prevent multi-category order fan-out double-counting.

## 2. Skewness, Non-Parametric Confirmation & 95% Confidence Intervals
- Check skewness on monetary and duration columns. Whenever `|skewness| > 1.0`:
  - Report **Median** alongside **Mean**.
  - Confirm parametric T-test / ANOVA findings with **Mann-Whitney U** (2 groups) or **Kruskal-Wallis H** (3+ groups).
- Report **95% Confidence Intervals** (analytical or bootstrap) for all headline group differences and lifts.

## 3. Confounding & Multicollinearity Control
- **Never** declare a 2-group correlation a causal root cause without controlling for confounders.
- Fit a **Multivariate OLS with HC3 heteroskedasticity-robust standard errors** (`statsmodels` `cov_type="HC3"`) or multivariate logistic regression controlling for operational, size, and category covariates (e.g., delay, lead time, `log(revenue)`, `item_qty`, category).
- Compute **VIF (Variance Inflation Factor)** on numeric predictors and flag any feature with `VIF > 5`.

## 4. Right-Censoring Check (Repeat, Churn & Retention)
- On bounded time-window datasets, recently acquired customers have not had enough time to repeat or churn.
- Always re-verify repeat/retention metrics on **matured cohorts** (e.g., minimum **90-day** and **180-day** observation windows prior to dataset end date) and report both overall and matured-cohort rates in `03_eda_summary.json` and `EXECUTIVE_REPORT.md`.

## 5. Honest ML Validation & Non-Linear Root-Cause Discovery
- **Temporal Split (Mandatory for time-ordered data):** Never rely solely on random 80/20 splits (which leak future trends). Train on earlier dates and evaluate on a strictly later out-of-time holdout period.
- **Imbalanced Metrics:** Always report **PR-AUC** (vs. base rate) alongside **ROC-AUC** for binary classification.
- **Non-Linear Drivers:** Fit a tree-based model (e.g., `HistGradientBoostingClassifier` / `Regressor`) and compute **Permutation Importance** on the out-of-time test set to surface non-linear drivers (e.g., `item_qty`, threshold cliffs) missed by linear models.

## 6. Verified State Output (`03_eda_summary.json`)
Persist reconciliation deltas, 95% CIs, non-parametric p-values, HC3 controlled effects, VIFs, matured-cohort rates, and out-of-time ML + permutation importance scores into `./analysis/state/03_eda_summary.json` so `executive-reporting` and `analysis-auditor` read exact verified values.
