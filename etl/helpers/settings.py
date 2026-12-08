"""Project settings: folder locations, API keys from .env, and the list of data sources.

Every other script imports its paths and constants from here, so a folder can be
renamed in one place.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ETL_DIR = Path(__file__).resolve().parent.parent  # the etl/ folder
DATA_DIR = ETL_DIR / "data"
DOWNLOADS_DIR = DATA_DIR / "raw_downloads"   # API answers and web pages, saved exactly as downloaded
HAND_EDITED_DIR = DATA_DIR / "hand_edited"   # CSVs written or corrected by hand
CSV_DIR = DATA_DIR / "csv_for_mysql"         # the finished CSVs, one per table, ready to load

load_dotenv(ETL_DIR / ".env")

API_NINJAS_KEY = os.getenv("API_NINJAS_KEY", "").strip()
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "").strip()
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "password")

# Kroger Products API (prices). Free app at developer.kroger.com.
KROGER_CLIENT_ID = os.getenv("KROGER_CLIENT_ID", "").strip()
KROGER_CLIENT_SECRET = os.getenv("KROGER_CLIENT_SECRET", "").strip()
KROGER_ZIP = os.getenv("KROGER_ZIP", "").strip() or "45202"  # a store near this ZIP supplies every price

# Open Food Facts asks every client to identify itself.
USER_AGENT = "MockTastic/1.0 (CS3200 student project" + (f"; {CONTACT_EMAIL}" if CONTACT_EMAIL else "") + ")"

# How NULL is written in the output CSVs. MySQL's LOAD DATA reads \N as NULL.
NULL = r"\N"

# Fixed random seed so synthetic data comes out the same on every run.
SEED = 42

# One row per data source. These become the Sources table, and every other
# table points at them through source_id.
SOURCES = [
    # (source_id, name, source_type, url)
    (1, "API Ninjas", "api", "https://api-ninjas.com/api/cocktail"),
    (2, "IBA", "website", "https://iba-world.com/cocktails/all-cocktails/"),
    (3, "Curated mocktails", "csv", None),
    (4, "Open Food Facts", "api", "https://world.openfoodfacts.org"),
    (5, "Open Prices", "api", "https://prices.openfoodfacts.org"),
    (6, "Manual price CSV", "manual", None),
    (7, "randomuser.me", "api", "https://randomuser.me"),
    (8, "Google Form", "manual", None),
    (9, "Synthetic", "synthetic", None),
    (10, "User", "user", None),
    (11, "Manual nutrition", "manual", None),
    (12, "Kroger", "api", "https://developer.kroger.com"),
    (13, "USDA FoodData Central", "api", "https://fdc.nal.usda.gov"),
]
SOURCE_ID = {name: sid for sid, name, _type, _url in SOURCES}
