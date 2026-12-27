"""Page 2 — City Intelligence."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import build_hourly_heatmap
from dashboard.components.theme import PALETTE, style_plotly
from src.unit_economics import compute_pnl_summary


def render(orders_df: pd.DataFrame, store_nights_df: pd.DataFrame) -> None:
    """Render City Intelligence page with rankings, margins, refunds, SLA, and heatmap."""
    st.subheader("City Intelligence & Regional Profitability")
    if orders_df.empty:
        st.warning("No orders match the current filter selection.")
        return

    sl = orders_df[orders_df["since_launch"]]
    if sl.empty:
        st.info("Select Week 9-16 (post-launch) dates to inspect post-launch city rankings and night profitability.")
        return

    city_all = compute_pnl_summary(orders_df, store_nights_df, group_col="city", include_store_cost_for_night=True)
    city_all = city_all.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    city_all["rank_net_gmv"] = city_all.index + 1

    night_only = sl[sl["is_night"]]
    city_night = compute_pnl_summary(night_only, store_nights_df, group_col="city", include_store_cost_for_night=True) if not night_only.empty else None

    st.markdown("#### Post-Launch Overall City Leaderboard")
    disp = city_all[[
        "rank_net_gmv", "city", "orders", "night_orders", "gross_gmv", "refunds",
        "net_gmv", "aov", "on_time_pct", "refund_rate_pct", "contribution_margin", "cm_per_order",
    ]].copy()
    st.dataframe(
        disp.style.format({
            "orders": "{:,}", "night_orders": "{:,}", "gross_gmv": "INR {:,.0f}",
            "refunds": "INR {:,.0f}", "net_gmv": "INR {:,.0f}", "aov": "INR {:,.2f}",
            "on_time_pct": "{:.2f}%", "refund_rate_pct": "{:.2f}%",
            "contribution_margin": "INR {:,.0f}", "cm_per_order": "INR {:,.2f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        fig_gmv = px.bar(
            city_all, x="city", y="net_gmv", color="city", text_auto=".3s",
            color_discrete_sequence=[PALETTE["primary"], PALETTE["cyan"], PALETTE["emerald"], PALETTE["amber"]],
            labels={"city": "City", "net_gmv": "Net GMV (INR)"},
        )
        st.plotly_chart(style_plotly(fig_gmv, "Net GMV by City (Since Launch)"), use_container_width=True)

    with c2:
        if city_night is not None and not city_night.empty:
            city_night_sorted = city_night.sort_values("cm_per_order")
            fig_ncm = px.bar(
                city_night_sorted, x="city", y="cm_per_order", text_auto=".2f",
                color=city_night_sorted["cm_per_order"] >= 0,
                color_discrete_map={True: PALETTE["emerald"], False: PALETTE["rose"]},
                labels={"city": "City", "cm_per_order": "Night CM / Order (INR)"},
            )
            fig_ncm.update_layout(showlegend=False)
            st.plotly_chart(style_plotly(fig_ncm, "Night Contribution Margin per Order by City"), use_container_width=True)
        else:
            st.info("No night orders in current filter selection.")

    c3, c4 = st.columns(2)
    with c3:
        fig_ref = px.bar(
            city_all, x="city", y="refund_rate_pct", color="on_time_pct", text_auto=".2f",
            color_continuous_scale="Tealgrn",
            labels={"city": "City", "refund_rate_pct": "Refund Rate (% GMV)", "on_time_pct": "On-Time %"},
        )
        st.plotly_chart(style_plotly(fig_ref, "Refund Rate (%) & On-Time SLA by City"), use_container_width=True)

    with c4:
        st.plotly_chart(build_hourly_heatmap(orders_df), use_container_width=True)

    st.markdown("#### City → Dark Store & Order-Level Drill-Down")
    avail_cities = sorted(sl["city"].unique().tolist())
    drill_city = st.selectbox("Select City to Drill Down into Store & Order Telemetry", avail_cities)
    city_sl = sl[sl["city"] == drill_city]
    store_drill = (
        city_sl.groupby(["store_id", "night_enabled"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            night_orders=("is_night", "sum"),
            net_gmv=("net_gmv", "sum"),
            variable_cm=("variable_cm", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            refund_rate_pct=("refund_amount", lambda s: 100.0 * s.sum() / city_sl.loc[s.index, "gmv"].sum()),
        )
        .sort_values("net_gmv", ascending=False)
    )
    st.dataframe(
        store_drill.style.format({
            "orders": "{:,}", "night_orders": "{:,}", "net_gmv": "INR {:,.0f}",
            "variable_cm": "INR {:,.0f}", "on_time_pct": "{:.2f}%", "refund_rate_pct": "{:.2f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )
    with st.expander(f"Sample Order-Level Records in {drill_city} (Top 100 Recent Orders)"):
        sample_cols = [
            "order_id", "order_ts_ist", "store_id", "day_or_night", "experiment_group",
            "gmv", "discount", "delivery_fee", "refund_amount", "variable_cm", "is_on_time",
        ]
        st.dataframe(
            city_sl.sort_values("order_ts_ist", ascending=False)[sample_cols].head(100),
            use_container_width=True,
            hide_index=True,
        )
