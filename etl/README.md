# Mock-Tastic ETL

Python scripts that collect the project's data from its sources and turn it into one clean CSV per database table. Loading the CSVs into MySQL is covered in [section 5](#5-load-the-csvs-into-mysql).

```
APIs and websites ──fetch_*.py──► data/raw_downloads/ ──build_mysql_csvs.py──► data/csv_for_mysql/*.csv ──load──► MySQL
                                  data/hand_edited/   ──┘   (hand-made CSVs)
```

### What's in this folder

```
etl/
├── README.md                          ← this file
├── .env                               ← API KEYS (never committed)
├── .env.example                       ← blank template of .env (committed, so keep it blank)
├── requirements.txt                   ← Python packages to install
│
├── run_pipeline.py                    ← runs every step below in order
├── fetch_iba_cocktails.py             ← step 1: reads the official IBA cocktail list (website)
├── fetch_api_ninjas_cocktails.py      ← step 2: calls API Ninjas for more cocktail recipes
├── fetch_random_users.py              ← step 3: gets sample users from randomuser.me
├── fetch_openfoodfacts_nutrition.py   ← step 5: finds nutrition facts per ingredient
├── fetch_openprices_prices.py         ← step 6: finds crowd-sourced store prices per barcode
├── fetch_kroger_prices.py             ← step 7: finds Kroger store prices per ingredient
├── build_mysql_csvs.py                ← steps 4 + 8: cleans and combines everything into one CSV per table
│
├── helpers/                           ← code shared by the scripts above (not run directly)
│   ├── settings.py                    ← folder paths, API key loading, list of data sources
│   ├── http_cache.py                  ← downloads a URL once and saves the answer
│   ├── utils.py                       ← name matching, title case, dates, JSON files
│   ├── parse_measurements.py          ← "1 1/2 oz gin" → gin, 45 ml
│   ├── clean_ingredients.py           ← name cleanup, merging spellings, alcoholic or not, ingredient type
│   ├── classify_drinks.py             ← category, flavor profile and difficulty rules
│   └── kroger_products.py             ← reads Kroger package sizes ("32 fl oz") and prices
│
└── data/
    ├── raw_downloads/                 ← API answers and web pages exactly as downloaded (not committed)
    ├── hand_edited/                   ← CSVs written or corrected by hand (committed)
    └── csv_for_mysql/                 ← finished CSVs, one per table, + report.txt (committed)
```

---

## 1. One-time setup

Install the packages once, straight onto your laptop's Python (3.11 or newer). From a terminal in this `etl` folder:

```bash
pip install -r requirements.txt
```

If `pip` is not found, use `python -m pip install -r requirements.txt` instead.

## 2. Where the API keys go

All keys go in **`etl/.env`**. Each line reads `NAME=value`, with no quotes or spaces. `.env` is in `.gitignore`, so it never gets committed. The scripts read it through `helpers/settings.py`, so you never edit a `.py` file to change a key.

| Line | Setting | Needed for | Where to get it |
|---|---|---|---|
| 5 | `API_NINJAS_KEY` | Cocktail recipes (step 2) | Your account page at api-ninjas.com. *Already set up.* |
| 15 | `KROGER_CLIENT_ID` | Grocery prices (step 7) | developer.kroger.com (steps below) |
| 16 | `KROGER_CLIENT_SECRET` | Grocery prices (step 7) | Same Kroger app |
| 17 | `KROGER_ZIP` | Which store's prices to use | Already `45202` (Cincinnati). Change it to use another store |
| | `CONTACT_EMAIL` | Optional. Sent only to Open Food Facts, which asks scripts to identify themselves | Your email |

