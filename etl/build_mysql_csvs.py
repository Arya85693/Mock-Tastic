"""Transform: turn everything in data/raw_downloads/ and data/hand_edited/ into clean CSVs, one per table.

Reads (whatever exists; missing sources are skipped with a message):
    data/raw_downloads/iba_cocktails.json          from fetch_iba_cocktails.py
    data/raw_downloads/api_ninjas_cocktails.json   from fetch_api_ninjas_cocktails.py
    data/raw_downloads/randomuser.json             from fetch_random_users.py
    data/raw_downloads/off/product_<barcode>.json  from fetch_openfoodfacts_nutrition.py
    data/raw_downloads/prices/<barcode>.json       from fetch_openprices_prices.py
    data/raw_downloads/kroger/*.json               from fetch_kroger_prices.py
    data/raw_downloads/usda/usda_foods.json        from fetch_usda_nutrition.py
    data/hand_edited/*.csv                    files you edit by hand

Writes data/csv_for_mysql/01_Sources.csv ... data/csv_for_mysql/11_UserInventory.csv, numbered in the
order they must be loaded (parents before children), plus data/csv_for_mysql/report.txt.
Column names match MYSQL-SPEC.md. NULL is written as \\N (what LOAD DATA expects).

Run: python build_mysql_csvs.py
"""

from __future__ import annotations

import csv
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import bcrypt
import pandas as pd

from helpers.kroger_products import first_size, parse_size, regular_price
from helpers.settings import (CSV_DIR, DEMO_PASSWORD, DOWNLOADS_DIR, HAND_EDITED_DIR, KROGER_ZIP, NULL, SEED, SOURCE_ID,
                              SOURCES)
from helpers.utils import file_time, load_json, match_key, nice_title, now_str, slug, strip_accents
from helpers.classify_drinks import flavor_profile, iba_category, make_difficulty, style_category
from helpers.clean_ingredients import EACH_WEIGHT_G, SKIP, canonical, clean_name, ingredient_type, is_alcoholic
from helpers.parse_measurements import TOP_UP_ML, UNITS, parse_line

# Amount given to a garnish the recipe doesn't measure ("garnish with a cherry"): one item,
# or a pinch (1 g) / a dash (1 ml) for garnishes counted by weight or volume.
GARNISH_DEFAULT = {"each": 1.0, "g": 1.0, "ml": 1.0}
# Leaves counted one by one but sometimes measured by volume ("1 1/2 c basil"); loosely packed leaves are about 0.1 g/ml
LEAFY_HERBS = {"basil", "mint", "cilantro", "parsley", "sage", "tarragon", "shiso leaf", "thyme leaf"}
LEAFY_G_PER_ML = 0.1

RUN_TIME = now_str()
RUN_DT = datetime.strptime(RUN_TIME, "%Y-%m-%d %H:%M:%S")
rng = random.Random(SEED)
report: list[str] = []


def note(message: str) -> None:
    if message not in report:  # the same gap can be found by more than one step
        report.append(message)


