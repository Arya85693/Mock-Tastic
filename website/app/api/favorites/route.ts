// POST /api/favorites  { drink_id, saved }  saves or unsaves a drink for the logged-in user.
import { NextResponse } from "next/server";
import { run } from "@/lib/server/db";
import { body, id } from "@/lib/server/input";
import { handle, requireUser } from "@/lib/server/session";

export const POST = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  const drink_id = id(input.drink_id, "Drink");
  if (input.saved) {
    await run("addFavorite", { user_id, drink_id }).catch((error) => {
      if (error?.status === 409) return { insertId: 0, affectedRows: 0 }; // already saved
      throw error;
    });
  } else {
    await run("removeFavorite", { user_id, drink_id });
  }
  return NextResponse.json({ ok: true });
});
