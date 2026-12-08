-- Mock-Tastic | 07_tests.sql
-- Prerequisites: 01-05 and committed import from 06.
-- Run on a development database, with no concurrent application writes.
-- Test routines commit their own transactions; do not run inside another transaction.
USE mocktastic;
SET @mt_saved_safe_updates = @@SESSION.sql_safe_updates;
SET SESSION sql_safe_updates = 0;
DROP PROCEDURE IF EXISTS mt_run_tests;
DROP TEMPORARY TABLE IF EXISTS mt_test_results;
CREATE TEMPORARY TABLE mt_test_results (
    test_no INT PRIMARY KEY,
    test_name VARCHAR(150) NOT NULL,
    result VARCHAR(4) NOT NULL
);
DELIMITER $$
CREATE PROCEDURE mt_run_tests()
BEGIN
    DECLARE tag VARCHAR(32);
    DECLARE s, u, v, w, d, a, b, c, p, p2 INT DEFAULT NULL;
    DECLARE bad BOOLEAN DEFAULT FALSE;
    SET tag = REPLACE(UUID(), '-', '');
    INSERT INTO Sources(name, source_type) VALUES(CONCAT('test_',tag),'synthetic');
    SET s = LAST_INSERT_ID();
    INSERT INTO Users(username,email,password_hash,source_id)
    VALUES(CONCAT('a_',tag),CONCAT('a_',tag,'@example.invalid'),'test-only-disabled',s);
    SET u = LAST_INSERT_ID();
    INSERT INTO Users(username,email,password_hash,source_id)
    VALUES(CONCAT('b_',tag),CONCAT('b_',tag,'@example.invalid'),'test-only-disabled',s);
    SET v = LAST_INSERT_ID();
    INSERT INTO Users(username,email,password_hash,source_id)
    VALUES(CONCAT('c_',tag),CONCAT('c_',tag,'@example.invalid'),'test-only-disabled',s);
    SET w = LAST_INSERT_ID();
    INSERT INTO Ingredients(name,base_unit) VALUES(CONCAT('a_',tag),'ml');
    SET a = LAST_INSERT_ID();
    INSERT INTO Ingredients(name,base_unit) VALUES(CONCAT('b_',tag),'ml');
    SET b = LAST_INSERT_ID();
    INSERT INTO Ingredients(name,base_unit) VALUES(CONCAT('c_',tag),'ml');
    SET c = LAST_INSERT_ID();
    INSERT INTO Drinks(name,category,flavor_profile,make_difficulty,instructions,source_id,created_by)
    VALUES(CONCAT('test_',tag),'Mocktail','Sweet','Easy','Test only',s,u);
    SET d = LAST_INSERT_ID();
    INSERT INTO Recipes(drink_id,ingredient_id,quantity) VALUES(d,a,30),(d,b,20);
    INSERT INTO UserInventory(user_id,ingredient_id,quantity) VALUES(v,a,100),(v,b,80);
    INSERT INTO IngredientNutrition(ingredient_id,kcal_per_100,sugar_g_per_100,source_id)
    VALUES(a,40,10,s),(b,80,20,s),(c,40,10,s);
    INSERT INTO IngredientPrices(ingredient_id,source_id,package_price,package_amount,recorded_at)
    VALUES(a,s,10,1000,'2025-01-01');
    SET p = LAST_INSERT_ID();
    INSERT INTO IngredientPrices(ingredient_id,source_id,package_price,package_amount,recorded_at)
    VALUES(a,s,20,1000,'2025-01-02');
    SET p2 = LAST_INSERT_ID();
    INSERT INTO IngredientPrices(ingredient_id,source_id,package_price,package_amount)
    VALUES(b,s,10,1000),(c,s,10,1000);
    INSERT INTO IngredientAliases(alias,ingredient_id) VALUES(CONCAT('alias_',tag),c);
    COMMIT;

    -- Test 1: Reject rating 6
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 3819 SET bad = TRUE;
        INSERT INTO Reviews(user_id,drink_id,rating) VALUES(v,d,6);
    END;
    INSERT INTO mt_test_results VALUES (1, 'Reject rating 6',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 2: Reject missing drink foreign key
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1452 SET bad = TRUE;
        INSERT INTO Recipes(drink_id,ingredient_id,quantity) VALUES(-1,a,1);
    END;
    INSERT INTO mt_test_results VALUES (2, 'Reject missing drink foreign key',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 3: Reject zero package price
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 3819 SET bad = TRUE;
        INSERT INTO IngredientPrices(ingredient_id,source_id,package_price,package_amount) VALUES(a,s,0,100);
    END;
    INSERT INTO mt_test_results VALUES (3, 'Reject zero package price',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 4: Reject negative inventory
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 3819 SET bad = TRUE;
        UPDATE UserInventory SET quantity=-1 WHERE user_id=v AND ingredient_id=a;
    END;
    INSERT INTO mt_test_results VALUES (4, 'Reject negative inventory',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 5: Restrict deletion of used ingredient
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1451 SET bad = TRUE;
        DELETE FROM Ingredients WHERE ingredient_id=a;
    END;
    INSERT INTO mt_test_results VALUES (5, 'Restrict deletion of used ingredient',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 6: Reject self review
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1644 SET bad = TRUE;
        CALL add_review(u,d,5,'self review');
    END;
    INSERT INTO mt_test_results VALUES (6, 'Reject self review',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 7: Insert review and sync rating
    CALL add_review(v,d,4,'test');
    INSERT INTO mt_test_results VALUES (7, 'Insert review and sync rating',
        IF(((SELECT avg_rating=4 AND review_count=1 FROM Drinks WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 8: Reject duplicate review
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1062 SET bad = TRUE;
        CALL add_review(v,d,5,'duplicate');
    END;
    INSERT INTO mt_test_results VALUES (8, 'Reject duplicate review',
        IF((bad), 'PASS', 'FAIL'));

    -- Test 9: Second review updates average
    CALL add_review(w,d,5,'test');
    INSERT INTO mt_test_results VALUES (9, 'Second review updates average',
        IF(((SELECT avg_rating=4.50 AND review_count=2 FROM Drinks WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 10: Update review rating
    UPDATE Reviews SET rating=2 WHERE user_id=v AND drink_id=d;
    INSERT INTO mt_test_results VALUES (10, 'Update review rating',
        IF(((SELECT avg_rating=3.50 AND review_count=2 FROM Drinks WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 11: Delete review syncs rating
    DELETE FROM Reviews WHERE user_id=w AND drink_id=d;
    INSERT INTO mt_test_results VALUES (11, 'Delete review syncs rating',
        IF(((SELECT avg_rating=2 AND review_count=1 FROM Drinks WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 12: Latest price view
    INSERT INTO mt_test_results VALUES (12, 'Latest price view',
        IF(((SELECT price_id=p2 AND price_per_unit=0.02 FROM CurrentIngredientPrice WHERE ingredient_id=a)), 'PASS', 'FAIL'));

    -- Test 13: Cost function and view
    INSERT INTO mt_test_results VALUES (13, 'Cost function and view',
        IF((drink_cost(d)=0.80 AND (SELECT estimated_cost=0.80 FROM DrinkCost WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 14: Sugar function and nutrition view
    INSERT INTO mt_test_results VALUES (14, 'Sugar function and nutrition view',
        IF((drink_sugar(d)=7 AND (SELECT total_kcal=28 AND total_sugar_g=7 FROM DrinkNutrition WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 15: Price change creates audit row
    UPDATE IngredientPrices SET package_price=25 WHERE price_id=p2;
    INSERT INTO mt_test_results VALUES (15, 'Price change creates audit row',
        IF(((SELECT COUNT(*)=1 FROM PriceHistory WHERE price_id=p2 AND old_price=20 AND new_price=25)), 'PASS', 'FAIL'));

    -- Test 16: Unrelated price update creates no audit row
    UPDATE IngredientPrices SET store_name='Test store' WHERE price_id=p2;
    INSERT INTO mt_test_results VALUES (16, 'Unrelated price update creates no audit row',
        IF(((SELECT COUNT(*)=1 FROM PriceHistory WHERE price_id=p2)), 'PASS', 'FAIL'));

    -- Test 17: Make drink deducts both quantities
    CALL make_drink(v,d);
    INSERT INTO mt_test_results VALUES (17, 'Make drink deducts both quantities',
        IF(((SELECT quantity=70 FROM UserInventory WHERE user_id=v AND ingredient_id=a) AND (SELECT quantity=60 FROM UserInventory WHERE user_id=v AND ingredient_id=b)), 'PASS', 'FAIL'));

    -- Test 18: Make drink failure leaves inventory unchanged
    SET bad = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1644 SET bad = TRUE;
        UPDATE UserInventory SET quantity=10 WHERE user_id=v AND ingredient_id=b;
        COMMIT;
        CALL make_drink(v,d);
    END;
    INSERT INTO mt_test_results VALUES (18, 'Make drink failure leaves inventory unchanged',
        IF((bad AND (SELECT quantity=70 FROM UserInventory WHERE user_id=v AND ingredient_id=a) AND (SELECT quantity=10 FROM UserInventory WHERE user_id=v AND ingredient_id=b)), 'PASS', 'FAIL'));

    -- Test 19: Merge duplicate recipe and inventory quantities
    INSERT INTO Recipes(drink_id,ingredient_id,quantity) VALUES(d,c,5);
    INSERT INTO UserInventory(user_id,ingredient_id,quantity) VALUES(v,c,7);
    COMMIT;
    CALL merge_ingredients(a,c);
    INSERT INTO mt_test_results VALUES (19, 'Merge duplicate recipe and inventory quantities',
        IF(((SELECT quantity=35 FROM Recipes WHERE drink_id=d AND ingredient_id=a) AND (SELECT quantity=77 FROM UserInventory WHERE user_id=v AND ingredient_id=a)), 'PASS', 'FAIL'));

    -- Test 20: Merge removes duplicate and repoints dependencies
    INSERT INTO mt_test_results VALUES (20, 'Merge removes duplicate and repoints dependencies',
        IF((NOT EXISTS(SELECT 1 FROM Ingredients WHERE ingredient_id=c)
        AND NOT EXISTS(SELECT 1 FROM Recipes WHERE ingredient_id=c)
        AND NOT EXISTS(SELECT 1 FROM UserInventory WHERE ingredient_id=c)
        AND NOT EXISTS(SELECT 1 FROM IngredientPrices WHERE ingredient_id=c)
        AND NOT EXISTS(SELECT 1 FROM IngredientNutrition WHERE ingredient_id=c)
        AND NOT EXISTS(SELECT 1 FROM IngredientAliases WHERE ingredient_id=c)
        AND EXISTS(SELECT 1 FROM IngredientAliases WHERE alias=CONCAT('c_',tag) AND ingredient_id=a)
        AND EXISTS(SELECT 1 FROM IngredientAliases WHERE alias=CONCAT('alias_',tag) AND ingredient_id=a)
        AND (SELECT COUNT(*)=3 FROM IngredientPrices WHERE ingredient_id=a)), 'PASS', 'FAIL'));

    -- Test 21: Delete drink cascades to dependent records
    INSERT INTO Favorites(user_id,drink_id) VALUES(v,d);
    DELETE FROM Drinks WHERE drink_id=d;
    INSERT INTO mt_test_results VALUES (21, 'Delete drink cascades to dependent records',
        IF((NOT EXISTS(SELECT 1 FROM Recipes WHERE drink_id=d) AND NOT EXISTS(SELECT 1 FROM Reviews WHERE drink_id=d) AND NOT EXISTS(SELECT 1 FROM Favorites WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Test 22: Deleted user recipe is logged
    INSERT INTO mt_test_results VALUES (22, 'Deleted user recipe is logged',
        IF((EXISTS(SELECT 1 FROM DeletedDrinksLog WHERE drink_id=d AND created_by=u)), 'PASS', 'FAIL'));

    INSERT INTO Drinks(name,category,flavor_profile,make_difficulty,instructions,source_id)
    VALUES(CONCAT('import_',tag),'Mocktail','Sweet','Easy','Test only',s);
    SET d=LAST_INSERT_ID();

    -- Test 23: Deleting imported drink creates no log
    DELETE FROM Drinks WHERE drink_id=d;
    INSERT INTO mt_test_results VALUES (23, 'Deleting imported drink creates no log',
        IF((NOT EXISTS(SELECT 1 FROM DeletedDrinksLog WHERE drink_id=d)), 'PASS', 'FAIL'));

    INSERT INTO Drinks(name,category,flavor_profile,make_difficulty,instructions,source_id,created_by)
    VALUES(CONCAT('owner_',tag),'Mocktail','Sweet','Easy','Test only',s,u);
    SET d=LAST_INSERT_ID();
    CALL add_review(v,d,4,'test');

    -- Test 24: Delete creator preserves drink and clears owner
    DELETE FROM Users WHERE user_id=u;
    INSERT INTO mt_test_results VALUES (24, 'Delete creator preserves drink and clears owner',
        IF((EXISTS(SELECT 1 FROM Drinks WHERE drink_id=d AND created_by IS NULL)), 'PASS', 'FAIL'));

    -- Test 25: Rating cache remains correct after reviewer deletion
    DELETE FROM Users WHERE user_id=v;
    INSERT INTO mt_test_results VALUES (25, 'Rating cache remains correct after reviewer deletion',
        IF(((SELECT avg_rating=0 AND review_count=0 FROM Drinks WHERE drink_id=d)), 'PASS', 'FAIL'));

    -- Simulate the website create-recipe transaction in SQL.
    COMMIT;
    SET bad=FALSE;
    START TRANSACTION;
    BEGIN
        DECLARE EXIT HANDLER FOR 1452 BEGIN SET bad=TRUE; ROLLBACK; END;
        INSERT INTO Drinks(name,category,flavor_profile,make_difficulty,instructions,source_id)
        VALUES(CONCAT('rollback_',tag),'Mocktail','Sweet','Easy','Test only',s);
        INSERT INTO Recipes(drink_id,ingredient_id,quantity) VALUES(LAST_INSERT_ID(),-1,10);
        COMMIT;
    END;

    -- Test 26: Create recipe transaction rolls back on bad ingredient
    INSERT INTO mt_test_results VALUES (26, 'Create recipe transaction rolls back on bad ingredient',
        IF((bad AND NOT EXISTS(SELECT 1 FROM Drinks WHERE name=CONCAT('rollback_',tag))), 'PASS', 'FAIL'));

    -- Remove only this run's fixtures (including audit rows).
    DELETE FROM Drinks WHERE source_id=s;
    DELETE FROM DeletedDrinksLog WHERE name IN (CONCAT('test_',tag),CONCAT('owner_',tag),CONCAT('import_',tag),CONCAT('rollback_',tag));
    DELETE FROM PriceHistory WHERE price_id IN (p,p2);
    DELETE FROM Users WHERE user_id IN (u,v,w);
    DELETE FROM Ingredients WHERE ingredient_id IN (a,b,c);
    DELETE FROM Sources WHERE source_id=s;
    COMMIT;
END$$
DELIMITER ;

CALL mt_run_tests();
SELECT * FROM mt_test_results ORDER BY test_no;
SELECT COUNT(*) AS total_tests,
       SUM(result='PASS') AS passed,
       SUM(result='FAIL') AS failed
FROM mt_test_results;
DROP PROCEDURE mt_run_tests;
DROP TEMPORARY TABLE mt_test_results;
SET SESSION sql_safe_updates = @mt_saved_safe_updates;
