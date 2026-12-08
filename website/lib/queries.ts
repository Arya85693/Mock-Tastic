// Helpers the pages use to look things up in the rows loaded from MySQL.
// Costs, ratings and nutrition totals come from the database (views and triggers); these only arrange them.
import type { Database, Drink, Ingredient, RecipeLine, Review } from "./types";

export type Lookup = {
  drink: (drinkId: number) => Drink | undefined;
  ingredient: (ingredientId: number) => Ingredient | undefined;
  lines: (drinkId: number) => RecipeLine[];
  reviews: (drinkId: number) => Review[];
  have: (ingredientId: number) => number;
  isFavorite: (drinkId: number) => boolean;
};

function group<T>(items: T[], key: (item: T) => number): Map<number, T[]> {
  const map = new Map<number, T[]>();
  for (const item of items) {
    const list = map.get(key(item));
    if (list) list.push(item);
    else map.set(key(item), [item]);
  }
  return map;
}

/** Built once per load so pages don't scan every array on every render. */
export function buildLookup(db: Database): Lookup {
  const drinks = new Map(db.drinks.map((row) => [row.drink_id, row]));
  const ingredients = new Map(db.ingredients.map((row) => [row.ingredient_id, row]));
  const lines = group(db.recipes, (row) => row.drink_id);
  const reviews = group(db.reviews, (row) => row.drink_id);
  const inventory = new Map(db.inventory.map((row) => [row.ingredient_id, row.quantity]));
  const favorites = new Set(db.favorites.map((row) => row.drink_id));
  return {
    drink: (drinkId) => drinks.get(drinkId),
    ingredient: (ingredientId) => ingredients.get(ingredientId),
    lines: (drinkId) => lines.get(drinkId) ?? [],
    reviews: (drinkId) => reviews.get(drinkId) ?? [],
    have: (ingredientId) => inventory.get(ingredientId) ?? 0,
    isFavorite: (drinkId) => favorites.has(drinkId),
  };
}

export type CostLine = {
  ingredient_id: number;
  name: string;
  quantity: number | null;
  base_unit: string;
  display_measure: string | null;
  is_optional: boolean;
  is_alcoholic: boolean;
  /** quantity x the ingredient's current price per unit; null when either is unknown. */
  lineCost: number | null;
};

export function costLines(look: Lookup, drinkId: number): CostLine[] {
  return look
    .lines(drinkId)
    .map((line) => {
      const ingredient = look.ingredient(line.ingredient_id);
      const price = ingredient?.price_per_unit ?? null;
      return {
        ingredient_id: line.ingredient_id,
        name: ingredient?.name ?? "Unknown ingredient",
        quantity: line.quantity,
        base_unit: ingredient?.base_unit ?? "",
        display_measure: line.display_measure,
        is_optional: Boolean(line.is_optional),
        is_alcoholic: Boolean(ingredient?.is_alcoholic),
        lineCost: line.quantity != null && price != null ? line.quantity * price : null,
      };
    })
    .sort((a, b) => Number(a.is_optional) - Number(b.is_optional) || a.name.localeCompare(b.name));
}

export type MissingIngredient = {
  ingredient_id: number;
  name: string;
  need: number | null;
  have: number;
  unit: string;
};

/**
 * The same rule as the make_drink procedure: every line that isn't optional needs a known
 * quantity, and the user must have at least that much.
 */
export function missingIngredients(look: Lookup, drinkId: number): MissingIngredient[] {
  return look.lines(drinkId).flatMap((line) => {
    if (line.is_optional) return [];
    const have = look.have(line.ingredient_id);
    if (line.quantity != null && have >= line.quantity) return [];
    const ingredient = look.ingredient(line.ingredient_id);
    return [{ ingredient_id: line.ingredient_id, name: ingredient?.name ?? "Unknown ingredient", need: line.quantity, have, unit: ingredient?.base_unit ?? "" }];
  });
}

export function canMake(look: Lookup, drinkId: number): boolean {
  return look.lines(drinkId).length > 0 && missingIngredients(look, drinkId).length === 0;
}

/** Up to `limit` drinks with the same flavor on the other side of the alcohol line, best rated first. */
export function alternatives(db: Database, drink: Drink, limit = 6): Drink[] {
  const pick = (match: (other: Drink) => boolean) =>
    db.drinks
      .filter((other) => other.drink_id !== drink.drink_id && other.is_alcoholic !== drink.is_alcoholic && match(other))
      .sort((a, b) => b.avg_rating - a.avg_rating || b.review_count - a.review_count)
      .slice(0, limit);
  const sameFlavor = pick((other) => other.flavor_profile === drink.flavor_profile);
  return sameFlavor.length > 0 ? sameFlavor : pick((other) => other.category === drink.category);
}

/** What the user's shelf is worth at current prices (unpriced ingredients count as 0). */
export function pantryValue(db: Database, look: Lookup): number {
  return db.inventory.reduce((sum, row) => sum + row.quantity * (look.ingredient(row.ingredient_id)?.price_per_unit ?? 0), 0);
}
