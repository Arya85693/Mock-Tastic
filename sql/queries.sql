-- Mock-Tastic | queries.sql
-- Prerequisites: scripts 01-06 and committed data import.
-- MySQL 8.0.16+. Run in one connection; CRUD examples roll back.
USE mocktastic;

-- Choose a demo user with inventory, preferring alex.
SET @u = (SELECT u.user_id FROM Users u JOIN UserInventory ui USING (user_id)
          GROUP BY u.user_id, u.username ORDER BY (u.username = 'alex') DESC,
          COUNT(*) DESC, u.user_id LIMIT 1);
SET @budget = 3.00;
SET @sugar_limit = 10;
SET @min_reviews = 2;

-- 1. Make now: Which drinks can the selected user make with sufficient
-- quantities of every required ingredient, ignoring optional garnishes?
SELECT d.drink_id, d.name, d.avg_rating
FROM Drinks d
WHERE @u IS NOT NULL
  AND EXISTS (SELECT 1 FROM Recipes r WHERE r.drink_id = d.drink_id AND r.is_optional = FALSE)
  AND NOT EXISTS (
    SELECT 1 FROM Recipes r
    LEFT JOIN UserInventory ui ON ui.ingredient_id = r.ingredient_id AND ui.user_id = @u
    WHERE r.drink_id = d.drink_id AND r.is_optional = FALSE
      AND (r.quantity IS NULL OR ui.ingredient_id IS NULL OR ui.quantity < r.quantity)
  )
ORDER BY d.avg_rating DESC, d.name;

-- 2. Almost there: Which drinks are missing one or two required ingredients,
-- and which ingredients are missing or insufficient?
SELECT d.drink_id, d.name, COUNT(*) AS missing_count,
       GROUP_CONCAT(i.name ORDER BY i.name SEPARATOR ', ') AS missing_ingredients
FROM Drinks d JOIN Recipes r USING (drink_id)
JOIN Ingredients i USING (ingredient_id)
LEFT JOIN UserInventory ui ON ui.ingredient_id = r.ingredient_id AND ui.user_id = @u
WHERE @u IS NOT NULL AND r.is_optional = FALSE
  AND (r.quantity IS NULL OR ui.ingredient_id IS NULL OR ui.quantity < r.quantity)
GROUP BY d.drink_id, d.name
HAVING COUNT(*) BETWEEN 1 AND 2
ORDER BY missing_count, d.name;

-- 3. Budget: Which drinks cost less than $3 to make?
SELECT drink_id, name, estimated_cost
FROM DrinkCost WHERE estimated_cost < @budget
ORDER BY estimated_cost, name;

-- 4. Cost breakdown: For a fully priced drink, how much does each ingredient
-- contribute to the total cost, in USD and as a percentage?
SET @d = (SELECT drink_id FROM DrinkCost WHERE estimated_cost IS NOT NULL
          ORDER BY ingredient_count DESC, drink_id LIMIT 1);
WITH costs AS (
  SELECT i.name, r.quantity, i.base_unit, r.quantity * p.price_per_unit AS line_cost
  FROM Recipes r JOIN Ingredients i USING (ingredient_id)
  JOIN CurrentIngredientPrice p USING (ingredient_id)
  WHERE r.drink_id = @d
)
SELECT name, quantity, base_unit, ROUND(line_cost, 4) AS ingredient_cost,
       ROUND(100 * line_cost / NULLIF(SUM(line_cost) OVER (), 0), 2) AS percent_of_total
FROM costs ORDER BY line_cost DESC, name;

-- 5. Alternatives: What is the cheapest fully priced mocktail sharing
-- each cocktail's flavor profile?
WITH alternatives AS (
  SELECT d.drink_id, d.name, d.flavor_profile, c.estimated_cost,
         ROW_NUMBER() OVER (PARTITION BY d.flavor_profile ORDER BY c.estimated_cost, d.drink_id) AS rn
  FROM Drinks d JOIN DrinkCost c USING (drink_id)
  WHERE d.is_alcoholic = FALSE AND c.estimated_cost IS NOT NULL
)
SELECT d.name AS cocktail, d.flavor_profile, a.name AS mocktail, a.estimated_cost
FROM Drinks d JOIN alternatives a ON a.flavor_profile = d.flavor_profile AND a.rn = 1
WHERE d.is_alcoholic = TRUE ORDER BY d.name;

-- 6. Category leaders: What are the top three rated drinks in each category
-- with at least two reviews? Compute actual ratings to avoid stale caches.
WITH ratings AS (
  SELECT drink_id, AVG(rating) AS avg_rating, COUNT(*) AS review_count
  FROM Reviews GROUP BY drink_id HAVING COUNT(*) >= 2
), ranked AS (
  SELECT d.category, d.name, r.avg_rating, r.review_count,
         ROW_NUMBER() OVER (PARTITION BY d.category ORDER BY r.avg_rating DESC, r.review_count DESC, d.drink_id) AS position_in_category
  FROM Drinks d JOIN ratings r USING (drink_id)
)
SELECT category, name, ROUND(avg_rating,2) AS avg_rating, review_count, position_in_category
FROM ranked WHERE position_in_category <= 3 ORDER BY category, position_in_category;