def read_csv(path) -> list[dict]:
    """Read a CSV you edit by hand. Accepts Excel/Google exports (BOM) and skips blank rows."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(fh)
                if any((v or "").strip() for v in row.values())]


def alias_key(text: str) -> str:
    """How MySQL's default collation (utf8mb4_0900_ai_ci) compares text: accents and case ignored.
    "cachaça" and "Cachaca" are the same primary key there, so only one of them may be written."""
    return strip_accents(text).casefold()


def one_line(text: str | None) -> str:
    return " ".join((text or "").split())


# ----------------------------------------------------------------------------- ingredient lines

def parse_ingredient(raw: str) -> dict | None:
    line = parse_line(raw)
    alias = clean_name(line.name)
    name = canonical(alias)
    if name in SKIP:
        return None
    return {"alias": alias, "ingredient": name, "quantity": line.quantity, "family": line.family,
            "optional": line.optional, "display": line.display}


_GARNISH_SPLIT = re.compile(r",|;|\band\b|\bor\b|\bwith\b")
_GARNISH_SENTENCE = re.compile(r"\b(sprinkle|on top|grate|dust|serve|spray|express|drops? of|float)\b", re.I)
_LONE_WORDS = {"zest", "peel", "twist", "slice", "wedge", "wheel", "sprig", "leaf"}


def garnish_lines(text: str) -> list[dict]:
    """IBA garnish text -> optional ingredient lines. 'Garnish with orange slice and a cherry.'"""
    body = re.sub(r"(?i)^(\s*(optional(ly)?|garnish(ed)?(\s+with)?)\s*:?\s*)+", "", text or "").strip(" .")
    if not body or _GARNISH_SENTENCE.search(body):
        return []
    out = []
    for part in _GARNISH_SPLIT.split(body):
        part = part.strip(" .")
        if not part or len(part.split()) > 5:
            continue
        parsed = parse_ingredient(part)
        if parsed and parsed["ingredient"] not in _LONE_WORDS:
            parsed["optional"] = True
            out.append(parsed)
    return out


def merge_lines(lines: list[dict]) -> list[dict]:
    """One row per ingredient per drink (the Recipes primary key)."""
    merged: dict[str, dict] = {}
    for line in lines:
        key = line["ingredient"]
        if key not in merged:
            merged[key] = dict(line)
            continue
        existing = merged[key]
        if existing["family"] == line["family"] and existing["quantity"] is not None and line["quantity"] is not None:
            existing["quantity"] = round(existing["quantity"] + line["quantity"], 2)
            existing["display"] = f"{existing['display']} + {line['display']}"[:50]
        existing["optional"] = existing["optional"] and line["optional"]
    return list(merged.values())


_GLASS = re.compile(
    r"\b(cocktail|martini|coupe|old[- ]fashioned|rocks|highball|collins|wine|hurricane|margarita|"
    r"champagne|shot|tumbler|sour|julep|nick and nora|goblet|tiki|copper|pint|balloon)\s+(glass|mug|cup|flute)\b"
    r"|\b(champagne flute|flute|copper mug|julep cup|tiki mug|coupe)\b", re.I)


def find_glass(text: str) -> str | None:
    match = _GLASS.search(text or "")
    return nice_title(match.group(0).lower()) if match else None


# ----------------------------------------------------------------------------- drinks

drinks: dict[str, dict] = {}       # match_key(name) -> drink record
duplicates: list[tuple[str, str, str]] = []


def add_drink(name: str, source: str, lines: list[dict], instructions: str, *, category: str | None = None,
              flavor: str | None = None, difficulty: str | None = None, glass: str | None = None,
              created_by: str | None = None) -> None:
    key = match_key(name)
    if not key:
        return
    if key in drinks:
        duplicates.append((name, drinks[key]["source"], source))
        return
    lines = merge_lines([l for l in lines if l])
    if not lines:
        note(f"skipped drink with no usable ingredients: {name} ({source})")
        return
    if not one_line(instructions):
        note(f"skipped drink with no instructions: {name} ({source})")
        return
    drinks[key] = {"name": nice_title(one_line(name))[:100], "source": source, "lines": lines,
                   "instructions": one_line(instructions), "category": category, "flavor": flavor,
                   "difficulty": difficulty, "glass": glass, "created_by": created_by}


def load_iba() -> None:
    data = load_json(DOWNLOADS_DIR / "iba_cocktails.json", default=None)
    if data is None:
        note("IBA: data/raw_downloads/iba_cocktails.json missing - run fetch_iba_cocktails.py")
        return
    for c in data:
        lines = [parse_ingredient(l) for l in c.get("ingredients", [])] + garnish_lines(c.get("garnish", ""))
        method = c.get("method", "")
        if c.get("notes"):
            method = f"{method} Note: {c['notes']}"
        add_drink(c["name"], "IBA", lines, method, category=iba_category(c.get("category", "")),
                  glass=find_glass(method))


def load_curated() -> None:
    rows = read_csv(HAND_EDITED_DIR / "curated_mocktails.csv")
    if not rows:
        note("Curated: data/hand_edited/curated_mocktails.csv missing or empty")
    for row in rows:
        lines = [parse_ingredient(part) for part in row.get("ingredients", "").split(";") if part.strip()]
        add_drink(row["name"], "Curated mocktails", lines, row.get("instructions", ""),
                  category=row.get("category") or "Mocktail", flavor=row.get("flavor_profile") or None,
                  difficulty=row.get("make_difficulty") or None,
                  glass=row.get("glass") or find_glass(row.get("instructions", "")),
                  created_by=row.get("created_by_username") or None)


def load_api_ninjas() -> None:
    data = load_json(DOWNLOADS_DIR / "api_ninjas_cocktails.json", default=None)
    if data is None:
        note("API Ninjas: data/raw_downloads/api_ninjas_cocktails.json missing - add your key to etl/.env and run fetch_api_ninjas_cocktails.py")
        return
    for c in data:
        lines = [parse_ingredient(str(l)) for l in c.get("ingredients", [])]
        add_drink(c["name"], "API Ninjas", lines, c.get("instructions", ""),
                  glass=find_glass(c.get("instructions", "")))


# ----------------------------------------------------------------------------- ingredients

def build_ingredients() -> tuple[list[dict], dict[str, dict]]:
    """Merge spellings that differ only by accents/punctuation, then pick each ingredient's base unit."""
    forms: dict[str, Counter] = defaultdict(Counter)
    for drink in drinks.values():
        for line in drink["lines"]:
            forms[match_key(line["ingredient"])][line["ingredient"]] += 1
    chosen = {key: counter.most_common(1)[0][0] for key, counter in forms.items()}
    for drink in drinks.values():
        drink["lines"] = merge_lines([{**l, "ingredient": chosen[match_key(l["ingredient"])]} for l in drink["lines"]])

    families: dict[str, Counter] = defaultdict(Counter)
    for drink in drinks.values():
        for line in drink["lines"]:
            if line["family"]:
                families[line["ingredient"]][line["family"]] += 1

    rows, by_name = [], {}
    for i, name in enumerate(sorted(set(chosen.values()), key=match_key), 1):
        alcoholic = is_alcoholic(name)
        kind = ingredient_type(name, alcoholic)
        fam = families.get(name)
        if fam:
            base = max(("ml", "g", "each"), key=lambda f: (fam.get(f, 0), -("ml", "g", "each").index(f)))
        elif kind in ("garnish", "fruit", "herb"):
            base = "each"
        elif kind == "spice":
            base = "g"
        else:
            base = "ml"
        row = {"ingredient_id": i, "name": nice_title(name)[:100], "ingredient_type": kind,
               "is_alcoholic": int(alcoholic), "base_unit": base}
        rows.append(row)
        by_name[name] = row
    return rows, by_name


