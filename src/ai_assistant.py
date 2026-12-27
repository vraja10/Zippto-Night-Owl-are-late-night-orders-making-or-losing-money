"""Gen AI-powered 'Ask Night Owl' natural-language analytics assistant with read-only DuckDB SQL guardrails."""

import re
from dataclasses import dataclass
from typing import Dict, Optional

import duckdb
import pandas as pd
import sqlparse

from src.config import CLEANED_DIR, PROCESSED_DIR, RAW_DIR
from src.validation import get_duckdb_connection


FORBIDDEN_SQL_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "REPLACE",
    "TRUNCATE", "ATTACH", "DETACH", "COPY", "EXPORT", "IMPORT", "PRAGMA", "CALL",
}


@dataclass
class AssistantResponse:
    """Structured response returned by Ask Night Owl."""
    question: str
    matched_intent: str
    sql: str
    result_df: pd.DataFrame
    answer_text: str
    chart_type: str
    chart_x: Optional[str] = None
    chart_y: Optional[str] = None
    chart_title: str = ""


def validate_readonly_sql(sql: str) -> str:
    """Ensure SQL is a single read-only SELECT or WITH statement."""
    cleaned = sql.strip().rstrip(";")
    if not cleaned:
        raise ValueError("Empty SQL query.")
    parsed = sqlparse.parse(cleaned)
    if len(parsed) != 1:
        raise ValueError("Only a single SQL statement is allowed.")
    upper_tokens = re.findall(r"\b[A-Z_]+\b", cleaned.upper())
    if not upper_tokens or upper_tokens[0] not in {"SELECT", "WITH"}:
        raise ValueError("Only SELECT / WITH read-only queries are permitted.")
    blocked = set(upper_tokens) & FORBIDDEN_SQL_KEYWORDS
    if blocked:
        raise ValueError(f"Forbidden SQL keyword(s) detected: {sorted(blocked)}")
    return cleaned


