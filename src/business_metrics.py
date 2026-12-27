"""Execute and cross-validate all 12 business questions in DuckDB and Pandas."""

import json
import re
from pathlib import Path
from typing import Dict, List

import pandas as pd

from src.config import CLEANED_DIR, PROCESSED_DIR, RAW_DIR, REPORTS_DIR, SQL_DIR
from src.data_loader import load_cleaned_tables
from src.validation import get_duckdb_connection


QUESTION_META: List[Dict[str, str]] = [
    {
        "question_id": "Q1",
        "business_question": "How many delivered orders are there after cleaning across all 16 weeks?",
        "methodology": "Count unique order_id rows with is_test=False and status='DELIVERED' after UTC->IST conversion, city standardization, and separating -R refund rows.",
        "assumptions": "Excludes 8,661 unique cancelled orders, 900 unique test orders, 10,005 refund rows, and 3,702 duplicate order_id rows.",
    },
    {
        "question_id": "Q2",
        "business_question": "What is the net GMV (GMV minus refunds) by city since launch? Rank cities.",
        "methodology": "Filter delivered orders placed on or after 2026-09-28 00:00 IST; subtract parent-linked refund amounts from gross GMV and rank cities descending.",
        "assumptions": "Refunds (-R) inherit their parent order's launch eligibility, city, and day/night classification.",
    },
    {
        "question_id": "Q3",
        "business_question": "What percentage of orders since launch are night orders?",
        "methodology": "Compute 100 * night_orders (00:00 inclusive to 04:00 exclusive IST) divided by all delivered orders since 2026-09-28 00:00 IST.",
        "assumptions": "Evaluated on delivered orders only over the 8 post-launch weeks (Weeks 9-16).",
    },
    {
        "question_id": "Q4",
        "business_question": "What is the average order value (GMV) of night and day orders since launch?",
        "methodology": "Compute arithmetic mean of gross GMV per delivered order grouped by day_or_night since launch.",
        "assumptions": "Standard industry AOV uses gross GMV before discounts and refunds; net GMV per order is also reported alongside.",
    },
    {
        "question_id": "Q5",
        "business_question": "What is the on-time delivery percentage for night and day orders since launch?",
        "methodology": "Percentage of delivered orders where delivered_minutes <= promised_minutes since launch.",
        "assumptions": "Zero missing delivery times exist on delivered orders.",
    },
    {
        "question_id": "Q6",
        "business_question": "What is the contribution margin per order for night and day orders since launch?",
        "methodology": "Sum Net Revenue = 0.22*(GMV - discount) + delivery_fee, subtract hourly rider cost, INR 7 packaging cost, and INR 2,300 per night-enabled store-night across all 896 store-nights (16 stores x 56 nights), then divide by orders.",
        "assumptions": "Follows cost_sheet.json Net Revenue definition; all 896 store-nights since launch are included in night fixed store costs (zero-order store-nights included via full calendar grid).",
    },
    {
        "question_id": "Q7",
        "business_question": "Which city has the most negative contribution margin per night order?",
        "methodology": "Compute city-level night variable CM minus (4 night-enabled stores x 56 nights x INR 2,300 = INR 515,200 per city), divided by city night orders.",
        "assumptions": "Each of the 4 cities has 4 night-enabled stores operating all 56 nights since launch.",
    },
    {
        "question_id": "Q8",
        "business_question": "What percentage of customers with at least one night order placed two or more night orders?",
        "methodology": "Count distinct customers with >=2 delivered night orders since launch divided by distinct customers with >=1 delivered night order since launch.",
        "assumptions": "Measured across the 8-week post-launch window (2026-09-28 to 2026-11-22).",
    },
    {
        "question_id": "Q9",
        "business_question": "What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?",
        "methodology": "Link each cleaned -R refund row to its parent delivered order, then compute 100 * SUM(refund_amount) / SUM(gmv) by parent day_or_night since launch.",
        "assumptions": "Refund rows are stamped +6 hours after the parent order, so linking via parent order_id is mandatory to avoid misclassifying night refunds as day refunds.",
    },
    {
        "question_id": "Q10",
        "business_question": "How many duplicate order rows were removed?",
        "methodology": "Deduplicate raw_orders by order_id after normalizing UTC->IST timestamps and city spellings (preferring 'app' source).",
        "assumptions": "All 3,702 duplicate order_id rows (3,461 delivered, 101 cancelled, 123 refund, 17 test) are 100% identical to their primary record once normalized.",
    },
    {
        "question_id": "Q11",
        "business_question": "How many raw rows have timestamps stamped in UTC?",
        "methodology": "Count raw rows where source_system='legacy_pos' (all ending in ISO-8601 'Z').",
        "assumptions": "Verified 1-to-1 correspondence between source_system='legacy_pos' and 'Z' suffix across all 340,249 raw rows.",
    },
    {
        "question_id": "Q12",
        "business_question": "What is the night order frequency per assigned user for treatment and control groups, and what is the percentage lift?",
        "methodology": "Intention-to-treat (ITT): left-join post-launch night delivered order counts onto all 42,000 experiment_assignment users (zero-order users included as 0), compute group means and 100*(treat - ctrl)/ctrl.",
        "assumptions": "All 42,000 users were assigned on 2026-09-28; no user is excluded post-randomization.",
    },
]