def to_base(amount: float | None, unit: str, ingredient: str, base: str) -> float | None:
    """Convert a package size such as (750, 'ml') or (12, 'oz') into the ingredient's base unit."""
    if amount is None or amount <= 0:
        return None
    unit = (unit or "").strip().lower().rstrip(".")
    if unit in ("each", "ct", "count", "pc", "pcs", "piece", "pieces", "unit", "units", ""):
        family, value = "each", amount
    elif unit in UNITS:
        family, factor = UNITS[unit]
        value = amount * factor
    else:
        return None
    if family == base:
        return round(value, 2)
    if {family, base} == {"ml", "g"}:
        return round(value, 2)  # liquids: 1 g taken as about 1 ml
    weight = EACH_WEIGHT_G.get(ingredient.lower())
    if not weight:
        return None
    if base == "each":  # a 200 g jar of cherries -> 40 cherries
        return round(value / weight, 2)
    return round(value * weight, 2)  # 1 lime -> 67 g (about 67 ml)


# ----------------------------------------------------------------------------- users

def kroger_prices(ingredient_by_key: dict[str, dict]) -> list[dict]:
    """One price row per ingredient picked in data/hand_edited/kroger_products.csv."""
    store_file = DOWNLOADS_DIR / "kroger" / f"location_{KROGER_ZIP}.json"
    stores = (load_json(store_file) or {}).get("data") or [] if store_file.exists() else []
    if not stores:
        return []
    store = stores[0]
    location_id = store["locationId"]
    store_name = " ".join(x for x in (store.get("name"), (store.get("address") or {}).get("city")) if x)[:100]
    rows = []
    for choice in read_csv(HAND_EDITED_DIR / "kroger_products.csv"):
        if choice.get("chosen_by") not in ("auto", "manual") or not choice.get("product_id"):
            continue
        ing = ingredient_by_key.get(match_key(choice["ingredient_name"]))
        if not ing:
            note(f"kroger_products.csv: unknown ingredient {choice.get('ingredient_name')!r}")
            continue
        path = DOWNLOADS_DIR / "kroger" / f"search_{location_id}_{slug(choice['ingredient_name'])}.json"
        products = (load_json(path) or {}).get("data") or [] if path.exists() else []
        product = next((p for p in products if p.get("productId") == choice["product_id"]), None)
        if product:  # the API's own answer
            price, _promo = regular_price(product)
            size, recorded = first_size(product), file_time(path)
        else:  # a manual pick that was not in the search results: use the row's own columns
            price = float(choice["regular_price"]) if choice.get("regular_price") else None
            size, recorded = choice.get("size", ""), RUN_TIME
        parsed = parse_size(size)
        amount = to_base(parsed[0], parsed[1], ing["name"], ing["base_unit"]) if parsed else None
        if not price or amount is None:
            note(f"kroger_products.csv: no usable price/size for {ing['name']} ({size!r}, counted in {ing['base_unit']})")
            continue
        rows.append({
            "ingredient_id": ing["ingredient_id"], "source_id": SOURCE_ID["Kroger"], "store_name": store_name or None,
            "package_price": round(price, 2), "package_amount": amount, "currency": "USD", "recorded_at": recorded,
        })
    return rows


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()


