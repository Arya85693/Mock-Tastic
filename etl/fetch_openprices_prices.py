"""Extract: store prices from Open Prices (by Open Food Facts).

Looks up every barcode chosen in data/hand_edited/ingredient_barcodes.csv and saves the
US-dollar prices people have reported for it. Coverage is uneven: many products
have no US prices, so fill the gaps in data/hand_edited/prices_by_hand.csv.

Needs:  data/hand_edited/ingredient_barcodes.csv (run fetch_openfoodfacts_nutrition.py first)
Output: data/raw_downloads/prices/<barcode>.json
Run:    python fetch_openprices_prices.py
"""

from __future__ import annotations

import csv
import sys

from helpers.http_cache import fetch, FetchError
from helpers.settings import DOWNLOADS_DIR, HAND_EDITED_DIR

PRICES_URL = "https://prices.openfoodfacts.org/api/v1/prices"
CACHE = DOWNLOADS_DIR / "prices"
CURRENCY = "USD"
DELAY = 0.5


def main() -> None:
    choices_csv = HAND_EDITED_DIR / "ingredient_barcodes.csv"
    if not choices_csv.exists():
        sys.exit("data/hand_edited/ingredient_barcodes.csv not found. Run fetch_openfoodfacts_nutrition.py first.")
    with choices_csv.open(encoding="utf-8", newline="") as fh:
        chosen = [r for r in csv.DictReader(fh) if r.get("chosen_by") in ("auto", "manual") and r.get("barcode")]

    print(f"Open Prices: looking up {len(chosen)} barcodes ...")
    found = 0
    for row in chosen:
        barcode = row["barcode"].strip()
        try:
            data = fetch(PRICES_URL, params={"product_code": barcode, "currency": CURRENCY, "size": 50},
                         cache_file=CACHE / f"{barcode}.json", min_interval=DELAY)
        except FetchError as exc:
            print(f"  ! {row['ingredient_name']} ({barcode}): {exc}")
            continue
        if data.get("items"):
            found += 1
    print(f"Open Prices: {found} of {len(chosen)} products have {CURRENCY} prices. "
          "Add the rest to data/hand_edited/prices_by_hand.csv.")


if __name__ == "__main__":
    main()
