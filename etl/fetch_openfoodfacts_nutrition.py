"""Extract: nutrition facts from Open Food Facts, one product per ingredient.

Step 1 (search): for each ingredient that has no product chosen yet, search
Open Food Facts by name, rank the results, and auto-pick the best one.
All candidates go to data/hand_edited/openfoodfacts_candidates.csv so you can check the picks.

Step 2 (fetch): download the full product record for every chosen barcode.

To override a pick: edit data/hand_edited/ingredient_barcodes.csv, put the barcode you
want, and set chosen_by to "manual". Manual rows are never changed by this script.
Set chosen_by to "skip" for ingredients that should have no nutrition data.

Needs:  data/csv_for_mysql/03_Ingredients.csv (run build_mysql_csvs.py once first)
Limits: Open Food Facts allows 10 searches per minute, so the first run takes a
        while (about 6.5 s per ingredient). Results are cached in data/raw_downloads/off/.
Run:    python fetch_openfoodfacts_nutrition.py            (all ingredients)
        python fetch_openfoodfacts_nutrition.py --limit 5  (just try a few)
"""

from __future__ import annotations

import argparse
import csv
import sys

from helpers.http_cache import fetch, FetchError
from helpers.settings import CSV_DIR, DOWNLOADS_DIR, HAND_EDITED_DIR
from helpers.utils import slug

SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"
PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
FIELDS = "code,product_name,brands,quantity,product_quantity,product_quantity_unit,nutriments,countries_tags"
CACHE = DOWNLOADS_DIR / "off"
SEARCH_DELAY = 6.5   # 10 searches per minute
PRODUCT_DELAY = 0.7  # product reads allow more

INGREDIENTS_CSV = CSV_DIR / "03_Ingredients.csv"
CHOICES_CSV = HAND_EDITED_DIR / "ingredient_barcodes.csv"
CANDIDATES_CSV = HAND_EDITED_DIR / "openfoodfacts_candidates.csv"
CHOICE_COLUMNS = ["ingredient_name", "barcode", "product_name", "chosen_by", "note"]


def load_choices() -> dict[str, dict]:
    if not CHOICES_CSV.exists():
        return {}
    with CHOICES_CSV.open(encoding="utf-8", newline="") as fh:
        return {row["ingredient_name"]: row for row in csv.DictReader(fh)}


def save_choices(choices: dict[str, dict]) -> None:
    with CHOICES_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CHOICE_COLUMNS)
        writer.writeheader()
        for name in sorted(choices):
            writer.writerow({col: choices[name].get(col, "") for col in CHOICE_COLUMNS})


def score(ingredient: str, product: dict) -> tuple[float, bool]:
    """Higher is better. Returns (score, good_enough_to_auto_pick)."""
    product_name = (product.get("product_name") or "").lower()
    if not product_name:
        return -100.0, False
    nutriments = product.get("nutriments") or {}
    has_kcal = nutriments.get("energy-kcal_100g") is not None
    words = [w for w in ingredient.lower().split() if len(w) > 2] or ingredient.lower().split()
    word_share = sum(1 for w in words if w in product_name) / max(len(words), 1)
    extra_words = len(product_name.split()) - len(ingredient.split())
    value = word_share * 10
    value += 3 if has_kcal else -5
    value += 2 if "en:united-states" in (product.get("countries_tags") or []) else 0
    value += 1 if product.get("product_quantity") else 0
    value += 3 if product_name.strip() == ingredient.lower() else 0
    value -= max(extra_words, 0) * 0.5  # prefer "lime juice" over "lime ginger sparkling drink"
    # Auto-pick only close matches: every word present and at most 1 extra word.
    # That rejects things like "Uncured Absinthe Salami" for absinthe or "Classic Basil Pesto" for basil.
    return round(value, 2), (word_share == 1.0 and has_kcal and extra_words <= 1)


