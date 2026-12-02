# Mock-Tastic: Changes Based on TA Feedback

**Database: MySQL 8 (InnoDB).** Supabase/PostgreSQL is dropped. All SQL below is MySQL syntax.

The TA asked for four things:

| # | TA feedback | What we change |
|---|---|---|
| 1 | Use more complex queries: **triggers** and **transactions** | Add 4 triggers, 3 transactional workflows (2 as stored procedures), plus views and window functions |
| 2 | The main challenge is **connecting the DB to the UI** | Map every page to its queries, add a data-access layer with `mysql2`, fix MySQL↔TypeScript type mismatches |
| 3 | **Expand data sources** beyond TheCocktailDB (e.g., reviews) | Add 4 more sources and a `Sources` table so every row records its origin |
| 4 | **Store ingredient pricing** in the DB for cost estimates | New `IngredientPrices` table, a `CurrentIngredientPrice` view, and normalized units in `Recipes` |

Age handling (alcoholic/non-alcoholic dropdown, relying on what the user says) stays as is. The TA said the professor won't be strict about it.

---

## 1. Schema changes

The original 7 tables stay. These are the additions and changes:

### New tables

```sql
-- Where each row came from (supports feedback #3)
CREATE TABLE Sources (
  source_id   INT AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(100) NOT NULL UNIQUE,   -- 'TheCocktailDB', 'Kaggle CSV', 'Manual mocktails', ...
  source_type ENUM('api','csv','manual','synthetic','user') NOT NULL,
  url         VARCHAR(255)
);

-- Map messy raw ingredient names to one canonical ingredient
-- e.g. 'fresh lime juice', 'Lime Juice', 'lime jc' -> Lime Juice
CREATE TABLE IngredientAliases (
  alias         VARCHAR(100) PRIMARY KEY,
  ingredient_id INT NOT NULL,
  FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE
);

-- Ingredient pricing (feedback #4). One row per price observation.
CREATE TABLE IngredientPrices (
  price_id       INT AUTO_INCREMENT PRIMARY KEY,
  ingredient_id  INT NOT NULL,
  source_id      INT NOT NULL,
  package_price  DECIMAL(8,2)  NOT NULL CHECK (package_price > 0),
  package_amount DECIMAL(10,2) NOT NULL CHECK (package_amount > 0), -- e.g. 750 (ml)
  base_unit      ENUM('ml','g','each') NOT NULL,
  price_per_unit DECIMAL(10,5) AS (package_price / package_amount) STORED,
  recorded_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ingredient_id) REFERENCES Ingredients(ingredient_id) ON DELETE CASCADE,
  FOREIGN KEY (source_id)     REFERENCES Sources(source_id)
);

-- Filled by a trigger whenever a price changes (see section 2)
CREATE TABLE PriceHistory (
  history_id    INT AUTO_INCREMENT PRIMARY KEY,
  price_id      INT NOT NULL,
  old_price     DECIMAL(8,2),
  new_price     DECIMAL(8,2),
  changed_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Filled by a trigger when a user-created recipe is deleted
CREATE TABLE DeletedDrinksLog (
  log_id     INT AUTO_INCREMENT PRIMARY KEY,
  drink_id   INT NOT NULL,
  name       VARCHAR(150) NOT NULL,
  created_by INT,
  deleted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### Columns to add to existing tables

| Table | New columns | Why |
|---|---|---|
| `Drinks` | `is_alcoholic BOOLEAN`, `created_by INT NULL` (FK → Users), `source_id INT` (FK → Sources), `avg_rating DECIMAL(3,2) DEFAULT 0`, `review_count INT DEFAULT 0` | `avg_rating` and `review_count` are kept up to date by triggers; `created_by` tells API drinks apart from user recipes |
| `Recipes` | `quantity DECIMAL(8,2)`, `unit ENUM('ml','g','each')`, `is_optional BOOLEAN DEFAULT FALSE`, `display_measure VARCHAR(50)` | Normalized units make cost math work; `is_optional` stops garnishes from counting as "missing"; `display_measure` keeps the original text ("1 1/2 oz") for the UI |
| `UserInventory` | `quantity DECIMAL(8,2)`, `unit ENUM('ml','g','each')` | Needed for the "make this drink" transaction |
| `Reviews` | `source_id INT` (FK → Sources), `UNIQUE (user_id, drink_id)`, `CHECK (rating BETWEEN 1 AND 5)` | Lets us track synthetic vs. real reviews; one review per user per drink |

Use `CHARACTER SET utf8mb4` on every table so names like "Piña Colada" and "Crème de Cassis" store correctly.

### View for current prices

```sql
CREATE VIEW CurrentIngredientPrice AS
SELECT ingredient_id, base_unit, price_per_unit
FROM (
  SELECT ip.*,
         ROW_NUMBER() OVER (PARTITION BY ingredient_id ORDER BY recorded_at DESC) AS rn
  FROM IngredientPrices ip
) ranked
WHERE rn = 1;
```

---

## 2. Triggers (feedback #1)

MySQL notes before writing these:
- MySQL only supports **row-level** triggers (`FOR EACH ROW`).
- A trigger **cannot modify the table that fired it** (a trigger on `Reviews` can update `Drinks` but not `Reviews`).
- Use `SIGNAL SQLSTATE '45000'` to reject a row with a custom error message, which the UI can show.
- Wrap each trigger in `DELIMITER $$ ... $$ DELIMITER ;` when running it from a SQL script.

### Trigger 1: Keep a drink's average rating and review count current

We need AFTER INSERT, AFTER UPDATE and AFTER DELETE versions. INSERT is shown:

```sql
DELIMITER $$
CREATE TRIGGER trg_reviews_after_insert
AFTER INSERT ON Reviews
FOR EACH ROW
BEGIN
  UPDATE Drinks
  SET avg_rating   = (SELECT IFNULL(AVG(rating), 0) FROM Reviews WHERE drink_id = NEW.drink_id),
      review_count = (SELECT COUNT(*)               FROM Reviews WHERE drink_id = NEW.drink_id)
  WHERE drink_id = NEW.drink_id;
