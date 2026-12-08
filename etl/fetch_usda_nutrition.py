"""Extract: generic nutrition values from USDA FoodData Central.

Open Food Facts lists packaged products, so it has almost nothing for liqueurs,
vermouths, syrups or plain juices. USDA FoodData Central is the US government's
free nutrition database and has generic entries for them ("Alcoholic beverage,
liqueur, coffee", "Vermouth, sweet"). It offers its data as bulk CSV downloads,
so no API key is needed.

Two USDA datasets are used:
    SR Legacy   the classic USDA standard reference foods
    Survey      FNDDS, the foods people report eating and drinking, incl. many drinks

Output: data/raw_downloads/usda/<dataset>.zip         the downloads, kept as they are
        data/raw_downloads/usda/usda_foods.json       fdc_id -> description, kcal, sugar, carbs per 100 g
Then:   pick a USDA food for each ingredient in data/hand_edited/usda_foods.csv
Run:    python fetch_usda_nutrition.py
"""

from __future__ import annotations

import csv
import io
import zipfile

import requests

from helpers.settings import DOWNLOADS_DIR, USER_AGENT
from helpers.utils import save_json

BASE = "https://fdc.nal.usda.gov/fdc-datasets/"
DATASETS = {
    "SR Legacy": "FoodData_Central_sr_legacy_food_csv_2018-04.zip",
    "Survey": "FoodData_Central_survey_food_csv_2024-10-31.zip",
}
# Nutrient codes in food_nutrient.csv. SR Legacy uses nutrient.csv ids; the Survey file uses
# the older nutrient numbers (208 energy, 269 sugars, 205 carbohydrate) in the same column.
NUTRIENTS = {
    "SR Legacy": {"kcal": ("1008",), "sugar": ("2000", "1063"), "carbs": ("1005",)},
    "Survey": {"kcal": ("208",), "sugar": ("269",), "carbs": ("205",)},
}
CACHE = DOWNLOADS_DIR / "usda"


def download(file_name: str):
    path = CACHE / file_name
    if not path.exists():
        print(f"  downloading {file_name} ...")
        CACHE.mkdir(parents=True, exist_ok=True)
        reply = requests.get(BASE + file_name, headers={"User-Agent": USER_AGENT}, timeout=300)
        reply.raise_for_status()
        path.write_bytes(reply.content)
    return path


def rows(archive: zipfile.ZipFile, table: str):
    """Read one CSV inside the zip without unpacking it."""
    member = next(n for n in archive.namelist() if n.endswith("/" + table) or n == table)
    with archive.open(member) as raw:
        yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))


def main() -> None:
    foods: dict[str, dict] = {}
    for dataset, file_name in DATASETS.items():
        print(f"USDA {dataset}:")
        with zipfile.ZipFile(download(file_name)) as archive:
            names = {r["fdc_id"]: r["description"] for r in rows(archive, "food.csv")}
            codes = NUTRIENTS[dataset]
            wanted = {c for group in codes.values() for c in group}
            values: dict[str, dict] = {}
            for r in rows(archive, "food_nutrient.csv"):
                if r["nutrient_id"] in wanted:
                    values.setdefault(r["fdc_id"], {})[r["nutrient_id"]] = float(r["amount"])

        def first(v: dict, key: str):
            return next((v[c] for c in codes[key] if c in v), None)

        kept = 0
        for fdc_id, v in values.items():
            kcal = first(v, "kcal")
            if fdc_id not in names or kcal is None:
                continue
            foods[fdc_id] = {"description": names[fdc_id], "dataset": dataset, "kcal_100g": kcal,
                             "sugars_100g": first(v, "sugar"), "carbs_100g": first(v, "carbs")}
            kept += 1
        print(f"  {kept} foods with energy values")
    save_json(CACHE / "usda_foods.json", foods)
    print(f"USDA: saved {len(foods)} foods. Pick one per ingredient in data/hand_edited/usda_foods.csv.")


if __name__ == "__main__":
    main()
