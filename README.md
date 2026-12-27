# Zippto Night Owl — Profitability, Unit Economics & A/B Readout

Eight weeks ago, Zippto launched **Night Owl** (`00:00–04:00 IST`) across 16 night-enabled dark stores in Bengaluru, Mumbai, Gurugram, and Hyderabad, while running a 50/50 free-delivery A/B test on 42,000 users. The CFO believes nights burn cash; Growth believes free delivery builds habit. This repository settles that debate using 16 weeks of order, refund, cost, and experiment data (`zippto_night_owl_v1.1`).

---

## Executive Verdict

- **Do night orders make or lose money?** They **lose money**: **-INR 21.52 per night order** (**-INR 631,513.43** total loss across 29,343 night orders in Weeks 9–16), compared to **+INR 97.17 per order** during daytime.
- **Did free delivery build a durable habit?** **No.** While pooled ITT frequency rose `+14.85%` (`p = 1.66e-10`), conversion barely budged (`21.53%` vs `21.18%`, `p = 0.377`), weekly lift decayed from **`+36.57%` in Week 9 down to `-0.03%` (`p = 0.994`) by Week 16**, and variable CM per assigned user dropped **`-30.96%`**.
- **What should Zippto do next?** **Stop free night delivery immediately**, **pause night stores in Hyderabad (`-INR 52.14/order`) and Gurugram (`-INR 50.65/order`)**, and **keep Bengaluru (`45.0` orders/store-night) and Mumbai (`40.1`)**, which both cross the `37.1` orders/store-night break-even the moment the INR 25 delivery fee is restored.

---

## Key Cleaning Decisions (340,249 Raw Rows → 316,981 Delivered Orders)

1. **UTC-to-IST Timestamp Fix (`102,224` UTC rows)**: `legacy_pos` records (`30.04%`) arrive in ISO-8601 UTC (`Z`) while `app` rows arrive in IST. Shifting UTC `+05:30` before extracting `00:00–03:59` prevents morning orders from leaking into the night window.
2. **Duplicate Removal (`3,702` duplicate `order_id` rows)**: Removed `1,133` exact duplicates plus `2,569` cross-system `app`/`legacy_pos` replays (`3,685` non-test, `17` test).
3. **City Standardization (`102,359` corrections)**: Normalized `Bombay`/`mumbai` → `Mumbai`, `BLR`/`Bangalore`/`bengaluru` → `Bengaluru`, `Gurgaon`/`gurugram` → `Gurugram`, `Hyd`/`hyderabad` → `Hyderabad`.
4. **Test & Cancelled Exclusions**: Removed `917` synthetic `C_TEST_QA` rows (`900` unique IDs) and excluded `8,661` unique `CANCELLED` orders from delivered metrics.
5. **Parent-Linked Refunds (`10,005` unique `-R` rows)**: Every refund row is stamped **+6 hours after** its parent order, so grouping by refund `created_at` misclassifies night refunds into daytime. Linking `-R` rows back to parent `order_id` recovers the true **2.72% night refund rate** vs **1.81% day**.

---

## Consolidated 12 Business Answers (DuckDB SQL)

| ID | Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders across all 16 weeks | **316,981** |
| **Q2** | Net GMV by city since launch (ranked) | #1 **Bengaluru** (INR 32,123,771.74), #2 **Mumbai** (INR 29,164,027.49), #3 **Gurugram** (INR 17,017,372.66), #4 **Hyderabad** (INR 16,815,852.52) |
| **Q3** | Night share of post-launch orders | **16.89%** (`29,343 / 173,726`) |
| **Q4** | Average Order Value (Night vs Day) | Night: **INR 475.08** \| Day: **INR 575.30** |
| **Q5** | On-Time SLA % (Night vs Day) | Night: **80.31%** \| Day: **66.58%** |
| **Q6** | Contribution Margin / Order (incl. 896 store-nights) | Night: **-INR 21.52/order** \| Day: **+INR 97.17/order** |
| **Q7** | Most negative Night CM city | **Hyderabad** (`-INR 52.14/night order`) |
| **Q8** | Night repeat rate (`2+` night orders) | **85.72%** (`7,687 / 8,968` night buyers) |
| **Q9** | Refund rate (% of GMV, Night vs Day) | Night: **2.72%** \| Day: **1.81%** |
| **Q10** | Duplicate order rows removed | **3,702** (`3,685` non-test, `17` test) |
| **Q11** | Raw rows stamped in UTC | **102,224** (`30.04%`) |
| **Q12** | Experiment night orders/user & lift | Free Delivery: **0.7467** \| Control: **0.6501** (**+14.85%** lift) |

---

## Architecture & Repository Layout

```mermaid
flowchart LR
    A["Raw CSV & JSON<br/>(340,249 raw rows)"] --> B["Cleaning & Audit<br/>src/data_cleaning.py"]
    B --> C["Cleaned Parquet<br/>data/cleaned/*.parquet"]
    C --> D["DuckDB SQL<br/>sql/01..04_*.sql"]
    C --> E["Unit Econ / A/B / Forecast<br/>src/*.py"]
    D --> F["Ask Night Owl Chat<br/>src/ai_assistant.py"]
    E --> G["Streamlit Platform<br/>app.py (10 Pages)"]
    F --> G
    E --> H["PDF & Google Doc Exports<br/>reports/"]
```

- **App Entrypoint**: [app.py](app.py) (`Night Owl Executive Intelligence Platform`, 10 pages, no login)
- **SQL Queries**: [sql/01_data_quality.sql](sql/01_data_quality.sql), [sql/02_business_questions.sql](sql/02_business_questions.sql), [sql/03_unit_economics.sql](sql/03_unit_economics.sql), [sql/04_experiment_analysis.sql](sql/04_experiment_analysis.sql)
- **Notebook**: [notebooks/exploratory_analysis.ipynb](notebooks/exploratory_analysis.ipynb) (works both in-repo and standalone in Colab)
- **Reports**: [reports/final_report.pdf](reports/final_report.pdf) (includes CFO Memo), [reports/cfo_memo.pdf](reports/cfo_memo.pdf), [reports/business_answers.md](reports/business_answers.md), [reports/google_doc_report.html](reports/google_doc_report.html), [reports/ai_judgment.md](reports/ai_judgment.md), [reports/interview_prep.md](reports/interview_prep.md)
- **Tests**: [tests/test_cleaning.py](tests/test_cleaning.py), [tests/test_metrics.py](tests/test_metrics.py), [tests/test_experiment.py](tests/test_experiment.py) (`10 passed`)

---

## Running Locally & Deploying (Windows PowerShell)

```powershell
# 1. Install dependencies
cd zippto-night-owl-analytics
pip install -r requirements.txt

# 2. Re-run full pipeline (cleaning, SQL, unit econ, experiment, forecast, PDFs)
$env:PYTHONPATH = "."
python scripts/run_pipeline.py

# 3. Run tests
python -m pytest -v

# 4. Launch Streamlit dashboard locally
python -m streamlit run app.py
```

**Streamlit Community Cloud**: Push this repo publicly to GitHub (cleaned Parquet & processed CSVs are tracked so the 35 MB raw `orders.csv` isn't needed on Cloud), open [share.streamlit.io](https://share.streamlit.io), select `app.py`, and deploy publicly without login.
