# Interview Preparation Guide — Zippto Night Owl Analytics

Beginner-friendly yet technically rigorous Q&A covering every architecture, SQL, statistical, and business decision in the project.

---

### 1. Project Architecture
**Q: How is the project structured and why?**
- **Answer**: We follow a clean layered analytics engineering pattern: `data/raw` (immutable source files) → `src/data_cleaning.py` → `data/cleaned/*.parquet` (standardized analytical tables) → `sql/` + `src/` (DuckDB SQL, Unit Economics, Experimentation, Forecasting, Gen AI SQL Assistant) → `dashboard/` (Streamlit multipage BI app) + `reports/` (PDF executive report and 1-page CFO memo). Separating data preparation from visualization keeps the Streamlit dashboard fast (<1s startup via Parquet caching) and ensures SQL, Python, and dashboard numbers never diverge.

### 2. Data Cleaning Decisions
**Q: What raw data issues did you find in `orders.csv` (340,249 rows) and how did you resolve them?**
- **Answer**: We resolved five issues: (1) `102,224` `legacy_pos` rows had UTC timestamps (`Z`) mixed with `238,025` `app` IST rows; (2) `102,359` rows had non-standard city spellings (`Bombay`, `BLR`, `Bangalore`, `Gurgaon`, `Hyd`, lowercase); (3) `3,702` duplicate `order_id` rows (`1,133` exact duplicates + `2,569` cross-system `app`/`legacy_pos` replays); (4) `917` synthetic `C_TEST_QA` test rows (`is_test=True`); and (5) `10,005` unique `-R` refund rows and `8,661` unique cancelled orders. Removing duplicates, test orders, refunds, and cancellations left **316,981** clean delivered orders.

### 3. SQL Queries & DuckDB
**Q: Why use DuckDB alongside Pandas?**
- **Answer**: DuckDB runs analytical SQL directly on CSV and Parquet files in-memory with zero server setup, making it ideal for 8 GB RAM laptops and Streamlit Community Cloud. In `src/validation.py`, we register `raw_orders` with `all_varchar=true` so raw `'Z'` timestamps aren't silently coerced before inspection, and we cross-check all 12 DuckDB answers against Pandas in `tests/test_metrics.py`.

### 4. Python Libraries
**Q: What role does each library play?**
- **Answer**: `pandas`/`numpy` handle cleaning and vectorized aggregation; `duckdb` executes analytical SQL; `scipy.stats` runs Welch t-tests and chi-square SRM checks; `statsmodels` fits Holt-Winters Exponential Smoothing; `plotly` powers interactive dark-theme charts; `streamlit` serves the BI app; `sqlparse` enforces read-only SQL guardrails; `reportlab` + `matplotlib` generate the PDFs; `pytest` automates verification.

### 5. UTC and IST Conversion
**Q: Why was UTC-to-IST conversion critical for Night Owl?**
- **Answer**: Night orders are defined as `00:00–04:00 IST`. Because IST is `UTC + 05:30`, a daytime morning order placed at `06:30 IST` (`01:00 UTC`) in `legacy_pos` would look like a `01:00` night order if UTC wasn't shifted `+05:30`! We verified 100% of `legacy_pos` timestamps ended with `'Z'` and converted them to naive IST before hour extraction.

### 6. Refund Handling
**Q: What hidden trap existed in the refund rows?**
- **Answer**: Refund rows have `order_id` ending in `-R` (e.g., `O0306630-R`), negative GMV (`-20%` to `-100%` of parent GMV), and timestamps stamped **exactly 6 hours after** the parent delivered order! That means a 01:00 IST night order gets its refund stamped at 07:00 IST (daytime), and a 20:00 IST day order gets its refund stamped at 02:00 IST (nighttime). Grouping refunds by their own timestamp yields **0% night refunds**. Linking `-R` rows to their parent `order_id` revealed the true **2.72% night refund rate** vs **1.81% day refund rate**.

### 7. Contribution Margin
**Q: How is Contribution Margin calculated?**
- **Answer**: Following `cost_sheet.json`, `Net Revenue = 22% * (GMV - discount) + delivery_fee`. From Net Revenue we subtract hourly `rider_cost` (`INR 58` at 00–03h vs `INR 34` daytime), `INR 7` packaging cost, and `INR 2,300` per night-enabled store-night. Daytime earns **+INR 97.17/order**, while Night loses **-INR 21.52/order** (`-INR 631,513` total).

### 8. Fixed Cost Allocation (Zero-Order Store-Nights)
**Q: Why build a complete `store_nights` calendar grid instead of grouping orders?**
- **Answer**: If a store stays open from 00:00–04:00 IST and gets 0 orders on a given night (or within a filtered slice), grouping `orders` alone drops that `INR 2,300` fixed cost! Building the Cartesian grid of `16 night-enabled stores × 56 launch nights = 896 store-nights` guarantees every `INR 2,300` fixed night cost (`INR 2,060,800` total) is accounted for.

