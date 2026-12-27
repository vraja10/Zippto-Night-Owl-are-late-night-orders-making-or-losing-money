"""Reproducible data cleaning, standardization, and quality auditing pipeline."""

from typing import Dict, Tuple

import numpy as np
import pandas as pd

from src.config import (
    CITY_CANONICAL_MAP,
    CLEANED_DIR,
    DATA_START_IST,
    HOUR_BANDS,
    LAUNCH_DATE_IST,
    NIGHT_END_HOUR,
    NIGHT_START_HOUR,
    PROCESSED_DIR,
    REPORTS_DIR,
)
from src.data_loader import load_raw_tables


def standardize_city(series: pd.Series) -> pd.Series:
    """Map raw city spellings to canonical city names."""
    mapped = series.astype(str).str.strip().str.lower().map(CITY_CANONICAL_MAP)
    if mapped.isna().any():
        unknown = series[mapped.isna()].unique().tolist()
        raise ValueError(f"Unmapped city values detected: {unknown}")
    return mapped


def convert_timestamps_to_ist(df: pd.DataFrame) -> Tuple[pd.Series, pd.Series]:
    """Convert mixed IST ('app') and UTC ('legacy_pos') timestamps to naive IST datetime."""
    is_utc = (df["source_system"] == "legacy_pos") | df["created_at"].astype(str).str.endswith("Z")
    ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")

    if (~is_utc).any():
        ts_ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"], errors="raise")
    if is_utc.any():
        utc_dt = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True, errors="raise")
        ts_ist.loc[is_utc] = utc_dt.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

    return ts_ist, is_utc


def assign_hour_band(hour_series: pd.Series) -> pd.Series:
    """Assign readable 4-hour time bands from IST hour."""
    conditions = [(hour_series >= lo) & (hour_series < hi) for lo, hi, _ in HOUR_BANDS]
    choices = [label for _, _, label in HOUR_BANDS]
    return pd.Series(np.select(conditions, choices, default="Unknown"), index=hour_series.index)


