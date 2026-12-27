"""Automated tests for data cleaning, timestamps, refunds, and quality counts."""

import pandas as pd
import pytest

from src.data_loader import load_cleaned_tables


@pytest.fixture(scope="module")
def tables():
    return load_cleaned_tables()


def test_duplicate_removal_and_unique_order_ids(tables):
    deliv = tables["orders_delivered"]
    refunds = tables["refunds"]
    dq = pd.read_csv("data/processed/data_quality_report.csv").set_index("metric")["value"]

    assert deliv["order_id"].is_unique
    assert refunds["order_id"].is_unique
    assert int(dq["Duplicate order_id rows removed (total)"]) == 3702
    assert len(deliv) == 316981


def test_utc_to_ist_conversion_and_raw_utc_count(tables):
    deliv = tables["orders_delivered"]
    dq = pd.read_csv("data/processed/data_quality_report.csv").set_index("metric")["value"]

    assert int(dq["Raw UTC timestamp rows (legacy_pos)"]) == 102224
    # All delivered orders in IST fall strictly within 2026-08-03 .. 2026-11-22
    assert deliv["order_ts_ist"].min() >= pd.Timestamp("2026-08-03 00:00:00")
    assert deliv["order_ts_ist"].max() <= pd.Timestamp("2026-11-22 23:59:59")


def test_night_and_day_classification(tables):
    deliv = tables["orders_delivered"]
    night = deliv[deliv["is_night"]]
    day = deliv[~deliv["is_night"]]

    assert set(night["hour"].unique()).issubset({0, 1, 2, 3})
    assert not set(day["hour"].unique()).intersection({0, 1, 2, 3})
    assert (night["day_or_night"] == "Night").all()
    assert (day["day_or_night"] == "Day").all()


def test_launch_date_filtering(tables):
    deliv = tables["orders_delivered"]
    pre_launch = deliv[~deliv["since_launch"]]
    post_launch = deliv[deliv["since_launch"]]

    assert int(pre_launch["is_night"].sum()) == 0
    assert post_launch["order_ts_ist"].min() >= pd.Timestamp("2026-09-28 00:00:00")
    assert pre_launch["order_ts_ist"].max() < pd.Timestamp("2026-09-28 00:00:00")


def test_refund_reconciliation(tables):
    deliv = tables["orders_delivered"]
    refunds = tables["refunds"]

    assert refunds["parent_order_id"].notna().all()
    assert len(refunds) == 10005
    assert pytest.approx(float(refunds["refund_amount"].sum()), abs=0.05) == float(deliv["refund_amount"].sum())
