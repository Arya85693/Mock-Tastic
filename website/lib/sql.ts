
export const SQL = {
  // ---------- Reading data ----------

  listDrinks: `
    SELECT d.*, dc.estimated_cost, dn.total_kcal,
           dn.total_sugar_g, u.username AS creator_username
    FROM Drinks d
    LEFT JOIN DrinkCost dc ON dc.drink_id = d.drink_id
    LEFT JOIN DrinkNutrition dn ON dn.drink_id = d.drink_id
    LEFT JOIN Users u ON u.user_id = d.created_by
    ORDER BY d.name
  `,

  listIngredients: `
    SELECT i.*, p.price_per_unit, p.package_price,
           p.package_amount, p.store_name
    FROM Ingredients i
    LEFT JOIN CurrentIngredientPrice p
      ON p.ingredient_id = i.ingredient_id
    ORDER BY i.name
  `,

  listRecipeLines: `
    SELECT drink_id, ingredient_id, quantity,
           display_measure, is_optional
    FROM Recipes
    ORDER BY drink_id, ingredient_id
  `,

  listReviews: `
    SELECT r.review_id, r.user_id, u.username,
           r.drink_id, r.rating, r.comment, r.date_created
    FROM Reviews r
    JOIN Users u ON u.user_id = r.user_id
    ORDER BY r.date_created DESC, r.review_id DESC
  `,

  listFavorites: `
    SELECT drink_id, date_saved
    FROM Favorites
    WHERE user_id = :user_id
    ORDER BY date_saved DESC, drink_id
  `,

  listInventory: `
    SELECT ingredient_id, quantity
    FROM UserInventory
    WHERE user_id = :user_id
    ORDER BY ingredient_id
  `,

  // ---------- Accounts ----------

  findUserByUsername: `
    SELECT user_id, username, password_hash
    FROM Users
    WHERE username = :username
  `,

  findUserById: `
    SELECT user_id, username, email, date_created
    FROM Users
    WHERE user_id = :user_id
  `,

  createUser: `
    INSERT INTO Users (
      username,
      email,
      password_hash,
      source_id
    )
    VALUES (
      :username,
      :email,
      :password_hash,
      (SELECT source_id FROM Sources WHERE name = 'User')
    )
  `,

  // ---------- Favorites ----------

  addFavorite: `
    INSERT INTO Favorites (user_id, drink_id)
    VALUES (:user_id, :drink_id)
  `,

  removeFavorite: `
    DELETE FROM Favorites
    WHERE user_id = :user_id
      AND drink_id = :drink_id
  `,

  // ---------- Reviews ----------

  addReview: `
    CALL add_review(
      :user_id,
      :drink_id,
      :rating,
      :comment
    )
  `,

  updateReview: `
    UPDATE Reviews
    SET rating = :rating,
        comment = :comment
    WHERE review_id = :review_id
      AND user_id = :user_id
  `,

  deleteReview: `
    DELETE FROM Reviews
    WHERE review_id = :review_id
      AND user_id = :user_id
  `,

  // ---------- Inventory ----------

  setInventory: `
    INSERT INTO UserInventory (
      user_id,
      ingredient_id,
      quantity
    )
    VALUES (
      :user_id,
      :ingredient_id,
      :quantity
    )
    ON DUPLICATE KEY UPDATE
      quantity = :quantity,
      updated_at = CURRENT_TIMESTAMP
  `,

  removeInventory: `
    DELETE FROM UserInventory
    WHERE user_id = :user_id
      AND ingredient_id = :ingredient_id
  `,

  makeDrink: `
    CALL make_drink(:user_id, :drink_id)
  `,

  // ---------- Recipe management ----------

  createDrink: `
    INSERT INTO Drinks (
      name,
      category,
      flavor_profile,
      make_difficulty,
      is_alcoholic,
      glass,
      instructions,
      source_id,
      created_by
    )
    VALUES (
      :name,
      :category,
      :flavor_profile,
      :make_difficulty,
      :is_alcoholic,
      :glass,
      :instructions,
      (SELECT source_id FROM Sources WHERE name = 'User'),
      :created_by
    )
  `,

  addRecipeLine: `
    INSERT INTO Recipes (
      drink_id,
      ingredient_id,
      quantity,
      display_measure,
      is_optional
    )
    VALUES (
      :drink_id,
      :ingredient_id,
      :quantity,
      :display_measure,
      :is_optional
    )
  `,

  updateDrink: `
    UPDATE Drinks
    SET name = :name,
        category = :category,
        flavor_profile = :flavor_profile,
        make_difficulty = :make_difficulty,
        is_alcoholic = :is_alcoholic,
        glass = :glass,
        instructions = :instructions
    WHERE drink_id = :drink_id
      AND created_by = :created_by
  `,

  clearRecipeLines: `
    DELETE FROM Recipes
    WHERE drink_id = :drink_id
  `,

  deleteDrink: `
    DELETE FROM Drinks
    WHERE drink_id = :drink_id
      AND created_by = :created_by
  `,
};

export type SqlName = keyof typeof SQL;