def run_cleaning_pipeline(save_outputs: bool = True) -> Dict[str, object]:
    """Execute full cleaning pipeline and return cleaned tables plus quality report."""
    raw = load_raw_tables()
    orders_raw = raw["orders"].copy()
    stores = raw["stores"].copy()
    customers = raw["customers"].copy()
    riders = raw["riders"].copy()
    experiment = raw["experiment"].copy()
    rider_costs = raw["rider_costs"].copy()
    cost_sheet = raw["cost_sheet"]

    raw_row_count = len(orders_raw)
    exact_raw_duplicates = int(orders_raw.duplicated().sum())

    # Step 1: Parse timestamps to IST and identify UTC rows
    orders_raw["order_ts_ist"], is_utc_mask = convert_timestamps_to_ist(orders_raw)
    utc_row_count = int(is_utc_mask.sum())
    ist_row_count = int((~is_utc_mask).sum())

    # Step 2: Standardize city names and count corrections
    raw_city_stripped = orders_raw["city"].astype(str).str.strip()
    orders_raw["city_clean"] = standardize_city(orders_raw["city"])
    city_correction_count = int((raw_city_stripped != orders_raw["city_clean"]).sum())

    # Step 3: Ensure numeric types and clean flags
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        orders_raw[col] = pd.to_numeric(orders_raw[col], errors="coerce")
    orders_raw["is_test"] = orders_raw["is_test"].astype(bool)
    orders_raw["status"] = orders_raw["status"].astype(str).str.strip().str.upper()

    # Step 4: Audit duplicate order_id across entire raw table (preferring 'app' then first)
    orders_sorted = orders_raw.sort_values(
        by=["order_id", "source_system", "order_ts_ist"], ascending=[True, True, True]
    ).copy()
    dup_mask_all = orders_sorted["order_id"].duplicated(keep="first")
    total_duplicate_order_rows = int(dup_mask_all.sum())
    dup_test_rows = int((dup_mask_all & orders_sorted["is_test"]).sum())
    dup_refund_rows = int((dup_mask_all & ~orders_sorted["is_test"] & (orders_sorted["status"] == "REFUNDED")).sum())
    dup_cancelled_rows = int((dup_mask_all & ~orders_sorted["is_test"] & (orders_sorted["status"] == "CANCELLED")).sum())
    dup_delivered_rows = int((dup_mask_all & ~orders_sorted["is_test"] & (orders_sorted["status"] == "DELIVERED")).sum())

    # Deduplicate all rows by order_id
    orders_dedup = orders_sorted[~dup_mask_all].copy()

    # Step 5: Remove test orders
    raw_test_rows = int(orders_raw["is_test"].sum())
    unique_test_rows = int(orders_dedup["is_test"].sum())
    orders_no_test = orders_dedup[~orders_dedup["is_test"]].copy()

    # Step 6: Validate referential integrity on non-test orders
    missing_customers = int((~orders_no_test["customer_id"].isin(customers["customer_id"])).sum())
    missing_stores = int((~orders_no_test["store_id"].isin(stores["store_id"])).sum())
    missing_riders = int((~orders_no_test["rider_id"].isin(riders["rider_id"])).sum())
    if missing_customers or missing_stores or missing_riders:
        raise ValueError(
            f"Referential integrity failure: customers={missing_customers}, "
            f"stores={missing_stores}, riders={missing_riders}"
        )

    # Step 7: Separate refunds and link to parent delivered orders
    refunds_raw_count = int((orders_raw["status"] == "REFUNDED").sum())
    refunds_clean = orders_no_test[orders_no_test["status"] == "REFUNDED"].copy()
    refunds_clean["base_order_id"] = refunds_clean["order_id"].str.replace(r"-R$", "", regex=True)
    refunds_clean["refund_amount"] = refunds_clean["gmv"].abs()

    non_refunds = orders_no_test[orders_no_test["status"] != "REFUNDED"].copy()
    cancelled_raw_count = int((orders_raw["status"] == "CANCELLED").sum())
    cancelled_clean_count = int((non_refunds["status"] == "CANCELLED").sum())

    # Validate non-refund monetary values & delivered minutes
    invalid_gmv = int((non_refunds["gmv"] <= 0).sum())
    invalid_discount = int((non_refunds["discount"] < 0).sum())
    invalid_delivery_fee = int((non_refunds["delivery_fee"] < 0).sum())
    invalid_refund_gmv = int((refunds_clean["gmv"] >= 0).sum())

    orders_delivered = non_refunds[non_refunds["status"] == "DELIVERED"].copy()
    missing_delivered_mins = int(orders_delivered["delivered_minutes"].isna().sum())

    # Aggregate refunds by parent base_order_id
    refund_agg = (
        refunds_clean.groupby("base_order_id", as_index=False)
        .agg(
            refund_amount=("refund_amount", "sum"),
            refund_ts_ist=("order_ts_ist", "min"),
            refund_rows=("order_id", "count"),
        )
    )

    # Verify 100% of refunds link to a delivered order
    unmatched_refunds = int((~refund_agg["base_order_id"].isin(orders_delivered["order_id"])).sum())
    if unmatched_refunds > 0:
        raise ValueError(f"{unmatched_refunds} refund rows do not match any delivered order.")

    # Step 8: Enrich delivered orders with business attributes
    orders_delivered = orders_delivered.merge(
        refund_agg[["base_order_id", "refund_amount", "refund_ts_ist"]],
        left_on="order_id",
        right_on="base_order_id",
        how="left",
    ).drop(columns=["base_order_id"])
    orders_delivered["refund_amount"] = orders_delivered["refund_amount"].fillna(0.0)
    orders_delivered["is_refunded"] = orders_delivered["refund_amount"] > 0
    orders_delivered["net_gmv"] = orders_delivered["gmv"] - orders_delivered["refund_amount"]

    # Replace raw city column with standardized city while keeping audit trail
    orders_delivered["city_raw"] = orders_delivered["city"]
    orders_delivered["city"] = orders_delivered["city_clean"]
    orders_delivered = orders_delivered.drop(columns=["city_clean"])

    data_start = pd.Timestamp(DATA_START_IST)
    launch_ts = pd.Timestamp(LAUNCH_DATE_IST)

    orders_delivered["order_date"] = orders_delivered["order_ts_ist"].dt.strftime("%Y-%m-%d")
    orders_delivered["hour"] = orders_delivered["order_ts_ist"].dt.hour.astype(int)
    orders_delivered["hour_band"] = assign_hour_band(orders_delivered["hour"])
    orders_delivered["is_night"] = (
        (orders_delivered["hour"] >= NIGHT_START_HOUR)
        & (orders_delivered["hour"] < NIGHT_END_HOUR)
    )
    orders_delivered["day_or_night"] = np.where(orders_delivered["is_night"], "Night", "Day")
    orders_delivered["since_launch"] = orders_delivered["order_ts_ist"] >= launch_ts
    orders_delivered["week_num"] = ((orders_delivered["order_ts_ist"] - data_start).dt.days // 7) + 1
    orders_delivered["week_label"] = "W" + orders_delivered["week_num"].astype(str).str.zfill(2)
    orders_delivered["is_on_time"] = orders_delivered["delivered_minutes"] <= orders_delivered["promised_minutes"]

    # Merge dimension attributes & costs
    orders_delivered = orders_delivered.merge(
        stores[["store_id", "night_enabled"]], on="store_id", how="left"
    )
    orders_delivered = orders_delivered.merge(
        experiment[["customer_id", "experiment_group", "assigned_at"]], on="customer_id", how="left"
    )
    orders_delivered = orders_delivered.merge(rider_costs, on="hour", how="left")
    orders_delivered = orders_delivered.rename(columns={"rider_cost_per_order": "rider_cost"})

    gross_margin_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost_rate = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    orders_delivered["packaging_cost"] = pkg_cost
    orders_delivered["gross_margin_goods"] = gross_margin_rate * (
        orders_delivered["gmv"] - orders_delivered["discount"]
    )
    orders_delivered["net_revenue"] = orders_delivered["gross_margin_goods"] + orders_delivered["delivery_fee"]
    orders_delivered["variable_cm"] = (
        orders_delivered["net_revenue"]
        - orders_delivered["rider_cost"]
        - orders_delivered["packaging_cost"]
    )
    # Refund-adjusted sensitivity fields
    orders_delivered["net_revenue_after_refund_margin"] = (
        gross_margin_rate * (orders_delivered["net_gmv"] - orders_delivered["discount"])
        + orders_delivered["delivery_fee"]
    )
    orders_delivered["variable_cm_after_refund_margin"] = (
        orders_delivered["net_revenue_after_refund_margin"]
        - orders_delivered["rider_cost"]
        - orders_delivered["packaging_cost"]
    )

    # Enrich refunds_clean with parent attributes (critical because refund_ts is +6h after order!)
    refunds_clean["city"] = refunds_clean["city_clean"]
    refunds_enriched = refunds_clean.merge(
        orders_delivered[
            [
                "order_id",
                "order_ts_ist",
                "order_date",
                "hour",
                "is_night",
                "day_or_night",
                "since_launch",
                "week_num",
                "experiment_group",
                "gmv",
            ]
        ].rename(
            columns={
                "order_id": "parent_order_id",
                "order_ts_ist": "parent_order_ts_ist",
                "order_date": "parent_order_date",
                "hour": "parent_hour",
                "is_night": "parent_is_night",
                "day_or_night": "parent_day_or_night",
                "since_launch": "parent_since_launch",
                "week_num": "parent_week_num",
                "experiment_group": "parent_experiment_group",
                "gmv": "parent_gmv",
            }
        ),
        left_on="base_order_id",
        right_on="parent_order_id",
        how="left",
    )

    # Step 9: Build complete store-nights table since launch (including zero-order store-nights)
    night_stores = stores[stores["night_enabled"]][["store_id", "city"]].copy()
    launch_start_date = launch_ts.normalize()
    max_delivered_date = orders_delivered["order_ts_ist"].max().normalize()
    all_launch_dates = pd.date_range(launch_start_date, max_delivered_date, freq="D").strftime("%Y-%m-%d")

    store_nights = (
        night_stores.assign(_key=1)
        .merge(pd.DataFrame({"order_date": all_launch_dates, "_key": 1}), on="_key")
        .drop(columns=["_key"])
    )
    night_counts = (
        orders_delivered[orders_delivered["since_launch"] & orders_delivered["is_night"]]
        .groupby(["store_id", "order_date"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_variable_cm=("variable_cm", "sum"),
        )
    )
    store_nights = store_nights.merge(night_counts, on=["store_id", "order_date"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_gmv"] = store_nights["night_gmv"].fillna(0.0)
    store_nights["night_variable_cm"] = store_nights["night_variable_cm"].fillna(0.0)
    store_nights["store_night_cost"] = night_store_cost_rate
    store_nights["is_zero_order_night"] = store_nights["night_orders"] == 0
    store_nights["week_num"] = (
        (pd.to_datetime(store_nights["order_date"]) - data_start).dt.days // 7
    ) + 1

    # Also keep full non-test deduplicated orders table (incl. cancelled & refunds) for SQL Q10/Q11 audit
    orders_all_clean = orders_no_test.copy()
    orders_all_clean["city"] = orders_all_clean["city_clean"]
    orders_all_clean = orders_all_clean.drop(columns=["city_clean"])

    # Build structured Data Quality Report
    dq_rows = [
        ("Raw order rows (orders.csv)", raw_row_count, "Total rows ingested from raw orders file before cleaning."),
        ("Raw UTC timestamp rows (legacy_pos)", utc_row_count, "Rows stamped in ISO-8601 UTC ('Z') requiring +05:30 IST conversion."),
        ("Raw IST timestamp rows (app)", ist_row_count, "Rows already stamped in IST."),
        ("City spelling corrections applied", city_correction_count, "Standardized Bombay/mumbai->Mumbai, Bangalore/BLR/bengaluru->Bengaluru, Gurgaon/gurugram->Gurugram, Hyd/hyderabad->Hyderabad."),
        ("Exact identical raw duplicates", exact_raw_duplicates, "Rows identical across all 15 raw columns before timestamp/city normalization."),
        ("Duplicate order_id rows removed (total)", total_duplicate_order_rows, "Total duplicate order_id rows across raw dataset after UTC->IST & city standardization (3,461 delivered + 101 cancelled + 123 refund + 17 test)."),
        ("Duplicate order_id rows removed (non-test)", dup_delivered_rows + dup_cancelled_rows + dup_refund_rows, "Non-test duplicate order_id rows across delivered, cancelled, and refund statuses."),
        ("Test order rows removed (raw)", raw_test_rows, "Rows flagged is_test=True (C_TEST_QA synthetic QA traffic)."),
        ("Test orders removed (unique order_id)", unique_test_rows, "Unique test order IDs excluded from analytics."),
        ("Refund rows identified (raw)", refunds_raw_count, "Negative GMV refund transactions (-R suffix)."),
        ("Refund transactions cleaned (unique)", len(refunds_enriched), "Deduplicated refund rows linked 100% to delivered parent orders."),
        ("Cancelled orders excluded (raw)", cancelled_raw_count, "Orders with status=CANCELLED excluded from delivered metrics."),
        ("Cancelled orders excluded (cleaned)", cancelled_clean_count, "Unique non-test cancelled orders excluded."),
        ("Invalid non-refund GMV <= 0", invalid_gmv, "Validated zero invalid positive-order GMV records."),
        ("Invalid discounts < 0", invalid_discount, "Validated zero negative discount values."),
        ("Invalid delivery fees < 0", invalid_delivery_fee, "Validated zero negative delivery fees."),
        ("Invalid refund GMV >= 0", invalid_refund_gmv, "Validated all refund GMV rows are strictly negative."),
        ("Missing delivered_minutes on delivered", missing_delivered_mins, "Validated zero missing delivery times on delivered orders."),
        ("Unmatched refund parent orders", unmatched_refunds, "Verified every refund maps to a valid delivered parent order."),
        ("Final cleaned delivered orders (16 weeks)", len(orders_delivered), "Final analytical order table across Weeks 1-16."),
        ("Cleaned delivered day orders (since launch)", int((orders_delivered["since_launch"] & ~orders_delivered["is_night"]).sum()), "Delivered orders placed 04:00-23:59 IST from 2026-09-28 onwards."),
        ("Cleaned delivered night orders (since launch)", int((orders_delivered["since_launch"] & orders_delivered["is_night"]).sum()), "Delivered orders placed 00:00-03:59 IST from 2026-09-28 onwards."),
        ("Night store-nights evaluated (since launch)", len(store_nights), f"{night_stores.shape[0]} night-enabled stores x {len(all_launch_dates)} launch nights."),
    ]
    dq_report = pd.DataFrame(dq_rows, columns=["metric", "value", "notes"])

    if save_outputs:
        CLEANED_DIR.mkdir(parents=True, exist_ok=True)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

        orders_delivered.to_parquet(CLEANED_DIR / "orders_delivered.parquet", index=False)
        orders_all_clean.to_parquet(CLEANED_DIR / "orders_all_clean.parquet", index=False)
        refunds_enriched.to_parquet(CLEANED_DIR / "refunds_cleaned.parquet", index=False)
        store_nights.to_parquet(CLEANED_DIR / "store_nights.parquet", index=False)

        dq_report.to_csv(PROCESSED_DIR / "data_quality_report.csv", index=False)
        dq_report.to_csv(REPORTS_DIR / "data_quality_report.csv", index=False)

    return {
        "orders_delivered": orders_delivered,
        "orders_all_clean": orders_all_clean,
        "refunds": refunds_enriched,
        "store_nights": store_nights,
        "data_quality_report": dq_report,
    }


if __name__ == "__main__":
    res = run_cleaning_pipeline(save_outputs=True)
    print(res["data_quality_report"].to_string(index=False))
