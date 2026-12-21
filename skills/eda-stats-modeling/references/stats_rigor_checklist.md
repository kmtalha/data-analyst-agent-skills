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

## 3. Confounding, Binary Targets & Multicollinearity Control
- **Never** declare a 2-group correlation a causal root cause without controlling for confounders.
- **Match Model Family to Target Type:** For continuous outcomes, fit **Multivariate OLS with HC3 robust SE** (`cov_type="HC3"`). For **binary outcomes** (e.g., Churn, Fraud, Conversion), use **Multivariate Logistic Regression (average marginal effects / odds ratios)** as the primary confounding model—never rely solely on a Linear Probability Model without reporting out-of-bounds `[0, 1]` predictions and verifying against Logit.
- **Multicollinearity Interpretation Rule (Critical):** Compute **VIF** on numeric predictors and flag any feature with `VIF > 5`. If a predictor has `VIF > 5` AND `p > 0.05`, **NEVER** claim *"this variable is not a driver / has no effect"*—high VIF inflates standard errors and makes the isolated effect **unidentifiable in observational data** (state explicitly that a controlled A/B experiment is required to isolate it).

## 4. Right-Censoring Check (Repeat, Churn & Retention)
- On bounded time-window datasets, recently acquired customers have not had enough time to repeat or churn.
- Always re-verify repeat/retention metrics on **matured cohorts** (e.g., minimum **90-day** and **180-day** observation windows prior to dataset end date) and report both overall and matured-cohort rates in `03_eda_summary.json` and `EXECUTIVE_REPORT.md`.

## 5. Honest ML Validation, Threshold Tuning & Feature-Timing Framing
- **Temporal Split (Mandatory for time-ordered data):** Never rely solely on random 80/20 splits (which leak future trends). Train on earlier dates and evaluate on a strictly later out-of-time holdout period.
- **Baseline Comparison (Mandatory):** Always evaluate a simple interpretable baseline (e.g., `LogisticRegression` for classification or `Ridge`/mean baseline for regression) alongside tree models (`HistGradientBoosting`) so the actual lift is transparent.
- **Imbalanced Threshold Tuning & Consistency (Mandatory when positive rate < 25%):** Never stop at default `0.5` probability threshold, and **never silently override** the tuned threshold downstream (e.g., `max(best_threshold, 0.50)`). If business operations use a 2-tier cutoff (e.g., `>= 0.50` for high-cost outreach and `0.35–0.50` for automated email), define and report **both** tiers explicitly and consistently across code and reports.
- **Probability Calibration & Net ROI (Mandatory for Dollar Impact):** Before multiplying predicted probabilities by revenue/ARR, verify calibration (**Brier score** + calibration curve / `CalibratedClassifierCV`). **Never** label gross saved revenue as `"ROI"`—always compute **Net ROI** subtracting outreach, discount/incentive, and false-positive costs across the full targeted cohort (both True Positives and False Positives).
- **Pre-Event vs. Post-Mortem Diagnostic Framing:** Explicitly inspect feature timing. If predictors include post-event variables (e.g., `delivery_delay_avg`, `delivery_lead_time_avg`), label the model clearly as a **post-event diagnostic / root-cause risk model**, NOT a checkout-time predictor.
- **Non-Linear Drivers:** Compute **Permutation Importance** on the out-of-time test set to surface non-linear drivers (e.g., `item_qty`, threshold cliffs) missed by linear models.

## 6. Modular Code & Fresh-Clone Safe Pipeline Tests
- **No Monolithic Functions:** Structure `eda_analysis.py` into small, focused functions (`< 80` lines each: e.g., `reconcile_grains()`, `analyze_segments()`, `run_confounding_model()`, `train_and_tune_models()`), orchestrated by a short `main()`.
- **Fresh-Clone Safe Tests (`tests/test_pipeline.py`):** Generate a lightweight `pytest` suite verifying cleaned row counts, zero raw PII, and `0.00` cross-grain accounting reconciliation. Tests **MUST pass on a fresh git clone** (never depend exclusively on gitignored `analysis/state/` files).

## 7. Verified State Output (`03_eda_summary.json`)
Persist reconciliation deltas, 95% CIs, non-parametric p-values, HC3 controlled effects, VIFs, matured-cohort rates, baseline vs. tuned out-of-time ML scores (including chosen threshold & feature-timing classification), and permutation importance scores into `./analysis/state/03_eda_summary.json` so `executive-reporting` and `analysis-auditor` read exact verified values.
