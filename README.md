# Mock-Tastic

**CS3200 Introduction to Databases — group project**

**Status: proposal reviewed by the TA; plan updated to address the feedback.** No application code, schema, or ETL scripts exist yet. The design below is the current plan and can still change. The full reasoning and example SQL for every change are in [TA-Feedback-Changes.md](TA-Feedback-Changes.md).

| | |
|---|---|
| Course | CS3200 Introduction to Databases |
| Members | Aryamaan Roy Choudhury, Rishab Madhugiri |
| Project name | Mock-Tastic — Cocktail and Mocktail Discovery and Recipe Management System |

## What the app is

A web app for discovering, creating, organizing, and reviewing cocktail and mocktail recipes. It holds drinks, ingredients, preparation steps, ratings, and estimated costs in one place. It includes nonalcoholic drinks so the app works for people under the legal drinking age.

Users can find drinks by preference, by the ingredients they already have, and by budget, instead of jumping between recipe sites.

## Stack

- **App:** Next.js and TypeScript (API routes / server actions; the browser never queries the database directly)
- **Database:** **MySQL 8 (InnoDB)**, accessed through `mysql2` with a connection pool and parameterized queries only
- **Data load:** Python ETL pipeline using Pandas

Supabase/PostgreSQL, which the proposal left as an option, is **not** being used.

## TA feedback and how we address it

| TA feedback | Our change |
|---|---|
| Use more complex queries: **triggers** and **transactions** | 4 triggers, 3 transactional workflows (2 as stored procedures), views, and window functions |
| The main challenge is **connecting the database to the UI** | Every page mapped to its queries, a dedicated data-access layer, and handling of MySQL↔TypeScript type differences |
| **Expand data sources** beyond TheCocktailDB (e.g., for reviews) | 4 more sources, each tracked in a `Sources` table |
| **Store ingredient pricing** in the database for cost estimates | `IngredientPrices` table, `CurrentIngredientPrice` view, normalized recipe units |

Age handling stays simple: drinks are labeled alcoholic or non-alcoholic and users filter with a dropdown, relying on what the user says. The TA said this is acceptable.

## Database design

### Tables

**Core (from the proposal):**

| Table | Purpose / key additions |
|---|---|
| `Users` | Accounts |
| `Drinks` | `is_alcoholic`, `created_by` (null for imported drinks), `source_id`, `avg_rating` and `review_count` (maintained by triggers) |
| `Ingredients` | Canonical ingredient list |
| `Recipes` | Drink↔ingredient junction: `quantity`, `unit` (ml / g / each), `is_optional` (garnishes), `display_measure` (original text, e.g. "1 1/2 oz") |
| `Reviews` | Rating 1–5 (CHECK), one review per user per drink (UNIQUE), `source_id` |
| `Favorites` | User↔drink junction |
| `UserInventory` | Ingredients a user has, with `quantity` and `unit` |

**New (from the TA feedback):**

| Table | Purpose |
|---|---|
| `Sources` | Where each row came from (API, CSV, manual, synthetic, user) |
| `IngredientAliases` | Maps messy raw names ("fresh lime juice", "Lime Juice") to one ingredient |
| `IngredientPrices` | Package price and size per ingredient, with a computed price per unit |
| `PriceHistory` | Price changes, filled by a trigger |
| `DeletedDrinksLog` | Deleted user-created recipes, filled by a trigger |

**View:** `CurrentIngredientPrice`, which picks the latest price per ingredient using `ROW_NUMBER()`.

All tables use InnoDB, `utf8mb4` (for names like "Piña Colada"), and primary and foreign keys throughout.

### Triggers

1. **Rating sync:** after a review is inserted, updated, or deleted, recompute `Drinks.avg_rating` and `review_count`.
2. **No self-reviews:** before a review is inserted, reject it with `SIGNAL` if the reviewer created the drink.
3. **Price history:** after a price is updated, log the old and new price in `PriceHistory`.
4. **Deleted recipe log:** before a user-created drink is deleted, archive it in `DeletedDrinksLog`.

### Transactions

1. **Create or edit a recipe:** the drink row and all its ingredient rows are saved together or not at all.
2. **`make_drink` stored procedure:** locks the user's inventory rows (`SELECT ... FOR UPDATE`), checks every required ingredient, deducts the quantities, and rolls back if anything is short.
3. **Merge duplicate ingredients:** repoints every reference to the surviving ingredient, then deletes the duplicate, all in one transaction.

### Key queries

- **What can I make?** Drinks where the user is missing 0 required ingredients.
- **Almost there:** drinks missing only 1–2 ingredients, listing which ones are missing.
- **Budget search:** estimated cost per drink from stored prices, filtered by a cost limit.
- Cheapest mocktail alternative to each cocktail in the same category.
- Top-rated drinks per category (window functions).
- Per-ingredient cost breakdown for a drink.
- Ingredients that would unlock the most new drinks for a user.
- Drink cost trend over time (from `PriceHistory`).
- Full CRUD on recipes, reviews, inventory, and favorites.

## Data sources and ETL

| Source | Provides |
|---|---|
| TheCocktailDB API | Main cocktail recipes, ingredients, images |
| Second recipe dataset (e.g., a Kaggle cocktail CSV; check its license) | More recipes, plus overlap with TheCocktailDB that we have to resolve |
| Hand-curated mocktail CSV | Non-alcoholic recipes |
| Ingredient price CSV (collected from store websites, or a grocery API) | Ingredient prices |
| Open Food Facts API (optional) | Sugar and calories for mixers and juices |
| Reviews: synthetic (Python `Faker`) and/or real reviews from classmates via a Google Form | Ratings and review text |

**Pipeline:** extract each source into its own DataFrame. Then clean it: normalize names through the alias map, convert free-text measures to quantity plus unit, and mark garnishes as optional. Dedupe drinks across sources. Load in foreign-key order with one transaction per source. Finally, report row counts and any ingredients that have no price.

## App pages

| Page | Database work |
|---|---|
| Browse / filter | Filters on category, alcoholic or not, ingredient, difficulty; sort by rating |
| Drink detail | Joins of drink, recipe, ingredients, cost breakdown, reviews |
| What can I make? | Missing-ingredient queries |
| Budget search | Cost-limit query |
| My inventory | CRUD on `UserInventory` |
| Create / edit recipe | Transaction 1 |
| "I made this" | `make_drink` stored procedure |
| Reviews | CRUD; triggers 1 and 2 fire, and the UI shows the trigger's error message |
| Favorites | Add / remove |
| Admin / data (optional) | Source counts, price history, deleted-recipe log (to show the triggers working in the demo) |

TypeScript has one interface per table. Note: `mysql2` returns `DECIMAL` as a string and `BOOLEAN` as `0`/`1`. Store times in UTC.

## Planned repository layout

```
schema.sql          tables, constraints, views
triggers.sql        all triggers
procedures.sql      stored procedures (transactions)
etl/                Python ETL scripts and source CSVs
app/                Next.js app
lib/db.ts           mysql2 connection pool
lib/queries/        SQL grouped by feature
```

## Next steps

1. Finalize the schema and write `schema.sql`, with an updated ER diagram.
2. Build the ETL in this order: TheCocktailDB → mocktail CSV → prices → second recipe source → reviews.
3. Write the triggers and stored procedures and test them in MySQL Workbench.
4. Build `lib/db.ts` and the query files, then the pages.
5. Prepare demo scripts showing each trigger firing and a transaction rolling back.

## Repository right now

Planning documents only: this README, [TA-Feedback-Changes.md](TA-Feedback-Changes.md), the TA feedback, and the proposal PDF.
