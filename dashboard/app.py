"""Night Owl Executive Intelligence Platform — Main Streamlit Application."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dashboard.components.theme import inject_custom_css
from dashboard.pages import (
    p1_executive_overview,
    p2_city_intelligence,
    p3_unit_economics,
    p4_customer_analytics,
    p5_experiment_intelligence,
    p6_data_quality,
    p7_demand_forecasting,
    p8_ask_night_owl,
    p9_cfo_memo_and_ai,
    p10_about_and_impact,
)
from src.config import PROCESSED_DIR
from src.data_loader import load_cleaned_tables


@st.cache_data(show_spinner="Loading Night Owl telemetry...")
def get_base_data() -> dict:
    """Load cleaned Parquet tables and precomputed analytics artifacts."""
    tables = load_cleaned_tables()
    return {
        "orders": tables["orders_delivered"],
        "store_nights": tables["store_nights"],
        "customers": tables["customers"],
        "dq_report": pd.read_csv(PROCESSED_DIR / "data_quality_report.csv"),
        "business_answers": pd.read_csv(PROCESSED_DIR / "business_answers.csv"),
        "exp_outputs": {
            "randomization": pd.read_csv(PROCESSED_DIR / "exp_randomization.csv"),
            "city_distribution": pd.read_csv(PROCESSED_DIR / "exp_city_distribution.csv"),
            "metrics": pd.read_csv(PROCESSED_DIR / "exp_metrics.csv"),
            "weekly_novelty": pd.read_csv(PROCESSED_DIR / "exp_weekly_novelty.csv"),
        },
        "fc_outputs": {
            "history_daily": pd.read_csv(PROCESSED_DIR / "forecast_history_daily.csv"),
            "model_comparison": pd.read_csv(PROCESSED_DIR / "forecast_model_comparison.csv"),
            "backtest": pd.read_csv(PROCESSED_DIR / "forecast_backtest.csv"),
            "forecast_daily": pd.read_csv(PROCESSED_DIR / "forecast_28d.csv"),
            "forecast_weekly": pd.read_csv(PROCESSED_DIR / "forecast_weekly.csv"),
        },
        "night_vs_day_behavior": pd.read_csv(PROCESSED_DIR / "night_vs_daytime_behavior.csv"),
    }


def apply_global_filters(
    orders_df: pd.DataFrame,
    store_nights_df: pd.DataFrame,
    cities: list,
    weeks: list,
    date_range: tuple,
    hour_bands: list,
    day_or_night: str,
    exp_groups: list,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter both delivered orders and store_nights consistently from sidebar selections."""
    o = orders_df.copy()
    sn = store_nights_df.copy()

    if cities:
        o = o[o["city"].isin(cities)]
        sn = sn[sn["city"].isin(cities)]
    if weeks:
        o = o[o["week_num"].isin(weeks)]
        sn = sn[sn["week_num"].isin(weeks)]
    if date_range and len(date_range) == 2:
        s_date, e_date = date_range[0].strftime("%Y-%m-%d"), date_range[1].strftime("%Y-%m-%d")
        o = o[(o["order_date"] >= s_date) & (o["order_date"] <= e_date)]
        sn = sn[(sn["order_date"] >= s_date) & (sn["order_date"] <= e_date)]
    if hour_bands:
        o = o[o["hour_band"].isin(hour_bands)]
    if day_or_night != "All":
        o = o[o["day_or_night"] == day_or_night]
    if exp_groups:
        o = o[o["experiment_group"].isin(exp_groups)]

    return o, sn


def render_sql_answers_page(answers_df: pd.DataFrame) -> None:
    """Display consolidated 12 business questions with SQL and executive interpretations."""
    st.subheader("12 Business Questions — Verified DuckDB SQL & Answers")
    st.dataframe(
        answers_df[["question_id", "business_question", "answer", "business_interpretation"]],
        use_container_width=True,
        hide_index=True,
    )
    for _, row in answers_df.iterrows():
        with st.expander(f"{row['question_id']}: {row['business_question']} -> {row['answer']}"):
            st.markdown(f"**Interpretation:** {row['business_interpretation']}")
            st.markdown(f"**Methodology:** {row['calculation_methodology']}")
            st.markdown(f"**Assumptions:** {row['assumptions']}")
            st.code(row["sql_query"], language="sql")