def search(name: str) -> list[dict]:
    params = {"search_terms": name, "search_simple": 1, "action": "process", "json": 1,
              "page_size": 10, "fields": FIELDS}
    data = fetch(SEARCH_URL, params=params, cache_file=CACHE / f"search_{slug(name)}.json",
                 min_interval=SEARCH_DELAY)
    return data.get("products", [])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=None, help="only search this many new ingredients")
    parser.add_argument("--include-alcoholic", action="store_true",
                        help="also search spirits and liqueurs (Open Food Facts rarely has good data for them)")
    args = parser.parse_args()

    if not INGREDIENTS_CSV.exists():
        sys.exit("data/csv_for_mysql/03_Ingredients.csv not found. Run build_mysql_csvs.py first.")
    with INGREDIENTS_CSV.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    ingredients = [r["name"] for r in rows if args.include_alcoholic or r["is_alcoholic"] == "0"]
    skipped = len(rows) - len(ingredients)
    if skipped:
        print(f"Skipping {skipped} alcoholic ingredients (use data/hand_edited/nutrition_by_hand.csv for those, "
              "or pass --include-alcoholic).")

    choices = load_choices()
    to_search = [n for n in ingredients if n not in choices or not choices[n].get("chosen_by")]
    if args.limit is not None:
        to_search = to_search[: args.limit]
    uncached = sum(1 for n in to_search if not (CACHE / f"search_{slug(n)}.json").exists())
    print(f"Open Food Facts: searching {len(to_search)} ingredients "
          f"({uncached} new searches, about {uncached * SEARCH_DELAY / 60:.0f} min) ...")

    candidate_rows = []
    if CANDIDATES_CSV.exists():
        with CANDIDATES_CSV.open(encoding="utf-8", newline="") as fh:
            candidate_rows = [r for r in csv.DictReader(fh) if r["ingredient_name"] not in to_search]

    for i, name in enumerate(to_search, 1):
        try:
            products = search(name)
        except FetchError as exc:
            print(f"  ! search failed for {name}: {exc}")
            continue
        ranked = sorted(((score(name, p), p) for p in products), key=lambda x: x[0][0], reverse=True)
        for rank, ((value, _ok), product) in enumerate(ranked[:5], 1):
            nutriments = product.get("nutriments") or {}
            candidate_rows.append({
                "ingredient_name": name, "rank": rank, "score": value, "barcode": product.get("code", ""),
                "product_name": product.get("product_name", ""), "brands": product.get("brands", ""),
                "quantity": product.get("quantity", ""), "kcal_100g": nutriments.get("energy-kcal_100g", ""),
                "sugars_100g": nutriments.get("sugars_100g", ""),
                "countries": ",".join(product.get("countries_tags") or [])[:80],
            })
        if ranked and ranked[0][0][1]:
            best = ranked[0][1]
            choices[name] = {"ingredient_name": name, "barcode": best.get("code", ""),
                             "product_name": best.get("product_name", ""), "chosen_by": "auto",
                             "note": f"score {ranked[0][0][0]}"}
        else:
            choices[name] = {"ingredient_name": name, "barcode": "", "product_name": "",
                             "chosen_by": "none", "note": "no confident match; pick one from openfoodfacts_candidates.csv"}
        if i % 10 == 0:
            print(f"  {i}/{len(to_search)}")
            save_choices(choices)  # keep progress if interrupted

    save_choices(choices)
    with CANDIDATES_CSV.open("w", encoding="utf-8", newline="") as fh:
        columns = ["ingredient_name", "rank", "score", "barcode", "product_name", "brands", "quantity",
                   "kcal_100g", "sugars_100g", "countries"]
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(candidate_rows)

    chosen = [c for c in choices.values() if c.get("chosen_by") in ("auto", "manual") and c.get("barcode")]
    print(f"Open Food Facts: fetching {len(chosen)} product records ...")
    for choice in chosen:
        barcode = choice["barcode"].strip()
        try:
            fetch(PRODUCT_URL.format(barcode), params={"fields": FIELDS},
                  cache_file=CACHE / f"product_{barcode}.json", min_interval=PRODUCT_DELAY)
        except FetchError as exc:
            print(f"  ! product {barcode} ({choice['ingredient_name']}): {exc}")

    counts = {}
    for c in choices.values():
        counts[c.get("chosen_by") or "?"] = counts.get(c.get("chosen_by") or "?", 0) + 1
    print(f"Open Food Facts: done. Choices by type: {counts}")
    print("  Check data/hand_edited/ingredient_barcodes.csv; fix wrong picks and set chosen_by=manual.")


if __name__ == "__main__":
    main()
