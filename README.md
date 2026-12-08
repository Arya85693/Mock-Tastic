# Mock-Tastic

**Cocktail and mocktail discovery and recipe management.** CS3200 Introduction to Databases group project by Aryamaan Roy Choudhury and Rishab Madhugiri.

Find drinks by what's in your cabinet, your budget and your diet. Save favorites, review recipes, and share your own. Every drink has a non-alcoholic alternative close by. Built on a MySQL database filled from several real data sources.

---

## What's where

```
mock-tastic/
├── website/   Next.js + TypeScript app: the pages people use
├── etl/       Python data pipeline: collects drinks, users, nutrition and prices, outputs one CSV per table
├── sql/       MySQL scripts: tables, functions, views, triggers, procedures, data load, tests, queries
└── docs/      Proposal, TA feedback and planning guides (local only, not committed)
```

| Folder | Read first | In one sentence |
|---|---|---|
| [website/](website/) | [website/README.md](website/README.md) | The app: browse, filter, recipes, reviews, favorites, inventory, "what can I make", compare |
| [etl/](etl/) | [etl/README.md](etl/README.md) | `fetch_*.py` download from each source, then `build_mysql_csvs.py` cleans and combines everything into `etl/data/csv_for_mysql/` |
| [sql/](sql/) | [sql/README.md](sql/README.md) | The numbered scripts that build and fill the `mocktastic` database, run in order 01 → 07, plus the graded queries and the backup |

## Data sources

| Source | Gives us | Script |
|---|---|---|
| International Bartenders Association (iba-world.com) | 102 official cocktails with categories | `etl/fetch_iba_cocktails.py` |
| API Ninjas Cocktail API | More cocktail recipes | `etl/fetch_api_ninjas_cocktails.py` |
| Hand-curated CSV | Mocktails | `etl/data/hand_edited/curated_mocktails.csv` |
| Open Food Facts API | Nutrition (calories, sugar) for mixers | `etl/fetch_openfoodfacts_nutrition.py` |
| USDA FoodData Central (bulk download) | Generic nutrition for spirits, liqueurs, wine, juices, syrups and fruit | `etl/fetch_usda_nutrition.py` |
| Nutrition entered by hand | Water and soda water (0 calories) | `etl/data/hand_edited/nutrition_by_hand.csv` |
| Kroger Products API | US grocery prices (juices, syrups, sodas, fruit) | `etl/fetch_kroger_prices.py` |
| Open Prices API (Open Food Facts) | Crowd-sourced store prices by barcode | `etl/fetch_openprices_prices.py` |
| Prices collected by hand | Spirits and anything the price APIs miss | `etl/data/hand_edited/prices_by_hand.csv` |
| randomuser.me API | Sample users | `etl/fetch_random_users.py` |
| Google Form | Real reviews from classmates | `etl/data/hand_edited/google_form_reviews.csv` |
| Synthetic (fixed random seed) | Extra reviews, favorites and inventory | `etl/build_mysql_csvs.py` |

## How to run

**1. Data pipeline** (needs Python 3.11+, plus the API Ninjas key and Kroger keys in `etl/.env`; see [etl/README.md](etl/README.md))

```bash
cd etl
pip install -r requirements.txt
python run_pipeline.py
```

**2. Database** (needs MySQL 8): run `sql/01_schema.sql` to `sql/07_tests.sql` in order in MySQL Workbench. See [sql/README.md](sql/README.md).

**3. Website** (needs Node.js 20+ and the loaded database)

```bash
cd website
npm install
cp .env.example .env.local   # then put your MySQL password in .env.local
npm run dev
```

Then open http://localhost:3000. The site reads and writes the MySQL database. Every SQL statement it runs is in [website/lib/sql.ts](website/lib/sql.ts). Sample logins: `alex`, `jordan`, `sam`, all with password `password`. See [website/README.md](website/README.md).

## Stack

Next.js and TypeScript · MySQL 8 (InnoDB) · Python (requests, pandas, BeautifulSoup)