END$$
DELIMITER ;
-- The DELETE version uses OLD.drink_id instead of NEW.drink_id.
```

**Why it's worth showing:** the browse page sorts by rating without recalculating `AVG()` across all reviews on every page load.

### Trigger 2: Block users from reviewing their own recipes

A CHECK constraint can't do this because it needs to look at another table.

```sql
DELIMITER $$
CREATE TRIGGER trg_reviews_before_insert
BEFORE INSERT ON Reviews
FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM Drinks
             WHERE drink_id = NEW.drink_id AND created_by = NEW.user_id) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'You cannot review your own recipe.';
  END IF;
END$$
DELIMITER ;
```

### Trigger 3: Log price changes

```sql
DELIMITER $$
CREATE TRIGGER trg_prices_after_update
AFTER UPDATE ON IngredientPrices
FOR EACH ROW
BEGIN
  IF OLD.package_price <> NEW.package_price THEN
    INSERT INTO PriceHistory (price_id, old_price, new_price)
    VALUES (NEW.price_id, OLD.package_price, NEW.package_price);
  END IF;
END$$
DELIMITER ;
```

### Trigger 4: Log deleted user recipes

```sql
DELIMITER $$
CREATE TRIGGER trg_drinks_before_delete
BEFORE DELETE ON Drinks
FOR EACH ROW
BEGIN
  IF OLD.created_by IS NOT NULL THEN
    INSERT INTO DeletedDrinksLog (drink_id, name, created_by)
    VALUES (OLD.drink_id, OLD.name, OLD.created_by);
  END IF;
END$$
DELIMITER ;
```

---

## 3. Transactions (feedback #1)

All tables must use **InnoDB** (the MySQL 8 default) or transactions won't work.

### Transaction 1: Create a user recipe (Drink + its Recipe rows together)

Without a transaction, a failure halfway through leaves a drink saved with no ingredients.

```sql
START TRANSACTION;
  INSERT INTO Drinks (name, category, is_alcoholic, instructions, created_by, source_id)
  VALUES ('Cucumber Cooler', 'Mocktail', FALSE, 'Shake and strain...', 12, 5);
  SET @new_id = LAST_INSERT_ID();

  INSERT INTO Recipes (drink_id, ingredient_id, quantity, unit, display_measure)
  VALUES (@new_id, 3, 60, 'ml', '2 oz'),
         (@new_id, 9, 15, 'ml', '1/2 oz');