- If `.env` is ever missing (for example on your partner's computer), copy `.env.example` to `.env` and fill in the values.
- **Never put a key in `.env.example`.** That file *is* committed to GitHub, as a blank template.
- **Never put a key in the website code.** If a key leaks, delete it on that service's dashboard and make a new one.

IBA, Open Food Facts, USDA FoodData Central, Open Prices and randomuser.me need no key.

### Getting the Kroger keys (free, about 10 minutes)

1. Go to **developer.kroger.com** and create a free account.
2. Open **My Apps → Create App** (sometimes called *Register App*). Give it any name, for example "Mock-Tastic". Choose the **Production** environment, not Certification.
3. Under the APIs, tick **Products** (public) and **Locations** (public). Leave the cart and identity APIs off. For the redirect URL, any address works, for example `http://localhost:3000/callback`, because this script never uses it.
4. Save. The app page shows a **Client ID** and a **Client Secret**.
5. Paste them into `etl/.env` after `KROGER_CLIENT_ID=` (line 15) and `KROGER_CLIENT_SECRET=` (line 16).
6. Test it on a few ingredients first: `python build_mysql_csvs.py` (if you haven't run it yet), then `python fetch_kroger_prices.py --limit 5`. It should print a store name and "auto-picked N of 5".

How the script uses them: it trades the ID and secret for a 30-minute access token (OAuth 2 "client credentials", scope `product.compact`). Then it finds one store near `KROGER_ZIP` and searches that store's products for each ingredient. Kroger only returns prices for a specific store. Kroger runs no stores in Massachusetts, so the default ZIP is in Cincinnati. Any ZIP near a Kroger-family store (Kroger, Ralphs, Fred Meyer, King Soopers, Harris Teeter, Smith's, Fry's and others) works. The limit is 10,000 product calls a day, and the script needs about one per ingredient.

## 3. Run it

```bash
python run_pipeline.py                    # everything
python run_pipeline.py --skip-nutrition   # skip Open Food Facts, USDA, Open Prices and Kroger (fast, for testing)
```

Or run the steps one at a time:

| Step | Command | Calls | Time on first run | Writes |
|---|---|---|---|---|
| 1 | `python fetch_iba_cocktails.py` | iba-world.com (about 108 pages, 1 per second) | ~2 min | `data/raw_downloads/iba_cocktails.json` |
| 2 | `python fetch_api_ninjas_cocktails.py` | API Ninjas (about 220 searches) | ~2 min | `data/raw_downloads/api_ninjas_cocktails.json` |
| 3 | `python fetch_random_users.py` | randomuser.me (1 call) | seconds | `data/raw_downloads/randomuser.json` |
| 4 | `python build_mysql_csvs.py` | nothing | seconds | `data/csv_for_mysql/*.csv` (first pass, so the ingredient list exists) |
| 5 | `python fetch_openfoodfacts_nutrition.py` | Open Food Facts (1 search per non-alcoholic ingredient, 10 per minute) | ~10-15 min | `data/raw_downloads/off/`, `data/hand_edited/ingredient_barcodes.csv`, `data/hand_edited/openfoodfacts_candidates.csv` |
| 6 | `python fetch_usda_nutrition.py` | USDA FoodData Central (2 bulk CSV downloads, about 9 MB, no key) | ~1 min | `data/raw_downloads/usda/` |
| 7 | `python fetch_openprices_prices.py` | Open Prices (1 per chosen barcode) | ~1 min | `data/raw_downloads/prices/` |
| 8 | `python fetch_kroger_prices.py` | Kroger (1 login, 1 store lookup, 1 search per ingredient) | ~1-2 min | `data/raw_downloads/kroger/`, `data/hand_edited/kroger_products.csv`, `data/hand_edited/kroger_candidates.csv` |
| 9 | `python build_mysql_csvs.py` | nothing | seconds | final `data/csv_for_mysql/*.csv` + `data/csv_for_mysql/report.txt` |

`run_pipeline.py` skips step 2 when there's no `API_NINJAS_KEY`, and step 8 when there are no Kroger keys, so it runs before every key is set up.

**Every API answer is saved in `data/raw_downloads/`.** Running a script again reads the saved copy, so a re-run costs no API calls and gives the same data. To fetch something fresh, delete its file in `data/raw_downloads/`.

The IBA step has already been run once, so `data/raw_downloads/iba/` and `data/raw_downloads/iba_cocktails.json` exist.

---

## 4. What to check and edit by hand (`data/hand_edited/`)

| File | What it is | What to do |
|---|---|---|
| `curated_mocktails.csv` | Hand-curated mocktails: the 8 sample mocktails from the website plus 9 well-known ones | **Check every recipe** and add more. `ingredients` is a `;`-separated list like `1 oz lime juice; 4 oz soda water; 1 lime wedge (garnish)`. Put a username in `created_by_username` to make it a user-created recipe (needed to demo the self-review trigger) |
| `ingredient_barcodes.csv` | Which Open Food Facts product represents each ingredient. Created by step 5 | Look through the `auto` picks. If one is wrong, pick a better barcode from `openfoodfacts_candidates.csv` (or search world.openfoodfacts.org), paste it in, and set `chosen_by` to `manual`. Set `skip` for ingredients that should have no nutrition |
| `openfoodfacts_candidates.csv` | The top 5 Open Food Facts matches per ingredient | Read-only reference for the file above |
| `kroger_products.csv` | Which Kroger product prices each ingredient. Created by step 7 | Same idea: check the `auto` picks (description and size). To fix one, copy a `product_id` from `kroger_candidates.csv`, paste it in, and set `chosen_by` to `manual`. Set `skip` for ingredients Kroger doesn't sell (usually spirits) |
| `kroger_candidates.csv` | The top 5 Kroger matches per ingredient, with size and price | Read-only reference for the file above |
| `usda_foods.csv` | Which USDA FoodData Central food gives the nutrition for each ingredient Open Food Facts doesn't cover (or covers without a sugar value) | `match` is `same` when USDA has that food, `generic` when it is the closest USDA entry for that kind of drink (all liqueurs use USDA "Liqueur", vermouths use "Wine, dessert, sweet/dry", bitters use 90-proof spirits). The `note` says why. To change one, look up a better `fdc_id` at fdc.nal.usda.gov |
| `nutrition_by_hand.csv` | Nutrition entered by hand; overrides both sources | Only water and soda water (0 calories). Add a row only with a value you can source |
| `prices_by_hand.csv` | Prices collected by hand from store websites | Mainly for **spirits and liqueurs**, which Kroger and Open Prices rarely list. One row per price: `ingredient_name, store_name, package_price, package_amount, package_unit, currency, recorded_at, url`. Example: `Gin,Total Wine,21.99,750,ml,USD,2026-12-05,https://...`. Units can be `ml, l, oz, fl oz, g, kg, lb, each` |
| `google_form_reviews.csv` | Export of the Google Form | Columns: `timestamp, reviewer, drink_name, rating, comment`. Each reviewer becomes a user. Drink names must match a drink (case and accents don't matter) |
| `ingredient_aliases.csv` | Extra name merges, e.g. `fresh mint leaves,mint` | Add a row whenever `report.txt` shows two names that are really one ingredient |

After editing anything in `data/hand_edited/`, run `python build_mysql_csvs.py` again.

**Check `data/csv_for_mysql/report.txt` after every run.** It lists:
- row counts per table
- drinks found in two sources, and which copy was kept
- recipe lines with no amount
- ingredients with no price or nutrition (the to-do list for `prices_by_hand.csv`)
- which ingredients were classified as alcoholic

---

## 5. Load the CSVs into MySQL

The CSVs in `data/csv_for_mysql/` match the tables in `docs/planning/MYSQL-SPEC.md`: same table names, same column names. Create the tables first with `sql/01_schema.sql`.

**Load them in file-number order** (parents before children):

```
01_Sources  02_Users  03_Ingredients  04_IngredientAliases  05_Drinks  06_Recipes
07_IngredientNutrition  08_IngredientPrices  09_Reviews  10_Favorites  11_UserInventory
```

`PriceHistory` and `DeletedDrinksLog` have no CSV, because the triggers fill them.

There are two ways to load:

**Option A: MySQL Workbench Table Data Import Wizard.** Right-click the table → *Table Data Import Wizard* → choose the CSV → *Use existing table* → check the column mapping → *Next*. One table at a time, in the order above.

**Option B: `LOAD DATA LOCAL INFILE` statements in `sql/06_load_data.sql`.** Facts about the files:
- encoding **UTF-8**, fields separated by **commas**, text wrapped in **double quotes** only when needed (quotes inside text are doubled), lines end with **`\n`**, **one header line** to skip
- **NULL is written as `\N`**
- booleans are `0` / `1`. Dates are `YYYY-MM-DD HH:MM:SS`
- every row already has its id, so foreign keys line up

The CSVs leave out columns the database works out itself: `Drinks.avg_rating` / `review_count` (the triggers) and `IngredientPrices.price_per_unit` (the generated column).

If you choose Option A and the wizard rejects `\N` values: change `NULL = r"\N"` in `helpers/settings.py` to `NULL = ""`, run `build_mysql_csvs.py` again, and re-import. Check afterwards that empty cells became NULL, not empty text.

---

## 6. How the data is cleaned

Describe these rules in the "data acquisition methodology" part of the overview PDF.

| Problem | Rule | Code |
|---|---|---|
| Measures written as text ("1 1/2 oz", "2 dashes", "juice of 1/2 lemon", "top up") | Converted to ml / g / each. 1 oz = 30 ml, dash = 1 ml, tsp = 5 ml, "top up" = 90 ml, juice of 1 lime = 30 ml | `helpers/parse_measurements.py` |
| API Ninjas' short units ("2 ds bitters", "1 bsp syrup", "8 lf mint", "1 twst orange peel") | Read as units, not as part of the name: ds = dash, bsp = bar spoon, T = tablespoon, t = teaspoon, c = cup, dr = drop, pn = pinch, spl = splash, rinse = 2 ml, pt / q = part; lf, sli, spg, twst, wdg = leaf, slice, sprig, twist, wedge. Also "1+1/4", ".5", footnotes like "gin[1]" and ratios like "2:1" | `helpers/parse_measurements.py` |
| Tiny amounts counted per item ("few drops of egg white") | Kept at 0.01 item at least, so the `quantity > 0` CHECK holds | `build_mysql_csvs.py` |
| Leaves measured by volume ("1 1/2 c basil", "2 oz mint") | Loose leaves taken as about 0.1 g per ml (not 1 g like a liquid) before turning grams into leaves, so a cup of basil is about 50 leaves, not 480 | `LEAFY_HERBS` in `build_mysql_csvs.py` |
| Same ingredient spelled many ways ("Fresh Lime Juice", "freshly squeezed lime juice") | Descriptive words removed, then alias list. All raw spellings saved in `04_IngredientAliases.csv` | `helpers/clean_ingredients.py` |
| Same drink in two sources | Matched by name, ignoring case, accents and punctuation. Priority: IBA > curated > API Ninjas | `build_mysql_csvs.py` |
| Alcoholic or not | Keyword list (spirit, liqueur and wine words), with exceptions like ginger beer and maraschino cherry. A drink is alcoholic if any ingredient is | `helpers/clean_ingredients.py` |
| Category | IBA's official category for IBA drinks; "Mocktail" for non-alcoholic; otherwise a style rule (Sparkling, Creamy, Frozen, Highball, Sour, Shooter, Spirit-forward) | `helpers/classify_drinks.py` |
| Flavor profile | Each ingredient votes for a flavor (citrus → Sour, bitters → Bitter …), and pours of 15 ml or more count double | `helpers/classify_drinks.py` |
| Difficulty | Number of required ingredients, plus points for techniques (muddle, blend, egg white, layering, flaming). Easy ≤ 4, Medium 5-6, Hard ≥ 7 | `helpers/classify_drinks.py` |
| Garnishes | Lines with "garnish" or "optional", plus IBA's garnish section, are marked `is_optional = 1` | `helpers/parse_measurements.py`, `build_mysql_csvs.py` |
| Garnishes with no amount ("garnish with a cherry", "half salt rim") | Given a default amount so they can be priced: 1 item, or 1 g (a pinch) / 1 ml (a dash) for garnishes counted by weight or volume. The original wording stays in `display_measure` | `GARNISH_DEFAULT` in `build_mysql_csvs.py` |
| Aliases that differ only by accent or case ("cachaça" / "cachaca") | Only one is written, because MySQL's default collation (`utf8mb4_0900_ai_ci`) treats them as the same key | `alias_key()` in `build_mysql_csvs.py` |
| Matching a store product to an ingredient (Open Food Facts, Kroger) | Every word of the ingredient name must appear in the product name, few extra words, and the product must have the needed data (calories, or a price and size). Otherwise no auto-pick, and a person chooses from the candidates file | `fetch_openfoodfacts_nutrition.py`, `fetch_kroger_prices.py` |
| Wedges, slices and peels, which no store sells on their own | Priced from the whole fruit's Kroger price: one lime, lemon or orange = 8 wedges or slices, or about 4 peel twists. Egg white and yolk use the price of one egg. Each such row says so in the `note` column of `kroger_products.csv` | `data/hand_edited/kroger_products.csv` |
| Package sizes ("32 fl oz", "1 gal", "6 ct / 12 fl oz", "24 bottles / 16.9 fl oz") | Converted to the ingredient's base unit. On Kroger, "fl oz" is volume (29.57 ml) and plain "oz" is weight (28.35 g) | `helpers/kroger_products.py` |
| Which price to keep | Regular shelf price, not a temporary sale price. Open Prices: the 5 most recent USD prices per product | `build_mysql_csvs.py` |
| Nutrition and prices for counted items (cherries, lime wedges) | Approximate item weights turn "per 100 g" into "per 100 items" | `EACH_WEIGHT_G` in `helpers/clean_ingredients.py` |
| Grams vs millilitres | For liquids, 1 g is treated as about 1 ml (the report counts how often) | `build_mysql_csvs.py` |
| Users and passwords | 3 demo accounts (`alex`, `jordan`, `sam`) + 60 from randomuser.me + Google Form reviewers. Every password is `DEMO_PASSWORD` from `.env`, stored only as a bcrypt hash | `build_mysql_csvs.py` |
| Synthetic reviews, favorites, inventory | Random with a fixed seed: the same rows every run (only the dates move with the run date). Each user reviews 2-8 drinks, favorites 3-8 and stocks 5-15 common ingredients. No one reviews their own recipe. One review per user per drink | `build_mysql_csvs.py` |

---

## 7. Files

See the folder map at the top of this file. Every script starts with a comment explaining what it reads, what it writes and how to run it.
