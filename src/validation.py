"""Validation utilities and DuckDB SQL vs Python consistency checks."""

from pathlib import Path
from typing import Dict

import duckdb
import pandas as pd

from src.config import CLEANED_DIR, RAW_DIR, SQL_DIR


def get_duckdb_connection(
    raw_dir: Path = RAW_DIR,
    cleaned_dir: Path = CLEANED_DIR,
) -> duckdb.DuckDBPyConnection:
    """Create an in-memory DuckDB connection with raw and cleaned views registered."""
    con = duckdb.connect(database=":memory:")

    raw_orders_path = (raw_dir / "orders.csv").as_posix()
    customers_path = (raw_dir / "customers.csv").as_posix()
    stores_path = (raw_dir / "stores.csv").as_posix()
    riders_path = (raw_dir / "riders.csv").as_posix()
    exp_path = (raw_dir / "experiment_assignment.csv").as_posix()
    rider_cost_path = (raw_dir / "cost_rider_by_hour.csv").as_posix()

    if (raw_dir / "orders.csv").exists():
        con.execute(f"create or replace view raw_orders as select * from read_csv_auto('{raw_orders_path}', header=true, all_varchar=true);")
    con.execute(f"create or replace view customers as select * from read_csv_auto('{customers_path}', header=true);")
    con.execute(f"create or replace view stores as select * from read_csv_auto('{stores_path}', header=true);")
    con.execute(f"create or replace view riders as select * from read_csv_auto('{riders_path}', header=true);")
    con.execute(f"create or replace view experiment_assignment as select * from read_csv_auto('{exp_path}', header=true);")
    con.execute(f"create or replace view cost_rider_by_hour as select * from read_csv_auto('{rider_cost_path}', header=true);")

    deliv_pq = (cleaned_dir / "orders_delivered.parquet").as_posix()
    ref_pq = (cleaned_dir / "refunds_cleaned.parquet").as_posix()
    sn_pq = (cleaned_dir / "store_nights.parquet").as_posix()
    all_pq = (cleaned_dir / "orders_all_clean.parquet").as_posix()

    if (cleaned_dir / "orders_delivered.parquet").exists():
        con.execute(f"create or replace view orders_delivered as select * from read_parquet('{deliv_pq}');")
        con.execute(f"create or replace view refunds_cleaned as select * from read_parquet('{ref_pq}');")
        con.execute(f"create or replace view store_nights as select * from read_parquet('{sn_pq}');")
        con.execute(f"create or replace view orders_all_clean as select * from read_parquet('{all_pq}');")

    return con


def validate_cleaned_outputs(tables: Dict[str, pd.DataFrame]) -> Dict[str, bool]:
    """Run structural and business-rule assertions on cleaned tables."""
    deliv = tables["orders_delivered"]
    refunds = tables["refunds"]
    store_nights = tables["store_nights"]

    checks = {
        "no_duplicate_delivered_order_ids": bool(deliv["order_id"].is_unique),
        "no_test_orders_in_delivered": bool((~deliv["is_test"]).all()),
        "only_delivered_status": bool((deliv["status"] == "DELIVERED").all()),
        "canonical_cities_only": bool(set(deliv["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}),
        "zero_night_orders_before_launch": bool((~(deliv["is_night"] & ~deliv["since_launch"])).all()),
        "all_refunds_linked": bool(refunds["parent_order_id"].notna().all()),
        "all_refund_amounts_positive": bool((refunds["refund_amount"] > 0).all()),
        "store_nights_complete_896": bool(len(store_nights) == 896),
        "no_null_experiment_group": bool(deliv["experiment_group"].notna().all()),
        "no_null_rider_cost": bool(deliv["rider_cost"].notna().all()),
    }
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise AssertionError(f"Validation checks failed: {failed}")
    return checks
