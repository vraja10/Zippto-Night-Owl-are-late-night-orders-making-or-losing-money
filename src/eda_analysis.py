"""Exploratory data analysis and statistical profiling utilities."""

from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats


def compute_statistical_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute central tendency, dispersion, shape, and IQR outliers for key numeric metrics."""
    cols = ["gmv", "net_gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes", "variable_cm"]
    rows = []
    for col in cols:
        s = df[col].dropna().astype(float)
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = int(((s < lower) | (s > upper)).sum())
        mode_val = float(s.mode().iloc[0]) if not s.mode().empty else np.nan
        rows.append({
            "metric": col,
            "count": int(len(s)),
            "mean": round(float(s.mean()), 3),
            "median": round(float(s.median()), 3),
            "mode": round(mode_val, 3),
            "variance": round(float(s.var(ddof=1)), 3),
            "std_dev": round(float(s.std(ddof=1)), 3),
            "skewness": round(float(stats.skew(s)), 3),
            "kurtosis": round(float(stats.kurtosis(s)), 3),
            "iqr": round(float(iqr), 3),
            "iqr_lower_bound": round(float(lower), 3),
            "iqr_upper_bound": round(float(upper), 3),
            "outlier_count": outliers,
            "outlier_pct": round(100.0 * outliers / len(s), 2),
        })
    return pd.DataFrame(rows)


def compute_correlation_and_covariance(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Compute Pearson correlation and covariance matrices across numeric order variables."""
    cols = ["gmv", "discount", "delivery_fee", "delivered_minutes", "refund_amount", "rider_cost", "variable_cm"]
    sub = df[cols].astype(float)
    return {
        "correlation": sub.corr().round(4),
        "covariance": sub.cov().round(2),
    }


def compute_customer_segments(df: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    """Segment all 42,000 customers by post-launch night vs day order behavior."""
    sl = df[df["since_launch"]].copy()
    agg = (
        sl.groupby("customer_id", as_index=False)
        .agg(
            total_orders_post=("order_id", "count"),
            night_orders=("is_night", "sum"),
            day_orders=("is_night", lambda s: (~s).sum()),
            total_gmv_post=("gmv", "sum"),
            net_gmv_post=("net_gmv", "sum"),
            total_var_cm=("variable_cm", "sum"),
            refunded_orders=("is_refunded", "sum"),
        )
    )
    merged = customers.merge(agg, on="customer_id", how="left").fillna(
        {
            "total_orders_post": 0,
            "night_orders": 0,
            "day_orders": 0,
            "total_gmv_post": 0.0,
            "net_gmv_post": 0.0,
            "total_var_cm": 0.0,
            "refunded_orders": 0,
        }
    )
    merged["night_orders"] = merged["night_orders"].astype(int)
    merged["day_orders"] = merged["day_orders"].astype(int)
    merged["total_orders_post"] = merged["total_orders_post"].astype(int)

    conditions = [
        merged["total_orders_post"] == 0,
        merged["night_orders"] == 0,
        merged["night_orders"] == 1,
        merged["night_orders"].between(2, 4),
        merged["night_orders"] >= 5,
    ]
    labels = [
        "Dormant (0 post-launch orders)",
        "Day-Only Loyalists",
        "One-Time Night Triers (1 night)",
        "Repeat Night Owls (2-4 night)",
        "Power Night Owls (5+ night)",
    ]
    merged["segment"] = np.select(conditions, labels, default="Other")
    return merged


def summarize_customer_segments(segmented_customers: pd.DataFrame) -> pd.DataFrame:
    """Aggregate KPIs per customer behavioral segment."""
    summary = (
        segmented_customers.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_post_orders=("total_orders_post", "mean"),
            avg_night_orders=("night_orders", "mean"),
            avg_day_orders=("day_orders", "mean"),
            avg_net_gmv=("net_gmv_post", "mean"),
            total_net_gmv=("net_gmv_post", "sum"),
        )
    )
    summary["customer_share_pct"] = (100.0 * summary["customers"] / len(segmented_customers)).round(2)
    return summary.sort_values("customers", ascending=False).reset_index(drop=True)
