"""Page 1 — Executive Overview."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import PALETTE, render_kpi_card, style_plotly
from dashboard.pages import p10_about_and_impact
from src.unit_economics import compute_pnl_summary


def render(orders_df: pd.DataFrame, store_nights_df: pd.DataFrame) -> None:
    """Render Executive Overview page with 9 KPIs, core charts, and About Me tab."""
    tab_exec, tab_about = st.tabs(["Executive KPIs & Trends", "About Me & Why This Platform Is Useful"])

    with tab_about:
        p10_about_and_impact.render()

    with tab_exec:
        _render_executive_tab(orders_df, store_nights_df)


def _render_executive_tab(orders_df: pd.DataFrame, store_nights_df: pd.DataFrame) -> None:
    """Render core executive overview KPIs and charts."""
    st.markdown(
        """
        <div class="hero-banner">
            <h2 style="margin:0;color:#F8FAFC;">Executive Overview — Night Owl Operations</h2>
            <p style="margin:4px 0 0 0;color:#CBD5E1;">
                16-week Quick-Commerce telemetry (Weeks 1-8 baseline, Weeks 9-16 Night Owl launch: 00:00-04:00 IST).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if orders_df.empty:
        st.warning("No orders match the current sidebar filter selection.")
        return

    total_orders = len(orders_df)
    gross_gmv = float(orders_df["gmv"].sum())
    net_gmv = float(orders_df["net_gmv"].sum())
    aov = gross_gmv / total_orders
    on_time_rate = 100.0 * float(orders_df["is_on_time"].mean())
    refund_rate = 100.0 * float(orders_df["refund_amount"].sum()) / gross_gmv if gross_gmv > 0 else 0.0

    # Contribution margin across filtered slice (include fixed store-night cost when post-launch night orders exist)
    has_night_sl = bool((orders_df["since_launch"] & orders_df["is_night"]).any())
    store_cost = float(store_nights_df["store_night_cost"].sum()) if has_night_sl else 0.0
    total_cm = float(orders_df["variable_cm"].sum()) - store_cost
    cm_per_order = total_cm / total_orders

    night_sl = orders_df[orders_df["since_launch"] & orders_df["is_night"]]
    if not night_sl.empty:
        nc = night_sl.groupby("customer_id").size()
        night_repeat_rate = 100.0 * float((nc >= 2).mean())
    else:
        night_repeat_rate = 0.0

    # 9 KPI Cards across 2 clean rows
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Total Orders", f"{total_orders:,}", "Delivered orders only", "neu")
    with c2:
        render_kpi_card("Gross GMV", f"INR {gross_gmv/1e6:,.2f}M", f"INR {gross_gmv:,.0f}", "neu")
    with c3:
        render_kpi_card("Net GMV", f"INR {net_gmv/1e6:,.2f}M", f"After INR {orders_df['refund_amount'].sum()/1e6:,.2f}M refunds", "neu")
    with c4:
        render_kpi_card("Average Order Value", f"INR {aov:,.2f}", "Gross GMV / Order", "neu")
    with c5:
        render_kpi_card(
            "Contribution Margin",
            f"INR {total_cm/1e6:,.2f}M",
            f"Includes INR {store_cost/1e6:,.2f}M night store cost",
            "pos" if total_cm >= 0 else "neg",
        )

    c6, c7, c8, c9 = st.columns(4)
    with c6:
        render_kpi_card("Margin per Order", f"INR {cm_per_order:,.2f}", "Net CM / Delivered order", "pos" if cm_per_order >= 0 else "neg")
    with c7:
        render_kpi_card("On-Time Delivery Rate", f"{on_time_rate:.2f}%", "Delivered <= Promised mins", "pos")
    with c8:
        render_kpi_card("Refund Rate (% GMV)", f"{refund_rate:.2f}%", f"{int(orders_df['is_refunded'].sum()):,} refunded orders", "neg" if refund_rate > 2.0 else "neu")
    with c9:
        render_kpi_card("Night Repeat Rate", f"{night_repeat_rate:.2f}%", "Customers with 2+ night orders", "pos" if night_repeat_rate >= 50 else "neu")

    # Charts Row 1: Weekly Orders & Weekly GMV Trends
    weekly = (
        orders_df.groupby(["week_num", "day_or_night"], as_index=False)
        .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
        .sort_values("week_num")
    )
    col_l, col_r = st.columns(2)
    with col_l:
        fig_wk = px.line(
            weekly, x="week_num", y="orders", color="day_or_night", markers=True,
            color_discrete_map={"Day": PALETTE["cyan"], "Night": PALETTE["primary"]},
            labels={"week_num": "Week (W1-W16)", "orders": "Delivered Orders", "day_or_night": "Period"},
        )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color=PALETTE["amber"], annotation_text="Night Launch (W9)")
        st.plotly_chart(style_plotly(fig_wk, "Weekly Order Trend (Day vs Night)"), use_container_width=True)

    with col_r:
        fig_gmv = px.area(
            weekly, x="week_num", y="net_gmv", color="day_or_night",
            color_discrete_map={"Day": PALETTE["cyan"], "Night": PALETTE["primary"]},
            labels={"week_num": "Week (W1-W16)", "net_gmv": "Net GMV (INR)", "day_or_night": "Period"},
        )
        st.plotly_chart(style_plotly(fig_gmv, "Weekly Net GMV Trend (INR)"), use_container_width=True)

    # Charts Row 2: City Performance & Post-Launch Night vs Day Profitability
    col_a, col_b = st.columns(2)
    with col_a:
        city_perf = (
            orders_df.groupby(["city", "day_or_night"], as_index=False)
            .agg(net_gmv=("net_gmv", "sum"), orders=("order_id", "count"))
        )
        fig_city = px.bar(
            city_perf, x="city", y="net_gmv", color="day_or_night", barmode="group",
            color_discrete_map={"Day": PALETTE["cyan"], "Night": PALETTE["primary"]},
            labels={"city": "City", "net_gmv": "Net GMV (INR)", "day_or_night": "Period"},
        )
        st.plotly_chart(style_plotly(fig_city, "City-Wise Net GMV Performance"), use_container_width=True)

    with col_b:
        sl_pnl = compute_pnl_summary(orders_df, store_nights_df, group_col="day_or_night", include_store_cost_for_night=True)
        if not sl_pnl.empty:
            fig_cm = px.bar(
                sl_pnl, x="day_or_night", y="cm_per_order", color="day_or_night", text_auto=".2f",
                color_discrete_map={"Day": PALETTE["emerald"], "Night": PALETTE["rose"]},
                labels={"day_or_night": "Period (Since Launch)", "cm_per_order": "CM per Order (INR)"},
            )
            fig_cm.add_hline(y=0, line_color="#CBD5E1", line_width=1)
            st.plotly_chart(style_plotly(fig_cm, "Post-Launch Contribution Margin per Order (INR)"), use_container_width=True)
        else:
            st.info("Filter includes no post-launch orders for Night vs Day CM comparison.")

    st.markdown(
        """
        <div class="insight-box">
            <strong>Executive Signal:</strong> Night Owl generates strong customer stickiness (85.7% repeat rate among night buyers) and superior SLA speed (80.3% on-time vs 66.6% daytime),
            but loses <strong>INR 21.52 per night order</strong> overall (-INR 631.5K total) due to lower basket size, free-delivery fee waivers, INR 58 night rider pay, and INR 2,300/store-night fixed store overhead.
        </div>
        """,
        unsafe_allow_html=True,
    )