### 9. A/B Testing (Intention-to-Treat)
**Q: Why include users with zero orders in the denominator (ITT)?**
- **Answer**: Randomization happens at assignment (`21,098` free delivery vs `20,902` control = `42,000` users). Filtering to only buyers introduces selection bias because the treatment itself can change who buys. Using all assigned users preserves unbiased causal estimation.

### 10. P-Values, Confidence Intervals & Hypothesis Testing
**Q: How do you interpret `p = 1.66e-10` vs `p = 0.377` and statistical vs business significance?**
- **Answer**: A p-value is the probability of observing a difference at least as extreme as the data if the null hypothesis (no effect) were true. At `alpha = 0.05`:
  - Night conversion rate (`21.53%` vs `21.18%`, `p = 0.377`) is **not statistically significant**—free delivery didn't recruit new night buyers.
  - Night orders/user (`0.7467` vs `0.6501`, `+14.85%`, `p = 1.66e-10`, bootstrap 95% CI `[+0.067, +0.126]`) is **statistically significant**, **yet commercially negative** because waiving the INR 25 delivery fee reduced variable CM per user by **-30.96%** (`p = 5.5e-48`). Never confuse statistical significance with profitability!

### 11. Randomization Checks & SRM
**Q: How did you validate the A/B test wasn't broken?**
- **Answer**: We ran Sample Ratio Mismatch (`chi-square p = 0.3389` vs 50/50), City balance (`p = 0.4925`), and pre-launch 8-week order & GMV balance (`p = 0.8257` and `p = 0.5337`, all SMDs `< 0.007`), proving clean randomization.

### 12. Novelty Effect
**Q: What happened week-by-week in the experiment?**
- **Answer**: Free delivery produced a classic **novelty decay**: Week 9 lift was **+36.57%** (`p < 0.0001`), Week 10 **+27.19%**, Weeks 11–14 **+10% to +14%**, Week 15 **+7.47%** (`p = 0.062`, insignificant), and Week 16 **-0.03%** (`p = 0.994`, zero lift). Long-term run-rate engagement gain is effectively zero.

### 13. Forecasting & Daytime Cross-Shopping
**Q: How did you forecast 4-week night demand without leakage?**
- **Answer**: Using the 56 post-launch days (`2026-09-28` to `2026-11-22`), we held out the final 14 days chronologically and compared Seasonal Naive (`t-7`), 7-Day Moving Average, and Holt-Winters ETS. Holt-Winters won (`MAE 15.49`, `RMSE 20.27`, `WAPE 3.05%`), projecting **14,157 orders** over the next 28 days (~506/night). For daytime cross-shopping, controlling for equal observation windows showed night buyers placed `3.439` day orders vs `3.437` for non-night buyers (`p = 0.9602`)—no halo effect.

### 14. Dashboard Design & AI SQL Validation
**Q: How does Ask Night Owl prevent hallucinated metrics or unsafe SQL?**
- **Answer**: It never guesses numbers from LLM weights. It maps natural language to verified DuckDB SQL (or accepts custom SQL), enforces single-statement `SELECT`/`WITH` validation via `sqlparse`, runs the query directly on `orders_delivered`/`store_nights`, and formats the narrative directly from the returned dataframe.

### 15. Business Recommendations
**Q: What is your final recommendation to the CFO?**
- **Answer**: **Stop free night delivery immediately** and **pause Hyderabad & Gurugram night operations**, keeping **Bengaluru & Mumbai**. Restoring the INR 25 fee drops store-night break-even from `47.2` to `37.1` orders—immediately making Bengaluru (`45.0` orders/store-night) and Mumbai (`40.1`) profitable while cutting `-INR 529K` in 8-week losses from Hyderabad and Gurugram.

### 16. Walkthrough Deep Dive: Could the Experiment Result Be Wrong?
**Q: If an interviewer challenges whether the A/B experiment result could be wrong, what 4 risks do you discuss?**
- **Answer**:
  1. **SUTVA / Shared Rider Interference**: Both arms share the same 240 riders and 16 dark stores. In Week 9 when treatment spiked `+36.6%`, shared rider capacity could create slight spillover onto control—though night SLA stayed at `80.3%` on-time, indicating ample capacity.
  2. **Novelty Effect Mistaken for Steady State**: Using the pooled 8-week `+14.85%` lift to forecast future demand would be wrong because weekly lift decayed to `-0.03%` (`p = 0.994`) by Week 16.
  3. **Zero-Inflated Skewness**: With `~78.5%` zero-order users, parametric t-tests can be sensitive if sample sizes were small; we verified with 1,500-resample user-level bootstrap 95% CIs (`[+0.067, +0.126]`).
  4. **Post-Treatment Conditioning on Buyer Metrics**: Order-level AOV (`p = 0.707`) and refund incidence (`p = 0.599`) condition on ordering, though conversion barely differed (`21.53%` vs `21.18%`, `p = 0.377`), keeping selection bias minimal.
