"""Page 3 — Unit Economics."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import build_pnl_waterfall
from dashboard.components.theme import PALETTE, style_plotly
from src.unit_economics import compute_break_even_analysis, compute_pnl_summary


def render(orders_df: pd.DataFrame, store_nights_df: pd.DataFrame) -> None:
    """Render Unit Economics page with waterfall, cost drivers, hourly profitability, and break-even."""
    st.subheader("Unit Economics, Fixed Store Costs & Break-Even Modeling")
    sl = orders_df[orders_df["since_launch"]]
    if sl.empty:
        st.info("Select post-launch weeks (W9-W16) to analyze Night Owl unit economics.")
        return

    day_vs_night = compute_pnl_summary(orders_df, store_nights_df, group_col="day_or_night", include_store_cost_for_night=True)
    hourly = compute_pnl_summary(orders_df, store_nights_df, group_col="hour", include_store_cost_for_night=False)
    hourly["day_or_night"] = hourly["hour"].apply(lambda h: "Night" if h < 4 else "Day")

    scope_opt = st.radio("Waterfall Scope", ["Night Orders Only", "Day Orders Only", "Combined Post-Launch"], horizontal=True)
    if scope_opt == "Night Orders Only" and "Night" in day_vs_night["day_or_night"].values:
        wf_row = day_vs_night[day_vs_night["day_or_night"] == "Night"].iloc[0]
    elif scope_opt == "Day Orders Only" and "Day" in day_vs_night["day_or_night"].values:
        wf_row = day_vs_night[day_vs_night["day_or_night"] == "Day"].iloc[0]
    else:
        wf_row = compute_pnl_summary(orders_df, store_nights_df, group_col=None, include_store_cost_for_night=True).iloc[0]

    c1, c2 = st.columns([1.3, 1.0])
    with c1:
        st.plotly_chart(build_pnl_waterfall(wf_row, f"P&L Waterfall — {scope_opt}"), use_container_width=True)
    with c2:
        cost_items = {
            "Rider Cost": float(wf_row["rider_cost"]),
            "Packaging Cost": float(wf_row["packaging_cost"]),
            "Night Store Cost": float(wf_row["night_store_cost"]),
        }
        fig_cost = px.pie(
            names=list(cost_items.keys()),
            values=list(cost_items.values()),
            hole=0.52,
            color_discrete_sequence=[PALETTE["rose"], PALETTE["amber"], PALETTE["primary"]],
        )
        st.plotly_chart(style_plotly(fig_cost, f"Operating Cost Mix — {scope_opt}", height=420), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        fig_hr = px.bar(
            hourly, x="hour", y="cm_per_order", color="day_or_night",
            color_discrete_map={"Day": PALETTE["cyan"], "Night": PALETTE["primary"]},
            labels={"hour": "Hour of Day (IST)", "cm_per_order": "Variable CM / Order (INR)", "day_or_night": "Period"},
        )
        st.plotly_chart(style_plotly(fig_hr, "Hourly Variable CM per Order (Before Store-Night Fixed Cost)"), use_container_width=True)

    with c4:
        fig_rc = px.line(
            hourly, x="hour", y="rider_cost", markers=True,
            color_discrete_sequence=[PALETTE["amber"]],
            labels={"hour": "Hour of Day (IST)", "rider_cost": "Total Rider Cost (INR)"},
        )
        st.plotly_chart(style_plotly(fig_rc, "Total Rider Spend by Hour (INR)"), use_container_width=True)

    st.markdown("#### Unit Economics by Hour Band (Including Night Store Fixed Cost on 00:00-03:59)")
    hb_pnl = compute_pnl_summary(orders_df, store_nights_df, group_col="hour_band", include_store_cost_for_night=True)
    if not hb_pnl.empty:
        hb_pnl = hb_pnl.sort_values("hour_band")
        c_hb1, c_hb2 = st.columns([1.0, 1.35])
        with c_hb1:
            fig_hb = px.bar(
                hb_pnl, x="hour_band", y="cm_per_order", text_auto=".2f",
                color=hb_pnl["cm_per_order"] >= 0,
                color_discrete_map={True: PALETTE["emerald"], False: PALETTE["rose"]},
                labels={"hour_band": "Hour Band (IST)", "cm_per_order": "Net CM / Order (INR)"},
            )
            fig_hb.update_layout(showlegend=False)
            st.plotly_chart(style_plotly(fig_hb, "Contribution Margin per Order by Hour Band (INR)"), use_container_width=True)
        with c_hb2:
            st.dataframe(
                hb_pnl[[
                    "hour_band", "orders", "gross_gmv", "net_revenue",
                    "rider_cost", "packaging_cost", "night_store_cost", "contribution_margin", "cm_per_order",
                ]].style.format({
                    "orders": "{:,}", "gross_gmv": "INR {:,.0f}", "net_revenue": "INR {:,.0f}",
                    "rider_cost": "INR {:,.0f}", "packaging_cost": "INR {:,.0f}",
                    "night_store_cost": "INR {:,.0f}", "contribution_margin": "INR {:,.0f}", "cm_per_order": "INR {:,.2f}",
                }),
                use_container_width=True,
                hide_index=True,
            )

    # Break-even analysis
    night_only = sl[sl["is_night"]]
    if not night_only.empty:
        st.markdown("#### Break-Even Orders per Store-Night (Fixed Cost = INR 2,300 / Store-Night)")
        be = compute_break_even_analysis(orders_df, store_nights_df)
        st.dataframe(
            be.style.format({
                "night_orders": "{:,}",
                "actual_orders_per_store_night": "{:.2f}",
                "avg_variable_cm_current_inr": "INR {:.2f}",
                "avg_variable_cm_paid_delivery_inr": "INR {:.2f}",
                "breakeven_orders_current_per_sn": "{:.1f}",
                "breakeven_orders_paid_deliv_per_sn": "{:.1f}",
                "volume_gap_per_sn": "{:.1f}",
                "volume_increase_needed_pct": "{:.1f}%",
                "total_cm_inr": "INR {:,.2f}",
                "cm_per_order_inr": "INR {:.2f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

        be_cities = be[be["scope"] != "Overall Night"]
        fig_be = go.Figure()
        fig_be.add_trace(go.Bar(name="Actual Orders / Store-Night", x=be_cities["scope"], y=be_cities["actual_orders_per_store_night"], marker_color=PALETTE["cyan"]))
        fig_be.add_trace(go.Bar(name="Break-Even (Current Mix)", x=be_cities["scope"], y=be_cities["breakeven_orders_current_per_sn"], marker_color=PALETTE["rose"]))
        fig_be.add_trace(go.Bar(name="Break-Even (If INR 25 Fee Restored)", x=be_cities["scope"], y=be_cities["breakeven_orders_paid_deliv_per_sn"], marker_color=PALETTE["emerald"]))
        fig_be.update_layout(barmode="group")
        st.plotly_chart(style_plotly(fig_be, "Actual vs Break-Even Volume per Store-Night by City"), use_container_width=True)
