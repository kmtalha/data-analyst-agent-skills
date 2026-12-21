# SQL & Power BI DAX Production Standards

## 1. Read-Only SQL Guidelines (SQL MCP & DuckDB)
- **Allowed:** `SELECT`, `WITH` (CTEs), `EXPLAIN`, `DESCRIBE`, `SHOW TABLES`.
- **Forbidden:** `DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `ALTER`, `GRANT`.
- Always use `LIMIT 100` when previewing raw rows; aggregate in SQL before pulling large tables into memory.
- Always use `NULLIF(denominator, 0)` to prevent division-by-zero errors.
- Prefer explicit column names over `SELECT *`.
- **Relational Modeling & Real JOINs:** Even when starting from a single flat CSV, normalize it into relational DuckDB tables (`dim_customers`, `dim_subscriptions`/`dim_products`, `fact_orders`/`fact_billing`) so SQL scripts demonstrate genuine multi-table `JOIN`s and grain-fan-out control.
- **Zero Dead CTE Columns:** Every window function computed inside a CTE (`NTILE`, `DENSE_RANK`, `RANK`, `LAG`, running totals) MUST be selected and used in the final output—never compute window columns only to discard them.

## 2. Power BI Modeling, `.pbip` & DAX Standards
- **Real Deliverable Format:** `.pbix` is a proprietary binary, so always deliver an official Microsoft **Power BI Project (`.pbip` + TMDL + PBIR)** via `generate_powerbi_project` / `scripts/generate_pbip.py` that opens directly in Power BI Desktop (never substitute an `.html` page when Power BI is requested).
- **Schema:** Always recommend a **Star Schema** (Fact tables in the center; Dimension tables like `DimDate`, `DimCustomer`, `DimProduct` with 1-to-Many single-direction relationships).
- **Safe Division:** Always use `DIVIDE(Numerator, Denominator, 0)` instead of `/`.
- **Variables:** Use `VAR ... RETURN` for readability and performance.
- **Time Intelligence:** Require a dedicated `DimDate` table marked as Date Table before writing `TOTALYTD`, `SAMEPERIODLASTYEAR`, or `DATEADD`.
- **Mobile Layout Guide:** Place max 3–4 KPI cards at the top, followed by 1–2 single-column trend/bar visuals; avoid wide multi-column tables on mobile.
