"""Central configuration and business definitions for Zippto Night Owl Analytics."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
CLEANED_DIR = DATA_DIR / "cleaned"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = BASE_DIR / "sql"
REPORTS_DIR = BASE_DIR / "reports"
NOTEBOOKS_DIR = BASE_DIR / "notebooks"

# Business calendar & definitions (IST)
TIMEZONE = "Asia/Kolkata"
DATA_START_IST = "2026-08-03 00:00:00"
LAUNCH_DATE_IST = "2026-09-28 00:00:00"
LAUNCH_DATE_ONLY = "2026-09-28"
NIGHT_START_HOUR = 0   # inclusive (00:00 IST)
NIGHT_END_HOUR = 4     # exclusive (04:00 IST)

CITY_CANONICAL_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

HOUR_BANDS = [
    (0, 4, "00:00-03:59 (Night)"),
    (4, 8, "04:00-07:59 (Early Morning)"),
    (8, 12, "08:00-11:59 (Morning)"),
    (12, 16, "12:00-15:59 (Afternoon)"),
    (16, 20, "16:00-19:59 (Evening)"),
    (20, 24, "20:00-23:59 (Late Evening)"),
]
