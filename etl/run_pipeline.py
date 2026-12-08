"""Run the whole data pipeline in order.

    python run_pipeline.py                    everything
    python run_pipeline.py --skip-nutrition   skip Open Food Facts, USDA, Open Prices and Kroger (slow the first time)

Steps:
    1. fetch_iba_cocktails.py            IBA website      -> data/raw_downloads/iba_cocktails.json
    2. fetch_api_ninjas_cocktails.py     API Ninjas       -> data/raw_downloads/api_ninjas_cocktails.json  (needs API_NINJAS_KEY)
    3. fetch_random_users.py             randomuser.me    -> data/raw_downloads/randomuser.json
    4. build_mysql_csvs.py               first pass, so the ingredient list exists
    5. fetch_openfoodfacts_nutrition.py  Open Food Facts  -> data/raw_downloads/off/
    6. fetch_usda_nutrition.py           USDA FoodData Central -> data/raw_downloads/usda/
    7. fetch_openprices_prices.py        Open Prices      -> data/raw_downloads/prices/
    8. fetch_kroger_prices.py            Kroger           -> data/raw_downloads/kroger/  (needs KROGER_CLIENT_ID/SECRET)
    9. build_mysql_csvs.py               final pass       -> data/csv_for_mysql/*.csv + report.txt

Every download is saved in data/raw_downloads/, so running this again only calls
the APIs for things it has not fetched before.
"""

from __future__ import annotations

import argparse
import sys

import build_mysql_csvs
import fetch_api_ninjas_cocktails
import fetch_iba_cocktails
import fetch_kroger_prices
import fetch_openfoodfacts_nutrition
import fetch_openprices_prices
import fetch_random_users
import fetch_usda_nutrition
from helpers.settings import API_NINJAS_KEY, KROGER_CLIENT_ID, KROGER_CLIENT_SECRET


def step(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-nutrition", action="store_true", help="skip Open Food Facts, USDA, Open Prices and Kroger")
    args = parser.parse_args()

    step("1/9 IBA cocktails")
    fetch_iba_cocktails.main()

    step("2/9 API Ninjas cocktails")
    if API_NINJAS_KEY:
        fetch_api_ninjas_cocktails.main()
    else:
        print("Skipped: no API_NINJAS_KEY in etl/.env (see README).")

    step("3/9 Random users")
    fetch_random_users.main()

    step("4/9 Build CSVs (first pass)")
    build_mysql_csvs.main()

    if not args.skip_nutrition:
        step("5/9 Open Food Facts nutrition")
        sys.argv = [sys.argv[0]]  # that script reads its own command-line options
        fetch_openfoodfacts_nutrition.main()
        step("6/9 USDA FoodData Central nutrition")
        fetch_usda_nutrition.main()
        step("7/9 Open Prices prices")
        fetch_openprices_prices.main()
        step("8/9 Kroger prices")
        if KROGER_CLIENT_ID and KROGER_CLIENT_SECRET:
            fetch_kroger_prices.main()
        else:
            print("Skipped: no KROGER_CLIENT_ID / KROGER_CLIENT_SECRET in etl/.env (see README).")

    step("9/9 Build CSVs (final)")
    build_mysql_csvs.main()
    print("\nDone. Check etl/data/csv_for_mysql/report.txt, then load the CSVs into MySQL (see etl/README.md).")


if __name__ == "__main__":
    main()