def build_users(form_rows: list[dict]) -> tuple[list[dict], dict[str, int], dict[str, int]]:
    """Returns (user rows, user_id by username, user_id by Google Form reviewer name)."""
    rows: list[dict] = []
    taken_names: set[str] = set()
    taken_emails: set[str] = set()

    def add(username: str, email: str, created: str, source: str) -> int:
        base = re.sub(r"[^a-z0-9_.]", "", username.lower())[:40] or "user"
        name, n = base, 1
        while name in taken_names:
            n += 1
            name = f"{base}{n}"
        mail = email.lower()[:100]
        if mail in taken_emails:
            local, _, domain = mail.partition("@")
            mail = f"{local}{len(taken_emails)}@{domain}"
        taken_names.add(name)
        taken_emails.add(mail)
        user_id = len(rows) + 1
        rows.append({"user_id": user_id, "username": name, "email": mail, "password_hash": hash_password(DEMO_PASSWORD),
                     "date_created": created, "source_id": SOURCE_ID[source]})
        return user_id

    # Demo accounts, matching the website's sample logins.
    for username in ("alex", "jordan", "sam"):
        add(username, f"{username}@example.com", "2026-09-01 12:00:00", "User")

    data = load_json(DOWNLOADS_DIR / "randomuser.json", default=None)
    if data is None:
        note("Users: data/raw_downloads/randomuser.json missing - run fetch_random_users.py")
    for person in (data or {}).get("results", []):
        registered = person.get("registered", {}).get("date", "")[:19].replace("T", " ") or RUN_TIME
        add(person["login"]["username"], person["email"], registered, "randomuser.me")

    by_reviewer: dict[str, int] = {}
    for reviewer in dict.fromkeys(r.get("reviewer", "").strip() for r in form_rows if r.get("reviewer", "").strip()):
        handle = re.sub(r"\s+", "_", reviewer.lower())
        by_reviewer[reviewer.lower()] = add(
            handle, f"{re.sub(r'[^a-z0-9_.]', '', handle) or 'reviewer'}@example.com", RUN_TIME, "Google Form")

    return rows, {row["username"]: row["user_id"] for row in rows}, by_reviewer


# ----------------------------------------------------------------------------- reviews etc.

COMMENTS = {
    5: ["Perfect {flavor} balance. Making this again.", "My new favorite.", "Exactly how a {name} should taste.",
        "Easy and delicious.", "Ten out of ten, would recommend."],
    4: ["Really good, a little {flavor} for me but great.", "Solid recipe.", "Tasty, and cheaper than I expected.",
        "Good, I added a bit more ice.", "Nice and refreshing."],
    3: ["Okay. Not bad, not amazing.", "Fine, but I'd tweak the ratios.", "Decent, a bit too {flavor}.",
        "Average. Took longer than I hoped."],
    2: ["Too {flavor} for my taste.", "Not really for me.", "Hard to get right at home."],
    1: ["Did not like this one.", "Way too strong.", "Would not make again."],
}