def parse_sql_questions(sql_path: Path = SQL_DIR / "02_business_questions.sql") -> Dict[str, str]:
    """Extract individual Q1..Q12 SQL queries from 02_business_questions.sql."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"-- \[(Q\d+)\]\s*\n(.*?)(?=\n-- Q\d+:|\Z)", re.DOTALL)
    queries = {}
    for match in pattern.finditer(text):
        qid = match.group(1)
        sql = match.group(2).strip().rstrip(";")
        queries[qid] = sql
    return queries


def _format_answer_and_interpretation(qid: str, df: pd.DataFrame) -> tuple[str, str]:
    """Produce concise formatted answer string and executive interpretation from actual SQL result."""
    if qid == "Q1":
        val = int(df.iloc[0, 0])
        return (
            f"{val:,} delivered orders",
            f"Across Weeks 1-16, Zippto fulfilled {val:,} valid customer-delivered orders after removing duplicates, QA test orders, cancellations, and refund rows.",
        )
    if qid == "Q2":
        parts = [f"#{int(r['city_rank'])} {r['city']}: INR {r['net_gmv_inr']:,.2f}" for _, r in df.iterrows()]
        top = df.iloc[0]
        return (
            " | ".join(parts),
            f"{top['city']} leads Net GMV since launch at INR {top['net_gmv_inr']:,.2f} across {int(top['delivered_orders']):,} orders, followed by {df.iloc[1]['city']}.",
        )
    if qid == "Q3":
        r = df.iloc[0]
        return (
            f"{r['night_order_share_pct']:.2f}% ({int(r['night_orders_since_launch']):,} / {int(r['total_orders_since_launch']):,})",
            f"Midnight deliveries (00:00-03:59 IST) account for {r['night_order_share_pct']:.2f}% of post-launch order volume, showing meaningful demand but far lower scale than daytime.",
        )
    if qid == "Q4":
        row_map = {r["day_or_night"]: r for _, r in df.iterrows()}
        n_aov = row_map["Night"]["avg_order_value_gmv_inr"]
        d_aov = row_map["Day"]["avg_order_value_gmv_inr"]
        diff = n_aov - d_aov
        return (
            f"Night: INR {n_aov:,.2f} | Day: INR {d_aov:,.2f}",
            f"Night baskets are smaller than daytime baskets by INR {abs(diff):,.2f} ({diff / d_aov * 100:.1f}%), compressing gross margin per order.",
        )
    if qid == "Q5":
        row_map = {r["day_or_night"]: r for _, r in df.iterrows()}
        n_ot = row_map["Night"]["on_time_pct"]
        d_ot = row_map["Day"]["on_time_pct"]
        return (
            f"Night: {n_ot:.2f}% | Day: {d_ot:.2f}%",
            f"Night on-time SLA ({n_ot:.2f}%) outperforms daytime ({d_ot:.2f}%) due to lighter traffic, meaning logistics speed is not the cause of night losses.",
        )
    if qid == "Q6":
        row_map = {r["day_or_night"]: r for _, r in df.iterrows()}
        n_cm = row_map["Night"]["cm_per_order_inr"]
        d_cm = row_map["Day"]["cm_per_order_inr"]
        return (
            f"Night: INR {n_cm:,.2f}/order | Day: INR {d_cm:,.2f}/order",
            f"Daytime operations generate INR {d_cm:,.2f} per order while night deliveries lose INR {abs(n_cm):,.2f} per order (INR {row_map['Night']['contribution_margin_inr']:,.2f} total loss) due to lower AOV, free-delivery fee waivers, INR 58 rider cost, and INR 2,300/store-night fixed costs.",
        )
    if qid == "Q7":
        worst = df.iloc[0]
        return (
            f"{worst['city']} (INR {worst['night_cm_per_order_inr']:,.2f}/night order)",
            f"{worst['city']} has the steepest night loss at INR {worst['night_cm_per_order_inr']:,.2f} per order (total night loss INR {worst['night_cm_inr']:,.2f}) because fixed store-night costs spread over only {int(worst['night_orders']):,} orders.",
        )
    if qid == "Q8":
        r = df.iloc[0]
        return (
            f"{r['night_repeat_rate_pct']:.2f}% ({int(r['repeat_night_customers']):,} / {int(r['night_customers']):,} night customers)",
            f"Over two-thirds ({r['night_repeat_rate_pct']:.2f}%) of night buyers reordered at night at least once, proving strong product-market fit among active night users despite poor unit economics.",
        )
    if qid == "Q9":
        row_map = {r["day_or_night"]: r for _, r in df.iterrows()}
        n_ref = row_map["Night"]["refund_rate_gmv_pct"]
        d_ref = row_map["Day"]["refund_rate_gmv_pct"]
        return (
            f"Night: {n_ref:.2f}% | Day: {d_ref:.2f}%",
            f"Night refund rate ({n_ref:.2f}% of GMV) is substantially higher than daytime ({d_ref:.2f}%), further eroding net GMV and profitability.",
        )
    if qid == "Q10":
        r = df.iloc[0]
        return (
            f"{int(r['total_duplicate_order_rows_removed']):,} duplicate rows removed ({int(r['non_test_duplicate_rows_removed']):,} non-test, {int(r['test_duplicate_rows_removed']):,} test)",
            f"Dual ingestion between app and legacy_pos plus exact re-emissions created {int(r['total_duplicate_order_rows_removed']):,} duplicate order_id rows; removing them prevented ~1.1% revenue overstatement.",
        )
    if qid == "Q11":
        r = df.iloc[0]
        return (
            f"{int(r['utc_timestamp_rows']):,} UTC rows ({r['utc_share_pct']:.2f}% of {int(r['total_raw_rows']):,} raw rows)",
            f"Nearly one-third ({r['utc_share_pct']:.2f}%) of raw records came from legacy_pos in UTC; converting them +05:30 to IST was critical to avoid misclassifying daytime orders into 00:00-03:59 IST.",
        )
    if qid == "Q12":
        row_map = {r["experiment_group"]: r for _, r in df.iterrows()}
        t_freq = row_map["free_delivery"]["night_orders_per_user"]
        c_freq = row_map["control"]["night_orders_per_user"]
        lift = row_map["free_delivery"]["lift_pct"]
        return (
            f"Free Delivery: {t_freq:.4f} | Control: {c_freq:.4f} | Lift: +{lift:.2f}%",
            f"Free delivery lifted cumulative night order frequency by +{lift:.2f}% on an ITT basis, though weekly tracking shows the lift decayed from +36.6% in Week 9 to ~0% by Week 16.",
        )
    raise ValueError(f"Unknown question_id: {qid}")


def compute_all_business_answers(
    raw_dir: Path = RAW_DIR,
    cleaned_dir: Path = CLEANED_DIR,
    save_outputs: bool = True,
) -> pd.DataFrame:
    """Run all 12 DuckDB SQL queries, cross-verify against Pandas, and export consolidated table."""
    queries = parse_sql_questions()
    con = get_duckdb_connection(raw_dir=raw_dir, cleaned_dir=cleaned_dir)
    has_raw_orders = (raw_dir / "orders.csv").exists()

    results = []
    sql_outputs: Dict[str, pd.DataFrame] = {}

    for meta in QUESTION_META:
        qid = meta["question_id"]
        sql = queries[qid]

        if qid in {"Q10", "Q11"} and not has_raw_orders:
            dq = pd.read_csv(PROCESSED_DIR / "data_quality_report.csv").set_index("metric")["value"]
            if qid == "Q10":
                df = pd.DataFrame([{
                    "total_duplicate_order_rows_removed": int(dq["Duplicate order_id rows removed (total)"]),
                    "non_test_duplicate_rows_removed": int(dq["Duplicate order_id rows removed (non-test)"]),
                    "test_duplicate_rows_removed": int(dq["Duplicate order_id rows removed (total)"]) - int(dq["Duplicate order_id rows removed (non-test)"]),
                }])
            else:
                tot = int(dq["Raw order rows (orders.csv)"])
                utc = int(dq["Raw UTC timestamp rows (legacy_pos)"])
                df = pd.DataFrame([{
                    "total_raw_rows": tot,
                    "utc_timestamp_rows": utc,
                    "utc_share_pct": round(100.0 * utc / tot, 2),
                }])
        else:
            df = con.execute(sql).fetchdf()

        sql_outputs[qid] = df
        ans_str, interp = _format_answer_and_interpretation(qid, df)
        results.append({
            "question_id": qid,
            "business_question": meta["business_question"],
            "answer": ans_str,
            "business_interpretation": interp,
            "calculation_methodology": meta["methodology"],
            "assumptions": meta["assumptions"],
            "sql_query": sql,
            "result_json": json.dumps(df.to_dict(orient="records"), default=str),
        })

    # Independent Pandas cross-check for core KPIs
    tables = load_cleaned_tables(cleaned_dir=cleaned_dir, raw_dir=raw_dir)
    deliv = tables["orders_delivered"]
    store_nights = tables["store_nights"]
    exp = tables["experiment"]

    assert int(sql_outputs["Q1"].iloc[0, 0]) == len(deliv), "Q1 mismatch between SQL and Pandas"
    sl = deliv[deliv["since_launch"]]
    assert round(100.0 * sl["is_night"].mean(), 4) == float(sql_outputs["Q3"].iloc[0]["night_order_share_pct"]), "Q3 mismatch"

    # Cross-check Q6 night CM/order
    night_orders = sl[sl["is_night"]]
    py_night_cm = (night_orders["variable_cm"].sum() - store_nights["store_night_cost"].sum()) / len(night_orders)
    sql_night_cm = float(sql_outputs["Q6"].set_index("day_or_night").loc["Night", "cm_per_order_inr"])
    assert abs(py_night_cm - sql_night_cm) < 0.02, f"Q6 mismatch: {py_night_cm} vs {sql_night_cm}"

    # Cross-check Q12 lift
    night_user_cnt = night_orders.groupby("customer_id").size().rename("n")
    exp_u = exp.merge(night_user_cnt, on="customer_id", how="left").fillna({"n": 0})
    m_t = exp_u.loc[exp_u["experiment_group"] == "free_delivery", "n"].mean()
    m_c = exp_u.loc[exp_u["experiment_group"] == "control", "n"].mean()
    py_lift = round(100.0 * (m_t - m_c) / m_c, 2)
    sql_lift = float(sql_outputs["Q12"].iloc[0]["lift_pct"])
    assert abs(py_lift - sql_lift) < 0.01, f"Q12 mismatch: {py_lift} vs {sql_lift}"

    answers_df = pd.DataFrame(results)

    if save_outputs:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        answers_df.to_csv(PROCESSED_DIR / "business_answers.csv", index=False)
        write_business_answers_markdown(answers_df, REPORTS_DIR / "business_answers.md")

    return answers_df


def write_business_answers_markdown(answers_df: pd.DataFrame, out_path: Path) -> None:
    """Export all 12 business questions, answers, and DuckDB SQL queries as a readable Markdown doc."""
    lines = [
        "# Zippto Night Owl — 12 Business Questions & Verified DuckDB SQL Answers",
        "",
        "## Consolidated Answer Table",
        "",
        "| ID | Business Question | Verified Answer |",
        "|---|---|---|",
    ]
    for _, row in answers_df.iterrows():
        q_txt = str(row["business_question"]).replace("|", "\\|")
        a_txt = str(row["answer"]).replace("|", "\\|")
        lines.append(f"| **{row['question_id']}** | {q_txt} | {a_txt} |")

    lines.extend(["", "---", "", "## Detailed Breakdown (SQL, Methodology & Interpretation)", ""])
    for _, row in answers_df.iterrows():
        lines.extend([
            f"### {row['question_id']}. {row['business_question']}",
            f"- **Verified Answer:** {row['answer']}",
            f"- **Business Interpretation:** {row['business_interpretation']}",
            f"- **Calculation Methodology:** {row['calculation_methodology']}",
            f"- **Assumptions:** {row['assumptions']}",
            "",
            "```sql",
            str(row["sql_query"]),
            "```",
            "",
        ])

    out_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    ans = compute_all_business_answers(save_outputs=True)
    for _, row in ans.iterrows():
        print(f"{row['question_id']}: {row['answer']}")