COMMIT;   -- or ROLLBACK if any insert failed
```

Editing a recipe works the same way: delete the old Recipe rows, insert the new ones and update the Drink row, all inside one transaction.

### Transaction 2: "I made this drink", deducting from the user's inventory (stored procedure)

This shows row locking (`SELECT ... FOR UPDATE`) and rolling back when a business rule fails.

```sql
DELIMITER $$
CREATE PROCEDURE make_drink(IN p_user INT, IN p_drink INT)
BEGIN
  DECLARE v_short INT DEFAULT 0;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  START TRANSACTION;

  -- Lock this user's inventory rows that the recipe needs
  SELECT COUNT(*) INTO v_short
  FROM Recipes r
  LEFT JOIN UserInventory ui
         ON ui.ingredient_id = r.ingredient_id AND ui.user_id = p_user
  WHERE r.drink_id = p_drink
    AND r.is_optional = FALSE
    AND (ui.quantity IS NULL OR ui.quantity < r.quantity)
  FOR UPDATE;

  IF v_short > 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Not enough ingredients in inventory.';
  END IF;

  UPDATE UserInventory ui
  JOIN Recipes r ON r.ingredient_id = ui.ingredient_id
  SET ui.quantity = ui.quantity - r.quantity
  WHERE ui.user_id = p_user AND r.drink_id = p_drink AND r.is_optional = FALSE;

  COMMIT;
END$$
DELIMITER ;
```

### Transaction 3: Merge duplicate ingredients (admin / ETL cleanup)

When two sources produce "Lime Juice" and "Fresh Lime Juice", we merge them in one transaction: repoint `Recipes`, `UserInventory`, `IngredientPrices` and `IngredientAliases` to the surviving ID, then delete the duplicate. Either everything moves or nothing does.

### Calling transactions from Next.js (`mysql2`)

```ts
const conn = await pool.getConnection();
try {
  await conn.beginTransaction();
  const [res] = await conn.execute(
    'INSERT INTO Drinks (name, category, is_alcoholic, instructions, created_by, source_id) VALUES (?, ?, ?, ?, ?, ?)',
    [name, category, isAlcoholic, instructions, userId, USER_SOURCE_ID]
  );
  const drinkId = (res as any).insertId;
  for (const ing of ingredients) {
    await conn.execute(
      'INSERT INTO Recipes (drink_id, ingredient_id, quantity, unit, display_measure) VALUES (?, ?, ?, ?, ?)',
      [drinkId, ing.id, ing.quantity, ing.unit, ing.display]
    );
  }
  await conn.commit();
} catch (err) {
  await conn.rollback();
  throw err;
} finally {
  conn.release();
}
```

For the stored procedure: `await pool.execute('CALL make_drink(?, ?)', [userId, drinkId]);`

---

## 4. Upgrading the planned queries

The TA summary lists our three main queries. Here are stronger versions that use the new schema.

### Drinks I'm missing only 1–2 ingredients for

```sql
SELECT d.drink_id, d.name,
       COUNT(*)                     AS required_ingredients,
       SUM(ui.ingredient_id IS NULL) AS missing_count,
       GROUP_CONCAT(CASE WHEN ui.ingredient_id IS NULL THEN i.name END) AS missing
FROM Drinks d
JOIN Recipes r      ON r.drink_id = d.drink_id AND r.is_optional = FALSE
JOIN Ingredients i  ON i.ingredient_id = r.ingredient_id
LEFT JOIN UserInventory ui
       ON ui.ingredient_id = r.ingredient_id AND ui.user_id = ?
GROUP BY d.drink_id, d.name
HAVING missing_count BETWEEN 1 AND 2      -- use = 0 for "can make now"
ORDER BY missing_count, d.avg_rating DESC;
```

### Drinks within a cost limit (uses stored prices)

```sql
SELECT d.drink_id, d.name, d.is_alcoholic,
       ROUND(SUM(r.quantity * p.price_per_unit), 2) AS est_cost
