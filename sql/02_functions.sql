-- Mock-Tastic | 02_functions.sql
-- Creates cost and sugar scalar functions.
-- Prerequisite: 01_schema.sql.
USE mocktastic;

DROP FUNCTION IF EXISTS drink_cost;
DROP FUNCTION IF EXISTS drink_sugar;

DELIMITER $$

-- Returns NULL if a recipe has unknown quantities,
-- missing prices, or no ingredients.

CREATE FUNCTION drink_cost(p_drink_id INT)
RETURNS DECIMAL(14,2)
READS SQL DATA
BEGIN
    DECLARE v_cost DECIMAL(14,2);

    SELECT CASE
        WHEN COUNT(r.ingredient_id) = 0 THEN NULL
        WHEN SUM(r.quantity IS NULL
                 OR cp.ingredient_id IS NULL) > 0 THEN NULL
        ELSE ROUND(SUM(r.quantity * cp.price_per_unit), 2)
    END INTO v_cost
    FROM Recipes r
    LEFT JOIN (
        SELECT ingredient_id, price_per_unit
        FROM (
            SELECT ingredient_id,
                   price_per_unit,
                   ROW_NUMBER() OVER (
                       PARTITION BY ingredient_id
                       ORDER BY recorded_at DESC, price_id DESC
                   ) AS rn
            FROM IngredientPrices
            WHERE currency = 'USD'
        ) p
        WHERE rn = 1
    ) cp ON cp.ingredient_id = r.ingredient_id
    WHERE r.drink_id = p_drink_id;

    RETURN v_cost;
END$$


-- Returns NULL if any recipe quantity or required
-- sugar measurement is unknown.
-- For ingredients with base_unit='each', nutrition
-- is meaningful only if supplied per 100 each.

CREATE FUNCTION drink_sugar(p_drink_id INT)
RETURNS DECIMAL(14,3)
READS SQL DATA
BEGIN
    DECLARE v_sugar DECIMAL(14,3);

    SELECT CASE
        WHEN COUNT(r.ingredient_id) = 0 THEN NULL
        WHEN SUM(r.quantity IS NULL
                 OR n.sugar_g_per_100 IS NULL) > 0 THEN NULL
        ELSE ROUND(
            SUM(r.quantity * n.sugar_g_per_100 / 100), 3
        )
    END INTO v_sugar
    FROM Recipes r
    LEFT JOIN IngredientNutrition n
        ON n.ingredient_id = r.ingredient_id
    WHERE r.drink_id = p_drink_id;

    RETURN v_sugar;
END$$

DELIMITER ;
