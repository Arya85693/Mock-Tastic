-- Mock-Tastic | 05_procedures.sql
-- Creates transactional make_drink, merge_ingredients and add_review.
USE mocktastic;
DROP PROCEDURE IF EXISTS make_drink;
DROP PROCEDURE IF EXISTS merge_ingredients;
DROP PROCEDURE IF EXISTS add_review;
DELIMITER $$

CREATE PROCEDURE make_drink(IN p_user INT, IN p_drink INT)
BEGIN
  DECLARE v_user INT;
  DECLARE v_drink INT;
  DECLARE v_short INT DEFAULT 0;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  START TRANSACTION;
  -- Serialize operations for a user and ensure both IDs are valid.
  SELECT user_id INTO v_user FROM Users WHERE user_id = p_user FOR UPDATE;
  IF v_user IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'User does not exist.';
  END IF;
  SELECT drink_id INTO v_drink FROM Drinks WHERE drink_id = p_drink;
  IF v_drink IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Drink does not exist.';
  END IF;

  -- Explicitly acquire row locks on the user's inventory (rather than an aggregate FOR UPDATE).
  BEGIN
    DECLARE v_finished BOOLEAN DEFAULT FALSE;
    DECLARE v_ingredient INT;
    DECLARE v_quantity DECIMAL(12,3);
    DECLARE inv_cursor CURSOR FOR
      SELECT ingredient_id, quantity FROM UserInventory WHERE user_id = p_user FOR UPDATE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_finished = TRUE;
    OPEN inv_cursor;
    inv_loop: LOOP
      FETCH inv_cursor INTO v_ingredient, v_quantity;
      IF v_finished THEN LEAVE inv_loop; END IF;
    END LOOP;
    CLOSE inv_cursor;
  END;

  SELECT COUNT(*) INTO v_short
  FROM Recipes r
  LEFT JOIN UserInventory ui ON ui.user_id = p_user AND ui.ingredient_id = r.ingredient_id
  WHERE r.drink_id = p_drink AND r.is_optional = FALSE
    AND (r.quantity IS NULL OR ui.ingredient_id IS NULL OR ui.quantity < r.quantity);

  IF v_short > 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Not enough ingredients in inventory (or recipe quantity is unknown).';
  END IF;

  UPDATE UserInventory ui
  JOIN Recipes r ON r.ingredient_id = ui.ingredient_id
  SET ui.quantity = ui.quantity - r.quantity
  WHERE ui.user_id = p_user AND r.drink_id = p_drink
    AND r.is_optional = FALSE;
  COMMIT;
END$$

-- If a recipe/inventory contains both IDs, combine the quantities rather than
-- violating the composite primary key. A NULL recipe quantity remains unknown.
-- Existing nutrition for the kept ingredient takes precedence over duplicate nutrition.
CREATE PROCEDURE merge_ingredients(IN p_keep INT, IN p_remove INT)
BEGIN
  DECLARE v_keep_id INT DEFAULT NULL;
  DECLARE v_remove_id INT DEFAULT NULL;
  DECLARE v_keep_unit VARCHAR(10);
  DECLARE v_remove_unit VARCHAR(10);
  DECLARE v_remove_name VARCHAR(150);
  DECLARE v_alias_owner INT DEFAULT NULL;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  IF p_keep IS NULL OR p_remove IS NULL OR p_keep = p_remove THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Provide two different ingredient IDs.';
  END IF;
  START TRANSACTION;

  -- Lock both ingredient parents in consistent numeric order.
  SELECT ingredient_id INTO v_keep_id FROM Ingredients
  WHERE ingredient_id = LEAST(p_keep,p_remove) FOR UPDATE;
  SELECT ingredient_id INTO v_remove_id FROM Ingredients
  WHERE ingredient_id = GREATEST(p_keep,p_remove) FOR UPDATE;
  IF v_keep_id IS NULL OR v_remove_id IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'One or both ingredient IDs do not exist.';
  END IF;

  SELECT base_unit INTO v_keep_unit FROM Ingredients WHERE ingredient_id = p_keep;
  SELECT base_unit, name INTO v_remove_unit, v_remove_name
  FROM Ingredients WHERE ingredient_id = p_remove;
  IF v_keep_unit <> v_remove_unit THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot merge ingredients with different base units.';
  END IF;

  -- Preserve existing recipes under p_keep; add quantities for shared drinks.
  INSERT INTO Recipes (drink_id, ingredient_id, quantity, display_measure, is_optional)
  SELECT src.drink_id, p_keep, src.quantity, src.display_measure, src.is_optional
  FROM Recipes AS src WHERE src.ingredient_id = p_remove
  ON DUPLICATE KEY UPDATE
    quantity = CASE WHEN Recipes.quantity IS NULL OR VALUES(quantity) IS NULL
                    THEN NULL ELSE Recipes.quantity + VALUES(quantity) END,
    is_optional = Recipes.is_optional AND VALUES(is_optional),
    display_measure = COALESCE(Recipes.display_measure, VALUES(display_measure));
  DELETE FROM Recipes WHERE ingredient_id = p_remove;

  INSERT INTO UserInventory (user_id, ingredient_id, quantity, updated_at)
  SELECT src.user_id, p_keep, src.quantity, src.updated_at FROM UserInventory AS src WHERE src.ingredient_id = p_remove
  ON DUPLICATE KEY UPDATE quantity = UserInventory.quantity + VALUES(quantity);
  DELETE FROM UserInventory WHERE ingredient_id = p_remove;

  UPDATE IngredientPrices SET ingredient_id = p_keep WHERE ingredient_id = p_remove;

  INSERT INTO IngredientNutrition
    (ingredient_id, product_barcode, product_name, kcal_per_100,
     sugar_g_per_100, carbs_g_per_100, source_id, retrieved_at)
  SELECT p_keep, src.product_barcode, src.product_name, src.kcal_per_100,
         src.sugar_g_per_100, src.carbs_g_per_100, src.source_id, src.retrieved_at
  FROM IngredientNutrition AS src WHERE src.ingredient_id = p_remove
  ON DUPLICATE KEY UPDATE product_name = IngredientNutrition.product_name;
  DELETE FROM IngredientNutrition WHERE ingredient_id = p_remove;

  UPDATE IngredientAliases SET ingredient_id = p_keep WHERE ingredient_id = p_remove;
  SELECT MIN(ingredient_id) INTO v_alias_owner FROM IngredientAliases WHERE alias = v_remove_name;
  IF v_alias_owner IS NOT NULL AND v_alias_owner <> p_keep THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Removed ingredient name is an alias of another ingredient.';
  END IF;
  INSERT INTO IngredientAliases (alias, ingredient_id) VALUES (v_remove_name, p_keep)
  ON DUPLICATE KEY UPDATE ingredient_id = VALUES(ingredient_id);

  DELETE FROM Ingredients WHERE ingredient_id = p_remove;
  COMMIT;
END$$

-- Review constraints and self-review trigger enforce validity automatically.
CREATE PROCEDURE add_review(
  IN p_user INT, IN p_drink INT, IN p_rating INT, IN p_comment VARCHAR(500)
)
BEGIN
  DECLARE v_source INT DEFAULT NULL;
  SELECT source_id INTO v_source FROM Sources WHERE name = 'User' LIMIT 1;
  INSERT INTO Reviews (user_id, drink_id, rating, comment, source_id)
  VALUES (p_user, p_drink, p_rating, p_comment, v_source);
END$$
DELIMITER ;
