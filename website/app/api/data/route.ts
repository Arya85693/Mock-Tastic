// GET /api/data: everything the pages read, straight from MySQL.
import { NextResponse } from "next/server";
import { rows } from "@/lib/server/db";
import { handle, sessionUserId } from "@/lib/server/session";
import type { Database, Drink, Favorite, Ingredient, InventoryRow, RecipeLine, Review, User } from "@/lib/types";

export const dynamic = "force-dynamic";

export const GET = handle(async (request) => {
  const userId = sessionUserId(request);
  const [drinks, ingredients, recipes, reviews] = await Promise.all([
    rows<Drink>("listDrinks"),
    rows<Ingredient>("listIngredients"),
    rows<RecipeLine>("listRecipeLines"),
    rows<Review>("listReviews"),
  ]);

  let user: User | null = null;
  let favorites: Favorite[] = [];
  let inventory: InventoryRow[] = [];
  if (userId != null) {
    [user] = await rows<User>("findUserById", { user_id: userId });
    if (user) {
      [favorites, inventory] = await Promise.all([
        rows<Favorite>("listFavorites", { user_id: userId }),
        rows<InventoryRow>("listInventory", { user_id: userId }),
      ]);
    }
  }

  const db: Database = { drinks, ingredients, recipes, reviews, favorites, inventory };
  return NextResponse.json({ db, user: user ?? null });
});
