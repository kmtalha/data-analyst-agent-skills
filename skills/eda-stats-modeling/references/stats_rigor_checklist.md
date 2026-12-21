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

## 5. Honest ML Validation, Threshold Tuning & Feature-Timing Framing
- **Temporal Split (Mandatory for time-ordered data):** Never rely solely on random 80/20 splits (which leak future trends). Train on earlier dates and evaluate on a strictly later out-of-time holdout period.
- **Baseline Comparison (Mandatory):** Always evaluate a simple interpretable baseline (e.g., `LogisticRegression` for classification or `Ridge`/mean baseline for regression) alongside tree models (`HistGradientBoosting`) so the actual lift is transparent.
- **Imbalanced Threshold Tuning (Mandatory when positive rate < 25%):** Never stop at default `0.5` probability threshold (which yields artificially tiny Recall on rare events). Tune the decision threshold on the Precision-Recall curve (e.g., max F1 or top-decile risk capture) and report **PR-AUC**, **ROC-AUC**, and **tuned Precision / Recall / F1**.
- **Pre-Event vs. Post-Mortem Diagnostic Framing:** Explicitly inspect feature timing. If predictors include post-event variables (e.g., `delivery_delay_avg`, `delivery_lead_time_avg`), label the model clearly as a **post-event diagnostic / root-cause risk model**, NOT a checkout-time predictor.
- **Non-Linear Drivers:** Compute **Permutation Importance** on the out-of-time test set to surface non-linear drivers (e.g., `item_qty`, threshold cliffs) missed by linear models.

## 6. Modular Code & Automated Pipeline Tests
- **No Monolithic Functions:** Structure `eda_analysis.py` into small, focused functions (`< 80` lines each: e.g., `reconcile_grains()`, `analyze_segments()`, `run_confounding_ols()`, `train_and_tune_models()`), orchestrated by a short `main()`.
- **Automated Verification (`tests/test_pipeline.py`):** Generate a lightweight `pytest` file verifying cleaned row counts, zero raw PII in processed data, and `0.00` cross-grain accounting reconciliation.

## 7. Verified State Output (`03_eda_summary.json`)
Persist reconciliation deltas, 95% CIs, non-parametric p-values, HC3 controlled effects, VIFs, matured-cohort rates, baseline vs. tuned out-of-time ML scores (including chosen threshold & feature-timing classification), and permutation importance scores into `./analysis/state/03_eda_summary.json` so `executive-reporting` and `analysis-auditor` read exact verified values.
