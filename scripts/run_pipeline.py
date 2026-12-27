"""End-to-end reproducible analytics pipeline orchestrator."""

from src.business_metrics import compute_all_business_answers
from src.data_cleaning import run_cleaning_pipeline
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import analyze_night_vs_daytime_behavior, run_demand_forecasting
from src.unit_economics import compute_all_unit_economics
from src.validation import validate_cleaned_outputs


def main() -> None:
    """Run cleaning, validation, SQL questions, unit economics, experiment, and forecasting."""
    print("1/6 Running data cleaning pipeline...")
    cleaned = run_cleaning_pipeline(save_outputs=True)
    validate_cleaned_outputs(cleaned)

    orders = cleaned["orders_delivered"]
    store_nights = cleaned["store_nights"]

    from src.data_loader import load_cleaned_tables
    tables = load_cleaned_tables()

    print("2/6 Executing and cross-validating 12 DuckDB business questions...")
    compute_all_business_answers(save_outputs=True)

    print("3/6 Computing unit economics and break-even models...")
    compute_all_unit_economics(orders, store_nights, save_outputs=True)

    print("4/6 Running A/B experiment statistical suite & novelty decay...")
    run_experiment_analysis(orders, tables["customers"], tables["experiment"], save_outputs=True)

    print("5/6 Running 4-week demand forecasting & daytime cross-shopping analysis...")
    run_demand_forecasting(orders, save_outputs=True)
    analyze_night_vs_daytime_behavior(orders, tables["customers"], save_outputs=True)

    print("6/6 Generating PDF executive report, 1-page CFO memo, and data dictionary...")
    from scripts.generate_reports import build_data_dictionary, _generate_charts, generate_cfo_memo_pdf, generate_final_report_pdf
    from src.config import REPORTS_DIR

    dd = build_data_dictionary(save=True)
    charts_dir = REPORTS_DIR / "_charts_tmp"
    chart_paths = _generate_charts(charts_dir)
    generate_cfo_memo_pdf()
    generate_final_report_pdf(chart_paths, dd)
    for p in charts_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    if charts_dir.exists():
        charts_dir.rmdir()

    print("Pipeline completed successfully.")


if __name__ == "__main__":
    main()
