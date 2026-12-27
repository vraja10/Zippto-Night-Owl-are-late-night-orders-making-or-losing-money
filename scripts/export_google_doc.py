"""Generate Google-Docs-ready Markdown and HTML report from verified processed outputs."""

import html
from pathlib import Path
import pandas as pd

from src.config import PROCESSED_DIR, REPORTS_DIR, SQL_DIR


def _df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        vals = [str(row[c]).replace("\n", " ").replace("|", "\\|") for c in cols]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _df_to_html(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    th = "".join(f"<th>{html.escape(str(c))}</th>" for c in cols)
    rows_html = []
    for _, row in df.iterrows():
        tds = "".join(f"<td>{html.escape(str(row[c]))}</td>" for c in cols)
        rows_html.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(rows_html)}</tbody></table>"


def build_google_doc_exports() -> tuple[Path, Path]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    dq = pd.read_csv(PROCESSED_DIR / "data_quality_report.csv")
    ba = pd.read_csv(PROCESSED_DIR / "business_answers.csv")
    ue_dn = pd.read_csv(PROCESSED_DIR / "ue_day_vs_night.csv")
    ue_hb = pd.read_csv(PROCESSED_DIR / "ue_hour_band.csv").sort_values("hour_band")
    ue_cn = pd.read_csv(PROCESSED_DIR / "ue_city_night.csv")
    ue_be = pd.read_csv(PROCESSED_DIR / "ue_breakeven.csv")
    ue_sens = pd.read_csv(PROCESSED_DIR / "ue_sensitivity.csv")
    exp_rand = pd.read_csv(PROCESSED_DIR / "exp_randomization.csv")
    exp_m = pd.read_csv(PROCESSED_DIR / "exp_metrics.csv")
    exp_nov = pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv")
    fc_comp = pd.read_csv(PROCESSED_DIR / "forecast_model_comparison.csv")
    fc_wk = pd.read_csv(PROCESSED_DIR / "forecast_weekly.csv")
    beh = pd.read_csv(PROCESSED_DIR / "night_vs_daytime_behavior.csv")
    ai_md = (REPORTS_DIR / "ai_judgment.md").read_text(encoding="utf-8")

    # Format clean subsets for tables
    ue_dn_fmt = ue_dn[["day_or_night", "orders", "gross_gmv", "discounts", "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution_margin", "cm_per_order"]].round(2)
    ue_hb_fmt = ue_hb[["hour_band", "orders", "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution_margin", "cm_per_order"]].round(2)
    ue_cn_fmt = ue_cn[["city", "orders", "store_nights", "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution_margin", "cm_per_order"]].round(2)
    exp_m_fmt = exp_m[["metric", "analysis_basis", "treatment_mean", "control_mean", "relative_lift_pct", "boot_ci95_low", "boot_ci95_high", "p_value", "significant_0_05"]]

    md_sections = [
        "# Zippto Night Owl Analytics — Complete Executive Report & CFO Memo",
        "**Project:** Zippto Night Owl (00:00–04:00 IST) | **Dataset:** `zippto_night_owl_v1.1` (16 Weeks: 03 Aug – 22 Nov 2026; Night Launch: 28 Sep 2026) | **Stack:** Python, DuckDB SQL, Pandas, SciPy, Statsmodels, Plotly, Streamlit",
        "---",
        "## Executive CFO Memorandum (1-Page Decision Summary)",
        "**TO:** Chief Financial Officer | **FROM:** Data Analyst (Gen AI) | **SUBJECT:** Night Delivery Profitability & Free-Delivery Experiment Readout",
        "### Executive Decision",
        "**STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.** Do **not** expand night operations under the current model: Night Owl loses **INR 21.52 per order (-INR 631,513.43 total)** across 29,343 night orders in Weeks 9–16, compared to **+INR 97.17 per order** during daytime. Restoring the INR 25 night delivery fee cuts per-store-night break-even from **47.2 to 37.1 orders**, making Bengaluru (45.0 orders/store-night) and Mumbai (40.1) profitable immediately while pausing Hyderabad and Gurugram.",
        "### Three Strongest Pieces of Evidence",
        "1. **Negative Night Unit Economics:** Night orders generate INR 475.08 AOV (vs INR 575.30 day), incur INR 58/order rider cost (vs INR 34 day) + INR 7 packaging + INR 2,060,800 store-night fixed cost (`896` store-nights × INR 2,300), yielding **-INR 21.52/order** (or **-INR 24.36 to -INR 34.44/order** under refund-loss sensitivity).",
        "2. **Free-Delivery Experiment Failed Commercially:** Pooled ITT lift of **+14.85%** (`0.7467` vs `0.6501` night orders/user, `p = 1.66e-10`) showed zero conversion gain (`21.53%` vs `21.18%`, `p = 0.377`), decayed via novelty from **+36.57% (W9)** down to **-0.03% (W16, `p = 0.994`)**, and reduced night variable CM per assigned user by **-30.96%** (`p = 5.5e-48`).",
        "3. **Severe City Polarization:** **Hyderabad** (`-INR 52.14/order`, `22.59` orders/store-night) and **Gurugram** (`-INR 50.65/order`, `23.39`) drive **83.8%** of total night losses (`-INR 529.3K`), whereas **Bengaluru** (`-INR 1.77/order`, `44.96`) and **Mumbai** (`-INR 9.41/order`, `40.06`) are already above the 37.1 paid-delivery break-even.",
        "### Strategic Decisions & Risks",
        "- **Expand?** No | **Continue current model?** No | **Stop free delivery?** Yes | **Restrict cities?** Yes — pause Hyderabad & Gurugram; keep Bengaluru & Mumbai | **Optimize costs/pricing?** Yes — restore INR 25 fee and test INR 599 MOV free-delivery threshold.",
        "- **Financial & Operational Risks:** Higher night refund rate (2.72% vs 1.81% day) could widen losses if spoiled inventory is written off 100%; removing free delivery may cause ~15% short-term repeat softening; rider availability at 00:00–04:00 must protect >75% SLA.",
        "---",
        "## M1. Data Quality & Cleaning Audit",
        "Every raw record in `orders.csv` (`340,249` rows) was audited and reconciled with zero row loss:",
        _df_to_md(dq),
        "**Critical Discovery (Refund Timestamp Lag):** Every `-R` refund row (`10,005` unique rows) is stamped **exactly 6.0 hours after** its parent delivered order. Grouping refunds by their own `created_at` misclassifies 100% of night refunds into 06:00–09:59 IST (`0%` night refund rate). Linking `-R` rows to their parent `order_id` restores the true **2.72% night refund rate**.",
        "---",
        "## M2. Unit Economics & Break-Even Analysis",
        "### Day vs Night P&L Since Launch",
        _df_to_md(ue_dn_fmt),
        "### Unit Economics by Hour Band (IST)",
        _df_to_md(ue_hb_fmt),
        "### Night Unit Economics by City (Including 224 Store-Nights per City)",
        _df_to_md(ue_cn_fmt),
        "### Break-Even Volume per Store-Night (Fixed Cost = INR 2,300/night)",
        _df_to_md(ue_be),
        "### Refund Accounting Sensitivity (Night Orders)",
        _df_to_md(ue_sens),
        "---",
        "## M3. All 12 Business Questions (DuckDB SQL & Verified Answers)",
        _df_to_md(ba[["question_id", "business_question", "answer", "business_interpretation"]]),
        "### SQL Queries (Q1–Q12)",
    ]
    for _, r in ba.iterrows():
        md_sections.append(f"**{r['question_id']}. {r['business_question']}** — *{r['answer']}*\n```sql\n{r['sql_query']}\n```")

    md_sections.extend([
        "---",
        "## M4. Free-Delivery A/B Experiment Readout",
        "### Randomization & SRM Validation",
        _df_to_md(exp_rand),
        "### Intention-to-Treat & Order-Level Experiment Metrics (alpha = 0.05)",
        _df_to_md(exp_m_fmt),
        "### Weekly Novelty Decay (Weeks 9–16)",
        _df_to_md(exp_nov),
        "### Could the Experiment Result Be Wrong? (Methodological Risks)",
        "1. **Shared Rider-Pool Spillover (SUTVA):** Both arms share 240 riders and 16 night stores; early-week treatment spikes (+36.6% in W9) could lightly affect control delivery times, though night SLA remained high at 80.3%.",
        "2. **Novelty vs Steady State:** Pooled 8-week lift (+14.85%) overstates steady-state impact because lift decayed to -0.03% (p = 0.994) by Week 16.",
        "3. **Zero-Inflated Skewness:** ~78.5% zero-order users verified via 1,500-resample user-level bootstrap 95% CIs (`[+0.067, +0.126]`).",
        "---",
        "## Bonus Analyses",
        "### 1. Do Night Customers Order More During the Day?",
        _df_to_md(beh),
        "After aligning all 42,000 customers on equal pre-launch (W1–W8) and post-launch (W9–W16) windows, night buyers placed **3.4391** post-launch daytime orders vs **3.4373** for non-night buyers (`p = 0.9602`)—no daytime halo effect.",
        "### 2. Four-Week Night Demand Forecast (Holt-Winters ETS)",
        _df_to_md(fc_comp),
        "\n",
        _df_to_md(fc_wk),
        "### 3. Ask Night Owl Natural-Language SQL Assistant",
        "Implemented in `src/ai_assistant.py` and `dashboard/pages/p8_ask_night_owl.py` with `sqlparse` single-statement read-only `SELECT`/`WITH` validation and zero-API-key execution against DuckDB.",
        "---",
        "## M7. AI Judgment Report",
        ai_md,
    ])

    md_path = REPORTS_DIR / "google_doc_report.md"
    md_path.write_text("\n\n".join(md_sections) + "\n", encoding="utf-8")

    # Build clean Google-Docs-paste-ready HTML version
    html_body = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Zippto Night Owl Analytics Report</title>",
        "<style>body{font-family:Arial,Helvetica,sans-serif;max-width:960px;margin:28px auto;line-height:1.45;color:#111827;}",
        "h1{color:#0F172A;border-bottom:2px solid #4F46E5;padding-bottom:6px;}h2{color:#1E3A8A;margin-top:26px;}h3{color:#334155;}",
        "table{border-collapse:collapse;width:100%;margin:12px 0;font-size:12.5px;}th,td{border:1px solid #CBD5E1;padding:6px 8px;text-align:left;vertical-align:top;}",
        "th{background:#0F172A;color:#FFFFFF;}tr:nth-child(even){background:#F8FAFC;}",
        "pre{background:#F1F5F9;border:1px solid #CBD5E1;padding:10px;font-size:11.5px;white-space:pre-wrap;}",
        ".callout{background:#EEF2FF;border-left:4px solid #4F46E5;padding:10px 14px;margin:12px 0;}</style></head><body>",
        "<h1>Zippto Night Owl Analytics — Complete Executive Report &amp; CFO Memo</h1>",
        "<p><strong>Dataset:</strong> zippto_night_owl_v1.1 (16 Weeks: 03 Aug – 22 Nov 2026; Night Launch: 28 Sep 2026) | <strong>Stack:</strong> Python, DuckDB SQL, Pandas, SciPy, Statsmodels, Plotly, Streamlit</p>",
        "<h2>M6. Executive CFO Memorandum (1-Page Decision Summary)</h2>",
        "<div class='callout'><strong>Executive Decision: STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.</strong> "
        "Night Owl loses <strong>INR 21.52 per order (-INR 631,513.43 total)</strong> across 29,343 night orders, vs +INR 97.17/order daytime. "
        "Restoring the INR 25 fee cuts store-night break-even from 47.2 to <strong>37.1 orders</strong>, making Bengaluru (45.0) and Mumbai (40.1) profitable immediately while pausing Hyderabad and Gurugram.</div>",
        "<p><strong>Three Strongest Evidence Pillars:</strong> (1) Negative Night Unit Economics (-INR 21.52/order baseline; -INR 24.36 to -INR 34.44 refund-adjusted); "
        "(2) Free-delivery experiment failed commercially (+14.85% pooled lift decayed to -0.03% by W16, flat conversion p=0.377, -30.96% CM/user); "
        "(3) City polarization (Hyderabad -INR 52.14/order &amp; Gurugram -INR 50.65/order drive 83.8% of night losses).</p>",
        "<p><strong>Risks &amp; Next Steps:</strong> Higher night refund rate (2.72% vs 1.81% day), ~15% volume elasticity when ending free delivery, and maintaining &gt;75% night SLA. Action: end free delivery, pause HYD/GUR, test INR 599 MOV threshold in BLR/MUM.</p>",
        "<h2>M1. Data Quality &amp; Cleaning Audit</h2>",
        "<p>Audited 340,249 raw order rows with 100% row conservation down to 316,981 delivered orders. Critically, every -R refund row is stamped +6.0 hours after its parent order, requiring parent-order join attribution.</p>",
        _df_to_html(dq),
        "<h2>M2. Unit Economics &amp; Break-Even Analysis</h2>",
        "<h3>Day vs Night P&amp;L Since Launch</h3>", _df_to_html(ue_dn_fmt),
        "<h3>Unit Economics by Hour Band (IST)</h3>", _df_to_html(ue_hb_fmt),
        "<h3>Night Unit Economics by City</h3>", _df_to_html(ue_cn_fmt),
        "<h3>Break-Even Volume per Store-Night</h3>", _df_to_html(ue_be),
        "<h3>Refund Accounting Sensitivity</h3>", _df_to_html(ue_sens),
        "<h2>M3. All 12 Business Questions (DuckDB SQL &amp; Verified Answers)</h2>",
        _df_to_html(ba[["question_id", "business_question", "answer", "business_interpretation"]]),
        "<h3>Executable DuckDB SQL Queries (Q1–Q12)</h3>",
    ]
    for _, r in ba.iterrows():
        html_body.append(f"<p><strong>{html.escape(r['question_id'])}. {html.escape(r['business_question'])}</strong> — {html.escape(r['answer'])}</p><pre>{html.escape(r['sql_query'])}</pre>")

    html_body.extend([
        "<h2>M4. Free-Delivery A/B Experiment Readout</h2>",
        "<h3>Randomization &amp; SRM Validation</h3>", _df_to_html(exp_rand),
        "<h3>Hypothesis Tests &amp; Bootstrap Confidence Intervals</h3>", _df_to_html(exp_m_fmt),
        "<h3>Weekly Novelty Effect Decay (W9–W16)</h3>", _df_to_html(exp_nov),
        "<h2>Bonus Analyses (Cross-Shopping, 4-Week Forecast, Ask Night Owl)</h2>",
        "<h3>Do Night Customers Order More During the Day?</h3>", _df_to_html(beh),
        "<h3>4-Week Night Demand Forecast (Holt-Winters ETS)</h3>", _df_to_html(fc_comp), _df_to_html(fc_wk),
        "<h2>M7. AI Judgment Report</h2>",
        "<p><strong>Where AI Helped:</strong> Pipeline scaffolding, DuckDB SQL authoring, statistical bootstrap/Holt-Winters modeling, Streamlit dashboard &amp; ReportLab PDF generation.<br/>"
        "<strong>How Checked:</strong> Independent Pandas cross-check assertions against DuckDB SQL (`tests/test_metrics.py`), 10-test pytest suite, and 10-page Streamlit `AppTest`.<br/>"
        "<strong>Genuine Mistakes Caught &amp; Fixed:</strong> (1) +6.0h refund timestamp offset causing 0% naive night refund rate—fixed via parent `order_id` join; (2) DuckDB `BinderException` on `created_at LIKE '%Z'`—fixed with `all_varchar=true` on `raw_orders`; (3) Missing `pandas` import in `p2`/`p3` dashboard modules.</p>",
        "</body></html>",
    ])
    html_path = REPORTS_DIR / "google_doc_report.html"
    html_path.write_text("\n".join(html_body), encoding="utf-8")
    return md_path, html_path


if __name__ == "__main__":
    mp, hp = build_google_doc_exports()
    print("Generated:", mp)
    print("Generated:", hp)
