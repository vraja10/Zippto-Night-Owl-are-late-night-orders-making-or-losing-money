"""Reusable Plotly visual builders for the Night Owl dashboard."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components.theme import PALETTE, style_plotly


def build_pnl_waterfall(pnl_row: pd.Series, title: str = "Revenue-to-Profit Waterfall (INR)") -> go.Figure:
    """Create a P&L waterfall chart from a single summary row."""
    labels = [
        "Gross Margin on Goods",
        "Delivery Fees",
        "Net Revenue",
        "Rider Cost",
        "Packaging Cost",
        "Night Store Cost",
        "Contribution Margin",
    ]
    measures = ["relative", "relative", "total", "relative", "relative", "relative", "total"]
    values = [
        float(pnl_row["gross_margin_goods"]),
        float(pnl_row["delivery_fees"]),
        0.0,
        -float(pnl_row["rider_cost"]),
        -float(pnl_row["packaging_cost"]),
        -float(pnl_row["night_store_cost"]),
        0.0,
    ]
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=labels,
            y=values,
            text=[f"INR {v/1e5:,.2f}L" if abs(v) > 0 else "" for v in values],
            textposition="outside",
            increasing={"marker": {"color": PALETTE["emerald"]}},
            decreasing={"marker": {"color": PALETTE["rose"]}},
            totals={"marker": {"color": PALETTE["primary"]}},
            connector={"line": {"color": "rgba(148,163,184,0.35)"}},
        )
    )
    return style_plotly(fig, title=title, height=420)


def build_hourly_heatmap(orders_df: pd.DataFrame) -> go.Figure:
    """Create a City x Hour average Variable CM heatmap."""
    sl = orders_df[orders_df["since_launch"]]
    piv = (
        sl.pivot_table(index="city", columns="hour", values="variable_cm", aggfunc="mean")
        .round(2)
    )
    fig = px.imshow(
        piv,
        color_continuous_scale="RdYlGn",
        aspect="auto",
        labels=dict(x="Hour of Day (IST)", y="City", color="Avg Var CM (INR)"),
    )
    return style_plotly(fig, title="Hourly Variable CM per Order by City (INR)", height=360)
