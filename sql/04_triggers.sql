-- Mock-Tastic | 04_triggers.sql
-- Creates 7 review, audit and validation triggers.
-- Prerequisite: 01-03.

USE mocktastic;

DROP TRIGGER IF EXISTS trg_reviews_before_insert;
DROP TRIGGER IF EXISTS trg_reviews_after_insert;
DROP TRIGGER IF EXISTS trg_reviews_after_update;
DROP TRIGGER IF EXISTS trg_reviews_after_delete;
DROP TRIGGER IF EXISTS trg_prices_after_update;
DROP TRIGGER IF EXISTS trg_drinks_before_delete;
DROP TRIGGER IF EXISTS trg_users_before_delete;

DELIMITER $$


-- =====================================================
-- TRIGGER 1: Prevent users from reviewing their own drinks
-- =====================================================

CREATE TRIGGER trg_reviews_before_insert
BEFORE INSERT ON Reviews
FOR EACH ROW
BEGIN
    IF EXISTS (
        SELECT 1
        FROM Drinks
        WHERE drink_id = NEW.drink_id
          AND created_by = NEW.user_id
    ) THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'You cannot review your own recipe.';
    END IF;
END$$


-- =====================================================
-- TRIGGER 2: Recalculate ratings after inserting a review
-- =====================================================

CREATE TRIGGER trg_reviews_after_insert
AFTER INSERT ON Reviews
FOR EACH ROW
BEGIN
    UPDATE Drinks d
    SET avg_rating = (
        SELECT COALESCE(ROUND(AVG(r.rating), 2), 0)
        FROM Reviews r
        WHERE r.drink_id = NEW.drink_id
    ),
    review_count = (
        SELECT COUNT(*)
        FROM Reviews r
        WHERE r.drink_id = NEW.drink_id
    )
    WHERE d.drink_id = NEW.drink_id;
END$$


-- =====================================================
-- TRIGGER 3: Recalculate ratings after updating a review
-- =====================================================

CREATE TRIGGER trg_reviews_after_update
AFTER UPDATE ON Reviews
FOR EACH ROW
BEGIN
    -- Recalculate the original drink if the review
    -- has been moved to a different drink.

    IF NEW.drink_id <> OLD.drink_id THEN
        UPDATE Drinks d
        SET avg_rating = (
            SELECT COALESCE(ROUND(AVG(r.rating), 2), 0)
            FROM Reviews r
            WHERE r.drink_id = OLD.drink_id
        ),
        review_count = (
            SELECT COUNT(*)
            FROM Reviews r
            WHERE r.drink_id = OLD.drink_id
        )
        WHERE d.drink_id = OLD.drink_id;
    END IF;

    -- Recalculate the rating of the current drink.

    UPDATE Drinks d
    SET avg_rating = (
        SELECT COALESCE(ROUND(AVG(r.rating), 2), 0)
        FROM Reviews r
        WHERE r.drink_id = NEW.drink_id
    ),
    review_count = (
        SELECT COUNT(*)
        FROM Reviews r
        WHERE r.drink_id = NEW.drink_id
    )
    WHERE d.drink_id = NEW.drink_id;
END$$


-- =====================================================
-- TRIGGER 4: Recalculate ratings after deleting a review
-- =====================================================

CREATE TRIGGER trg_reviews_after_delete
AFTER DELETE ON Reviews
FOR EACH ROW
BEGIN
    UPDATE Drinks d
    SET avg_rating = (
        SELECT COALESCE(ROUND(AVG(r.rating), 2), 0)
        FROM Reviews r
        WHERE r.drink_id = OLD.drink_id
    ),
    review_count = (
        SELECT COUNT(*)
        FROM Reviews r
        WHERE r.drink_id = OLD.drink_id
    )
    WHERE d.drink_id = OLD.drink_id;
END$$


-- =====================================================
-- TRIGGER 5: Record ingredient price changes
-- =====================================================

CREATE TRIGGER trg_prices_after_update
AFTER UPDATE ON IngredientPrices
FOR EACH ROW
BEGIN
    IF OLD.package_price <> NEW.package_price THEN
        INSERT INTO PriceHistory (
            price_id,
            old_price,
            new_price
        )
        VALUES (
            NEW.price_id,
            OLD.package_price,
            NEW.package_price
        );
    END IF;
END$$


-- =====================================================
-- TRIGGER 6: Archive deleted user-created drinks
-- =====================================================

CREATE TRIGGER trg_drinks_before_delete
BEFORE DELETE ON Drinks
FOR EACH ROW
BEGIN
    IF OLD.created_by IS NOT NULL THEN
        INSERT INTO DeletedDrinksLog (
            drink_id,
            name,
            created_by
        )
        VALUES (
            OLD.drink_id,
            OLD.name,
            OLD.created_by
        );
    END IF;
END$$


-- =====================================================
-- TRIGGER 7: Maintain ratings when a user is deleted
-- =====================================================

-- MySQL foreign-key cascades do not activate triggers.
-- Explicitly deleting the user's reviews before deleting
-- the user ensures trg_reviews_after_delete fires for
-- every affected review and recalculates drink ratings.

CREATE TRIGGER trg_users_before_delete
BEFORE DELETE ON Users
FOR EACH ROW
BEGIN
    DELETE FROM Reviews
    WHERE user_id = OLD.user_id;
END$$


DELIMITER ;
