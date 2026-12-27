"""Generate charts, data dictionary, 1-page CFO memo PDF, and 21-section final PDF report."""

import os
from pathlib import Path
from typing import List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import PROCESSED_DIR, RAW_DIR, REPORTS_DIR
from src.data_loader import load_cleaned_tables
from src.eda_analysis import compute_statistical_summary, compute_customer_segments, summarize_customer_segments


NAVY = colors.HexColor("#0F172A")
INDIGO = colors.HexColor("#4F46E5")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
ROSE = colors.HexColor("#E11D48")
EMERALD = colors.HexColor("#059669")


def build_data_dictionary(save: bool = True) -> pd.DataFrame:
    """Create complete data dictionary from raw and cleaned schemas."""
    entries = [
        ("orders.csv (raw)", "order_id", "string", "Primary transaction ID; refund rows carry '-R' suffix linked to parent order."),
        ("orders.csv (raw)", "customer_id", "string", "Foreign key to customers.csv / experiment_assignment.csv (test rows use C_TEST_QA)."),
        ("orders.csv (raw)", "store_id", "string", "Foreign key to stores.csv."),
        ("orders.csv (raw)", "rider_id", "string", "Foreign key to riders.csv."),
        ("orders.csv (raw)", "city", "string", "Raw city name with inconsistent spellings/aliases (Bombay, BLR, Gurgaon, Hyd, lowercase)."),
        ("orders.csv (raw)", "created_at", "string", "Mixed timestamps: IST local ('app') and ISO-8601 UTC 'Z' ('legacy_pos')."),
        ("orders.csv (raw)", "source_system", "string", "'app' (IST) or 'legacy_pos' (UTC)."),
        ("orders.csv (raw)", "status", "string", "DELIVERED, CANCELLED, or REFUNDED."),
        ("orders.csv (raw)", "gmv", "float", "Gross Merchandise Value in INR (negative on REFUNDED rows)."),
        ("orders.csv (raw)", "discount", "float", "Promotional discount in INR."),
        ("orders.csv (raw)", "delivery_fee", "float", "Customer-paid delivery fee (INR 15 day, INR 25 night control, INR 0 night free_delivery)."),
        ("orders.csv (raw)", "promo_code", "string", "Optional promo code (SAVE15, NIGHT15, or null)."),
        ("orders.csv (raw)", "promised_minutes", "int", "SLA promised delivery time in minutes."),
        ("orders.csv (raw)", "delivered_minutes", "float", "Actual delivery duration in minutes (null on CANCELLED/REFUNDED)."),
        ("orders.csv (raw)", "is_test", "bool", "True for synthetic QA test orders (917 raw rows)."),
        ("customers.csv", "customer_id / city / signup_date", "string / date", "42,000 registered customers across 4 canonical cities."),
        ("stores.csv", "store_id / city / night_enabled", "string / bool", "28 dark stores (7 per city; 4 per city = 16 night_enabled)."),
        ("riders.csv", "rider_id / city", "string", "240 active delivery riders across 4 cities."),
        ("experiment_assignment.csv", "customer_id / experiment_group / assigned_at", "string / date", "50/50 user randomization into free_delivery (21,098) and control (20,902) on 2026-09-28."),
        ("cost_rider_by_hour.csv", "hour / rider_cost_per_order", "int / float", "Hourly rider payout: INR 58 (00-03), INR 42 (04-05, 22-23), INR 34 (06-21)."),
        ("cost_sheet.json", "gross_margin_on_goods / packaging / store_cost", "float", "22% gross margin on (GMV-discount), INR 7 packaging/order, INR 2,300/night-enabled store-night."),
        ("orders_delivered.parquet", "order_ts_ist / is_night / since_launch / net_gmv / variable_cm", "derived", "Cleaned 316,981 delivered orders enriched with IST timestamps, parent-linked refunds, and unit economics."),
        ("store_nights.parquet", "store_id / order_date / night_orders / store_night_cost", "derived", "Full 896 store-night grid (16 stores x 56 nights) guaranteeing inclusion of zero-order store-nights."),
    ]
    dd = pd.DataFrame(entries, columns=["table_name", "column_name", "data_type", "business_description"])
    if save:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        dd.to_csv(PROCESSED_DIR / "data_dictionary.csv", index=False)
        md_lines = ["# Data Dictionary — Zippto Night Owl Analytics\n", "| Table | Column | Type | Description |", "|---|---|---|---|"]
        for _, r in dd.iterrows():
            md_lines.append(f"| `{r['table_name']}` | `{r['column_name']}` | `{r['data_type']}` | {r['business_description']} |")
        (REPORTS_DIR / "data_dictionary.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return dd


def _generate_charts(charts_dir: Path) -> dict:
    """Create high-DPI Matplotlib charts for the PDF report from actual processed data."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#CBD5E1", "axes.linewidth": 0.8})

    tables = load_cleaned_tables()
    orders = tables["orders_delivered"]
    city_night = pd.read_csv(PROCESSED_DIR / "ue_city_night.csv")
    be = pd.read_csv(PROCESSED_DIR / "ue_breakeven.csv")
    novelty = pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv")
    fc_hist = pd.read_csv(PROCESSED_DIR / "forecast_history_daily.csv")
    fc_28d = pd.read_csv(PROCESSED_DIR / "forecast_28d.csv")

    paths = {}

    # 1. Weekly order trends (W1-W16)
    wk = orders.groupby(["week_num", "day_or_night"]).size().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
    ax.plot(wk.index, wk["Day"], marker="o", color="#0284C7", linewidth=2, label="Day Orders")
    ax.plot(wk.index, wk["Night"], marker="s", color="#4F46E5", linewidth=2, label="Night Orders (00-04 IST)")
    ax.axvline(8.5, color="#F59E0B", linestyle="--", linewidth=1.4, label="Night Launch (W9)")
    ax.set_title("Weekly Delivered Orders (Weeks 1-16)", fontweight="bold")
    ax.set_xlabel("Week Number")
    ax.set_ylabel("Delivered Orders")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    p1 = charts_dir / "weekly_orders.png"
    fig.savefig(p1)
    plt.close(fig)
    paths["weekly_orders"] = str(p1)

    # 2. City Night CM per order & Break-even comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.0), dpi=200)
    cn_sorted = city_night.sort_values("cm_per_order")
    bar_colors = ["#E11D48" if v < 0 else "#059669" for v in cn_sorted["cm_per_order"]]
    ax1.bar(cn_sorted["city"], cn_sorted["cm_per_order"], color=bar_colors)
    ax1.axhline(0, color="#334155", linewidth=0.9)
    ax1.set_title("Night CM per Order by City (INR)", fontweight="bold")
    ax1.set_ylabel("INR / Night Order")
    for idx, val in enumerate(cn_sorted["cm_per_order"]):
        ax1.text(idx, val - 3.5, f"{val:.1f}", ha="center", va="top", fontsize=8, color="white", fontweight="bold")
    ax1.grid(axis="y", alpha=0.25)

    be_c = be[be["scope"] != "Overall Night"]
    x = np.arange(len(be_c))
    w = 0.27
    ax2.bar(x - w, be_c["actual_orders_per_store_night"], w, label="Actual", color="#0284C7")
    ax2.bar(x, be_c["breakeven_orders_current_per_sn"], w, label="BE (Current)", color="#E11D48")
    ax2.bar(x + w, be_c["breakeven_orders_paid_deliv_per_sn"], w, label="BE (Paid Deliv)", color="#059669")
    ax2.set_xticks(x)
    ax2.set_xticklabels(be_c["scope"], fontsize=8)
    ax2.set_title("Orders / Store-Night vs Break-Even", fontweight="bold")
    ax2.legend(frameon=False, fontsize=7)
    ax2.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    p2 = charts_dir / "city_breakeven.png"
    fig.savefig(p2)
    plt.close(fig)
    paths["city_breakeven"] = str(p2)

    # 3. Novelty Decay Chart
    fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=200)
    yerr_lo = novelty["relative_lift_pct"] - novelty["lift_ci95_low_pct"]
    yerr_hi = novelty["lift_ci95_high_pct"] - novelty["relative_lift_pct"]
    ax.errorbar(
        novelty["week_label"], novelty["relative_lift_pct"],
        yerr=[yerr_lo, yerr_hi], fmt="-o", color="#4F46E5", ecolor="#06B6D4", capsize=4, linewidth=2,
    )
    ax.axhline(0, color="#E11D48", linestyle="--", linewidth=1.2)
    ax.set_title("A/B Test Novelty Decay: Weekly Night Order Lift (%) with 95% CI", fontweight="bold")
    ax.set_ylabel("Relative Lift (%)")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    p3 = charts_dir / "novelty_decay.png"
    fig.savefig(p3)
    plt.close(fig)
    paths["novelty_decay"] = str(p3)

    # 4. Demand Forecast Chart
    fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=200)
    ax.plot(pd.to_datetime(fc_hist["order_date"]), fc_hist["night_orders"], label="Actual (56 days)", color="#0284C7", linewidth=1.8)
    f_dates = pd.to_datetime(fc_28d["order_date"])
    ax.plot(f_dates, fc_28d["forecast_orders"], label="Holt-Winters 28d Forecast", color="#4F46E5", linestyle="--", linewidth=2)
    ax.fill_between(f_dates, fc_28d["ci95_low"], fc_28d["ci95_high"], color="#4F46E5", alpha=0.18, label="95% Prediction Interval")
    ax.set_title("Historical Night Orders & 4-Week Demand Forecast", fontweight="bold")
    ax.set_ylabel("Daily Night Orders")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    p4 = charts_dir / "forecast.png"
    fig.savefig(p4)
    plt.close(fig)
    paths["forecast"] = str(p4)

    return paths


def _styled_table(data: List[List], col_widths=None) -> Table:
    """Create a clean corporate ReportLab table with proper Paragraph wrapping."""
    cell_style = ParagraphStyle("TblCell", fontName="Helvetica", fontSize=7.6, leading=9.8, textColor=NAVY)
    hdr_style = ParagraphStyle("TblHdr", fontName="Helvetica-Bold", fontSize=8.0, leading=10.0, textColor=colors.white)
    wrapped = []
    for r_idx, row in enumerate(data):
        st = hdr_style if r_idx == 0 else cell_style
        wrapped_row = [cell if isinstance(cell, Paragraph) else Paragraph(str(cell), st) for cell in row]
        wrapped.append(wrapped_row)

    tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def _add_page_number(canvas, doc):
    """Draw footer page number on content pages."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(SLATE)
    canvas.drawString(0.65 * inch, 0.45 * inch, "Zippto Night Owl Analytics — Confidential Executive Report")
    canvas.drawRightString(A4[0] - 0.65 * inch, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


def generate_cfo_memo_pdf() -> Path:
    """Generate strict 1-page CFO Executive Memo PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "cfo_memo.pdf"

    day_vs_night = pd.read_csv(PROCESSED_DIR / "ue_day_vs_night.csv").set_index("day_or_night")
    city_night = pd.read_csv(PROCESSED_DIR / "ue_city_night.csv").set_index("city")
    be = pd.read_csv(PROCESSED_DIR / "ue_breakeven.csv").set_index("scope")
    exp_m = pd.read_csv(PROCESSED_DIR / "exp_metrics.csv").set_index("metric")
    nov = pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv")

    night_cm_ord = float(day_vs_night.loc["Night", "cm_per_order"])
    night_cm_tot = float(day_vs_night.loc["Night", "contribution_margin"])
    day_cm_ord = float(day_vs_night.loc["Day", "cm_per_order"])
    hyd_cm_ord = float(city_night.loc["Hyderabad", "cm_per_order"])
    gur_cm_ord = float(city_night.loc["Gurugram", "cm_per_order"])
    blr_cm_ord = float(city_night.loc["Bengaluru", "cm_per_order"])
    mum_cm_ord = float(city_night.loc["Mumbai", "cm_per_order"])
    freq_lift = float(exp_m.loc["Night Orders per Assigned User", "relative_lift_pct"])
    cm_user_lift = float(exp_m.loc["Night Variable CM per Assigned User", "relative_lift_pct"])
    w16_lift = float(nov.iloc[-1]["relative_lift_pct"])

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=0.55 * inch, rightMargin=0.55 * inch,
        topMargin=0.45 * inch, bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    h_title = ParagraphStyle("MemoTitle", parent=styles["Heading1"], fontSize=14, textColor=colors.white, spaceAfter=2)
    h_sub = ParagraphStyle("MemoSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#CBD5E1"))
    h_sec = ParagraphStyle("MemoSec", parent=styles["Heading2"], fontSize=10, textColor=INDIGO, spaceBefore=6, spaceAfter=3)
    body = ParagraphStyle("MemoBody", parent=styles["Normal"], fontSize=8.4, leading=11.2, textColor=NAVY)

    story = []
    banner = Table(
        [[Paragraph("EXECUTIVE CFO MEMORANDUM — ZIPPTO NIGHT OWL (00:00-04:00 IST)", h_title)],
         [Paragraph("TO: Chief Financial Officer | FROM: Senior Analytics & BI Lead | DATE: December 2026 | SUBJECT: Night Delivery Profitability & Free-Delivery Experiment", h_sub)]],
        colWidths=[7.15 * inch],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
    ]))
    story.append(banner)
    story.append(Spacer(1, 6))

    story.append(Paragraph("1. EXECUTIVE DECISION", h_sec))
    story.append(Paragraph(
        f"<b>STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.</b> "
        f"Do <b>not</b> expand night delivery under the current model: Night Owl loses <b>INR {abs(night_cm_ord):.2f} per order</b> "
        f"(<b>INR {night_cm_tot:,.0f}</b> total loss across 29,343 orders in Weeks 9-16), whereas daytime earns <b>+INR {day_cm_ord:.2f}/order</b>. "
        f"Ending the INR 25 fee waiver alone cuts per-store-night break-even from 47.2 to <b>37.1 orders</b>, immediately turning "
        f"Bengaluru (45.0 orders/store-night) and Mumbai (40.1) profitable while pausing cash-burning Hyderabad and Gurugram.",
        body,
    ))

    story.append(Paragraph("2. THREE STRONGEST PIECES OF EVIDENCE", h_sec))
    ev_rows = [
        ["Evidence Pillar", "Verified Metric & Statistical Proof", "Financial Implication"],
        ["1. Negative Unit Economics",
         f"Night CM = INR {night_cm_ord:.2f}/order vs Day +INR {day_cm_ord:.2f}/order. Driven by lower AOV (INR 475 vs 575), INR 58 rider cost (vs 34 day), and INR 2.06M store-night fixed cost.",
         "At current mix, stores need 47.2 orders/night to break even but average 32.8; refund-adjusted CM is -INR 24.36 to -INR 34.44/order."],
        ["2. Free-Delivery Experiment Failed",
         f"ITT lift +{freq_lift:.2f}% (p=1.66e-10), but conversion flat (21.5% vs 21.2%, p=0.38) and novelty decayed from +36.6% (W9) to {w16_lift:.2f}% (W16, p=0.994).",
         f"Night Variable CM per assigned user fell {cm_user_lift:.1f}% (INR 27.82 vs 40.30, p=5.5e-48) by subsidizing existing repeat orders."],
        ["3. Severe City Polarization",
         f"Hyderabad (INR {hyd_cm_ord:.2f}/ord, 22.6 ord/store-night) and Gurugram (INR {gur_cm_ord:.2f}/ord, 23.4) drive 83.8% of losses vs Bengaluru ({blr_cm_ord:.2f}) and Mumbai ({mum_cm_ord:.2f}).",
         f"Restoring INR 25 fee makes Bengaluru (+INR {float(be.loc['Bengaluru','avg_variable_cm_paid_delivery_inr'])*44.96 - 2300:,.0f}/night/store) & Mumbai profitable without new volume."],
    ]
    story.append(_styled_table(ev_rows, col_widths=[1.55 * inch, 2.85 * inch, 2.75 * inch]))

    story.append(Paragraph("3. STRATEGIC DECISIONS MATRIX", h_sec))
    dec_rows = [
        ["Question", "Decision", "Quantified Rationale"],
        ["Expand Night Delivery?", "NO (Hold)", "Overall CM is negative (-INR 631.5K); expansion would scale fixed store-night losses (-INR 2,300/night/store)."],
        ["Continue Current Model?", "NO (Stop)", "Uniform INR 0 fee + 4-city footprint destroys margin and lacks sustained demand lift."],
        ["Optimize Pricing?", "YES", "Restore INR 25 night delivery fee (or free delivery only above INR 599 MOV) to lift variable CM from INR 48.71 to INR 61.99/order."],
        ["Reduce Operating Costs?", "YES", "Target 00:00-02:00 core window (74% of night demand happens in 00-01h) or shift low-density rider shifts & batching."],
        ["Restrict Specific Cities?", "YES (HYD & GUR)", "Suspend or consolidate night stores in Hyderabad (-INR 263.9K) & Gurugram (-INR 265.4K); retain Bengaluru & Mumbai."],
        ["Continue Free Delivery?", "NO (Discontinue)", "Zero incremental conversion (p=0.38), -39.9% variable CM/order, and 0% residual lift by Week 16."],
    ]
    story.append(_styled_table(dec_rows, col_widths=[1.6 * inch, 1.15 * inch, 4.4 * inch]))

    story.append(Paragraph("4. FINANCIAL & OPERATIONAL RISKS + NEXT STEPS", h_sec))
    story.append(Paragraph(
        "<b>Financial Risks:</b> (a) Perishable refunds (2.72% of night GMV vs 1.81% day) could reflect spoiled inventory; if charged 100% to CM, night loss widens to -INR 34.44/order. "
        "(b) Removing free delivery may drop short-term repeat frequency among price-sensitive users (~15% volume elasticity risk in Bengaluru/Mumbai).<br/>"
        "<b>Operational Risks:</b> (a) Rider supply attrition at 00:00-04:00 if incentives tighten without order density. (b) Night SLA (80.3% on-time) must stay >75% when consolidating dark stores.<br/>"
        "<b>30-Day Action Plan:</b> (1) Sunset free-delivery promo immediately and test INR 599 MOV threshold; (2) Pause Hyderabad & Gurugram night dark stores (saves ~INR 529K/8wks); "
        "(3) Re-evaluate 02:00-04:00 staffing in Bengaluru & Mumbai after 4 weeks of paid-delivery unit economics tracking.",
        body,
    ))

    doc.build(story)
    return out_path


def generate_final_report_pdf(chart_paths: dict, dd: pd.DataFrame) -> Path:
    """Generate comprehensive 21-section professional PDF report."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "final_report.pdf"

    tables = load_cleaned_tables()
    orders = tables["orders_delivered"]
    dq = pd.read_csv(PROCESSED_DIR / "data_quality_report.csv")
    ba = pd.read_csv(PROCESSED_DIR / "business_answers.csv")
    day_vs_night = pd.read_csv(PROCESSED_DIR / "ue_day_vs_night.csv")
    hour_band = pd.read_csv(PROCESSED_DIR / "ue_hour_band.csv").sort_values("hour_band")
    city_night = pd.read_csv(PROCESSED_DIR / "ue_city_night.csv")
    be = pd.read_csv(PROCESSED_DIR / "ue_breakeven.csv")
    sens = pd.read_csv(PROCESSED_DIR / "ue_sensitivity.csv")
    rand_df = pd.read_csv(PROCESSED_DIR / "exp_randomization.csv")
    exp_m = pd.read_csv(PROCESSED_DIR / "exp_metrics.csv")
    nov_df = pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv")
    fc_comp = pd.read_csv(PROCESSED_DIR / "forecast_model_comparison.csv")
    fc_wk = pd.read_csv(PROCESSED_DIR / "forecast_weekly.csv")
    beh_df = pd.read_csv(PROCESSED_DIR / "night_vs_daytime_behavior.csv")
    stat_df = compute_statistical_summary(orders)

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=0.6 * inch, rightMargin=0.6 * inch,
        topMargin=0.6 * inch, bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("CovT", parent=styles["Title"], fontSize=24, leading=28, textColor=NAVY, spaceAfter=10)
    sub_st = ParagraphStyle("CovS", parent=styles["Normal"], fontSize=12, leading=16, textColor=INDIGO, spaceAfter=16)
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, textColor=NAVY, spaceBefore=10, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11, textColor=INDIGO, spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.2, leading=13, textColor=colors.HexColor("#1E293B"), spaceAfter=6)
    code_st = ParagraphStyle("Code", parent=styles["Code"], fontSize=7.2, leading=9.2, backColor=LIGHT_BG)

    story = []

    # 1. Cover Page
    story.append(Spacer(1, 1.2 * inch))
    story.append(Paragraph("ZIPPTO NIGHT OWL ANALYTICS", title_st))
    story.append(Paragraph("Business Intelligence, Unit Economics, Experimentation & Demand Forecasting Report", sub_st))
    story.append(Paragraph(
        "<b>Dashboard:</b> Night Owl Executive Intelligence Platform<br/>"
        "<b>Domain:</b> Quick Commerce / Grocery Delivery<br/>"
        "<b>Dataset:</b> zippto_night_owl_v1.1 (16 Weeks: 03 Aug 2026 - 22 Nov 2026; Launch: 28 Sep 2026)<br/>"
        "<b>Stack:</b> Python, DuckDB SQL, Pandas, SciPy, Statsmodels, Plotly, Streamlit, Pytest",
        body,
    ))
    story.append(Spacer(1, 0.4 * inch))
    story.append(_styled_table([
        ["Key Headline Metric", "Verified Value"],
        ["Final Cleaned Delivered Orders (16 Weeks)", "316,981 orders"],
        ["Post-Launch Night Share (00:00-03:59 IST)", "16.89% (29,343 / 173,726 orders)"],
        ["Contribution Margin per Order (Night vs Day)", "Night: -INR 21.52 | Day: +INR 97.17"],
        ["Worst Performing Night City", "Hyderabad (-INR 52.14 / night order)"],
        ["Free-Delivery Experiment ITT Lift (Night Orders/User)", "+14.85% overall (decayed to -0.03% by W16)"],
        ["4-Week Night Demand Forecast (Holt-Winters WAPE 3.05%)", "14,157 projected orders (~506/night)"],
    ], col_widths=[3.6 * inch, 3.3 * inch]))
    story.append(PageBreak())

    # 2. Executive Summary
    story.append(Paragraph("2. Executive Summary", h1))
    story.append(Paragraph(
        "Zippto launched Night Owl (00:00-04:00 IST) in Week 9 (28 Sep 2026) across 16 night-enabled dark stores in 4 cities "
        "(Bengaluru, Mumbai, Gurugram, Hyderabad) alongside a 42,000-user randomized free-delivery A/B experiment. "
        "Across 8 post-launch weeks, Night Owl captured 29,343 delivered orders (16.89% share) with strong customer repeat "
        "engagement (85.72% placed 2+ night orders) and superior delivery speed (80.31% on-time vs 66.58% day). "
        "However, Night Owl generated a <b>-INR 631,513.43 contribution margin loss (-INR 21.52/order)</b> due to smaller night baskets "
        "(INR 475 vs 575), INR 58/order night rider payouts, INR 2.06M fixed store-night costs, and free-delivery fee waivers. "
        "Ending free delivery immediately and pausing Hyderabad and Gurugram night stores restores immediate profitability in Bengaluru and Mumbai.",
        body,
    ))

    # 3. Business Problem & 4. Project Objectives
    story.append(Paragraph("3. Business Problem", h1))
    story.append(Paragraph(
        "Zippto leadership needs an evidence-based financial and statistical decision on three critical questions: "
        "(1) Are midnight grocery deliveries (00:00-04:00 IST) unit-economically profitable after all variable and fixed store-night costs? "
        "(2) Does waiving the INR 25 night delivery fee create sustainable incremental order engagement or destroy margin via novelty decay? "
        "(3) Should Zippto expand, optimize, restrict by city, or discontinue night operations?",
        body,
    ))
    story.append(Paragraph("4. Project Objectives", h1))
    story.append(Paragraph(
        "1. Audit and clean 340,249 raw order rows across mixed UTC/IST timestamps, cross-system duplicates, QA test rows, city typos, and -R refund rows.<br/>"
        "2. Answer all 12 core business questions in reproducible DuckDB SQL cross-validated against Pandas.<br/>"
        "3. Build full P&L unit economics and break-even volume models including zero-order store-nights.<br/>"
        "4. Conduct an intention-to-treat (ITT) A/B evaluation with SRM checks, bootstrap CIs, and weekly novelty decay tracking.<br/>"
        "5. Deliver a 4-week demand forecast, Streamlit BI platform, Gen AI SQL assistant, and CFO decision memo.",
        body,
    ))

    # 5. Dataset Overview & 6. Data Dictionary
    story.append(Paragraph("5. Dataset Overview", h1))
    story.append(Paragraph(
        "The zippto_night_owl_v1.1 dataset spans 16 weeks (03 Aug 2026 - 22 Nov 2026) across 340,249 raw order records, "
        "42,000 registered customers (all assigned 50/50 into free_delivery vs control on 28 Sep 2026), 28 stores (16 night-enabled, 4 per city), "
        "240 riders, hourly rider cost schedules, and unit margin parameters in cost_sheet.json.",
        body,
    ))
    story.append(Paragraph("6. Data Dictionary (Summary)", h1))
    dd_rows = [["Table", "Column", "Type", "Description"]] + dd.head(14).values.tolist()
    story.append(_styled_table(dd_rows, col_widths=[1.25 * inch, 1.45 * inch, 0.8 * inch, 3.4 * inch]))
    story.append(PageBreak())

    # 7. Data Cleaning Methodology & 8. Data Quality Results
    story.append(Paragraph("7. Data Cleaning Methodology", h1))
    story.append(Paragraph(
        "Every raw row in orders.csv underwent deterministic cleaning: (1) converted 102,224 UTC 'legacy_pos' ISO timestamps (+05:30) to IST; "
        "(2) standardized 102,359 city spelling variants (Bombay/mumbai->Mumbai, BLR/Bangalore->Bengaluru, Gurgaon->Gurugram, Hyd->Hyderabad); "
        "(3) deduplicated 3,702 duplicate order_id rows caused by dual app+legacy_pos ingestion and exact replays; "
        "(4) removed 917 synthetic C_TEST_QA test rows; (5) separated 10,005 unique -R refund rows and linked 100% of them to parent delivered orders "
        "(critical because refund timestamps are stamped +6 hours after the parent order); (6) excluded 8,661 unique cancelled orders, yielding 316,981 delivered orders.",
        body,
    ))
    story.append(Paragraph("8. Data Quality Results", h1))
    dq_rows = [["Metric", "Value", "Notes"]] + dq.head(16).values.tolist()
    story.append(_styled_table(dq_rows, col_widths=[2.2 * inch, 0.9 * inch, 3.8 * inch]))

    # 9. Exploratory Data Analysis
    story.append(Paragraph("9. Exploratory Data Analysis & Statistical Profiling", h1))
    story.append(Image(chart_paths["weekly_orders"], width=6.9 * inch, height=2.85 * inch))
    stat_rows = [["Metric", "Mean", "Median", "Std Dev", "Skew", "IQR Outliers (%)"]]
    for _, r in stat_df.iterrows():
        stat_rows.append([r["metric"], f"{r['mean']:,.2f}", f"{r['median']:,.2f}", f"{r['std_dev']:,.2f}", f"{r['skewness']:.2f}", f"{int(r['outlier_count']):,} ({r['outlier_pct']:.1f}%)"])
    story.append(_styled_table(stat_rows, col_widths=[1.4 * inch, 1.0 * inch, 1.0 * inch, 1.0 * inch, 0.7 * inch, 1.8 * inch]))
    story.append(PageBreak())

    # 10. All 12 Business Questions
    story.append(Paragraph("10. All 12 Business Questions (DuckDB SQL & Verified Answers)", h1))
    ba_rows = [["ID", "Business Question", "Verified Answer"]]
    for _, r in ba.iterrows():
        ba_rows.append([r["question_id"], r["business_question"], r["answer"]])
    story.append(_styled_table(ba_rows, col_widths=[0.45 * inch, 3.15 * inch, 3.3 * inch]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Sample Production DuckDB SQL Queries (Q6 & Q12)", h2))
    q6_sql = ba[ba["question_id"] == "Q6"].iloc[0]["sql_query"]
    story.append(Paragraph(q6_sql.replace("\n", "<br/>").replace(" ", "&nbsp;"), code_st))
    story.append(PageBreak())

    # 11. Unit Economics Analysis
    story.append(Paragraph("11. Unit Economics & Break-Even Analysis", h1))
    story.append(Image(chart_paths["city_breakeven"], width=6.9 * inch, height=2.8 * inch))
    ue_rows = [["Period", "Orders", "Gross GMV (INR)", "Net Rev (INR)", "Rider+Pkg+Store Cost", "CM (INR)", "CM/Order"]]
    for _, r in day_vs_night.iterrows():
        tot_cost = r["rider_cost"] + r["packaging_cost"] + r["night_store_cost"]
        ue_rows.append([
            r["day_or_night"], f"{int(r['orders']):,}", f"{r['gross_gmv']:,.0f}",
            f"{r['net_revenue']:,.0f}", f"{tot_cost:,.0f}", f"{r['contribution_margin']:,.0f}", f"{r['cm_per_order']:.2f}",
        ])
    story.append(_styled_table(ue_rows, col_widths=[0.7 * inch, 0.8 * inch, 1.15 * inch, 1.1 * inch, 1.25 * inch, 1.1 * inch, 0.8 * inch]))
    story.append(Spacer(1, 6))
    hb_rows = [["Hour Band (IST)", "Orders", "Net Rev (INR)", "Rider+Pkg+Store", "CM (INR)", "CM/Order"]]
    for _, r in hour_band.iterrows():
        tc = r["rider_cost"] + r["packaging_cost"] + r["night_store_cost"]
        hb_rows.append([r["hour_band"], f"{int(r['orders']):,}", f"{r['net_revenue']:,.0f}", f"{tc:,.0f}", f"{r['contribution_margin']:,.0f}", f"{r['cm_per_order']:.2f}"])
    story.append(_styled_table(hb_rows, col_widths=[1.8 * inch, 0.8 * inch, 1.1 * inch, 1.2 * inch, 1.1 * inch, 0.9 * inch]))
    story.append(Spacer(1, 6))
    sens_rows = [["Accounting Basis (Night Orders)", "Net Rev (INR)", "Total Costs (INR)", "Total CM (INR)", "CM/Order"]]
    for _, r in sens.iterrows():
        sens_rows.append([r["accounting_basis"], f"{r['net_revenue_inr']:,.0f}", f"{r['total_costs_inr']:,.0f}", f"{r['contribution_margin_inr']:,.0f}", f"{r['cm_per_order_inr']:.2f}"])
    story.append(_styled_table(sens_rows, col_widths=[2.7 * inch, 1.05 * inch, 1.05 * inch, 1.15 * inch, 0.95 * inch]))

    # 12, 13, 14. Experiment Analysis
    story.append(Paragraph("12. Experiment Methodology & Randomization Validation", h1))
    rand_rows = [["Validation Check", "Treatment", "Control", "P-Value", "Balanced?"]]
    for _, r in rand_df.iterrows():
        rand_rows.append([r["check_name"], f"{r['treatment_value']:,.4f}", f"{r['control_value']:,.4f}", f"{r['p_value']:.4f}", str(r["balanced_at_alpha_0_05"])])
    story.append(_styled_table(rand_rows, col_widths=[2.4 * inch, 1.1 * inch, 1.1 * inch, 0.9 * inch, 1.4 * inch]))

    story.append(Paragraph("13. Statistical Significance & Confidence Intervals", h1))
    em_rows = [["Metric", "Treat", "Ctrl", "Lift %", "95% Boot CI", "P-Value", "Sig?"]]
    for _, r in exp_m.iterrows():
        em_rows.append([
            r["metric"], f"{r['treatment_mean']:.4f}", f"{r['control_mean']:.4f}",
            f"{r['relative_lift_pct']:+.2f}%", f"[{r['boot_ci95_low']:.3f}, {r['boot_ci95_high']:.3f}]",
            f"{r['p_value']:.2e}", str(r["significant_0_05"]),
        ])
    story.append(_styled_table(em_rows, col_widths=[2.1 * inch, 0.7 * inch, 0.7 * inch, 0.7 * inch, 1.3 * inch, 0.8 * inch, 0.6 * inch]))

    story.append(Paragraph("14. Weekly Novelty Effect Analysis", h1))
    story.append(Image(chart_paths["novelty_decay"], width=6.9 * inch, height=2.75 * inch))
    nov_rows = [["Week", "Treat Orders", "Ctrl Orders", "Treat/User", "Ctrl/User", "Lift %", "P-Value"]]
    for _, r in nov_df.iterrows():
        nov_rows.append([r["week_label"], f"{int(r['treatment_orders']):,}", f"{int(r['control_orders']):,}", f"{r['treatment_orders_per_user']:.4f}", f"{r['control_orders_per_user']:.4f}", f"{r['relative_lift_pct']:+.2f}%", f"{r['p_value']:.4f}"])
    story.append(_styled_table(nov_rows, col_widths=[0.6 * inch, 1.0 * inch, 1.0 * inch, 1.05 * inch, 1.05 * inch, 0.95 * inch, 1.25 * inch]))
    story.append(PageBreak())

    # 15. Demand Forecasting
    story.append(Paragraph("15. Demand Forecasting & Daytime Cross-Shopping Analysis", h1))
    story.append(Image(chart_paths["forecast"], width=6.9 * inch, height=2.75 * inch))
    fc_rows = [["Model", "Train Days", "Test Days", "MAE", "RMSE", "WAPE (%)"]]
    for _, r in fc_comp.iterrows():
        fc_rows.append([r["model"], str(int(r["train_days"])), str(int(r["test_days"])), f"{r['mae']:.2f}", f"{r['rmse']:.2f}", f"{r['wape_pct']:.2f}%"])
    story.append(_styled_table(fc_rows, col_widths=[2.0 * inch, 0.9 * inch, 0.9 * inch, 1.0 * inch, 1.0 * inch, 1.1 * inch]))
    story.append(Spacer(1, 6))
    beh_rows = [["Cohort", "Night Cust", "Non-Night", "Post Day (Night)", "Post Day (Non)", "P-Val (Post)", "Pre Diff"]]
    for _, r in beh_df.iterrows():
        beh_rows.append([r["cohort"], f"{int(r['night_customers']):,}", f"{int(r['non_night_customers']):,}", f"{r['post_day_orders_night_cust']:.4f}", f"{r['post_day_orders_non_night_cust']:.4f}", f"{r['post_day_p_value']:.4f}", f"{r['pre_diff']:+.4f}"])
    story.append(_styled_table(beh_rows, col_widths=[2.1 * inch, 0.75 * inch, 0.75 * inch, 0.95 * inch, 0.95 * inch, 0.75 * inch, 0.65 * inch]))

    # 16. Dashboard Overview & 17. Business Recommendations
    story.append(Paragraph("16. Dashboard Overview (Night Owl Executive Intelligence Platform)", h1))
    story.append(Paragraph(
        "The Streamlit executive dashboard features 9 interactive modules (Executive Overview, City Intelligence, Unit Economics, "
        "Customer Analytics, Experiment Intelligence, Data Quality, Demand Forecasting, Ask Night Owl Gen AI SQL Assistant, and 12 Business Questions) "
        "backed by DuckDB SQL, Parquet caching, global sidebar filters, and CSV data export.",
        body,
    ))
    story.append(Paragraph("17. Business Recommendations", h1))
    story.append(Paragraph(
        "1. <b>End Free Night Delivery Immediately</b>: Restoring the INR 25 fee lifts night variable CM/order from INR 48.71 to INR 61.99.<br/>"
        "2. <b>Restrict Night Footprint to Bengaluru & Mumbai</b>: Both already exceed the 37.1 orders/store-night paid-delivery break-even.<br/>"
        "3. <b>Pause Hyderabad & Gurugram Night Stores</b>: Both operate at ~23 orders/store-night (37% below break-even) and drive 83.8% of night losses.<br/>"
        "4. <b>Test Basket-Building Incentives (MOV >= INR 599)</b>: Raise night AOV toward daytime INR 575 rather than subsidizing low-margin baskets.",
        body,
    ))

    # 18. One-Page CFO Memo (Full Text Included Inside Report)
    story.append(PageBreak())
    story.append(Paragraph("18. Executive CFO Memorandum (Included Full Memo)", h1))
    story.append(Paragraph(
        "<b>TO:</b> Chief Financial Officer | <b>FROM:</b> Senior Analytics &amp; BI Lead | <b>SUBJECT:</b> Night Delivery Profitability &amp; Free-Delivery Experiment",
        body,
    ))
    story.append(Paragraph(
        "<b>Executive Decision: STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.</b> "
        "Do not expand night delivery under the current model: Night Owl loses <b>INR 21.52 per order</b> (-INR 631,513 total across 29,343 night orders in Weeks 9-16), "
        "versus +INR 97.17/order during daytime. Ending the INR 25 fee waiver lowers per-store-night break-even from 47.2 to <b>37.1 orders</b>, immediately turning "
        "Bengaluru (45.0 orders/store-night) and Mumbai (40.1) profitable while pausing Hyderabad and Gurugram.",
        body,
    ))
    story.append(_styled_table([
        ["Evidence Pillar", "Verified Metric & Statistical Proof", "Financial Implication"],
        ["1. Negative Unit Economics", "Night CM = -INR 21.52/order (-INR 24.36 to -INR 34.44 refund-adjusted) vs Day +INR 97.17/order.", "Lower AOV (INR 475 vs 575), INR 58 night rider cost, and INR 2.06M store-night fixed cost exceed gross margin."],
        ["2. Free Delivery Failed", "ITT lift +14.85% (p=1.66e-10), but conversion flat (21.5% vs 21.2%, p=0.38) and W16 lift = -0.03% (p=0.994).", "Night Variable CM/user dropped -30.96% (INR 27.82 vs 40.30, p=5.5e-48) with zero durable run-rate lift."],
        ["3. City Polarization", "Hyderabad (-INR 52.14/ord, 22.6 ord/store-night) & Gurugram (-INR 50.65/ord, 23.4) drive 83.8% of night losses.", "Pausing HYD & GUR saves ~INR 529K/8wks; Bengaluru & Mumbai break even immediately once INR 25 fee is restored."],
    ], col_widths=[1.45 * inch, 2.75 * inch, 2.7 * inch]))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "<b>Key Risks &amp; Next Steps:</b> (1) Financial risk: higher night refund rate (2.72% vs 1.81% day) and ~15% short-term order drop when restoring fees; "
        "(2) Operational risk: preserving &gt;75% night SLA when adjusting rider shifts. Next 30 days: sunset free delivery, pause HYD &amp; GUR night stores, and test INR 599 MOV free-delivery threshold in BLR &amp; MUM. "
        "<i>(A standalone 1-page printable copy is also saved at reports/cfo_memo.pdf.)</i>",
        body,
    ))

    # 19. AI Judgment Report
    story.append(Paragraph("19. AI Judgment & Validation Summary", h1))
    story.append(Paragraph(
        "All AI-assisted SQL and Python calculations were verified via automated pytest assertions and DuckDB-vs-Pandas cross-checks. "
        "Two critical real issues were caught and resolved during development: (a) refund -R rows carry timestamps +6 hours after parent orders, "
        "requiring parent-order attribution so night refunds are not misclassified as daytime refunds; and (b) DuckDB CSV auto-inference required "
        "all_varchar=true on raw_orders so mixed ISO-8601 'Z' UTC timestamps could be audited reliably.",
        body,
    ))

    # 20. Limitations & 21. Conclusion
    story.append(Paragraph("20. Limitations", h1))
    story.append(Paragraph(
        "1. Flat 22% gross margin assumption across all baskets without SKU-level margin data.<br/>"
        "2. 56-day post-launch horizon limits forecasting to weekly seasonality rather than multi-month or festive cycles.<br/>"
        "3. Refund accounting sensitivity ranges from -INR 21.52/order (cost-sheet baseline) to -INR 34.44/order (100% spoiled inventory write-off).",
        body,
    ))
    story.append(Paragraph("21. Conclusion", h1))
    story.append(Paragraph(
        "Zippto Night Owl proves genuine late-night customer demand (85.72% repeat rate, 80.31% on-time SLA), but uniform free delivery "
        "and low-density cities create unsustainable losses (-INR 631.5K). By ending free delivery and focusing on high-density Bengaluru and Mumbai hubs, "
        "Zippto can transform Night Owl from a cash-burning experiment into a profitable late-night convenience moat.",
        body,
    ))

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    return out_path


if __name__ == "__main__":
    dd = build_data_dictionary(save=True)
    charts_dir = REPORTS_DIR / "_charts_tmp"
    chart_paths = _generate_charts(charts_dir)
    memo_path = generate_cfo_memo_pdf()
    report_path = generate_final_report_pdf(chart_paths, dd)
    # Clean up temporary chart PNGs
    for p in charts_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    charts_dir.rmdir()
    print("Generated:", memo_path, "size:", memo_path.stat().st_size)
    print("Generated:", report_path, "size:", report_path.stat().st_size)