def main() -> None:
    """Main Streamlit entrypoint."""
    st.set_page_config(
        page_title="Night Owl Executive Intelligence Platform",
        page_icon="🦉",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()

    data = get_base_data()
    orders_all = data["orders"]
    sn_all = data["store_nights"]

    with st.sidebar:
        st.markdown("## 🦉 Zippto Night Owl")
        st.caption("Executive Intelligence Platform")

        page = st.radio(
            "Navigation",
            [
                "Executive Overview",
                "City Intelligence",
                "Unit Economics",
                "Customer Analytics",
                "Experiment Intelligence",
                "Data Quality",
                "Demand Forecasting",
                "Ask Night Owl (Gen AI)",
                "12 Business Questions (SQL)",
                "CFO Memo & AI Judgment",
                "About & Project Value",
            ],
        )

        st.markdown("---")
        st.markdown("### Global Filters")
        all_cities = sorted(orders_all["city"].unique().tolist())
        sel_cities = st.multiselect("City", all_cities, default=all_cities)

        all_weeks = sorted(orders_all["week_num"].unique().tolist())
        sel_weeks = st.multiselect("Week (1-16)", all_weeks, default=all_weeks)

        min_d = pd.to_datetime(orders_all["order_date"].min()).date()
        max_d = pd.to_datetime(orders_all["order_date"].max()).date()
        sel_dates = st.date_input("Date Range (IST)", value=(min_d, max_d), min_value=min_d, max_value=max_d)

        all_bands = [
            "00:00-03:59 (Night)",
            "04:00-07:59 (Early Morning)",
            "08:00-11:59 (Morning)",
            "12:00-15:59 (Afternoon)",
            "16:00-19:59 (Evening)",
            "20:00-23:59 (Late Evening)",
        ]
        sel_bands = st.multiselect("Hour Band", all_bands, default=all_bands)

        sel_period = st.radio("Day or Night", ["All", "Night", "Day"], horizontal=True)

        all_exp = sorted(orders_all["experiment_group"].unique().tolist())
        sel_exp = st.multiselect("Experiment Group", all_exp, default=all_exp)

        filtered_orders, filtered_sn = apply_global_filters(
            orders_all, sn_all, sel_cities, sel_weeks, sel_dates, sel_bands, sel_period, sel_exp
        )

        st.markdown("---")
        st.caption(f"Filtered Orders: **{len(filtered_orders):,}** / {len(orders_all):,}")
        csv_sample = filtered_orders.head(50000).to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Filtered Data (CSV)",
            data=csv_sample,
            file_name="zippto_filtered_orders.csv",
            mime="text/csv",
            help="Downloads up to 50,000 filtered rows for lightweight browser export.",
        )
        st.markdown("---")
        st.markdown("**Author:** RAJA V (`@vraja10`)  \nRole: Data Analyst (Gen AI)")

    if page == "Executive Overview":
        p1_executive_overview.render(filtered_orders, filtered_sn)
    elif page == "City Intelligence":
        p2_city_intelligence.render(filtered_orders, filtered_sn)
    elif page == "Unit Economics":
        p3_unit_economics.render(filtered_orders, filtered_sn)
    elif page == "Customer Analytics":
        p4_customer_analytics.render(filtered_orders, data["customers"], data["night_vs_day_behavior"])
    elif page == "Experiment Intelligence":
        p5_experiment_intelligence.render(data["exp_outputs"])
    elif page == "Data Quality":
        p6_data_quality.render(data["dq_report"])
    elif page == "Demand Forecasting":
        p7_demand_forecasting.render(data["fc_outputs"])
    elif page == "Ask Night Owl (Gen AI)":
        p8_ask_night_owl.render()
    elif page == "12 Business Questions (SQL)":
        render_sql_answers_page(data["business_answers"])
    elif page == "CFO Memo & AI Judgment":
        p9_cfo_memo_and_ai.render()
    elif page == "About & Project Value":
        p10_about_and_impact.render()


if __name__ == "__main__":
    main()
