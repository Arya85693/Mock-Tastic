"""Extract: US grocery prices from the Kroger Products API.

Step 1 (store): finds one Kroger-family store near KROGER_ZIP. Prices are per store,
so every price comes from this one store.
Step 2 (search): searches the store's products for each ingredient, ranks the results
and auto-picks the best one. All candidates go to data/hand_edited/kroger_candidates.csv
so you can check the picks.

To override a pick: edit data/hand_edited/kroger_products.csv, put the product_id you
want (from kroger_candidates.csv), and set chosen_by to "manual". Manual rows are never
changed by this script. Set chosen_by to "skip" for ingredients that should get no
Kroger price (for example spirits, which most Kroger stores do not list).

Needs:  KROGER_CLIENT_ID and KROGER_CLIENT_SECRET in etl/.env (free, developer.kroger.com)
        data/csv_for_mysql/03_Ingredients.csv (run build_mysql_csvs.py once first)
Limits: 10,000 product calls per day. One search per ingredient, cached in
        data/raw_downloads/kroger/, so a re-run costs no calls.
Run:    python fetch_kroger_prices.py            (all ingredients)
        python fetch_kroger_prices.py --limit 5  (just try a few)
"""

from __future__ import annotations

import argparse
import csv
import sys

import requests

from helpers.http_cache import FetchError, fetch
from helpers.kroger_products import first_size, parse_size, regular_price
from helpers.settings import (CSV_DIR, DOWNLOADS_DIR, HAND_EDITED_DIR, KROGER_CLIENT_ID, KROGER_CLIENT_SECRET,
                              KROGER_ZIP)
from helpers.utils import match_key, slug

TOKEN_URL = "https://api.kroger.com/v1/connect/oauth2/token"
LOCATIONS_URL = "https://api.kroger.com/v1/locations"
PRODUCTS_URL = "https://api.kroger.com/v1/products"
CACHE = DOWNLOADS_DIR / "kroger"
DELAY = 0.3

INGREDIENTS_CSV = CSV_DIR / "03_Ingredients.csv"
CHOICES_CSV = HAND_EDITED_DIR / "kroger_products.csv"
CANDIDATES_CSV = HAND_EDITED_DIR / "kroger_candidates.csv"
CHOICE_COLUMNS = ["ingredient_name", "product_id", "description", "size", "regular_price", "chosen_by", "note"]
CANDIDATE_COLUMNS = ["ingredient_name", "rank", "product_id", "description", "brand", "size", "regular_price",
                     "promo_price"]

# Words that say nothing about what the product is.
FILLER = {"fresh", "freshly", "squeezed", "organic", "simple", "truth", "kroger", "private", "selection", "brand",
          "the", "of", "and", "with", "100"}
_token: str | None = None


# ----------------------------------------------------------------------------- API calls

def get_token(force: bool = False) -> str:
    """OAuth 2 client-credentials token. Kroger tokens last 30 minutes."""
    global _token
    if _token and not force:
        return _token
    resp = requests.post(TOKEN_URL, auth=(KROGER_CLIENT_ID, KROGER_CLIENT_SECRET),
                         data={"grant_type": "client_credentials", "scope": "product.compact"}, timeout=30)
    if resp.status_code != 200:
        sys.exit(f"Kroger login failed (HTTP {resp.status_code}). Check KROGER_CLIENT_ID and "
                 f"KROGER_CLIENT_SECRET in etl/.env. Answer: {resp.text[:200]}")
    _token = resp.json()["access_token"]
    return _token


def kroger_get(url: str, params: dict, cache_file) -> dict:
    """GET with the bearer token; logs in again once if the token has expired."""
    for attempt in range(2):
        headers = {"Authorization": f"Bearer {get_token(force=attempt > 0)}", "Accept": "application/json"}
        try:
            return fetch(url, params=params, headers=headers, cache_file=cache_file, min_interval=DELAY)
        except FetchError as exc:
            if exc.status == 401 and attempt == 0:
                continue
            raise
    return {}


def find_store() -> dict:
    data = kroger_get(LOCATIONS_URL, {"filter.zipCode.near": KROGER_ZIP, "filter.limit": 1},
                      CACHE / f"location_{KROGER_ZIP}.json")
    stores = data.get("data") or []
    if not stores:
        sys.exit(f"No Kroger-family store found near ZIP {KROGER_ZIP}. Set KROGER_ZIP in etl/.env "
                 "to a ZIP code in a Kroger state, for example 45202 (Cincinnati).")
    return stores[0]


