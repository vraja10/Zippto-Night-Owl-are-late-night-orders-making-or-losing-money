"""Automated tests for A/B experiment ITT denominators, percentage lift, and read-only AI SQL."""

import pytest

from src.ai_assistant import ask_night_owl, validate_readonly_sql
from src.data_loader import load_cleaned_tables
from src.experiment_analysis import build_user_experiment_table, check_randomization_balance, compute_experiment_metrics


@pytest.fixture(scope="module")
def tables():
    return load_cleaned_tables()


def test_experiment_itt_denominators_and_lift(tables):
    user_df = build_user_experiment_table(tables["orders_delivered"], tables["customers"], tables["experiment"])
    assert len(user_df) == 42000

    treat = user_df[user_df["experiment_group"] == "free_delivery"]
    ctrl = user_df[user_df["experiment_group"] == "control"]
    assert len(treat) == 21098
    assert len(ctrl) == 20902

    # Check percentage lift matches manual calculation
    m_t = float(treat["night_orders"].mean())
    m_c = float(ctrl["night_orders"].mean())
    expected_lift = 100.0 * (m_t - m_c) / m_c

    metrics = compute_experiment_metrics(user_df, tables["orders_delivered"], n_boot=200)
    row = metrics[metrics["metric"] == "Night Orders per Assigned User"].iloc[0]
    assert pytest.approx(float(row["relative_lift_pct"]), abs=0.02) == round(expected_lift, 2)
    assert row["p_value"] < 0.05

    # Randomization balance checks pass at alpha=0.05
    rand = check_randomization_balance(user_df)["balance_checks"]
    assert rand["balanced_at_alpha_0_05"].all()


def test_ai_assistant_readonly_guardrails():
    with pytest.raises(ValueError):
        validate_readonly_sql("DROP TABLE orders_delivered")
    with pytest.raises(ValueError):
        validate_readonly_sql("SELECT 1; DELETE FROM customers")

    resp = ask_night_owl("Are night deliveries profitable?")
    assert not resp.result_df.empty
    assert "unprofitable" in resp.answer_text.lower()
