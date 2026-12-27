"""Four-week night demand forecasting and night-customer daytime behavior analysis."""

from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import PROCESSED_DIR


def _wape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denom = float(np.sum(np.abs(y_true)))
    return float(100.0 * np.sum(np.abs(y_true - y_pred)) / denom) if denom > 0 else 0.0


def build_daily_night_series(orders_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate clean post-launch night orders to daily time series (56 days)."""
    night = orders_df[orders_df["since_launch"] & orders_df["is_night"]].copy()
    daily = (
        night.groupby("order_date", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
        )
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    daily["date"] = pd.to_datetime(daily["order_date"])
    daily["day_of_week"] = daily["date"].dt.day_name()
    return daily


def _fit_predict_models(train_y: np.ndarray, horizon: int) -> Dict[str, np.ndarray]:
    """Fit Naive (7-day seasonal), 7-Day Moving Average, and Holt-Winters models."""
    # 1. Seasonal Naive (repeat last 7 days cyclically)
    last_week = train_y[-7:]
    naive_pred = np.array([last_week[i % 7] for i in range(horizon)], dtype=float)

    # 2. 7-Day Moving Average (flat projection of trailing 7-day mean)
    ma7_val = float(np.mean(train_y[-7:]))
    ma7_pred = np.full(horizon, ma7_val, dtype=float)

    # 3. Holt-Winters Exponential Smoothing (additive damped trend + 7-day seasonal)
    hw_fit = ExponentialSmoothing(
        train_y,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=7,
    ).fit(optimized=True)
    hw_pred = np.asarray(hw_fit.forecast(horizon), dtype=float)

    return {
        "Seasonal Naive (t-7)": naive_pred,
        "7-Day Moving Average": ma7_pred,
        "Holt-Winters ETS": hw_pred,
    }


def run_demand_forecasting(
    orders_df: pd.DataFrame,
    test_days: int = 14,
    forecast_days: int = 28,
    save_outputs: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Run chronological train/test evaluation and produce 4-week (28-day) forecast with intervals."""
    daily = build_daily_night_series(orders_df)
    y = daily["night_orders"].to_numpy(dtype=float)

    split_idx = len(y) - test_days
    train_y, test_y = y[:split_idx], y[split_idx:]
    test_dates = daily["order_date"].iloc[split_idx:].tolist()

    test_preds = _fit_predict_models(train_y, horizon=test_days)

    eval_rows = []
    backtest_rows = []
    for model_name, preds in test_preds.items():
        mae = float(np.mean(np.abs(test_y - preds)))
        rmse = float(np.sqrt(np.mean((test_y - preds) ** 2)))
        wape = _wape(test_y, preds)
        eval_rows.append({
            "model": model_name,
            "train_days": split_idx,
            "test_days": test_days,
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "wape_pct": round(wape, 2),
        })
        for d, actual, pred in zip(test_dates, test_y, preds):
            backtest_rows.append({
                "order_date": d,
                "model": model_name,
                "actual_orders": int(actual),
                "predicted_orders": round(float(pred), 2),
            })

    eval_df = pd.DataFrame(eval_rows).sort_values("rmse").reset_index(drop=True)
    backtest_df = pd.DataFrame(backtest_rows)
    best_model_name = str(eval_df.iloc[0]["model"])

    # Refit all models on full 56 days and produce 28-day (4-week) forecast
    full_preds = _fit_predict_models(y, horizon=forecast_days)
    best_forecast = full_preds[best_model_name]

    # Estimate residual std from best model on test window (or in-sample) for prediction intervals
    best_test_resid_std = float(np.std(test_y - test_preds[best_model_name], ddof=1))
    last_date = daily["date"].max()
    future_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=forecast_days, freq="D")

    forecast_rows = []
    for h_idx, f_date in enumerate(future_dates, start=1):
        # Uncertainty widens gently across forecast weeks (1 + 0.08 * week_ahead)
        scale = best_test_resid_std * np.sqrt(1.0 + 0.10 * ((h_idx - 1) // 7))
        pt = float(best_forecast[h_idx - 1])
        forecast_rows.append({
            "order_date": f_date.strftime("%Y-%m-%d"),
            "forecast_week": f"Forecast W{((h_idx - 1) // 7) + 1}",
            "day_of_week": f_date.day_name(),
            "best_model": best_model_name,
            "forecast_orders": round(pt, 1),
            "ci80_low": round(max(0.0, pt - 1.2816 * scale), 1),
            "ci80_high": round(pt + 1.2816 * scale, 1),
            "ci95_low": round(max(0.0, pt - 1.96 * scale), 1),
            "ci95_high": round(pt + 1.96 * scale, 1),
            "naive_forecast": round(float(full_preds["Seasonal Naive (t-7)"][h_idx - 1]), 1),
            "ma7_forecast": round(float(full_preds["7-Day Moving Average"][h_idx - 1]), 1),
            "hw_forecast": round(float(full_preds["Holt-Winters ETS"][h_idx - 1]), 1),
        })
    forecast_df = pd.DataFrame(forecast_rows)

    weekly_forecast_df = (
        forecast_df.groupby("forecast_week", as_index=False)
        .agg(
            start_date=("order_date", "min"),
            end_date=("order_date", "max"),
            forecast_orders=("forecast_orders", "sum"),
            ci80_low=("ci80_low", "sum"),
            ci80_high=("ci80_high", "sum"),
            ci95_low=("ci95_low", "sum"),
            ci95_high=("ci95_high", "sum"),
        )
    )

    if save_outputs:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        daily.to_csv(PROCESSED_DIR / "forecast_history_daily.csv", index=False)
        eval_df.to_csv(PROCESSED_DIR / "forecast_model_comparison.csv", index=False)
        backtest_df.to_csv(PROCESSED_DIR / "forecast_backtest.csv", index=False)
        forecast_df.to_csv(PROCESSED_DIR / "forecast_28d.csv", index=False)
        weekly_forecast_df.to_csv(PROCESSED_DIR / "forecast_weekly.csv", index=False)

    return {
        "history_daily": daily,
        "model_comparison": eval_df,
        "backtest": backtest_df,
        "forecast_daily": forecast_df,
        "forecast_weekly": weekly_forecast_df,
    }


def analyze_night_vs_daytime_behavior(
    orders_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    save_outputs: bool = True,
) -> pd.DataFrame:
    """Compare daytime ordering of night vs non-night customers while controlling for observation window."""
    sl = orders_df[orders_df["since_launch"]].copy()
    night_cust_ids = set(sl.loc[sl["is_night"], "customer_id"].unique())

    # Post-launch daytime orders (equal 56-day observation window for all assigned customers)
    post_day = (
        sl[~sl["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(post_day_orders=("order_id", "count"), post_day_gmv=("gmv", "sum"))
    )
    # Pre-launch orders (Weeks 1-8: removes post-launch simultaneity)
    pre_day = (
        orders_df[~orders_df["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
    )

    u = (
        customers_df.merge(post_day, on="customer_id", how="left")
        .merge(pre_day, on="customer_id", how="left")
        .fillna({"post_day_orders": 0, "post_day_gmv": 0.0, "pre_orders": 0, "pre_gmv": 0.0})
    )
    u["is_night_customer"] = u["customer_id"].isin(night_cust_ids)
    u["signup_dt"] = pd.to_datetime(u["signup_date"])
    # Customers signed up before data start have full 16-week observation period
    u["full_16wk_tenure"] = u["signup_dt"] <= pd.Timestamp("2026-08-03")

    rows = []
    for cohort_label, sub in [("All Customers (42,000)", u), ("Full-Tenure Cohort (Signup <= 2026-08-03)", u[u["full_16wk_tenure"]])]:
        n_grp = sub[sub["is_night_customer"]]
        d_grp = sub[~sub["is_night_customer"]]
        _, p_post = stats.ttest_ind(n_grp["post_day_orders"], d_grp["post_day_orders"], equal_var=False)
        _, p_pre = stats.ttest_ind(n_grp["pre_orders"], d_grp["pre_orders"], equal_var=False)
        rows.append({
            "cohort": cohort_label,
            "night_customers": int(len(n_grp)),
            "non_night_customers": int(len(d_grp)),
            "post_day_orders_night_cust": round(float(n_grp["post_day_orders"].mean()), 4),
            "post_day_orders_non_night_cust": round(float(d_grp["post_day_orders"].mean()), 4),
            "post_day_diff": round(float(n_grp["post_day_orders"].mean() - d_grp["post_day_orders"].mean()), 4),
            "post_day_p_value": round(float(p_post), 4),
            "pre_orders_night_cust": round(float(n_grp["pre_orders"].mean()), 4),
            "pre_orders_non_night_cust": round(float(d_grp["pre_orders"].mean()), 4),
            "pre_diff": round(float(n_grp["pre_orders"].mean() - d_grp["pre_orders"].mean()), 4),
            "pre_p_value": round(float(p_pre), 4),
        })

    out_df = pd.DataFrame(rows)
    if save_outputs:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(PROCESSED_DIR / "night_vs_daytime_behavior.csv", index=False)
    return out_df


if __name__ == "__main__":
    from src.data_loader import load_cleaned_tables

    t = load_cleaned_tables()
    fc = run_demand_forecasting(t["orders_delivered"], save_outputs=True)
    print("=== Model Comparison (14-day chronological holdout) ===")
    print(fc["model_comparison"].to_string(index=False))
    print("\n=== 4-Week Weekly Forecast ===")
    print(fc["forecast_weekly"].to_string(index=False))
    beh = analyze_night_vs_daytime_behavior(t["orders_delivered"], t["customers"], save_outputs=True)
    print("\n=== Night Customer vs Non-Night Customer Daytime Orders ===")
    print(beh.to_string(index=False))