def search(name: str, location_id: str) -> list[dict]:
    data = kroger_get(PRODUCTS_URL, {"filter.term": name, "filter.locationId": location_id, "filter.limit": 10},
                      CACHE / f"search_{location_id}_{slug(name)}.json")
    return data.get("data") or []


# ----------------------------------------------------------------------------- picking

def words(text: str) -> set[str]:
    return {w for w in match_key(text).split() if w not in FILLER}


def score(ingredient: str, product: dict) -> tuple[float, bool]:
    """Higher is better. Returns (score, good_enough_to_auto_pick)."""
    wanted = words(ingredient)
    brand = words(product.get("brand") or "")
    have = words(product.get("description") or "") - brand
    regular, _promo = regular_price(product)
    sized = parse_size(first_size(product)) is not None
    if not wanted:
        return 0.0, False
    hits = len(wanted & have) / len(wanted)
    extra = len(have - wanted)
    value = hits * 10 - extra + (2 if regular else 0) + (1 if sized else 0)
    return value, hits == 1.0 and bool(regular) and sized and extra <= 2


def load_choices() -> dict[str, dict]:
    if not CHOICES_CSV.exists():
        return {}
    with CHOICES_CSV.open(encoding="utf-8", newline="") as fh:
        return {row["ingredient_name"]: row for row in csv.DictReader(fh)}


def save_rows(path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="only search this many new ingredients")
    args = parser.parse_args()

    if not (KROGER_CLIENT_ID and KROGER_CLIENT_SECRET):
        sys.exit("No KROGER_CLIENT_ID / KROGER_CLIENT_SECRET in etl/.env. See etl/README.md, section 2.")
    if not INGREDIENTS_CSV.exists():
        sys.exit("data/csv_for_mysql/03_Ingredients.csv not found. Run build_mysql_csvs.py first.")
    with INGREDIENTS_CSV.open(encoding="utf-8", newline="") as fh:
        ingredients = [row["name"] for row in csv.DictReader(fh)]

    store = find_store()
    location_id = store["locationId"]
    print(f"Kroger: using store {store.get('name', '?')} ({location_id}), ZIP {KROGER_ZIP}")

    choices = load_choices()
    to_search = [n for n in ingredients if choices.get(n, {}).get("chosen_by") not in ("manual", "skip")]
    if args.limit:
        to_search = to_search[:args.limit]
    print(f"Kroger: searching {len(to_search)} ingredients ...")

    candidate_rows: list[dict] = []
    if CANDIDATES_CSV.exists():
        with CANDIDATES_CSV.open(encoding="utf-8", newline="") as fh:
            candidate_rows = [r for r in csv.DictReader(fh) if r["ingredient_name"] not in to_search]

    picked = 0
    for name in to_search:
        try:
            products = search(name, location_id)
        except FetchError as exc:
            print(f"  ! {name}: {exc}")
            continue
        ranked = sorted(products, key=lambda p: score(name, p)[0], reverse=True)
        for rank, product in enumerate(ranked[:5], 1):
            regular, promo = regular_price(product)
            candidate_rows.append({"ingredient_name": name, "rank": rank, "product_id": product.get("productId"),
                                   "description": product.get("description"), "brand": product.get("brand"),
                                   "size": first_size(product), "regular_price": regular or "",
                                   "promo_price": promo or ""})
        best = ranked[0] if ranked else None
        if best and score(name, best)[1]:
            regular, _promo = regular_price(best)
            choices[name] = {"ingredient_name": name, "product_id": best.get("productId"),
                             "description": best.get("description"), "size": first_size(best),
                             "regular_price": regular, "chosen_by": "auto", "note": ""}
            picked += 1
        else:
            choices[name] = {"ingredient_name": name, "chosen_by": "none",
                             "note": "no confident match; pick one from kroger_candidates.csv or skip"}

    save_rows(CHOICES_CSV, CHOICE_COLUMNS, [choices[n] for n in sorted(choices)])
    candidate_rows.sort(key=lambda r: (r["ingredient_name"], int(r["rank"])))
    save_rows(CANDIDATES_CSV, CANDIDATE_COLUMNS, candidate_rows)
    print(f"Kroger: auto-picked {picked} of {len(to_search)}.")
    print("  Check data/hand_edited/kroger_products.csv; fix wrong picks and set chosen_by=manual.")


if __name__ == "__main__":
    main()
