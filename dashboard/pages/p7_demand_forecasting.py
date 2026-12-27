"""Page 7 — Demand Forecasting."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.theme import PALETTE, render_kpi_card, style_plotly


def render(fc_outputs: dict) -> None:
    """Render Demand Forecasting page with model backtest, 4-week forecast, and prediction intervals."""
    st.subheader("Night Demand Forecasting (4-Week Horizon)")

    hist = fc_outputs["history_daily"]
    comp = fc_outputs["model_comparison"]
    fc_daily = fc_outputs["forecast_daily"]
    fc_weekly = fc_outputs["forecast_weekly"]

    best = comp.iloc[0]
    tot_4wk = float(fc_daily["forecast_orders"].sum())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Winning Model", str(best["model"]), "Lowest holdout RMSE", "pos")
    with c2:
        render_kpi_card("Holdout WAPE", f"{best['wape_pct']:.2f}%", f"MAE {best['mae']:.2f} | RMSE {best['rmse']:.2f}", "pos")
    with c3:
        render_kpi_card("4-Week Projected Demand", f"{tot_4wk:,.0f} orders", f"~{fc_daily['forecast_orders'].mean():.0f} orders / night", "neu")
    with c4:
        render_kpi_card("95% Weekly Range (W4)", f"{fc_weekly.iloc[-1]['ci95_low']:,.0f} - {fc_weekly.iloc[-1]['ci95_high']:,.0f}", "Forecast W4 bounds", "neu")

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hist["order_date"], y=hist["night_orders"],
        mode="lines+markers", name="Historical Actuals (56 days)",
        line=dict(color=PALETTE["cyan"], width=2.5),
    ))
    fig.add_trace(go.Scatter(
        x=fc_daily["order_date"], y=fc_daily["ci95_high"],
        mode="lines", line=dict(width=0), showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=fc_daily["order_date"], y=fc_daily["ci95_low"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(99, 102, 241, 0.22)", name="95% Prediction Interval",
    ))
    fig.add_trace(go.Scatter(
        x=fc_daily["order_date"], y=fc_daily["forecast_orders"],
        mode="lines+markers", name=f"4-Week Forecast ({best['model']})",
        line=dict(color=PALETTE["primary"], width=3, dash="dot"),
    ))
    st.plotly_chart(style_plotly(fig, "Historical Night Orders & 28-Day Forecast with 95% Prediction Band", height=440), use_container_width=True)

    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("#### Chronological Holdout Comparison (14-Day Test Set)")
        st.dataframe(comp, use_container_width=True, hide_index=True)
    with col_r:
        st.markdown("#### 4-Week Forecast Summary")
        st.dataframe(
            fc_weekly.style.format({
                "forecast_orders": "{:,.1f}",
                "ci80_low": "{:,.1f}", "ci80_high": "{:,.1f}",
                "ci95_low": "{:,.1f}", "ci95_high": "{:,.1f}",
            }),
            use_container_width=True,
            hide_index=True,
        )