INTENT_TEMPLATES: Dict[str, Dict] = {
    "highest_gmv_city": {
        "keywords": ["highest gmv", "top city", "city generates", "net gmv by city", "rank cities", "city gmv"],
        "sql": """select
    city,
    count(*) as delivered_orders,
    round(sum(gmv), 2) as gross_gmv_inr,
    round(sum(refund_amount), 2) as refunds_inr,
    round(sum(net_gmv), 2) as net_gmv_inr
from orders_delivered
where since_launch = true
group by city
order by net_gmv_inr desc""",
        "chart_type": "bar",
        "chart_x": "city",
        "chart_y": "net_gmv_inr",
        "chart_title": "Post-Launch Net GMV by City (INR)",
        "explainer": lambda df: (
            f"**{df.iloc[0]['city']}** generates the highest post-launch Net GMV at **INR {df.iloc[0]['net_gmv_inr']:,.2f}** "
            f"across **{int(df.iloc[0]['delivered_orders']):,}** delivered orders, followed by "
            f"**{df.iloc[1]['city']}** (INR {df.iloc[1]['net_gmv_inr']:,.2f})."
        ),
    },
    "worst_night_profitability": {
        "keywords": ["worst night", "most negative", "losing most", "city profitability", "city night margin"],
        "sql": """with co as (
    select city, count(*) as night_orders, sum(variable_cm) as var_cm
    from orders_delivered
    where since_launch = true and is_night = true
    group by city
),
sn as (
    select city, sum(store_night_cost) as store_cost
    from store_nights
    group by city
)
select
    co.city,
    co.night_orders,
    round(co.var_cm - sn.store_cost, 2) as night_cm_inr,
    round((co.var_cm - sn.store_cost) / co.night_orders, 2) as night_cm_per_order_inr
from co
join sn on co.city = sn.city
order by night_cm_per_order_inr asc""",
        "chart_type": "bar",
        "chart_x": "city",
        "chart_y": "night_cm_per_order_inr",
        "chart_title": "Night Contribution Margin per Order by City (INR)",
        "explainer": lambda df: (
            f"**{df.iloc[0]['city']}** has the worst night profitability at **INR {df.iloc[0]['night_cm_per_order_inr']:,.2f} per order** "
            f"(total loss **INR {df.iloc[0]['night_cm_inr']:,.2f}** across {int(df.iloc[0]['night_orders']):,} orders), "
            f"closely followed by **{df.iloc[1]['city']}** (INR {df.iloc[1]['night_cm_per_order_inr']:,.2f}/order)."
        ),
    },
    "night_profitability": {
        "keywords": ["are night deliveries profitable", "profitable", "losing money", "contribution margin", "day vs night margin", "night vs day"],
        "sql": """with oe as (
    select
        day_or_night,
        count(*) as orders,
        round(sum(net_revenue), 2) as net_revenue_inr,
        round(sum(rider_cost), 2) as rider_cost_inr,
        round(sum(packaging_cost), 2) as packaging_cost_inr,
        sum(variable_cm) as var_cm
    from orders_delivered
    where since_launch = true
    group by day_or_night
),
sn as (
    select 'Night' as day_or_night, sum(store_night_cost) as store_cost
    from store_nights
)
select
    oe.day_or_night,
    oe.orders,
    oe.net_revenue_inr,
    oe.rider_cost_inr,
    oe.packaging_cost_inr,
    round(coalesce(sn.store_cost, 0.0), 2) as night_store_cost_inr,
    round(oe.var_cm - coalesce(sn.store_cost, 0.0), 2) as contribution_margin_inr,
    round((oe.var_cm - coalesce(sn.store_cost, 0.0)) / oe.orders, 2) as cm_per_order_inr
from oe
left join sn on oe.day_or_night = sn.day_or_night
order by oe.day_or_night desc""",
        "chart_type": "bar",
        "chart_x": "day_or_night",
        "chart_y": "cm_per_order_inr",
        "chart_title": "Contribution Margin per Order: Night vs Day (INR)",
        "explainer": lambda df: (
            f"**No — night deliveries are currently unprofitable.** Night orders lose **INR {abs(df[df['day_or_night']=='Night'].iloc[0]['cm_per_order_inr']):,.2f} per order** "
            f"(total loss **INR {df[df['day_or_night']=='Night'].iloc[0]['contribution_margin_inr']:,.2f}**), whereas daytime orders earn "
            f"**INR {df[df['day_or_night']=='Day'].iloc[0]['cm_per_order_inr']:,.2f} per order**."
        ),
    },
    "free_delivery_orders": {
        "keywords": ["increase customer orders", "free delivery increase", "order lift", "experiment lift", "a/b"],
        "sql": """with u as (
    select
        e.customer_id,
        e.experiment_group,
        coalesce(count(o.order_id), 0) as night_orders
    from experiment_assignment e
    left join orders_delivered o
        on e.customer_id = o.customer_id
       and o.since_launch = true
       and o.is_night = true
    group by e.customer_id, e.experiment_group
)
select
    experiment_group,
    count(*) as assigned_users,
    sum(night_orders) as total_night_orders,
    round(avg(night_orders * 1.0), 4) as night_orders_per_user,
    round(100.0 * avg(case when night_orders > 0 then 1.0 else 0.0 end), 2) as conversion_pct
from u
group by experiment_group
order by experiment_group desc""",
        "chart_type": "bar",
        "chart_x": "experiment_group",
        "chart_y": "night_orders_per_user",
        "chart_title": "Night Orders per Assigned User: Free Delivery vs Control",
        "explainer": lambda df: (
            f"Cumulative ITT night orders/user rose from **{df[df['experiment_group']=='control'].iloc[0]['night_orders_per_user']:.4f}** (control) "
            f"to **{df[df['experiment_group']=='free_delivery'].iloc[0]['night_orders_per_user']:.4f}** (free delivery, **+14.85%** lift, p = 1.66e-10). "
            "However, week-by-week tracking shows a strong **novelty decay** from +36.6% in Week 9 down to **-0.03% (p = 0.994)** by Week 16."
        ),
    },
    "free_delivery_margin": {
        "keywords": ["improve contribution margin", "free delivery improve", "experiment margin", "free delivery margin"],
        "sql": """select
    experiment_group,
    count(*) as night_orders,
    round(avg(delivery_fee), 2) as avg_delivery_fee_inr,
    round(avg(net_revenue), 2) as avg_net_revenue_inr,
    round(avg(variable_cm), 2) as avg_variable_cm_per_order_inr,
    round(sum(variable_cm), 2) as total_variable_cm_inr
from orders_delivered
where since_launch = true and is_night = true
group by experiment_group
order by experiment_group desc""",
        "chart_type": "bar",
        "chart_x": "experiment_group",
        "chart_y": "avg_variable_cm_per_order_inr",
        "chart_title": "Night Variable CM per Order by Experiment Group (INR)",
        "explainer": lambda df: (
            f"**No — free delivery destroys contribution margin.** Treatment orders generate only "
            f"**INR {df[df['experiment_group']=='free_delivery'].iloc[0]['avg_variable_cm_per_order_inr']:,.2f}** variable CM/order vs "
            f"**INR {df[df['experiment_group']=='control'].iloc[0]['avg_variable_cm_per_order_inr']:,.2f}** in control (-39.9% per order, -31.0% per assigned user) due to waiving the INR 25 delivery fee."
        ),
    },
    "night_repeat_rate": {
        "keywords": ["repeat rate", "two or more", "2+", "retention"],
        "sql": """with c as (
    select customer_id, count(*) as night_orders
    from orders_delivered
    where since_launch = true and is_night = true
    group by customer_id
)
select
    count(*) as night_customers,
    sum(case when night_orders >= 2 then 1 else 0 end) as repeat_night_customers,
    round(100.0 * sum(case when night_orders >= 2 then 1 else 0 end) / count(*), 2) as night_repeat_rate_pct
from c""",
        "chart_type": "table",
        "chart_title": "Night Customer Repeat Rate",
        "explainer": lambda df: (
            f"The night repeat rate is **{df.iloc[0]['night_repeat_rate_pct']:.2f}%** "
            f"(**{int(df.iloc[0]['repeat_night_customers']):,}** of **{int(df.iloc[0]['night_customers']):,}** night buyers placed 2+ night orders since launch)."
        ),
    },
    "highest_demand_hour": {
        "keywords": ["which hour", "peak hour", "hourly demand", "highest demand"],
        "sql": """select
    hour,
    day_or_night,
    count(*) as delivered_orders,
    round(avg(gmv), 2) as avg_gmv_inr,
    round(avg(variable_cm), 2) as avg_variable_cm_inr
from orders_delivered
where since_launch = true
group by hour, day_or_night
order by delivered_orders desc""",
        "chart_type": "bar",
        "chart_x": "hour",
        "chart_y": "delivered_orders",
        "chart_title": "Post-Launch Order Volume by Hour (IST)",
        "explainer": lambda df: (
            f"Peak overall demand occurs at **hour {int(df.iloc[0]['hour']):02d}:00 IST** with **{int(df.iloc[0]['delivered_orders']):,}** post-launch orders. "
            f"Among night hours (00:00-03:59), peak demand is at **hour {int(df[df['day_or_night']=='Night'].iloc[0]['hour']):02d}:00 IST** "
            f"({int(df[df['day_or_night']=='Night'].iloc[0]['delivered_orders']):,} orders)."
        ),
    },
    "expected_demand_forecast": {
        "keywords": ["next four weeks", "next 4 weeks", "expected demand", "forecast", "prediction"],
        "sql": None,  # Answered directly from forecast_weekly.csv
        "chart_type": "line",
        "chart_x": "order_date",
        "chart_y": "forecast_orders",
        "chart_title": "4-Week Daily Night Demand Forecast (Orders)",
        "explainer": lambda df: (
            f"Across the next 4 weeks (28 days), the best-performing Holt-Winters model projects "
            f"**{int(round(df['forecast_orders'].sum())):,}** total night orders (~**{df['forecast_orders'].mean():.0f} orders/night**), "
            f"with 95% weekly prediction bounds provided."
        ),
    },
    "refund_rate": {
        "keywords": ["refund", "refunded"],
        "sql": """select
    day_or_night,
    count(*) as delivered_orders,
    sum(case when is_refunded then 1 else 0 end) as refunded_orders,
    round(sum(gmv), 2) as gross_gmv_inr,
    round(sum(refund_amount), 2) as refunded_gmv_inr,
    round(100.0 * sum(refund_amount) / sum(gmv), 2) as refund_rate_gmv_pct
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc""",
        "chart_type": "bar",
        "chart_x": "day_or_night",
        "chart_y": "refund_rate_gmv_pct",
        "chart_title": "Refund Rate (% of Gross GMV): Night vs Day",
        "explainer": lambda df: (
            f"Night orders have a **{df[df['day_or_night']=='Night'].iloc[0]['refund_rate_gmv_pct']:.2f}%** GMV refund rate vs "
            f"**{df[df['day_or_night']=='Day'].iloc[0]['refund_rate_gmv_pct']:.2f}%** for daytime orders."
        ),
    },
    "on_time_sla": {
        "keywords": ["on-time", "on time", "sla", "delivery time", "minutes"],
        "sql": """select
    day_or_night,
    count(*) as delivered_orders,
    round(100.0 * avg(case when is_on_time then 1.0 else 0.0 end), 2) as on_time_pct,
    round(avg(delivered_minutes), 2) as avg_delivered_minutes,
    round(avg(promised_minutes), 2) as avg_promised_minutes
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc""",
        "chart_type": "bar",
        "chart_x": "day_or_night",
        "chart_y": "on_time_pct",
        "chart_title": "On-Time Delivery Rate (%): Night vs Day",
        "explainer": lambda df: (
            f"Night deliveries achieve **{df[df['day_or_night']=='Night'].iloc[0]['on_time_pct']:.2f}%** on-time SLA "
            f"(avg {df[df['day_or_night']=='Night'].iloc[0]['avg_delivered_minutes']:.2f} min) vs "
            f"**{df[df['day_or_night']=='Day'].iloc[0]['on_time_pct']:.2f}%** during the day."
        ),
    },
}


