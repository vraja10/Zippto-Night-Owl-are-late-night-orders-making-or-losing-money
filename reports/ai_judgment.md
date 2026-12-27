# Judgment & Validation Notes — Zippto Night Owl

## 1. Where I Used AI
- **Pipeline & Boilerplate Speedup**: Used AI to scaffold the modular `src/` package layout, Pandas/DuckDB data loaders, and Streamlit dark-theme CSS.
- **SQL Drafting**: Drafted initial lowercase DuckDB queries for `Q1`–`Q12`, store-night fixed cost joins, and the read-only templates in `src/ai_assistant.py`.
- **Statistical & Forecasting Wiring**: Accelerated SciPy hypothesis-test boilerplate, 1,500-resample bootstrap confidence intervals, and Holt-Winters backtesting.
- **Report Formatting**: Generated ReportLab table layouts and Matplotlib charts directly from the processed CSVs.

## 2. How I Checked Every Output
- **SQL vs Pandas Cross-Checks**: In `src/business_metrics.py` and `tests/test_metrics.py`, every headline figure (`316,981` delivered orders, `16.89%` night share, `-INR 21.52` night CM/order, `+14.85%` experiment lift) is computed independently in DuckDB SQL and in Pandas and asserted to match.
- **Row-Level Conservation**: Verified `316,981 (delivered) + 8,661 (cancelled) + 10,005 (refunds) + 900 (test) + 3,702 (duplicates) = 340,249` raw rows so no records silently vanished.
- **Automated Testing & UI Checks**: Ran 10 `pytest` unit/integration tests covering cleaning rules, zero-order store-night costs, ITT denominators (`42,000` users), and read-only SQL guardrails, plus Streamlit `AppTest` across all 10 dashboard pages.

## 3. Genuine AI Mistakes Caught During the Build
1. **The +6 Hour Refund Timestamp Trap (`0%` Night Refunds Bug)**:
   - *What went wrong*: When I first checked refund rates by grouping `REFUNDED` (`-R`) rows on their own `created_at` hour, the query reported **0 night refunds** even though 1,357 night orders had refunds.
   - *Why it happened*: Inspecting `(refund.created_at - parent.created_at)` showed every refund row in this dataset is stamped **exactly 6.0 hours after** its parent order. Night orders (`00:00–03:59`) got refunds stamped at `06:00–09:59`, while evening orders (`18:00–21:59`) got refunds stamped at `00:00–03:59` (`2,946` misclassified rows).
   - *How I fixed it*: Linked every `-R` row to its parent `order_id` in `src/data_cleaning.py`, inheriting `parent_is_night` and `parent_since_launch` to recover the true **2.72% night refund rate** vs **1.81% day**.
2. **DuckDB `BinderException` on Mixed Timestamps (`Q11`)**:
   - *What went wrong*: DuckDB's `read_csv_auto` inferred `created_at` on `raw_orders` as a timestamp type, causing `created_at LIKE '%Z'` in `Q11` to crash with a `BinderException`.
   - *How I fixed it*: Registered `raw_orders` with `all_varchar=true` in `src/validation.py` so raw ISO `'Z'` UTC strings and local IST strings can be audited cleanly before conversion.
3. **Missing `pandas` Import & Unwrapped PDF Tables**:
   - *What went wrong*: Early drafts of `p2_city_intelligence.py` and `p3_unit_economics.py` missed `import pandas as pd`, `p3` missed `day_or_night` on the hourly slice, and ReportLab `Table` cells overflowed column widths when passed plain strings instead of `Paragraph` objects.
   - *How I fixed it*: Added `import pandas as pd`, derived `day_or_night` on the hourly dataframe, wrapped all PDF table cells in `Paragraph(...)`, and visually inspected the rendered PDF pages.

## 4. Remaining Limitations
- All SKUs share a flat 22% gross margin assumption from `cost_sheet.json`—category-level margin optimization isn't possible without item-level COGS.
- If perishable refunded groceries are written off 100% rather than losing only the 22% margin, night CM worsens from `-INR 21.52` to `-INR 34.44/order` (shown explicitly in the sensitivity table).
- With 56 post-launch days, Holt-Winters captures weekly seasonality (`3.05%` WAPE) but cannot model multi-month or holiday cycles.
