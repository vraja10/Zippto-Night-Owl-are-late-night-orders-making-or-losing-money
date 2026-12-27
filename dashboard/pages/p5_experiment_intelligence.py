"""Page 5 — Experiment Intelligence."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.theme import PALETTE, render_kpi_card, style_plotly


def render(exp_outputs: dict) -> None:
    """Render Free-Delivery A/B Experiment results, randomization checks, and novelty decay."""
    st.subheader("A/B Experiment Intelligence — Free Night Delivery vs Control")

    metrics_df = exp_outputs["metrics"]
    rand_df = exp_outputs["randomization"]
    novelty_df = exp_outputs["weekly_novelty"]

    freq_row = metrics_df[metrics_df["metric"] == "Night Orders per Assigned User"].iloc[0]
    conv_row = metrics_df[metrics_df["metric"] == "Night Conversion Rate (>=1 night order)"].iloc[0]
    cm_row = metrics_df[metrics_df["metric"] == "Night Variable CM per Assigned User"].iloc[0]
    w16_row = novelty_df.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Night Orders / User Lift",
            f"+{freq_row['relative_lift_pct']:.2f}%",
            f"{freq_row['treatment_mean']:.4f} vs {freq_row['control_mean']:.4f} (p={freq_row['p_value']:.2e})",
            "pos",
        )
    with c2:
        render_kpi_card(
            "Night Conversion Rate",
            f"{conv_row['treatment_mean']*100:.2f}% vs {conv_row['control_mean']*100:.2f}%",
            f"p = {conv_row['p_value']:.4f} (Not significant)",
            "neu",
        )
    with c3:
        render_kpi_card(
            "Night Variable CM / User",
            f"{cm_row['relative_lift_pct']:.2f}%",
            f"INR {cm_row['treatment_mean']:.2f} vs INR {cm_row['control_mean']:.2f}",
            "neg",
        )
    with c4:
        render_kpi_card(
            "Week 16 Residual Lift",
            f"{w16_row['relative_lift_pct']:.2f}%",
            f"Decayed from +36.57% in W9 (p={w16_row['p_value']:.3f})",
            "neg",
        )

    # Novelty effect chart with 95% CI
    col_l, col_r = st.columns(2)
    with col_l:
        fig_nov = go.Figure()
        fig_nov.add_trace(
            go.Scatter(
                x=novelty_df["week_label"],
                y=novelty_df["relative_lift_pct"],
                mode="lines+markers",
                name="Weekly Lift (%)",
                line=dict(color=PALETTE["primary"], width=3),
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=(novelty_df["lift_ci95_high_pct"] - novelty_df["relative_lift_pct"]).tolist(),
                    arrayminus=(novelty_df["relative_lift_pct"] - novelty_df["lift_ci95_low_pct"]).tolist(),
                    color=PALETTE["cyan"],
                ),
            )
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color=PALETTE["rose"], annotation_text="Zero Lift")
        st.plotly_chart(style_plotly(fig_nov, "Novelty Decay: Weekly Order Frequency Lift (%) with 95% CI"), use_container_width=True)

    with col_r:
        wk_melt = novelty_df.melt(
            id_vars=["week_label"],
            value_vars=["treatment_orders_per_user", "control_orders_per_user"],
            var_name="Group",
            value_name="Night Orders / User",
        )
        wk_melt["Group"] = wk_melt["Group"].replace({
            "treatment_orders_per_user": "Free Delivery (Treatment)",
            "control_orders_per_user": "Control (INR 25 Fee)",
        })
        fig_wk = px.line(
            wk_melt, x="week_label", y="Night Orders / User", color="Group", markers=True,
            color_discrete_map={"Free Delivery (Treatment)": PALETTE["emerald"], "Control (INR 25 Fee)": PALETTE["amber"]},
        )
        st.plotly_chart(style_plotly(fig_wk, "Weekly Night Orders per Assigned User by Group"), use_container_width=True)

    st.markdown("#### Full Hypothesis Test Suite (alpha = 0.05, Analytical + User-Level Bootstrap 95% CI)")
    st.dataframe(
        metrics_df[[
            "metric", "analysis_basis", "treatment_mean", "control_mean",
            "relative_lift_pct", "ci95_low", "ci95_high", "boot_ci95_low", "boot_ci95_high",
            "p_value", "significant_0_05", "effect_size",
        ]],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Randomization & Sample Ratio Mismatch (SRM) Validation")
    st.dataframe(rand_df, use_container_width=True, hide_index=True)

    st.markdown(
        """
        <div class="insight-box">
            <strong>Statistical vs Business Significance:</strong> Although cumulative night order frequency lift (+14.85%) is highly statistically significant (p = 1.66e-10),
            it fails commercially: (1) free delivery did not acquire net-new night users (conversion p = 0.377), (2) variable contribution margin per user dropped <strong>-31.0%</strong>,
            and (3) the entire frequency lift vanished by Week 16 (-0.03%, p = 0.994).
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Methodological Risk Check: Could the Experiment Result Be Wrong?"):
        st.markdown(
            """
            1. **Shared Rider-Pool Spillover (SUTVA Interference)**: Treatment and control users share the same 240 riders and 16 dark stores. Early-week treatment order surges (+36.6% in W9) may have slightly strained rider capacity for control users, though higher night on-time SLA (80.3% vs 66.6% day) suggests minimal congestion bias.
            2. **Novelty Decay vs Pooled Average**: Interpreting the pooled 8-week lift (+14.85%) as a steady-state run rate is misleading because lift decayed monotonically to -0.03% (p = 0.994) by Week 16.
            3. **Zero-Inflated Skewness**: ~78.5% of assigned users placed 0 night orders; we validated analytical Welch t-test CIs against **1,500-resample user-level bootstrap 95% CIs**, confirming identical conclusions.
            4. **Order-Level Selection Conditioning**: Conditional order metrics (Night AOV, Refund Incidence) are only observed for buyers, though non-significant conversion difference (+0.35 pp, p = 0.377) limits selection bias.
            """
        )