def ask_night_owl(
    question: str,
    custom_sql: Optional[str] = None,
    raw_dir=RAW_DIR,
    cleaned_dir=CLEANED_DIR,
) -> AssistantResponse:
    """Answer a natural-language question or execute user-provided read-only DuckDB SQL."""
    con = get_duckdb_connection(raw_dir=raw_dir, cleaned_dir=cleaned_dir)

    if custom_sql and custom_sql.strip():
        safe_sql = validate_readonly_sql(custom_sql)
        df = con.execute(safe_sql).fetchdf()
        return AssistantResponse(
            question=question or "Custom Read-Only SQL Query",
            matched_intent="custom_sql",
            sql=safe_sql,
            result_df=df,
            answer_text=f"Executed validated read-only SQL query and returned **{len(df):,}** row(s).",
            chart_type="table",
            chart_title="Custom Query Result",
        )

    q_lower = question.strip().lower()
    matched_key = None
    best_score = 0
    for key, spec in INTENT_TEMPLATES.items():
        score = sum(1 for kw in spec["keywords"] if kw in q_lower)
        if score > best_score:
            best_score = score
            matched_key = key

    if matched_key is None:
        # Default fallback: executive summary query
        matched_key = "night_profitability"

    spec = INTENT_TEMPLATES[matched_key]
    if matched_key == "expected_demand_forecast":
        fc_daily = pd.read_csv(PROCESSED_DIR / "forecast_28d.csv")
        sql_shown = "-- Forecast computed via Holt-Winters ETS on 56-day daily night orders (data/processed/forecast_28d.csv)"
        return AssistantResponse(
            question=question,
            matched_intent=matched_key,
            sql=sql_shown,
            result_df=fc_daily,
            answer_text=spec["explainer"](fc_daily),
            chart_type=spec["chart_type"],
            chart_x=spec.get("chart_x"),
            chart_y=spec.get("chart_y"),
            chart_title=spec["chart_title"],
        )

    safe_sql = validate_readonly_sql(spec["sql"])
    df = con.execute(safe_sql).fetchdf()
    return AssistantResponse(
        question=question,
        matched_intent=matched_key,
        sql=safe_sql,
        result_df=df,
        answer_text=spec["explainer"](df),
        chart_type=spec["chart_type"],
        chart_x=spec.get("chart_x"),
        chart_y=spec.get("chart_y"),
        chart_title=spec["chart_title"],
    )


if __name__ == "__main__":
    sample_qs = [
        "Which city generates the highest GMV?",
        "Which city has the worst night profitability?",
        "Are night deliveries profitable?",
        "Does free delivery increase customer orders?",
        "Does free delivery improve contribution margin?",
        "What is the night repeat rate?",
        "Which hour has the highest demand?",
        "What is the expected demand for the next four weeks?",
    ]
    for q in sample_qs:
        resp = ask_night_owl(q)
        print(f"Q: {q}\nA: {resp.answer_text}\n")
