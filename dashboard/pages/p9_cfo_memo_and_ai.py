"""Page 9 — CFO Executive Memo & AI Judgment Report."""

import pandas as pd
import streamlit as st

from src.config import PROCESSED_DIR, REPORTS_DIR


def render() -> None:
    """Render CFO Executive Memo and AI Judgment report directly in the live dashboard."""
    st.subheader("CFO Executive Memo & AI Judgment Report")

    tab_cfo, tab_ai = st.tabs(["1-Page CFO Executive Memo (M6)", "AI Judgment Report (M7)"])

    with tab_cfo:
        day_vs_night = pd.read_csv(PROCESSED_DIR / "ue_day_vs_night.csv").set_index("day_or_night")
        city_night = pd.read_csv(PROCESSED_DIR / "ue_city_night.csv").set_index("city")
        exp_m = pd.read_csv(PROCESSED_DIR / "exp_metrics.csv").set_index("metric")
        nov = pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv")

        st.markdown(
            f"""
            ### Executive Decision
            **STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.**
            Do **not** expand night delivery under the current model: Night Owl loses **INR {abs(float(day_vs_night.loc['Night', 'cm_per_order'])):.2f} per order**
            (**INR {float(day_vs_night.loc['Night', 'contribution_margin']):,.0f}** total loss across 29,343 night orders), while daytime earns **+INR {float(day_vs_night.loc['Day', 'cm_per_order']):.2f}/order**.
            Ending the INR 25 delivery fee waiver lowers store-night break-even from **47.2 to 37.1 orders**, turning Bengaluru (45.0) and Mumbai (40.1) profitable immediately while pausing Hyderabad and Gurugram.

            ### Three Strongest Pieces of Evidence
            1. **Negative Night Unit Economics**: Night CM is **-INR 21.52/order** (and **-INR 24.36** to **-INR 34.44/order** under refund-loss sensitivity) driven by lower AOV (INR 475 vs 575), INR 58 night rider cost, and INR 2.06M store-night fixed costs.
            2. **Free-Delivery Experiment Failed Commercially**: Pooled ITT lift of **+{float(exp_m.loc['Night Orders per Assigned User', 'relative_lift_pct']):.2f}%** (p=1.66e-10) decayed from +36.57% in W9 to **{float(nov.iloc[-1]['relative_lift_pct']):.2f}%** in W16 (p=0.994), with flat conversion (21.5% vs 21.2%, p=0.377) and **-30.96%** lower variable CM per assigned user.
            3. **City Polarization**: **Hyderabad** (`INR {float(city_night.loc['Hyderabad', 'cm_per_order']):.2f}/order`, 22.6 orders/store-night) and **Gurugram** (`INR {float(city_night.loc['Gurugram', 'cm_per_order']):.2f}/order`, 23.4) drive 83.8% of total night losses.

            ### Financial & Operational Risks
            - **Financial**: Higher night refund rate (2.72% vs 1.81% day) and potential ~15% short-term order elasticity when ending free delivery.
            - **Operational**: Maintaining >75% night SLA and rider availability at 00:00-04:00 without excessive surge pay.
            """
        )

        cfo_pdf_path = REPORTS_DIR / "cfo_memo.pdf"
        if cfo_pdf_path.exists():
            st.download_button(
                "Download 1-Page CFO Memo (PDF)",
                data=cfo_pdf_path.read_bytes(),
                file_name="zippto_cfo_memo.pdf",
                mime="application/pdf",
            )

    with tab_ai:
        ai_md_path = REPORTS_DIR / "ai_judgment.md"
        if ai_md_path.exists():
            st.markdown(ai_md_path.read_text(encoding="utf-8"))
        rep_pdf_path = REPORTS_DIR / "final_report.pdf"
        if rep_pdf_path.exists():
            st.download_button(
                "Download Full 21-Section Report (PDF)",
                data=rep_pdf_path.read_bytes(),
                file_name="zippto_night_owl_final_report.pdf",
                mime="application/pdf",
            )