-- 7. Low sugar: Which mocktails contain less than 10 grams of sugar?
SELECT d.drink_id, d.name, n.total_sugar_g, n.total_kcal
FROM Drinks d JOIN DrinkNutrition n USING (drink_id)
WHERE d.is_alcoholic = FALSE AND n.total_sugar_g < @sugar_limit
ORDER BY n.total_sugar_g, d.name;

-- 8. Shopping recommendation: Which one ingredient, bought in sufficient
-- quantity, unlocks the most additional drinks for the selected user?
-- Drinks with unknown required quantities cannot be confirmed makeable.
WITH missing AS (
  SELECT r.drink_id, r.ingredient_id, r.quantity,
         GREATEST(r.quantity - COALESCE(ui.quantity,0),0) AS shortfall
  FROM Recipes r LEFT JOIN UserInventory ui
    ON ui.ingredient_id = r.ingredient_id AND ui.user_id = @u
  WHERE @u IS NOT NULL AND r.is_optional = FALSE
    AND (r.quantity IS NULL OR ui.ingredient_id IS NULL OR ui.quantity < r.quantity)
), one_missing AS (
  SELECT drink_id, MIN(ingredient_id) AS ingredient_id, MAX(shortfall) AS shortfall
  FROM missing GROUP BY drink_id HAVING COUNT(*) = 1 AND COUNT(quantity) = 1
)
SELECT i.ingredient_id, i.name, COUNT(*) AS drinks_unlocked,
       MAX(m.shortfall) AS quantity_to_unlock_each_individually, i.base_unit
FROM one_missing m JOIN Ingredients i USING (ingredient_id)
GROUP BY i.ingredient_id, i.name, i.base_unit
ORDER BY drinks_unlocked DESC, i.name LIMIT 1;

-- 9. Ingredient matching: Which drinks contain all three canonical ingredients:
-- lime juice, mint and soda water (relational division)?
SELECT d.drink_id, d.name
FROM Drinks d JOIN Recipes r USING (drink_id) JOIN Ingredients i USING (ingredient_id)
WHERE LOWER(i.name) IN ('lime juice','mint','soda water')
GROUP BY d.drink_id, d.name
HAVING COUNT(DISTINCT LOWER(i.name)) = 3 ORDER BY d.name;

-- 10. Popularity: What are the ten most-favorited drinks and their actual
-- average ratings? Aggregate separately to avoid join fan-out.
WITH fav AS (SELECT drink_id, COUNT(*) AS favorites FROM Favorites GROUP BY drink_id),
     rat AS (SELECT drink_id, AVG(rating) AS avg_rating FROM Reviews GROUP BY drink_id)
SELECT d.drink_id, d.name, f.favorites, ROUND(r.avg_rating,2) AS avg_rating
FROM fav f JOIN Drinks d USING (drink_id) LEFT JOIN rat r USING (drink_id)
ORDER BY f.favorites DESC, d.drink_id LIMIT 10;

-- 11. Review generosity: Which users wrote more than two reviews, and how
-- does their average rating compare with the overall averages of drinks they reviewed?
WITH rat AS (SELECT drink_id, AVG(rating) AS drink_avg FROM Reviews GROUP BY drink_id)
SELECT u.user_id, u.username, COUNT(*) AS reviews_written,
       ROUND(AVG(r.rating),2) AS average_given,
       ROUND(AVG(a.drink_avg),2) AS average_for_reviewed_drinks,
       ROUND(AVG(r.rating - a.drink_avg),2) AS generosity_difference
FROM Users u JOIN Reviews r USING (user_id) JOIN rat a USING (drink_id)
GROUP BY u.user_id, u.username HAVING COUNT(*) > @min_reviews
ORDER BY generosity_difference DESC, u.user_id;

-- 12. Ingredient frequency: Which ingredients occur in the most recipes?
SELECT i.ingredient_id, i.name, COUNT(*) AS recipes_using_ingredient
FROM Ingredients i JOIN Recipes r USING (ingredient_id)
GROUP BY i.ingredient_id, i.name ORDER BY recipes_using_ingredient DESC, i.name LIMIT 20;

-- 13. Source comparison: How many drinks came from each source, how many
-- have complete prices, and what is their average estimated cost?
SELECT s.source_id, s.name, COUNT(d.drink_id) AS drink_count,
       COUNT(c.estimated_cost) AS fully_priced_count,
       ROUND(AVG(c.estimated_cost),2) AS average_cost
FROM Sources s LEFT JOIN Drinks d USING (source_id)
LEFT JOIN DrinkCost c ON c.drink_id = d.drink_id
GROUP BY s.source_id, s.name ORDER BY drink_count DESC, s.name;