FROM Drinks d
JOIN Recipes r                ON r.drink_id = d.drink_id
JOIN CurrentIngredientPrice p ON p.ingredient_id = r.ingredient_id AND p.base_unit = r.unit
GROUP BY d.drink_id, d.name, d.is_alcoholic
HAVING est_cost <= ?
ORDER BY est_cost;
```

### More queries to show range

- **Cheapest mocktail alternative to each cocktail in the same category:** a correlated subquery or `RANK() OVER (PARTITION BY category ORDER BY est_cost)`.
- **Top-rated drinks per category:** a window function over `avg_rating`.
- **Cost breakdown for one drink:** per-ingredient cost and its percentage of the total.
- **Ingredients that unlock the most new drinks for a user:** "buy this one item and you can make 5 more drinks". This is a strong showcase query.
- **Price trend:** joins `PriceHistory` to show how a drink's cost changed over time.

---

## 5. Expanding data sources (feedback #3)

Every row gets a `source_id` so we can show in the demo where each piece of data came from.

| Source | What it provides | How we load it |
|---|---|---|
| **TheCocktailDB API** (existing) | Main cocktail recipes, ingredients, images | Python `requests` → Pandas → MySQL |
| **A second recipe dataset** (e.g., a cocktail CSV from Kaggle; check its license) | More recipes; creates real duplicates we have to resolve | Pandas; match on normalized drink name, use `IngredientAliases` |
| **Hand-curated mocktail CSV** | Non-alcoholic recipes (TheCocktailDB has few) | CSV we write ourselves |
| **Ingredient price CSV** | Package price and size for each ingredient | Collected by hand from grocery/liquor store websites, or a grocery API such as Kroger's developer API (check its terms) |
| **Open Food Facts API** (optional) | Sugar/calories for mixers and juices | Enables a "low-sugar mocktail" filter |
| **Reviews** | Ratings and review text | There's no good public cocktail-review dataset, so (a) **generate synthetic users and reviews** with Python `Faker`, and/or (b) collect real ones from classmates through a Google Form exported to CSV. Label them with `source_type = 'synthetic'` or `'manual'` |

### ETL pipeline changes

1. **Extract** from each source into its own Pandas DataFrame.
2. **Clean:** trim and lowercase names, resolve them through the alias map, convert free-text measures ("1 1/2 oz", "2 cl", "dash", "top up") to `quantity + unit` (ml/g/each), and mark garnishes as optional.
3. **Dedupe** drinks across sources by normalized name and keep the most complete record.
4. **Load** in foreign-key order: `Sources → Ingredients → IngredientAliases → Drinks → Recipes → IngredientPrices → Users → Reviews`. Use one transaction per source so a failed load doesn't leave half a dataset behind.
5. **Report:** print row counts per source and the ingredients that have no price, so we can fill the gaps.

---

## 6. Connecting the database to the UI (feedback #2)

The TA called this the hardest part, so we should plan it early.

### Architecture

- Next.js **API routes or server actions**; the browser never talks to MySQL directly.
- One `lib/db.ts` with a `mysql2/promise` connection pool, and **parameterized queries only** (`?` placeholders, never string concatenation) to prevent SQL injection.
- A `lib/queries/` folder with one file per feature, so the SQL is easy to find for grading.
- Local dev: MySQL 8 installed locally or in Docker, with `schema.sql`, `triggers.sql`, `procedures.sql` and `seed/` checked into the repo.

### Pages and the queries behind them

| Page | DB operations |
|---|---|
| Browse / filter | SELECT with filters on category, `is_alcoholic`, ingredient, difficulty; sort by `avg_rating` (trigger-maintained) |
| Drink detail | Joins of Drinks + Recipes + Ingredients + cost breakdown + reviews |
| What can I make? | "Missing 0 / 1–2 ingredients" query |
| Budget search | Cost-limit query |
| My inventory | CRUD on `UserInventory` |
| Create / edit recipe | **Transaction 1** |
| "I made this" button | **`make_drink` stored procedure (Transaction 2)** |
| Reviews | INSERT/UPDATE/DELETE; **Triggers 1 & 2** fire, and the UI shows the trigger's error message |
| Favorites | INSERT/DELETE on `Favorites` |
| Admin / data page (optional) | Source counts, price history, deleted-recipe log, so we can show triggers working during the demo |

### MySQL ↔ TypeScript type gotchas

- `DECIMAL` comes back from `mysql2` as a **string** by default. Convert it, or set the pool's `decimalNumbers` option.
- `BOOLEAN` is really `TINYINT(1)` and comes back as `0`/`1`, not `true`/`false`.
- `DATETIME` timezones: store everything in UTC.
- Write a TypeScript interface per table (`Drink`, `Ingredient`, ...) that matches the columns exactly, so mismatches show up at compile time.

---

## 7. Housekeeping

- **Update `README.md`.** It still says Supabase (PostgreSQL) and mentions the old "Portfolio/Pourfolio" names. Change it to MySQL and Mock-Tastic, and list the new tables, triggers and transactions.
- Add an **ER diagram** with the new tables (Sources, IngredientAliases, IngredientPrices, PriceHistory, DeletedDrinksLog).

## Suggested order of work

1. Finalize the schema with the new tables and columns, and write `schema.sql`.
2. Build the ETL for TheCocktailDB, then the mocktail CSV, then the price CSV, then the second recipe source, then synthetic reviews.
3. Write the triggers and stored procedures, and test them directly in MySQL Workbench.
4. Build `lib/db.ts` and the query files, then the pages in the order of the table in section 6.
5. Prepare demo scripts that show each trigger firing and a transaction rolling back.
