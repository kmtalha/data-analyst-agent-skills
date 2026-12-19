# Blackboard State JSON Schemas (`./analysis/state/`)

All skills MUST read and write these exact JSON structures so handoffs between skills and `audit_report.py` remain deterministic across models.

## 1. `./analysis/state/01_schema.json` (Written by `analyst-router` via `profile_dataset`)
```json
{
  "file": "sample_data/sample_sales.csv",
  "engine": "duckdb",
  "row_count": 200,
  "column_count": 13,
  "columns": [
    {
      "name": "gross_amount",
      "type": "DOUBLE",
      "null_count": 4,
      "null_pct": 2.0,
      "distinct_count": 185,
      "min": 250.0,
      "max": 48500.0,
      "avg": 6420.5
    }
  ]
}
```
*(For `.xlsx`/`.xls` files, also includes `"sheets": [...]` and `"active_sheet": "..."`.)*

## 2. `./analysis/state/02_clean_log.json` (Written by `data-prep-etl`)
```json
{
  "input_file": "sample_data/sample_sales.csv",
  "output_file": "./analysis/cleaned_data.csv",
  "rows_before": 200,
  "rows_after": 168,
  "rows_dropped": 32,
  "dropped_pct": 16.0,
  "hitl_gate2_approved": true,
  "dropped_reasons": {
    "excluded_order_status": 22,
    "exact_duplicates": 6,
    "null_critical_fields": 4
  },
  "masked_columns": ["customer_name", "customer_email", "phone_number"],
  "derived_columns": ["net_revenue", "gross_margin_pct", "order_month"],
  "assumptions": [
    "Excluded Cancelled, Test, and Fraud orders per metrics.yaml."
  ]
}
```

## 3. `./analysis/state/03_eda_summary.json` (Written by `eda-stats-modeling`)
```json
{
  "dataset_rows": 168,
  "timeframe": {"start": "2026-01-01", "end": "2026-06-30"},
  "headline_kpis": {
    "net_revenue": 1254320.5,
    "gross_margin_pct": 24.68,
    "active_customers": 84,
    "average_order_value": 7466.19
  },
  "segment_breakdowns": {
    "by_region": [
      {"region": "Dhaka", "net_revenue": 640210.0, "share_pct": 51.04}
    ]
  },
  "inferential_tests": [
    {"test": "welch_ttest", "comparison": "Dhaka vs Chattogram AOV", "statistic": 2.14, "p_value": 0.034}
  ],
  "predictive_metrics": {
    "model": "none",
    "mae": null,
    "rmse": null,
    "r2": null
  }
}
```

## 4. `./analysis/state/04_audit_status.json` (Written by `analysis-auditor`)
```json
{
  "status": "PASS",
  "retry_count": 0,
  "checked_number_count": 14,
  "unverified_numbers": [],
  "pii_leaks": [],
  "gate1_questions_answered": true,
  "row_counts_verified": true
}
```
