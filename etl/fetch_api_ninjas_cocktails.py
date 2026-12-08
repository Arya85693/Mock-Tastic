"""Extract: cocktail recipes from the API Ninjas Cocktail API.

The API returns at most 10 cocktails per request and cannot list everything, so
this script searches many terms: every IBA cocktail name (if fetch_iba_cocktails.py has
run), a list of popular drink names and styles, and common base ingredients.
Each response is saved under data/raw_downloads/api_ninjas/, so re-running costs no API calls.

Needs:  API_NINJAS_KEY in etl/.env
Output: data/raw_downloads/api_ninjas_cocktails.json
Run:    python fetch_api_ninjas_cocktails.py
"""

from __future__ import annotations

import sys

from helpers.http_cache import fetch, FetchError
from helpers.settings import API_NINJAS_KEY, DOWNLOADS_DIR
from helpers.utils import load_json, match_key, save_json, slug

ENDPOINT = "https://api.api-ninjas.com/v1/cocktail"
CACHE = DOWNLOADS_DIR / "api_ninjas"
DELAY = 0.3  # seconds between requests

# Name searches match partially: "margarita" also returns "strawberry margarita".
NAME_TERMS = [
    "margarita", "mojito", "martini", "daiquiri", "punch", "sour", "fizz", "collins", "spritz", "smash",
    "julep", "toddy", "flip", "mule", "sunrise", "colada", "cosmopolitan", "manhattan", "negroni",
    "old fashioned", "russian", "long island", "lemonade", "sangria", "screwdriver", "bloody mary",
    "mai tai", "zombie", "hurricane", "paloma", "gimlet", "sidecar", "rickey", "cobbler", "sling",
    "highball", "tonic", "lemon drop", "appletini", "fuzzy navel", "sex on the beach", "mudslide",
    "bahama mama", "blue lagoon", "kamikaze", "sea breeze", "cape codder", "greyhound", "salty dog",
    "tom collins", "white lady", "aviation", "bellini", "mimosa", "kir", "grasshopper", "alexander",
    "eggnog", "cider", "shandy", "michelada", "caipirinha", "pina", "virgin", "shirley temple",
    "arnold palmer", "nojito", "mocktail", "cooler", "smoothie", "slush", "iced tea", "spritzer",
]

# Ingredient searches return cocktails that contain every listed ingredient.
INGREDIENT_TERMS = [
    "vodka", "gin", "rum", "tequila", "whiskey", "bourbon", "brandy", "cognac", "mezcal", "scotch",
    "triple sec", "vermouth", "campari", "amaretto", "coffee liqueur", "champagne", "prosecco", "wine",
    "beer", "lime juice", "lemon juice", "orange juice", "pineapple juice", "cranberry juice",
    "grapefruit juice", "mint", "ginger beer", "ginger ale", "tonic water", "soda water", "cola",
    "grenadine", "simple syrup", "honey", "cream", "coconut cream", "egg white", "bitters",
    "strawberries", "basil", "cucumber", "peach", "lemonade",
]


def search(param: str, term: str) -> list[dict]:
    cache_file = CACHE / f"{param}_{slug(term)}.json"
    try:
        data = fetch(ENDPOINT, params={param: term}, headers={"X-Api-Key": API_NINJAS_KEY},
                     cache_file=cache_file, min_interval=DELAY)
    except FetchError as exc:
        if exc.status in (401, 403):
            sys.exit("API Ninjas rejected the key. Check API_NINJAS_KEY in etl/.env "
                     "(copy it again from your API Ninjas account page).")
        if exc.status == 400:
            print(f"  skipped {param}={term!r}: {exc}")
            return []
        raise
    if isinstance(data, dict):  # an error object instead of a list
        print(f"  unexpected answer for {param}={term!r}: {str(data)[:120]}")
        return []
    return data


def main() -> None:
    if not API_NINJAS_KEY:
        sys.exit("No API key found. Copy etl/.env.example to etl/.env and put your key after API_NINJAS_KEY=")

    iba = load_json(DOWNLOADS_DIR / "iba_cocktails.json", default=[])
    iba_names = [c["name"] for c in iba]
    if not iba_names:
        print("Tip: run fetch_iba_cocktails.py first so every IBA cocktail name is searched too.")

    jobs = [("name", t) for t in dict.fromkeys(iba_names + NAME_TERMS)] + [("ingredients", t) for t in INGREDIENT_TERMS]
    uncached = sum(1 for p, t in jobs if not (CACHE / f"{p}_{slug(t)}.json").exists())
    print(f"API Ninjas: {len(jobs)} searches ({uncached} not cached yet, so that many API calls) ...")

    cocktails: dict[str, dict] = {}
    for i, (param, term) in enumerate(jobs, 1):
        for item in search(param, term):
            name = (item.get("name") or "").strip()
            if not name or not item.get("ingredients"):
                continue
            key = match_key(name)
            if key not in cocktails:
                cocktails[key] = {
                    "name": name,
                    "ingredients": [str(x) for x in item["ingredients"]],
                    "instructions": item.get("instructions") or "",
                    "found_by": f"{param}={term}",
                }
        if i % 25 == 0:
            print(f"  {i}/{len(jobs)} searches, {len(cocktails)} distinct cocktails so far")

    save_json(DOWNLOADS_DIR / "api_ninjas_cocktails.json", list(cocktails.values()))
    print(f"API Ninjas: saved {len(cocktails)} distinct cocktails to data/raw_downloads/api_ninjas_cocktails.json")


if __name__ == "__main__":
    main()
