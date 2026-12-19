# Executive Visual Design Reference System (`viz-bi-excel`)

This guide codifies four industry-leading, free visualization standards — **Financial Times (FT) Visual Vocabulary**, **IBCS (International Business Communication Standards)**, **Power BI Data Stories Gallery / SaaS UI**, and **Storytelling with Data** — so every dashboard and chart looks executive-ready and tailored to the client's business.

---

## 1. FT Visual Vocabulary — Smart KPI-to-Chart Selection Matrix

Never pick charts blindly or alphabetically. Match the **business question** from `03_eda_summary.json` to the right visual:

| Business Question / Story | Best Power BI Visual (`dashboard_spec.json` `type`) | Why It Works |
|---|---|---|
| Headline KPIs (Revenue, Orders, AOV, Rating, Risk %) | `card` (max 4 per page, each with a domain `icon`: `revenue`, `orders`, `trend`, `check`, `alert`) | Instant 3-second executive scan |
| Volume Trend + Risk/Rate Overlay (e.g. Monthly GMV + Late Delivery %) | `combo` (`lineClusteredColumnComboChart`) | Shows scale (bars) and efficiency/risk (line) together without clutter |
| Single Metric Over Time | `area` or `line` over `DimDate.YearMonth` | Smooth 3px stroke highlights momentum & seasonality |
| Ranking / Top-N Contributors (e.g. Top 10 Categories or Regions) | `bar` (`clusteredBarChart`, `top_n: 10`, sorted **DESC**) | Horizontal labels stay readable; Pareto leaders stand out immediately |
| Portfolio Trade-Off (e.g. Category Revenue vs. Review Score, Bubble = Orders) | `scatter` (`scatterChart`) | Exposes "High GMV / Low Rating" danger zones in one glance |
| Share / Composition (3–12 categories, e.g. Payment Mix or Region Share) | `treemap` (3–12 groups) or `donut` (2–5 groups) | Instant part-to-whole clarity; never use Donut for >5 slices |
| Multi-Metric Risk / Scorecard Comparison | `matrix` (`pivotTable`) or `table` (`tableEx`) | Lets executives inspect exact metrics side-by-side per segment |
| Interactive Executive Filtering | `slicer` (horizontal tile mode, 2–8 clean values) | Clean SaaS pill filtering without wasting canvas height |

**Strict Anti-Patterns (Never Do These):**
- Never put a **2-value binary column** (e.g., `buyer_segment`, `is_late`) on the main horizontal Bar Chart — use it for a `donut` or `slicer`.
- Never wrap `*_pct`, `*_ratio`, `*_rate`, or `*_score` columns in `SUM(...)` — always use `AVERAGE(...)` or `DIVIDE(...)`.
- Never compute `Gross Margin %` from shipping/freight cost — only use true COGS (`cogs`, `cost_of_goods`).

---

## 2. Industry Brand Palettes & IBCS Semantic Colors

Match `--palette` (or custom `--header-color` + `--accent-color`) to the client's industry:

| Domain / Company Type | Palette (`--palette`) | Semantic Guidance (IBCS) |
|---|---|---|
| E-commerce / Marketplace / Retail | `ecommerce` (Indigo `#1E1B4B` + Vibrant Orange `#EA580C`) | Highlight growth leaders in primary accent; late/refund risk in coral/amber |
| B2B SaaS / Enterprise / Consulting | `corporate` (Deep Navy `#0F172A` + Electric Blue `#2563EB`) | Neutral slate for baseline, blue for actuals, teal for targets |
| FinTech / Banking / Payments | `fintech` (Forest `#064E3B` + Emerald `#10B981`) | Positive net flow in emerald, risk/default in amber/crimson |
| Healthcare / Logistics / Ops | `healthcare` (Deep Teal `#134E4A` + Medical Blue `#0284C7`) | SLA compliance in teal, breaches/delays in rose |
| Executive Dark-Mode / Tech Demo | `dark` (Midnight `#0B1220` + Cyan `#22D3EE`) | High-contrast neon cyan/emerald on deep slate cards |

