"""Comprehensive unit economics, fixed-cost allocation, and break-even modeling."""

from typing import Dict

import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR


def _filter_store_nights(
    store_nights: pd.DataFrame,
    cities: list | None = None,
    weeks: list | None = None,
    date_range: tuple | None = None,
) -> pd.DataFrame:
    """Filter store_nights consistently with order filters."""
    sn = store_nights.copy()
    if cities:
        sn = sn[sn["city"].isin(cities)]
    if weeks:
        sn = sn[sn["week_num"].isin(weeks)]
    if date_range and len(date_range) == 2:
        start_d, end_d = str(date_range[0]), str(date_range[1])
        sn = sn[(sn["order_date"] >= start_d) & (sn["order_date"] <= end_d)]
    return sn


def compute_pnl_summary(
    orders_df: pd.DataFrame,
    store_nights_df: pd.DataFrame,
    group_col: str | None = None,
    include_store_cost_for_night: bool = True,
) -> pd.DataFrame:
    """Compute full P&L table globally or grouped by a dimension."""
    sl = orders_df[orders_df["since_launch"]].copy()
    if sl.empty:
        return pd.DataFrame()

    if group_col is None:
        sl["_all"] = "All"
        gcol = "_all"
    else:
        gcol = group_col

    agg = (
        sl.groupby(gcol, as_index=False)
        .agg(
            orders=("order_id", "count"),
            night_orders=("is_night", "sum"),
            gross_gmv=("gmv", "sum"),
            discounts=("discount", "sum"),
            refunds=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            gross_margin_goods=("gross_margin_goods", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_cm=("variable_cm", "sum"),
            variable_cm_refund_adj=("variable_cm_after_refund_margin", "sum"),
            on_time_orders=("is_on_time", "sum"),
        )
    )

    if include_store_cost_for_night:
        if gcol == "day_or_night":
            sn_cost = pd.DataFrame([
                {"day_or_night": "Night", "night_store_cost": float(store_nights_df["store_night_cost"].sum()), "store_nights": len(store_nights_df)},
                {"day_or_night": "Day", "night_store_cost": 0.0, "store_nights": 0},
            ])
            agg = agg.merge(sn_cost, on="day_or_night", how="left")
        elif gcol == "hour_band":
            sn_cost = pd.DataFrame([
                {"hour_band": "00:00-03:59 (Night)", "night_store_cost": float(store_nights_df["store_night_cost"].sum()), "store_nights": len(store_nights_df)},
            ])
            agg = agg.merge(sn_cost, on="hour_band", how="left")
            agg["night_store_cost"] = np.where(agg["night_orders"] > 0, agg["night_store_cost"].fillna(0.0), 0.0)
            agg["store_nights"] = np.where(agg["night_orders"] > 0, agg["store_nights"].fillna(0).astype(int), 0)
        elif gcol in {"city", "week_num", "order_date"}:
            sn_grp = (
                store_nights_df.groupby(gcol, as_index=False)
                .agg(night_store_cost=("store_night_cost", "sum"), store_nights=("store_id", "count"))
            )
            agg = agg.merge(sn_grp, on=gcol, how="left")
            # Only attribute night store cost if group has night orders (or if night-only slice)
            agg["night_store_cost"] = np.where(agg["night_orders"] > 0, agg["night_store_cost"].fillna(0.0), 0.0)
            agg["store_nights"] = np.where(agg["night_orders"] > 0, agg["store_nights"].fillna(0).astype(int), 0)
        elif gcol == "_all":
            has_night = int(agg["night_orders"].sum()) > 0
            agg["night_store_cost"] = float(store_nights_df["store_night_cost"].sum()) if has_night else 0.0
            agg["store_nights"] = len(store_nights_df) if has_night else 0
        else:
            agg["night_store_cost"] = 0.0
            agg["store_nights"] = 0
    else:
        agg["night_store_cost"] = 0.0
        agg["store_nights"] = 0

    agg["night_store_cost"] = agg["night_store_cost"].fillna(0.0)
    agg["store_nights"] = agg["store_nights"].fillna(0).astype(int)
    agg["contribution_margin"] = agg["variable_cm"] - agg["night_store_cost"]
    agg["cm_refund_adj"] = agg["variable_cm_refund_adj"] - agg["night_store_cost"]
    agg["cm_per_order"] = agg["contribution_margin"] / agg["orders"]
    agg["cm_refund_adj_per_order"] = agg["cm_refund_adj"] / agg["orders"]
    agg["cm_pct_net_rev"] = 100.0 * agg["contribution_margin"] / agg["net_revenue"].replace(0, np.nan)
    agg["aov"] = agg["gross_gmv"] / agg["orders"]
    agg["on_time_pct"] = 100.0 * agg["on_time_orders"] / agg["orders"]
    agg["refund_rate_pct"] = 100.0 * agg["refunds"] / agg["gross_gmv"].replace(0, np.nan)

    if group_col is None:
        agg = agg.drop(columns=["_all"])
    return agg


def compute_break_even_analysis(
    orders_df: pd.DataFrame,
    store_nights_df: pd.DataFrame,
    night_store_cost_per_night: float = 2300.0,
) -> pd.DataFrame:
    """Calculate break-even night orders per store-night by city and overall under current vs paid-delivery pricing."""
    night = orders_df[orders_df["since_launch"] & orders_df["is_night"]].copy()
    rows = []

    for scope, df_sub, sn_sub in [
        ("Overall Night", night, store_nights_df),
        *[(c, night[night["city"] == c], store_nights_df[store_nights_df["city"] == c]) for c in sorted(night["city"].unique())],
    ]:
        n_orders = len(df_sub)
        n_sn = len(sn_sub)
        actual_orders_per_sn = n_orders / n_sn if n_sn > 0 else 0.0
        avg_var_cm_current = float(df_sub["variable_cm"].mean()) if n_orders > 0 else 0.0

        # Scenario if INR 25 delivery fee charged to all (eliminating free-delivery waiver)
        ctrl_only = df_sub[df_sub["experiment_group"] == "control"]
        avg_var_cm_paid_delivery = float(ctrl_only["variable_cm"].mean()) if len(ctrl_only) > 0 else avg_var_cm_current

        be_orders_current = (
            night_store_cost_per_night / avg_var_cm_current if avg_var_cm_current > 0 else np.inf
        )
        be_orders_paid = (
            night_store_cost_per_night / avg_var_cm_paid_delivery if avg_var_cm_paid_delivery > 0 else np.inf
        )
        gap_orders_current = be_orders_current - actual_orders_per_sn
        gap_pct_current = (100.0 * gap_orders_current / actual_orders_per_sn) if actual_orders_per_sn > 0 else np.inf

        rows.append({
            "scope": scope,
            "night_orders": n_orders,
            "store_nights": n_sn,
            "actual_orders_per_store_night": round(actual_orders_per_sn, 2),
            "avg_variable_cm_current_inr": round(avg_var_cm_current, 2),
            "avg_variable_cm_paid_delivery_inr": round(avg_var_cm_paid_delivery, 2),
            "breakeven_orders_current_per_sn": round(be_orders_current, 1),
            "breakeven_orders_paid_deliv_per_sn": round(be_orders_paid, 1),
            "volume_gap_per_sn": round(gap_orders_current, 1),
            "volume_increase_needed_pct": round(gap_pct_current, 1),
            "total_cm_inr": round(float(df_sub["variable_cm"].sum()) - n_sn * night_store_cost_per_night, 2),
            "cm_per_order_inr": round((float(df_sub["variable_cm"].sum()) - n_sn * night_store_cost_per_night) / n_orders, 2) if n_orders else 0.0,
        })

    return pd.DataFrame(rows)


def compute_all_unit_economics(
    orders_df: pd.DataFrame,
    store_nights_df: pd.DataFrame,
    save_outputs: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Compute and optionally export all unit economics dimensions."""
    night_only = orders_df[orders_df["since_launch"] & orders_df["is_night"]]

    day_vs_night = compute_pnl_summary(orders_df, store_nights_df, group_col="day_or_night", include_store_cost_for_night=True)
    city_night = compute_pnl_summary(night_only, store_nights_df, group_col="city", include_store_cost_for_night=True)
    city_all = compute_pnl_summary(orders_df, store_nights_df, group_col="city", include_store_cost_for_night=True)
    weekly_night = compute_pnl_summary(night_only, store_nights_df, group_col="week_num", include_store_cost_for_night=True)
    weekly_all = compute_pnl_summary(orders_df, store_nights_df, group_col="week_num", include_store_cost_for_night=True)
    hourly = compute_pnl_summary(orders_df, store_nights_df, group_col="hour", include_store_cost_for_night=False)
    hour_band = compute_pnl_summary(orders_df, store_nights_df, group_col="hour_band", include_store_cost_for_night=True)
    exp_night = compute_pnl_summary(night_only, store_nights_df, group_col="experiment_group", include_store_cost_for_night=False)
    breakeven = compute_break_even_analysis(orders_df, store_nights_df)

    # Sensitivity table comparing accounting variants on Night orders
    n_sn_cost = float(store_nights_df["store_night_cost"].sum())
    n_ord = len(night_only)
    sensitivity = pd.DataFrame([
        {
            "accounting_basis": "Cost Sheet Formula (0.22*(GMV-discount)+DeliveryFee)",
            "net_revenue_inr": round(float(night_only["net_revenue"].sum()), 2),
            "total_costs_inr": round(float(night_only["rider_cost"].sum() + night_only["packaging_cost"].sum()) + n_sn_cost, 2),
            "contribution_margin_inr": round(float(night_only["variable_cm"].sum()) - n_sn_cost, 2),
            "cm_per_order_inr": round((float(night_only["variable_cm"].sum()) - n_sn_cost) / n_ord, 2),
        },
        {
            "accounting_basis": "Net-GMV Margin Adjusted (0.22*(GMV-Refund-discount)+DeliveryFee)",
            "net_revenue_inr": round(float(night_only["net_revenue_after_refund_margin"].sum()), 2),
            "total_costs_inr": round(float(night_only["rider_cost"].sum() + night_only["packaging_cost"].sum()) + n_sn_cost, 2),
            "contribution_margin_inr": round(float(night_only["variable_cm_after_refund_margin"].sum()) - n_sn_cost, 2),
            "cm_per_order_inr": round((float(night_only["variable_cm_after_refund_margin"].sum()) - n_sn_cost) / n_orders_safe(n_ord), 2),
        },
        {
            "accounting_basis": "Full Refund Loss Charged to CM (NetRev - Full Refund)",
            "net_revenue_inr": round(float(night_only["net_revenue"].sum() - night_only["refund_amount"].sum()), 2),
            "total_costs_inr": round(float(night_only["rider_cost"].sum() + night_only["packaging_cost"].sum()) + n_sn_cost, 2),
            "contribution_margin_inr": round(float(night_only["variable_cm"].sum() - night_only["refund_amount"].sum()) - n_sn_cost, 2),
            "cm_per_order_inr": round((float(night_only["variable_cm"].sum() - night_only["refund_amount"].sum()) - n_sn_cost) / n_orders_safe(n_ord), 2),
        },
    ])

    outputs = {
        "day_vs_night": day_vs_night,
        "city_night": city_night,
        "city_all": city_all,
        "weekly_night": weekly_night,
        "weekly_all": weekly_all,
        "hourly": hourly,
        "hour_band": hour_band,
        "experiment_night": exp_night,
        "breakeven": breakeven,
        "sensitivity": sensitivity,
    }

    if save_outputs:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        for name, df in outputs.items():
            df.to_csv(PROCESSED_DIR / f"ue_{name}.csv", index=False)

    return outputs


def n_orders_safe(n: int) -> int:
    return n if n > 0 else 1


if __name__ == "__main__":
    from src.data_loader import load_cleaned_tables

    t = load_cleaned_tables()
    out = compute_all_unit_economics(t["orders_delivered"], t["store_nights"], save_outputs=True)
    print("=== Day vs Night ===")
    print(out["day_vs_night"].to_string(index=False))
    print("\n=== City Night ===")
    print(out["city_night"].to_string(index=False))
    print("\n=== Break-Even ===")
    print(out["breakeven"].to_string(index=False))
    print("\n=== Sensitivity ===")
    print(out["sensitivity"].to_string(index=False))
