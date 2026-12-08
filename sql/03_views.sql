-- Mock-Tastic | 03_views.sql
-- Creates current price, drink cost, and nutrition views. Prerequisite: 01-02.
USE mocktastic;

CREATE OR REPLACE VIEW CurrentIngredientPrice AS
SELECT ingredient_id, price_id, source_id, store_name, package_price,
       package_amount, currency, price_per_unit, recorded_at
FROM (
  SELECT ip.*,
         ROW_NUMBER() OVER (PARTITION BY ingredient_id ORDER BY recorded_at DESC, price_id DESC) AS rn
  FROM IngredientPrices ip WHERE currency = 'USD'
) ranked
WHERE rn = 1;

-- NULL estimated_cost means not every recipe component can be priced.
CREATE OR REPLACE VIEW DrinkCost AS
SELECT d.drink_id, d.name,
  CASE WHEN COUNT(r.ingredient_id) = 0 OR
            COALESCE(SUM(r.quantity IS NULL OR p.price_id IS NULL), 0) > 0
       THEN NULL ELSE ROUND(SUM(r.quantity * p.price_per_unit), 2) END AS estimated_cost,
  COALESCE(SUM(r.ingredient_id IS NOT NULL AND (r.quantity IS NULL OR p.price_id IS NULL)), 0) AS unpriced_ingredients,
  COUNT(r.ingredient_id) AS ingredient_count
FROM Drinks d
LEFT JOIN Recipes r ON r.drink_id = d.drink_id
LEFT JOIN CurrentIngredientPrice p ON p.ingredient_id = r.ingredient_id
GROUP BY d.drink_id, d.name;

-- NULL totals mean one or more ingredient measurements are unknown.
CREATE OR REPLACE VIEW DrinkNutrition AS
SELECT d.drink_id, d.name,
  CASE WHEN COUNT(r.ingredient_id) = 0 OR
            COALESCE(SUM(r.quantity IS NULL OR n.kcal_per_100 IS NULL), 0) > 0
       THEN NULL ELSE ROUND(SUM(r.quantity * n.kcal_per_100 / 100), 2) END AS total_kcal,
  CASE WHEN COUNT(r.ingredient_id) = 0 OR
            COALESCE(SUM(r.quantity IS NULL OR n.sugar_g_per_100 IS NULL), 0) > 0
       THEN NULL ELSE ROUND(SUM(r.quantity * n.sugar_g_per_100 / 100), 2) END AS total_sugar_g,
  COALESCE(SUM(r.ingredient_id IS NOT NULL AND
    (r.quantity IS NULL OR n.kcal_per_100 IS NULL OR n.sugar_g_per_100 IS NULL)), 0) AS incomplete_ingredients
FROM Drinks d
LEFT JOIN Recipes r ON r.drink_id = d.drink_id
LEFT JOIN IngredientNutrition n ON n.ingredient_id = r.ingredient_id
GROUP BY d.drink_id, d.name;
