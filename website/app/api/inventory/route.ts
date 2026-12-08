// PUT /api/inventory     { ingredient_id, quantity }  (runs SQL.setInventory)
// DELETE /api/inventory  { ingredient_id }            (runs SQL.removeInventory)
import { NextResponse } from "next/server";
import { run } from "@/lib/server/db";
import { amount, body, id } from "@/lib/server/input";
import { handle, requireUser } from "@/lib/server/session";

export const PUT = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  await run("setInventory", {
    user_id,
    ingredient_id: id(input.ingredient_id, "Ingredient"),
    quantity: amount(input.quantity, "Quantity", { allowZero: true }),
  });
  return NextResponse.json({ ok: true });
});

export const DELETE = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  await run("removeInventory", { user_id, ingredient_id: id(input.ingredient_id, "Ingredient") });
  return NextResponse.json({ ok: true });
});