-- 14. Data quality: Which ingredients lack a current USD price or complete
-- calorie/sugar nutrition data?
SELECT i.ingredient_id, i.name, 'Missing USD price' AS issue
FROM Ingredients i LEFT JOIN CurrentIngredientPrice p USING (ingredient_id)
WHERE p.price_id IS NULL
UNION ALL
SELECT i.ingredient_id, i.name, 'Missing nutrition' AS issue
FROM Ingredients i LEFT JOIN IngredientNutrition n USING (ingredient_id)
WHERE n.ingredient_id IS NULL OR n.kcal_per_100 IS NULL OR n.sugar_g_per_100 IS NULL
ORDER BY name, issue;

-- 15. Price history: For a drink with logged price changes, how have its
-- ingredient package prices and estimated line costs changed over time?
-- Uses current recipe quantity and package size; not a historical total cost.
SET @history_drink = (SELECT MIN(r.drink_id) FROM PriceHistory h
 JOIN IngredientPrices p USING (price_id) JOIN Recipes r USING (ingredient_id)
 WHERE p.currency = 'USD');
SELECT d.name AS drink, i.name AS ingredient, h.changed_at, p.currency,
       h.old_price, h.new_price,
       ROUND(r.quantity * h.old_price / p.package_amount, 4) AS old_line_cost,
       ROUND(r.quantity * h.new_price / p.package_amount, 4) AS new_line_cost
FROM PriceHistory h JOIN IngredientPrices p USING (price_id)
JOIN Ingredients i USING (ingredient_id) JOIN Recipes r USING (ingredient_id)
JOIN Drinks d USING (drink_id)
WHERE d.drink_id = @history_drink AND p.currency = 'USD'
ORDER BY h.changed_at, h.history_id;

-- 16. Virgin alternatives: How do cocktails and their Virgin versions
-- compare in estimated cost and sugar content?
SELECT c.name AS cocktail, v.name AS virgin_mocktail,
       cc.estimated_cost AS cocktail_cost, vc.estimated_cost AS mocktail_cost,
       cn.total_sugar_g AS cocktail_sugar, vn.total_sugar_g AS mocktail_sugar
FROM Drinks c JOIN Drinks v ON v.name = CONCAT('Virgin ',c.name)
LEFT JOIN DrinkCost cc ON cc.drink_id = c.drink_id
LEFT JOIN DrinkCost vc ON vc.drink_id = v.drink_id
LEFT JOIN DrinkNutrition cn ON cn.drink_id = c.drink_id
LEFT JOIN DrinkNutrition vn ON vn.drink_id = v.drink_id
WHERE c.is_alcoholic = TRUE AND v.is_alcoholic = FALSE ORDER BY c.name;

-- 17. Inventory value: What is the total current USD value of the selected
-- user's inventory? Report priced subtotal separately when prices are missing.
SELECT u.user_id, u.username,
       CASE WHEN SUM(ui.quantity > 0 AND p.price_id IS NULL) > 0 THEN NULL
            ELSE ROUND(COALESCE(SUM(ui.quantity * p.price_per_unit),0),2) END AS total_value,
       ROUND(COALESCE(SUM(ui.quantity * p.price_per_unit),0),2) AS priced_subtotal,
       SUM(ui.quantity > 0 AND p.price_id IS NULL) AS unpriced_items
FROM Users u JOIN UserInventory ui USING (user_id)
LEFT JOIN CurrentIngredientPrice p USING (ingredient_id)
WHERE u.user_id = @u GROUP BY u.user_id, u.username;

-- CRUD examples: run on committed data, in the same connection.
-- All changes below are rolled back. No stored procedure with internal COMMIT is called.
START TRANSACTION;
SET @fav_drink = (SELECT MIN(d.drink_id) FROM Drinks d WHERE @u IS NOT NULL
 AND NOT EXISTS (SELECT 1 FROM Favorites f WHERE f.user_id = @u AND f.drink_id = d.drink_id));
SET @inv = (SELECT MIN(ingredient_id) FROM UserInventory WHERE user_id = @u);
SET @review = (SELECT MIN(review_id) FROM Reviews WHERE user_id = @u);

-- 18. Create: How can a user add a drink to favorites?
INSERT INTO Favorites (user_id, drink_id)
SELECT @u, @fav_drink WHERE @u IS NOT NULL AND @fav_drink IS NOT NULL;

-- 19. Read: Which drinks has the user saved as favorites?
SELECT d.drink_id, d.name, f.date_saved FROM Favorites f JOIN Drinks d USING (drink_id)
WHERE f.user_id = @u ORDER BY f.date_saved DESC, d.name;

-- 20. Update: How can a user increase an inventory quantity by ten base units?
UPDATE UserInventory SET quantity = quantity + 10 WHERE user_id = @u AND ingredient_id = @inv;

-- 21. Delete: How can a user remove a saved favorite?
DELETE FROM Favorites WHERE user_id = @u AND drink_id = @fav_drink;

-- 22. Delete: How can a user remove a review and activate the rating trigger?
DELETE FROM Reviews WHERE review_id = @review AND user_id = @u;

ROLLBACK;
-- End of graded queries.
