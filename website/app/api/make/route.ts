// POST /api/make  { drink_id }  "I made this": runs SQL.makeDrink, which takes the recipe out of your inventory.
import { NextResponse } from "next/server";
import { run } from "@/lib/server/db";
import { body, id } from "@/lib/server/input";
import { handle, requireUser } from "@/lib/server/session";

export const POST = handle(async (request) => {
  const user_id = requireUser(request);
  await run("makeDrink", { user_id, drink_id: id((await body(request)).drink_id, "Drink") });
  return NextResponse.json({ ok: true });
});
