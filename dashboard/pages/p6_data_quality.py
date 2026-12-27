"""Page 6 — Data Quality."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import PALETTE, render_kpi_card, style_plotly


def render(dq_df: pd.DataFrame) -> None:
    """Render Data Quality & Cleaning Audit page."""
    st.subheader("Data Quality Audit & Reproducible Cleaning Pipeline")

    m = dq_df.set_index("metric")["value"]
    raw_rows = int(m["Raw order rows (orders.csv)"])
    final_rows = int(m["Final cleaned delivered orders (16 weeks)"])
    dup_rows = int(m["Duplicate order_id rows removed (total)"])
    utc_rows = int(m["Raw UTC timestamp rows (legacy_pos)"])
    test_rows = int(m["Test order rows removed (raw)"])
    city_fix = int(m["City spelling corrections applied"])
    refund_rows = int(m["Refund transactions cleaned (unique)"])

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Raw Order Rows", f"{raw_rows:,}", "orders.csv ingested", "neu")
    with c2:
        render_kpi_card("Cleaned Delivered Orders", f"{final_rows:,}", f"{final_rows/raw_rows*100:.1f}% retained", "pos")
    with c3:
        render_kpi_card("Duplicate Rows Removed", f"{dup_rows:,}", "Exact + cross-system dups", "neg")
    with c4:
        render_kpi_card("UTC Rows Converted", f"{utc_rows:,}", f"{utc_rows/raw_rows*100:.2f}% shifted +05:30 IST", "neu")

    funnel_df = pd.DataFrame([
        {"Stage": "1. Raw Order Rows", "Rows": raw_rows},
        {"Stage": "2. After Deduplication", "Rows": raw_rows - dup_rows},
        {"Stage": "3. After Removing Test Orders", "Rows": raw_rows - dup_rows - int(m["Test orders removed (unique order_id)"])},
        {"Stage": "4. Excluding Refund (-R) Rows", "Rows": raw_rows - dup_rows - int(m["Test orders removed (unique order_id)"]) - refund_rows},
        {"Stage": "5. Final Delivered Orders", "Rows": final_rows},
    ])

    col_l, col_r = st.columns(2)
    with col_l:
        fig_f = px.bar(
            funnel_df, x="Rows", y="Stage", orientation="h", text_auto=",",
            color_discrete_sequence=[PALETTE["primary"]],
        )
        fig_f.update_yaxes(autorange="reversed")
        st.plotly_chart(style_plotly(fig_f, "Row-Level Cleaning Reconciliation Funnel"), use_container_width=True)

    with col_r:
        issues_df = pd.DataFrame([
            {"Issue Type": "City Spellings Standardized", "Count": city_fix},
            {"Issue Type": "UTC Timestamps -> IST", "Count": utc_rows},
            {"Issue Type": "Refund (-R) Rows Linked", "Count": refund_rows},
            {"Issue Type": "Cancelled Orders Excluded", "Count": int(m["Cancelled orders excluded (cleaned)"])},
            {"Issue Type": "Duplicate order_id Removed", "Count": dup_rows},
            {"Issue Type": "Test Orders (C_TEST_QA)", "Count": test_rows},
        ])
        fig_i = px.bar(
            issues_df, x="Count", y="Issue Type", orientation="h", text_auto=",",
            color_discrete_sequence=[PALETTE["cyan"]],
        )
        fig_i.update_yaxes(autorange="reversed")
        st.plotly_chart(style_plotly(fig_i, "Data Quality Issues Resolved"), use_container_width=True)

    st.markdown("#### Complete Data Quality Audit Table")
    st.dataframe(dq_df, use_container_width=True, hide_index=True)
