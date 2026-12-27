"""Executive dark theme styling, KPI cards, and Plotly layout helper."""

import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "primary": "#6366F1",
    "cyan": "#22D3EE",
    "emerald": "#10B981",
    "amber": "#F59E0B",
    "rose": "#F43F5E",
    "slate": "#94A3B8",
    "bg": "#0B1020",
    "card": "#131B2E",
    "border": "#1E293B",
}


def inject_custom_css() -> None:
    """Inject executive BI dark-theme CSS into Streamlit."""
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(circle at top right, #16203A 0%, #0B1020 55%);
        }
        [data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        .kpi-card {
            background: linear-gradient(145deg, rgba(19, 27, 46, 0.96), rgba(15, 23, 42, 0.96));
            border: 1px solid #1E293B;
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 10px;
            box-shadow: 0 4px 18px rgba(0, 0, 0, 0.25);
        }
        .kpi-label {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 6px;
            font-weight: 600;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
        }
        .kpi-delta {
            font-size: 0.8rem;
            margin-top: 6px;
            font-weight: 500;
        }
        .delta-pos { color: #10B981; }
        .delta-neg { color: #F43F5E; }
        .delta-neu { color: #22D3EE; }
        .hero-banner {
            background: linear-gradient(90deg, rgba(99, 102, 241, 0.18), rgba(34, 211, 238, 0.08));
            border: 1px solid rgba(99, 102, 241, 0.35);
            border-radius: 14px;
            padding: 18px 22px;
            margin-bottom: 18px;
        }
        .insight-box {
            background: rgba(19, 27, 46, 0.85);
            border-left: 4px solid #6366F1;
            border-radius: 8px;
            padding: 12px 16px;
            margin: 10px 0 16px 0;
            color: #E2E8F0;
            font-size: 0.92rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, delta: str = "", tone: str = "neu") -> None:
    """Render a styled KPI card with optional delta line."""
    tone_cls = {"pos": "delta-pos", "neg": "delta-neg", "neu": "delta-neu"}.get(tone, "delta-neu")
    delta_html = f'<div class="kpi-delta {tone_cls}">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    """Apply consistent dark BI styling to any Plotly figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#F8FAFC"), x=0.01),
        template="plotly_dark",
        paper_bgcolor="rgba(19, 27, 46, 0.55)",
        plot_bgcolor="rgba(11, 16, 32, 0.35)",
        height=height,
        margin=dict(l=40, r=24, t=48, b=40),
        font=dict(color="#E2E8F0", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        hovermode="x unified",
    )
    fig.update_xaxes(gridcolor="rgba(148, 163, 184, 0.12)", zerolinecolor="rgba(148, 163, 184, 0.2)")
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.12)", zerolinecolor="rgba(148, 163, 184, 0.2)")
    return fig
