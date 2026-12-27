"""Page 4 — Customer Analytics."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import PALETTE, render_kpi_card, style_plotly
from src.eda_analysis import compute_customer_segments, summarize_customer_segments


def render(orders_df: pd.DataFrame, customers_df: pd.DataFrame, night_vs_day_df: pd.DataFrame) -> None:
    """Render Customer Analytics page with segmentation, repeat rates, and behavior."""
    st.subheader("Customer Segmentation, Repeat Behavior & Spend Patterns")
    if orders_df.empty:
        st.warning("No orders match the current filter selection.")
        return

    unique_buyers = int(orders_df["customer_id"].nunique())
    orders_per_cust = orders_df.groupby("customer_id").size()
    repeat_buyers = int((orders_per_cust >= 2).sum())
    overall_repeat_pct = 100.0 * repeat_buyers / unique_buyers if unique_buyers else 0.0

    night_sl = orders_df[orders_df["since_launch"] & orders_df["is_night"]]
    night_cust_counts = night_sl.groupby("customer_id").size()
    night_buyers = len(night_cust_counts)
    night_repeat_pct = 100.0 * float((night_cust_counts >= 2).mean()) if night_buyers else 0.0
    avg_spend = float(orders_df.groupby("customer_id")["net_gmv"].sum().mean())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Active Unique Customers", f"{unique_buyers:,}", f"Out of {len(customers_df):,} total", "neu")
    with c2:
        render_kpi_card("Repeat Buyers (2+ Orders)", f"{repeat_buyers:,}", f"{overall_repeat_pct:.1f}% of active buyers", "pos")
    with c3:
        render_kpi_card("Night Repeat Rate", f"{night_repeat_pct:.2f}%", f"{int((night_cust_counts>=2).sum()):,} / {night_buyers:,} night buyers", "pos")
    with c4:
        render_kpi_card("Avg Net Spend / Active Buyer", f"INR {avg_spend:,.0f}", f"Avg {orders_per_cust.mean():.2f} orders/buyer", "neu")

    sl = orders_df[orders_df["since_launch"]]
    if not sl.empty:
        # Filter customers to cities represented in filtered orders if city filter applied
        active_cities = orders_df["city"].unique()
        cust_sub = customers_df[customers_df["city"].isin(active_cities)]
        seg_df = compute_customer_segments(orders_df, cust_sub)
        seg_summary = summarize_customer_segments(seg_df)

        col_l, col_r = st.columns(2)
        with col_l:
            fig_seg = px.bar(
                seg_summary, x="segment", y="customers", color="avg_net_gmv", text_auto=",",
                color_continuous_scale="Viridis",
                labels={"segment": "Customer Segment", "customers": "Customers", "avg_net_gmv": "Avg Post-Launch Net GMV"},
            )
            st.plotly_chart(style_plotly(fig_seg, "Customer Behavioral Segmentation (Post-Launch)"), use_container_width=True)

        with col_r:
            freq_dist = orders_df.groupby("customer_id")["order_id"].count().clip(upper=15).value_counts().sort_index().reset_index()
            freq_dist.columns = ["order_count_capped_15", "customers"]
            fig_freq = px.bar(
                freq_dist, x="order_count_capped_15", y="customers",
                color_discrete_sequence=[PALETTE["cyan"]],
                labels={"order_count_capped_15": "Orders Placed (15 = 15+)", "customers": "Customers"},
            )
            st.plotly_chart(style_plotly(fig_freq, "Customer Order Frequency Distribution"), use_container_width=True)

        st.markdown("#### Segment Metrics Summary")
        st.dataframe(
            seg_summary.style.format({
                "customers": "{:,}", "customer_share_pct": "{:.2f}%",
                "avg_post_orders": "{:.2f}", "avg_night_orders": "{:.2f}",
                "avg_day_orders": "{:.2f}", "avg_net_gmv": "INR {:,.2f}",
                "total_net_gmv": "INR {:,.0f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("#### Do Night Customers Order More During Daytime?")
    st.dataframe(night_vs_day_df, use_container_width=True, hide_index=True)
    st.markdown(
        """
        <div class="insight-box">
            <strong>Bias-Controlled Finding:</strong> After aligning all 42,000 customers on identical pre-launch (Weeks 1-8) and post-launch (Weeks 9-16) observation windows,
            night customers placed <strong>3.439 daytime orders</strong> vs <strong>3.437</strong> for non-night customers (p = 0.9602). Night service does not create a daytime halo effect.
        </div>
        """,
        unsafe_allow_html=True,
    )
