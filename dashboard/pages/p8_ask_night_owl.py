"""Page 8 — Ask Night Owl (Gen AI Analytics Assistant)."""

import plotly.express as px
import streamlit as st

from dashboard.components.theme import PALETTE, style_plotly
from src.ai_assistant import ask_night_owl


EXAMPLE_QUESTIONS = [
    "Which city generates the highest GMV?",
    "Which city has the worst night profitability?",
    "Are night deliveries profitable?",
    "Does free delivery increase customer orders?",
    "Does free delivery improve contribution margin?",
    "What is the night repeat rate?",
    "Which hour has the highest demand?",
    "What is the expected demand for the next four weeks?",
]


def render() -> None:
    """Render natural-language and read-only SQL analytics assistant."""
    st.subheader("Ask Night Owl — Gen AI & Read-Only DuckDB SQL Assistant")
    st.caption("Zero-API-key deterministic SQL analytics engine with strict read-only guardrails (SELECT / WITH only).")

    st.markdown("**Quick Questions:**")
    cols = st.columns(4)
    selected_q = None
    for idx, q in enumerate(EXAMPLE_QUESTIONS):
        if cols[idx % 4].button(q, key=f"quick_q_{idx}", use_container_width=True):
            selected_q = q

    if "ai_question" not in st.session_state:
        st.session_state["ai_question"] = EXAMPLE_QUESTIONS[2]
    if selected_q:
        st.session_state["ai_question"] = selected_q

    question = st.text_input("Ask a business question in plain English:", key="ai_question")

    with st.expander("Advanced: Run Custom Read-Only DuckDB SQL"):
        custom_sql = st.text_area(
            "Optional custom SELECT / WITH query against orders_delivered, store_nights, experiment_assignment, customers, stores, riders:",
            height=110,
            placeholder="select city, count(*) as orders, round(sum(net_gmv), 2) as net_gmv from orders_delivered where since_launch = true group by city order by net_gmv desc",
        )
        run_custom = st.button("Execute Custom Read-Only SQL")

    try:
        resp = ask_night_owl(question, custom_sql=custom_sql if run_custom and custom_sql.strip() else None)
    except Exception as exc:
        st.error(f"Query rejected by guardrail: {exc}")
        return

    st.markdown(f'<div class="insight-box">{resp.answer_text}</div>', unsafe_allow_html=True)

    col_chart, col_sql = st.columns([1.25, 1.0])
    with col_chart:
        if resp.chart_type == "bar" and resp.chart_x and resp.chart_y and not resp.result_df.empty:
            fig = px.bar(
                resp.result_df, x=resp.chart_x, y=resp.chart_y, text_auto=True,
                color_discrete_sequence=[PALETTE["primary"]],
            )
            st.plotly_chart(style_plotly(fig, resp.chart_title), use_container_width=True)
        elif resp.chart_type == "line" and resp.chart_x and resp.chart_y and not resp.result_df.empty:
            fig = px.line(
                resp.result_df, x=resp.chart_x, y=resp.chart_y, markers=True,
                color_discrete_sequence=[PALETTE["cyan"]],
            )
            st.plotly_chart(style_plotly(fig, resp.chart_title), use_container_width=True)
        else:
            st.dataframe(resp.result_df, use_container_width=True, hide_index=True)

    with col_sql:
        st.markdown("**Validated Read-Only SQL Executed**")
        st.code(resp.sql, language="sql")
        st.markdown("**Query Output Table**")
        st.dataframe(resp.result_df, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Query Results (CSV)",
            data=resp.result_df.to_csv(index=False).encode("utf-8"),
            file_name="night_owl_query_result.csv",
            mime="text/csv",
        )
