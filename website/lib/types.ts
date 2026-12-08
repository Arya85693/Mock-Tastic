/** Shapes of the rows the website reads. Column names match the MySQL schema (sql/01_schema.sql). */

export const FLAVORS = [
  "Sour", "Sweet", "Bitter", "Creamy", "Fruity", "Herbal", "Spicy", "Strong", "Refreshing", "Balanced", "Other",
] as const;
export const DIFFICULTIES = ["Easy", "Medium", "Hard"] as const;

export type Flavor = (typeof FLAVORS)[number];
export type Difficulty = (typeof DIFFICULTIES)[number];
export type BaseUnit = "ml" | "g" | "each";

/** The logged-in user (never includes the password hash). */
export type User = {
  user_id: number;
  username: string;
  email: string;
  date_created: string;
};

/** A Drinks row plus its cost (DrinkCost view), nutrition (DrinkNutrition view) and the creator's name. */
export type Drink = {
  drink_id: number;
  name: string;
  category: string;
  flavor_profile: Flavor;
  make_difficulty: Difficulty;
  is_alcoholic: 0 | 1;
  glass: string | null;
  instructions: string;
  created_by: number | null;
  creator_username: string | null;
  date_added: string;
  avg_rating: number;
  review_count: number;
  estimated_cost: number | null;
  total_kcal: number | null;
  total_sugar_g: number | null;
};

/** An Ingredients row plus its current price (CurrentIngredientPrice view). */
export type Ingredient = {
  ingredient_id: number;
  name: string;
  ingredient_type: string | null;
  is_alcoholic: 0 | 1;
  base_unit: BaseUnit;
  price_per_unit: number | null;
  package_price: number | null;
  package_amount: number | null;
  store_name: string | null;
};

/** A Recipes row. quantity is in the ingredient's base_unit, or NULL when the source gave no amount. */
export type RecipeLine = {
  drink_id: number;
  ingredient_id: number;
  quantity: number | null;
  display_measure: string | null;
  is_optional: 0 | 1;
};

export type Review = {
  review_id: number;
  user_id: number;
  username: string;
  drink_id: number;
  rating: number;
  comment: string | null;
  date_created: string;
};

export type Favorite = { drink_id: number; date_saved: string };
export type InventoryRow = { ingredient_id: number; quantity: number };

/** Everything the pages read, loaded from MySQL by GET /api/data. */
export type Database = {
  drinks: Drink[];
  ingredients: Ingredient[];
  recipes: RecipeLine[];
  reviews: Review[];
  favorites: Favorite[];
  inventory: InventoryRow[];
};

/** What the recipe form sends to create or edit a drink. */
export type DrinkDraft = {
  name: string;
  category: string;
  flavor_profile: Flavor;
  make_difficulty: Difficulty;
  is_alcoholic: 0 | 1;
  glass: string;
  instructions: string;
  lines: { ingredient_id: number; quantity: number | null; display_measure: string; is_optional: 0 | 1 }[];
};