def parse_form_time(text: str) -> str:
    for fmt in ("%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip(), fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return RUN_TIME


def recent_time(days: int = 120) -> str:
    moment = RUN_DT - timedelta(seconds=rng.randint(0, days * 24 * 3600))
    return moment.strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------------- writing

def write(filename: str, rows: list[dict], columns: list[str], int_columns: tuple[str, ...] = ()) -> int:
    frame = pd.DataFrame(rows, columns=columns)
    for column in int_columns:
        frame[column] = frame[column].astype("Int64")
    frame.to_csv(CSV_DIR / filename, index=False, na_rep=NULL, lineterminator="\n", encoding="utf-8")
    return len(frame)


def main() -> None:
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    # Start clean, so running this twice in one process gives identical output.
    rng.seed(SEED)
    drinks.clear()
    duplicates.clear()
    report.clear()

    # 1. Drinks from every source. Order = priority when the same drink appears twice.
    load_iba()
    load_curated()
    load_api_ninjas()
    ingredient_rows, ingredient_by_name = build_ingredients()
    ingredient_by_key = {match_key(name): row for name, row in ingredient_by_name.items()}

    # 2. Users (needed for created_by and reviews).
    form_rows = read_csv(HAND_EDITED_DIR / "google_form_reviews.csv")
    user_rows, user_id_by_name, user_id_by_reviewer = build_users(form_rows)

    # 3. Drinks and recipe lines.
    drink_rows, recipe_rows, alias_rows = [], [], {}
    mismatched_units, approximated, garnish_filled = [], 0, 0
    for drink_id, drink in enumerate(drinks.values(), 1):
        lines = drink["lines"]
        for line in lines:
            ing = ingredient_by_name[line["ingredient"]]
            if line["quantity"] is None and not line["optional"] and ing["ingredient_type"] == "soda":
                line["quantity"], line["family"] = TOP_UP_ML, "ml"  # "Soda water" with no amount = top up
            elif line["quantity"] is None and line["optional"]:
                line["quantity"], line["family"] = GARNISH_DEFAULT[ing["base_unit"]], ing["base_unit"]
                garnish_filled += 1
        alcoholic = any(ingredient_by_name[l["ingredient"]]["is_alcoholic"] for l in lines)
        if drink["source"] == "Curated mocktails" and alcoholic:
            note(f"check: curated drink {drink['name']} contains an alcoholic ingredient")
        created_by = None
        if drink["created_by"]:
            created_by = user_id_by_name.get(drink["created_by"].lower())
            if created_by is None:
                note(f"curated drink {drink['name']}: unknown created_by_username {drink['created_by']!r}")
        drink_rows.append({
            "drink_id": drink_id, "name": drink["name"],
            "category": drink["category"] or style_category(lines, drink["instructions"], alcoholic),
            "flavor_profile": drink["flavor"] or flavor_profile(lines, alcoholic),
            "make_difficulty": drink["difficulty"] or make_difficulty(lines, drink["instructions"]),
            "is_alcoholic": int(alcoholic), "glass": drink["glass"], "instructions": drink["instructions"],
            "source_id": SOURCE_ID[drink["source"]], "created_by": created_by, "date_added": RUN_TIME,
        })
        drink["drink_id"] = drink_id
        for line in lines:
            ing = ingredient_by_name[line["ingredient"]]
            quantity = line["quantity"]
            base, family = ing["base_unit"], line["family"]
            weight = EACH_WEIGHT_G.get(ing["name"].lower())
            if quantity is not None and family != base:
                if {family, base} == {"ml", "g"}:
                    approximated += 1  # 1 g taken as about 1 ml
                elif family == "each" and weight:
                    quantity = round(quantity * weight, 2)  # 1 egg white -> 30 ml
                elif base == "each" and weight:
                    if family == "ml" and ing["name"].lower() in LEAFY_HERBS:
                        quantity *= LEAFY_G_PER_ML  # a cup of loose leaves weighs far less than a cup of water
                    # "few drops of egg white" is 0.003 of an egg white; keep it above 0 for the CHECK
                    quantity = max(round(quantity / weight, 2), 0.01)
                elif family == "each" and base == "ml" and quantity >= 5:
                    quantity = round(quantity, 2)  # "90 pineapple juice" on the IBA site means 90 ml
                    approximated += 1
                elif line["optional"]:  # "half salt rim": an unmeasurable garnish gets the default amount
                    quantity = GARNISH_DEFAULT[base]
                    garnish_filled += 1
                else:
                    mismatched_units.append(f"{drink['name']}: {line['display']} (ingredient counted in {base})")
                    quantity = None
            recipe_rows.append({"drink_id": drink_id, "ingredient_id": ing["ingredient_id"], "quantity": quantity,
                                "display_measure": line["display"], "is_optional": int(line["optional"])})
            alias = line["alias"][:100]
            if alias and alias_key(alias) not in alias_rows:
                alias_rows[alias_key(alias)] = {"alias": alias, "ingredient_id": ing["ingredient_id"]}
    for name, row in ingredient_by_name.items():  # every canonical name is also its own alias
        alias_rows.setdefault(alias_key(name[:100]), {"alias": name[:100], "ingredient_id": row["ingredient_id"]})

    # 4. Nutrition: Open Food Facts first, then USDA FoodData Central (data/hand_edited/usda_foods.csv)
    #    for the gaps; data/hand_edited/nutrition_by_hand.csv overrides both.
    nutrition: dict[int, dict] = {}
    choices = read_csv(HAND_EDITED_DIR / "ingredient_barcodes.csv")
    chosen = [c for c in choices if c.get("chosen_by") in ("auto", "manual") and c.get("barcode")]
    for choice in chosen:
        ing = ingredient_by_key.get(match_key(choice["ingredient_name"]))
        path = DOWNLOADS_DIR / "off" / f"product_{choice['barcode']}.json"
        if not ing or not path.exists():
            continue
        product = (load_json(path) or {}).get("product") or {}
        values = product.get("nutriments") or {}
        kcal = values.get("energy-kcal_100g")
        if kcal is None and values.get("energy_100g") is not None:
            kcal = float(values["energy_100g"]) / 4.184  # kJ -> kcal
        sugar, carbs = values.get("sugars_100g"), values.get("carbohydrates_100g")
        if kcal is None and sugar is None:
            continue
        factor = 1.0
        if ing["base_unit"] == "each":
            weight = EACH_WEIGHT_G.get(ing["name"].lower())
            if not weight:
                note(f"nutrition skipped for {ing['name']}: counted per item and no item weight in EACH_WEIGHT_G")
                continue
            factor = float(weight)  # per 100 g -> per 100 items

        def scaled(v):
            return None if v is None else round(max(float(v), 0.0) * factor, 2)

        nutrition[ing["ingredient_id"]] = {
            "ingredient_id": ing["ingredient_id"], "product_barcode": choice["barcode"],
            "product_name": (product.get("product_name") or choice.get("product_name") or None),
            "kcal_per_100": scaled(kcal), "sugar_g_per_100": scaled(sugar), "carbs_g_per_100": scaled(carbs),
            "source_id": SOURCE_ID["Open Food Facts"], "retrieved_at": file_time(path),
        }
    # USDA FoodData Central fills what Open Food Facts doesn't have (liqueurs, wine, juices, syrups).
    usda_foods = load_json(DOWNLOADS_DIR / "usda" / "usda_foods.json") or {}
    usda_time = file_time(DOWNLOADS_DIR / "usda" / "usda_foods.json") if usda_foods else RUN_TIME
    for row in read_csv(HAND_EDITED_DIR / "usda_foods.csv"):
        ing = ingredient_by_key.get(match_key(row.get("ingredient_name", "")))
        food = usda_foods.get(row.get("fdc_id", ""))
        have = nutrition.get(ing["ingredient_id"]) if ing else None
        if not ing or not food or (have and have["kcal_per_100"] is not None and have["sugar_g_per_100"] is not None):
            continue  # keep an Open Food Facts row that is complete
        factor = 1.0
        if ing["base_unit"] == "each":
            weight = EACH_WEIGHT_G.get(ing["name"].lower())
            if not weight:
                note(f"nutrition skipped for {ing['name']}: counted per item and no item weight in EACH_WEIGHT_G")
                continue
            factor = float(weight)

        def per_100(v):
            return None if v is None else round(max(float(v), 0.0) * factor, 2)

        nutrition[ing["ingredient_id"]] = {
            "ingredient_id": ing["ingredient_id"], "product_barcode": None,
            "product_name": f"USDA {row['fdc_id']}: {food['description']}",
            "kcal_per_100": per_100(food["kcal_100g"]), "sugar_g_per_100": per_100(food["sugars_100g"]),
            "carbs_g_per_100": per_100(food["carbs_100g"]), "source_id": SOURCE_ID["USDA FoodData Central"],
            "retrieved_at": usda_time,
        }
    for row in read_csv(HAND_EDITED_DIR / "nutrition_by_hand.csv"):
        ing = ingredient_by_key.get(match_key(row.get("ingredient_name", "")))
        if not ing:
            continue  # the starter file lists common spirits; ones you don't use are ignored

        def num(v):
            return round(float(v), 2) if v not in (None, "") else None

        nutrition[ing["ingredient_id"]] = {
            "ingredient_id": ing["ingredient_id"], "product_barcode": None, "product_name": row.get("note") or None,
            "kcal_per_100": num(row.get("kcal_per_100")), "sugar_g_per_100": num(row.get("sugar_g_per_100")),
            "carbs_g_per_100": num(row.get("carbs_g_per_100")), "source_id": SOURCE_ID["Manual nutrition"],
            "retrieved_at": RUN_TIME,
        }
    for row in nutrition.values():
        if row["product_name"]:
            row["product_name"] = row["product_name"][:150]

    # 5. Prices: Kroger + Open Prices (USD, regular price) + data/hand_edited/prices_by_hand.csv.
    price_rows: list[dict] = []
    per_ingredient: dict[int, list[dict]] = defaultdict(list)
    for choice in chosen:
        ing = ingredient_by_key.get(match_key(choice["ingredient_name"]))
        path = DOWNLOADS_DIR / "prices" / f"{choice['barcode']}.json"
        if not ing or not path.exists():
            continue
        for item in (load_json(path) or {}).get("items", []):
            if item.get("currency") != "USD":
                continue
            price = item.get("price")
            if item.get("price_is_discounted") and item.get("price_without_discount"):
                price = item["price_without_discount"]
            product = item.get("product") or {}
            amount = to_base(product.get("product_quantity"), product.get("product_quantity_unit") or "",
                             ing["name"], ing["base_unit"])
            if not price or float(price) <= 0 or amount is None:
                continue
            per_ingredient[ing["ingredient_id"]].append({
                "ingredient_id": ing["ingredient_id"], "source_id": SOURCE_ID["Open Prices"],
                "store_name": ((item.get("location") or {}).get("osm_name") or None),
                "package_price": round(float(price), 2), "package_amount": amount, "currency": "USD",
                "recorded_at": f"{item.get('date') or RUN_TIME[:10]} 00:00:00",
            })
    for rows in per_ingredient.values():  # keep the 5 most recent observations per ingredient
        price_rows.extend(sorted(rows, key=lambda r: r["recorded_at"], reverse=True)[:5])
    price_rows.extend(kroger_prices(ingredient_by_key))
    for row in read_csv(HAND_EDITED_DIR / "prices_by_hand.csv"):
        ing = ingredient_by_key.get(match_key(row.get("ingredient_name", "")))
        if not ing:
            note(f"prices_by_hand.csv: unknown ingredient {row.get('ingredient_name')!r}")
            continue
        try:
            price = float(row["package_price"])
            amount = to_base(float(row["package_amount"]), row.get("package_unit", ""), ing["name"], ing["base_unit"])
        except (KeyError, ValueError):
            note(f"prices_by_hand.csv: bad number in row for {row.get('ingredient_name')}")
            continue
        if price <= 0 or amount is None:
            note(f"prices_by_hand.csv: could not convert {row.get('package_amount')} {row.get('package_unit')} "
                 f"for {ing['name']} (counted in {ing['base_unit']})")
            continue
        recorded = row.get("recorded_at") or RUN_TIME[:10]
        price_rows.append({
            "ingredient_id": ing["ingredient_id"], "source_id": SOURCE_ID["Manual price CSV"],
            "store_name": row.get("store_name") or None, "package_price": round(price, 2),
            "package_amount": amount, "currency": (row.get("currency") or "USD").upper()[:3],
            "recorded_at": recorded if len(recorded) > 10 else f"{recorded} 00:00:00",
        })
    for price_id, row in enumerate(price_rows, 1):
        row["price_id"] = price_id

    # 6. Reviews: Google Form first, then synthetic ones.
    drink_by_key = {match_key(d["name"]): d for d in drink_rows}
    review_rows, reviewed = [], set()
    for row in form_rows:
        drink = drink_by_key.get(match_key(row.get("drink_name", "")))
        user_id = user_id_by_reviewer.get(row.get("reviewer", "").strip().lower())
        try:
            rating = int(float(row.get("rating", "")))
        except ValueError:
            rating = 0
        if not drink or not user_id or not 1 <= rating <= 5:
            note(f"google_form_reviews.csv: skipped row {row}")
            continue
        if (user_id, drink["drink_id"]) in reviewed or drink["created_by"] == user_id:
            continue
        reviewed.add((user_id, drink["drink_id"]))
        review_rows.append({"user_id": user_id, "drink_id": drink["drink_id"], "rating": rating,
                            "comment": one_line(row.get("comment"))[:500] or None,
                            "source_id": SOURCE_ID["Google Form"], "date_created": parse_form_time(row.get("timestamp", ""))})
    for user in user_rows:
        options = [d for d in drink_rows if d["created_by"] != user["user_id"]
                   and (user["user_id"], d["drink_id"]) not in reviewed]
        for drink in rng.sample(options, min(len(options), rng.randint(2, 8))):
            rating = rng.choices([1, 2, 3, 4, 5], weights=[5, 10, 20, 35, 30])[0]
            comment = None
            if rng.random() > 0.2:
                comment = rng.choice(COMMENTS[rating]).format(flavor=drink["flavor_profile"].lower(), name=drink["name"])
            reviewed.add((user["user_id"], drink["drink_id"]))
            review_rows.append({"user_id": user["user_id"], "drink_id": drink["drink_id"], "rating": rating,
                                "comment": comment, "source_id": SOURCE_ID["Synthetic"], "date_created": recent_time()})
    review_rows.sort(key=lambda r: r["date_created"])
    for review_id, row in enumerate(review_rows, 1):
        row["review_id"] = review_id

    # 7. Favorites and inventory (synthetic).
    favorite_rows = []
    for user in user_rows:
        for drink in rng.sample(drink_rows, min(len(drink_rows), rng.randint(3, 8))):
            favorite_rows.append({"user_id": user["user_id"], "drink_id": drink["drink_id"], "date_saved": recent_time()})

    usage = Counter(r["ingredient_id"] for r in recipe_rows if not r["is_optional"])
    by_id = {row["ingredient_id"]: row for row in ingredient_rows}
    popular = [i for i, _ in usage.most_common()]
    popular_soft = [i for i in popular if not by_id[i]["is_alcoholic"]]

    def stock(ingredient_id: int, generous: bool) -> float:
        base = by_id[ingredient_id]["base_unit"]
        if base == "each":
            return 12.0 if generous else float(rng.randint(1, 12))
        if base == "g":
            return 1000.0 if generous else float(rng.choice([250, 500, 1000]))
        return 1000.0 if generous else float(rng.choice([250, 500, 750, 1000]))

    shelves = {"alex": (popular_soft[:12], True), "jordan": (popular[:15], True), "sam": (popular_soft[:6], True)}
    inventory_rows = []
    for user in user_rows:
        if user["username"] in shelves:
            picks, generous = shelves[user["username"]]
        else:
            pool = popular[:60]
            picks, generous = rng.sample(pool, min(len(pool), rng.randint(5, 15))), False
        for ingredient_id in picks:
            inventory_rows.append({"user_id": user["user_id"], "ingredient_id": ingredient_id,
                                   "quantity": stock(ingredient_id, generous), "updated_at": recent_time(60)})

    # 8. Write the CSVs, numbered in load order.
    source_rows = [{"source_id": sid, "name": name, "source_type": kind, "url": url,
                    "retrieved_at": RUN_TIME if kind in ("api", "website") else None} for sid, name, kind, url in SOURCES]
    counts = {
        "01_Sources.csv": write("01_Sources.csv", source_rows, ["source_id", "name", "source_type", "url", "retrieved_at"]),
        "02_Users.csv": write("02_Users.csv", user_rows,
                              ["user_id", "username", "email", "password_hash", "date_created", "source_id"]),
        "03_Ingredients.csv": write("03_Ingredients.csv", ingredient_rows,
                                    ["ingredient_id", "name", "ingredient_type", "is_alcoholic", "base_unit"]),
        "04_IngredientAliases.csv": write("04_IngredientAliases.csv", list(alias_rows.values()), ["alias", "ingredient_id"]),
        "05_Drinks.csv": write("05_Drinks.csv", drink_rows,
                               ["drink_id", "name", "category", "flavor_profile", "make_difficulty", "is_alcoholic",
                                "glass", "instructions", "source_id", "created_by", "date_added"], ("created_by",)),
        "06_Recipes.csv": write("06_Recipes.csv", recipe_rows,
                                ["drink_id", "ingredient_id", "quantity", "display_measure", "is_optional"]),
        "07_IngredientNutrition.csv": write("07_IngredientNutrition.csv", list(nutrition.values()),
                                            ["ingredient_id", "product_barcode", "product_name", "kcal_per_100",
                                             "sugar_g_per_100", "carbs_g_per_100", "source_id", "retrieved_at"]),
        "08_IngredientPrices.csv": write("08_IngredientPrices.csv", price_rows,
                                         ["price_id", "ingredient_id", "source_id", "store_name", "package_price",
                                          "package_amount", "currency", "recorded_at"]),
        "09_Reviews.csv": write("09_Reviews.csv", review_rows,
                                ["review_id", "user_id", "drink_id", "rating", "comment", "source_id", "date_created"]),
        "10_Favorites.csv": write("10_Favorites.csv", favorite_rows, ["user_id", "drink_id", "date_saved"]),
        "11_UserInventory.csv": write("11_UserInventory.csv", inventory_rows,
                                      ["user_id", "ingredient_id", "quantity", "updated_at"]),
    }

    # 9. Report.
    by_source = Counter(d["source"] for d in drinks.values())
    priced = {r["ingredient_id"] for r in price_rows}
    used = set(usage)
    lines = [f"Mock-Tastic ETL report - {RUN_TIME}", "", "Rows written (load in this order):"]
    lines += [f"  {name:28} {count:6}" for name, count in counts.items()]
    lines += ["", "Drinks by source:"] + [f"  {s:20} {n}" for s, n in by_source.most_common()]
    lines += [f"  mocktails: {sum(1 for d in drink_rows if not d['is_alcoholic'])}",
              f"  user-created (created_by set): {sum(1 for d in drink_rows if d['created_by'])}"]
    lines += ["", f"Same drink in two sources (kept the first): {len(duplicates)}"]
    lines += [f"  {name}: kept {kept}, dropped {dropped}" for name, kept, dropped in duplicates[:40]]
    lines += ["", f"Recipe lines with no amount: {sum(1 for r in recipe_rows if r['quantity'] is None)}",
              f"Garnish lines with no amount, set to 1 item / 1 g / 1 ml: {garnish_filled}",
              f"Recipe lines where g and ml were treated as equal: {approximated}",
              f"Recipe lines whose unit did not fit the ingredient (amount left empty): {len(mismatched_units)}"]
    lines += [f"  {m}" for m in mismatched_units[:40]]
    lines += ["", f"Ingredients used in recipes with NO price: {len(used - priced)}"]
    lines += ["  " + ", ".join(sorted(by_id[i]["name"] for i in used - priced))]
    lines += ["", f"Ingredients with NO nutrition: {len(used - set(nutrition))}"]
    lines += ["  " + ", ".join(sorted(by_id[i]["name"] for i in used - set(nutrition)))]
    lines += ["", "Ingredients classified as alcoholic (check these):"]
    lines += ["  " + ", ".join(r["name"] for r in ingredient_rows if r["is_alcoholic"])]
    lines += ["", "Notes:"] + [f"  {m}" for m in report]
    (CSV_DIR / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("Transform: wrote these files to etl/data/csv_for_mysql/:")
    for name, count in counts.items():
        print(f"  {name:28} {count:6} rows")
    print(f"  report.txt  ({len(report)} notes, {len(duplicates)} cross-source duplicates)")


if __name__ == "__main__":
    main()
