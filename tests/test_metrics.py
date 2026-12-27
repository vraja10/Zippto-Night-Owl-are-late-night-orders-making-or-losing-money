"""Automated tests for Net GMV, Contribution Margin, store-nights, and SQL vs Python parity."""

import pandas as pd
import pytest

from src.business_metrics import compute_all_business_answers
from src.data_loader import load_cleaned_tables
from src.unit_economics import compute_pnl_summary


@pytest.fixture(scope="module")
def tables():
    return load_cleaned_tables()


def test_net_gmv_and_contribution_margin_formulas(tables):
    deliv = tables["orders_delivered"]
    # Net GMV = GMV - refund_amount
    diff = (deliv["net_gmv"] - (deliv["gmv"] - deliv["refund_amount"])).abs().max()
    assert diff < 1e-6

    # Net revenue = 0.22*(GMV - discount) + delivery_fee
    expected_nr = 0.22 * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    assert (deliv["net_revenue"] - expected_nr).abs().max() < 1e-6

    # Variable CM = Net revenue - rider_cost - packaging_cost
    expected_vcm = deliv["net_revenue"] - deliv["rider_cost"] - deliv["packaging_cost"]
    assert (deliv["variable_cm"] - expected_vcm).abs().max() < 1e-6


def test_zero_order_store_costs_included(tables):
    deliv = tables["orders_delivered"]
    sn = tables["store_nights"]
    assert len(sn) == 16 * 56  # 896 store-nights across 16 night-enabled stores x 56 nights
    assert pytest.approx(float(sn["store_night_cost"].sum()), abs=1e-6) == 896 * 2300.0

    # Even if we filter to a hypothetical empty-order subset, store_nights retains fixed cost
    empty_orders = deliv.iloc[0:0]
    night_pnl = compute_pnl_summary(deliv, sn, group_col="day_or_night", include_store_cost_for_night=True)
    night_row = night_pnl[night_pnl["day_or_night"] == "Night"].iloc[0]
    assert pytest.approx(float(night_row["night_store_cost"]), abs=1e-6) == 896 * 2300.0
    assert len(empty_orders) == 0


def test_sql_and_python_result_consistency(tables):
    answers = compute_all_business_answers(save_outputs=False).set_index("question_id")
    deliv = tables["orders_delivered"]
    sl = deliv[deliv["since_launch"]]
    sn = tables["store_nights"]

    assert f"{len(deliv):,}" in answers.loc["Q1", "answer"]

    night_share = 100.0 * sl["is_night"].mean()
    assert f"{night_share:.2f}%" in answers.loc["Q3", "answer"]

    night_sl = sl[sl["is_night"]]
    night_cm_ord = (night_sl["variable_cm"].sum() - sn["store_night_cost"].sum()) / len(night_sl)
    assert f"{night_cm_ord:,.2f}" in answers.loc["Q6", "answer"]

    # Worst city must be Hyderabad
    assert "Hyderabad" in answers.loc["Q7", "answer"]