---

## 3. SaaS Canvas Layout & `dashboard_spec.json` Blueprint

`generate_pbip.py` renders a **2x Retina (`2560×1440`) PNG Canvas Wallpaper** (`canvas_designer.py`) per page with a 192px left navigation sidebar, top header bar, soft Gaussian drop-shadow rounded card slots, and KPI icon badges, plus clickable sidebar navigation buttons.

Write `./analysis/dashboard_spec.json` tailored to `03_eda_summary.json` before invoking `generate_pbip.py --spec ./analysis/dashboard_spec.json`:

```json
{
  "company": "Olist",
  "title": "Olist — Commercial & Operations Intelligence",
  "subtitle": "Revenue Growth, Delivery Risk & Category Portfolio",
  "palette": "ecommerce",
  "measures": [
    {"name": "Total Net Revenue", "expression": "SUM(FactOrders[net_revenue])", "format": "#,0.00", "icon": "revenue"},
    {"name": "Delivered Orders", "expression": "COUNTROWS(FactOrders)", "format": "#,0", "icon": "orders"},
    {"name": "Late Delivery %", "expression": "AVERAGE(FactOrders[is_late])", "format": "0.0%", "icon": "alert"},
    {"name": "Avg Review Score", "expression": "AVERAGE(FactOrders[review_score])", "format": "0.00", "icon": "check"}
  ],
  "pages": [
    {
      "name": "Executive Overview",
      "layout": "kpis_2charts_slicer",
      "visuals": [
        {"type": "card", "measure": "Total Net Revenue", "icon": "revenue"},
        {"type": "card", "measure": "Delivered Orders", "icon": "orders"},
        {"type": "card", "measure": "Late Delivery %", "icon": "alert"},
        {"type": "card", "measure": "Avg Review Score", "icon": "check"},
        {"type": "combo", "title": "Monthly Revenue & Late Delivery %", "category": "DimDate.YearMonth", "column_measure": "Total Net Revenue", "line_measure": "Late Delivery %"},
        {"type": "bar", "title": "Top 10 Categories by Revenue", "category": "category", "measure": "Total Net Revenue", "top_n": 10},
        {"type": "slicer", "title": "Filter by Delivery Status", "column": "delivery_status"}
      ]
    },
    {
      "name": "Category Portfolio",
      "layout": "top2_bottom1",
      "visuals": [
        {"type": "scatter", "title": "Category Revenue vs Avg Review Score", "details": "category", "x_measure": "Total Net Revenue", "y_measure": "Avg Review Score", "size_measure": "Delivered Orders"},
        {"type": "treemap", "title": "Revenue Share by Payment Type", "category": "payment_type", "measure": "Total Net Revenue"},
        {"type": "matrix", "title": "Category Risk & Performance Scorecard", "rows": "category", "measures": ["Total Net Revenue", "Delivered Orders", "Late Delivery %", "Avg Review Score"]}
      ]
    }
  ]
}
```

Supported page `layout` presets: `kpis_2charts_slicer` (Page 1 Executive Grid), `top2_bottom1` (2 charts + full-width matrix), and `2x2` (4 analytical charts).

---

## 4. Editorial / Infographic Style for Static Report Charts (`./analysis/charts/*.png`)

Apply **Storytelling with Data** polish to every `matplotlib` / `seaborn` PNG embedded in `EXECUTIVE_REPORT.md`:
1. **Action Title + Subtitle:** State the insight in the title (e.g., *"Late Deliveries (>8d) Cut Review Scores by 2.4 Stars"*), not a generic label (*"Review Score by Delay"*).
2. **Spotlight Highlighting:** Color normal bars muted cool-gray (`#CBD5E1`) and spotlight ONLY the top driver or risk bar in the brand accent color (`#EA580C` / `#2563EB` / `#E11D48`).
3. **Declutter:** Remove top and right spines (`ax.spines[['top','right']].set_visible(False)`), drop redundant legends when direct value labels are placed on bars/lines, and export at `dpi=300` with `facecolor='#FFFFFF'` and generous padding.
