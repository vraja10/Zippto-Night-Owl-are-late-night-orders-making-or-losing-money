"""Data loading utilities for raw, cleaned, and processed Zippto datasets."""

import json
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

from src.config import CLEANED_DIR, PROCESSED_DIR, RAW_DIR


def load_cost_parameters(raw_dir: Path = RAW_DIR) -> Tuple[Dict, pd.DataFrame]:
    """Load cost_sheet.json and cost_rider_by_hour.csv."""
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    rider_costs = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    rider_costs["hour"] = rider_costs["hour"].astype(int)
    rider_costs["rider_cost_per_order"] = rider_costs["rider_cost_per_order"].astype(float)
    return cost_sheet, rider_costs


def load_raw_tables(raw_dir: Path = RAW_DIR) -> Dict[str, pd.DataFrame]:
    """Load all raw CSV tables and cost parameters into memory."""
    cost_sheet, rider_costs = load_cost_parameters(raw_dir)
    return {
        "orders": pd.read_csv(raw_dir / "orders.csv", low_memory=False),
        "customers": pd.read_csv(raw_dir / "customers.csv"),
        "stores": pd.read_csv(raw_dir / "stores.csv"),
        "riders": pd.read_csv(raw_dir / "riders.csv"),
        "experiment": pd.read_csv(raw_dir / "experiment_assignment.csv"),
        "rider_costs": rider_costs,
        "cost_sheet": cost_sheet,
    }


def load_cleaned_tables(cleaned_dir: Path = CLEANED_DIR, raw_dir: Path = RAW_DIR) -> Dict[str, pd.DataFrame]:
    """Load cleaned Parquet tables along with dimension and cost tables."""
    cost_sheet, rider_costs = load_cost_parameters(raw_dir)
    return {
        "orders_delivered": pd.read_parquet(cleaned_dir / "orders_delivered.parquet"),
        "orders_all_clean": pd.read_parquet(cleaned_dir / "orders_all_clean.parquet"),
        "refunds": pd.read_parquet(cleaned_dir / "refunds_cleaned.parquet"),
        "store_nights": pd.read_parquet(cleaned_dir / "store_nights.parquet"),
        "customers": pd.read_csv(raw_dir / "customers.csv"),
        "stores": pd.read_csv(raw_dir / "stores.csv"),
        "riders": pd.read_csv(raw_dir / "riders.csv"),
        "experiment": pd.read_csv(raw_dir / "experiment_assignment.csv"),
        "rider_costs": rider_costs,
        "cost_sheet": cost_sheet,
    }


def load_processed_csv(name: str, processed_dir: Path = PROCESSED_DIR) -> pd.DataFrame:
    """Load a precomputed CSV artifact from data/processed."""
    return pd.read_csv(processed_dir / name)
