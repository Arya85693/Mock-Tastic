# Mock-Tastic website

The Next.js front end for the CS3200 project. It reads and writes the `mocktastic` MySQL database: browsing, recipes, reviews, favorites, inventory and accounts all go through MySQL.

## Set up

You need Node.js 20+, and the database loaded with `sql/01` to `sql/06` (see [../sql/README.md](../sql/README.md)).

1. Install the packages:
   ```bash
   cd website
   npm install
   ```
2. Create `website/.env.local` (copy `.env.example`) and fill in your MySQL login:
   ```
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=your MySQL password
   DB_NAME=mocktastic
   SESSION_SECRET=any long random text
   ```
   `.env.local` is ignored by git. Never commit it or put the password anywhere else.
3. Write the SQL in [lib/sql.ts](lib/sql.ts) (see below).
4. Start the site and open http://localhost:3000:
   ```bash
   npm run dev
   ```
   The site picks up changes to `.env.local` by itself.

Sample logins from the data pipeline: `alex`, `jordan`, `sam` (and the other generated users), all with the password `password`.

## Where the SQL is

Every statement the site runs is in **[lib/sql.ts](lib/sql.ts)**, one entry per action. Inputs are named placeholders (`:user_id`), and the server fills them in safely. Until an entry is written, the site says which one is missing:

- the first five (`listDrinks`, `listIngredients`, `listRecipeLines`, `listReviews`, `findUserById`) are needed for the site to load at all;
- the others are needed only by the feature that uses them, which shows "SQL.x is not written yet" when you try it.

Each page has a "SQL behind this page" box that shows the statements from `lib/sql.ts`, for the demo.

What the database does by itself, through the scripts in `sql/`:

| Feature | Done by |
|---|---|
| Drink cost | `DrinkCost` view (from `CurrentIngredientPrice`) |
| Calories and sugar | `DrinkNutrition` view |
| Rating and review count | triggers on `Reviews` |
| No reviewing your own recipe | trigger on `Reviews` (its message is shown on the page) |
| "I made this" (takes the recipe out of your inventory) | `make_drink` procedure, in a transaction |
| Deleting a recipe | cascades, plus the `DeletedDrinksLog` trigger |

Creating and editing a recipe runs inside one transaction from the website: the drink and all its ingredient lines are saved together, or nothing is.

## How it fits together

```
browser pages  ->  app/api/* routes (server)  ->  lib/server/db.ts  ->  MySQL
                                                 runs the statements in lib/sql.ts
```

| Path | What it is |
|---|---|
| `lib/sql.ts` | Every SQL statement |
| `lib/server/db.ts` | MySQL connection pool, runs a statement, transactions, readable error messages |
| `lib/server/session.ts` | Login cookie (signed with `SESSION_SECRET`) |
| `app/api/data` | Loads everything the pages read |
| `app/api/auth` | Log in, register (passwords stored as bcrypt hashes), log out |
| `app/api/drinks`, `favorites`, `reviews`, `inventory`, `make` | One route per kind of change |
| `lib/store.tsx` | What the pages use: loads from `/api/data`, sends changes, reloads |
| `lib/queries.ts` | Arranges the loaded rows for the pages (no SQL) |

The browser never talks to MySQL directly, and the database password stays on the server.
