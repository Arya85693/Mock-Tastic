// POST /api/drinks    { draft }            create a drink and its lines in one transaction
// PUT /api/drinks     { drink_id, draft }  edit a drink you created, in one transaction
// DELETE /api/drinks  { drink_id }         delete a drink you created
import type { PoolConnection } from "mysql2/promise";
import { NextResponse } from "next/server";
import { run, transaction, UserFacingError } from "@/lib/server/db";
import { amount, body, id, oneOf, text } from "@/lib/server/input";
import { handle, requireUser } from "@/lib/server/session";
import { DIFFICULTIES, FLAVORS } from "@/lib/types";

function drinkFields(value: unknown) {
  const draft = (value ?? {}) as Record<string, unknown>;
  const fields = {
    name: text(draft.name, "Name", 150)!,
    category: text(draft.category, "Category", 100)!,
    flavor_profile: oneOf(draft.flavor_profile, "Flavor", FLAVORS),
    make_difficulty: oneOf(draft.make_difficulty, "Difficulty", DIFFICULTIES),
    is_alcoholic: draft.is_alcoholic ? 1 : 0,
    glass: text(draft.glass, "Glass", 100, { required: false }),
    instructions: text(draft.instructions, "Instructions", 4000)!,
  };
  const rawLines = Array.isArray(draft.lines) ? draft.lines : [];
  if (rawLines.length === 0) throw new UserFacingError("Add at least one ingredient.");
  const seen = new Set<number>();
  const lines = rawLines.map((raw, index) => {
    const line = (raw ?? {}) as Record<string, unknown>;
    const ingredient_id = id(line.ingredient_id, `Ingredient on line ${index + 1}`);
    if (seen.has(ingredient_id)) throw new UserFacingError("Each ingredient can appear only once in a recipe.");
    seen.add(ingredient_id);
    return {
      ingredient_id,
      quantity: amount(line.quantity, `Amount on line ${index + 1}`),
      display_measure: text(line.display_measure, `Measure on line ${index + 1}`, 100, { required: false }),
      is_optional: line.is_optional ? 1 : 0,
    };
  });
  return { fields, lines };
}

async function saveLines(connection: PoolConnection, drink_id: number, lines: ReturnType<typeof drinkFields>["lines"]) {
  for (const line of lines) await run("addRecipeLine", { drink_id, ...line }, connection);
}

export const POST = handle(async (request) => {
  const created_by = requireUser(request);
  const { fields, lines } = drinkFields((await body(request)).draft);
  const drink_id = await transaction(async (connection) => {
    const { insertId } = await run("createDrink", { ...fields, created_by }, connection).catch((error) => {
      if (error?.status === 409) throw new UserFacingError("A drink with that name already exists.", 409);
      throw error;
    });
    if (!insertId) throw new UserFacingError("SQL.createDrink must be a single INSERT so the new drink_id can be read.", 500);
    await saveLines(connection, insertId, lines); // a bad line rolls back the drink too
    return insertId;
  });
  return NextResponse.json({ drink_id });
});

export const PUT = handle(async (request) => {
  const created_by = requireUser(request);
  const input = await body(request);
  const drink_id = id(input.drink_id, "Drink");
  const { fields, lines } = drinkFields(input.draft);
  await transaction(async (connection) => {
    const { affectedRows } = await run("updateDrink", { ...fields, drink_id, created_by }, connection);
    if (affectedRows === 0) throw new UserFacingError("Only the person who created this drink can edit it.", 403);
    await run("clearRecipeLines", { drink_id }, connection);
    await saveLines(connection, drink_id, lines);
  });
  return NextResponse.json({ drink_id });
});

export const DELETE = handle(async (request) => {
  const created_by = requireUser(request);
  const drink_id = id((await body(request)).drink_id, "Drink");
  const { affectedRows } = await run("deleteDrink", { drink_id, created_by });
  if (affectedRows === 0) throw new UserFacingError("Only the person who created this drink can delete it.", 403);
  return NextResponse.json({ ok: true });
});
