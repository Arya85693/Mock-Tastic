// POST /api/reviews  { drink_id, rating, comment }   (runs SQL.addReview)
// PATCH /api/reviews { review_id, rating, comment }  (runs SQL.updateReview)
// DELETE /api/reviews { review_id }                  (runs SQL.deleteReview)
import { NextResponse } from "next/server";
import { run, UserFacingError } from "@/lib/server/db";
import { body, id, text } from "@/lib/server/input";
import { handle, requireUser } from "@/lib/server/session";

function rating(value: unknown): number {
  const number = Number(value);
  if (!Number.isInteger(number) || number < 1 || number > 5) throw new UserFacingError("Pick a rating from 1 to 5.");
  return number;
}

export const POST = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  await run("addReview", {
    user_id,
    drink_id: id(input.drink_id, "Drink"),
    rating: rating(input.rating),
    comment: text(input.comment, "Comment", 500, { required: false }),
  }).catch((error) => {
    if (error?.status === 409) throw new UserFacingError("You've already reviewed this drink. Edit your review instead.", 409);
    throw error;
  });
  return NextResponse.json({ ok: true });
});

export const PATCH = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  const { affectedRows } = await run("updateReview", {
    user_id,
    review_id: id(input.review_id, "Review"),
    rating: rating(input.rating),
    comment: text(input.comment, "Comment", 500, { required: false }),
  });
  if (affectedRows === 0) throw new UserFacingError("That review isn't yours, or it no longer exists.", 404);
  return NextResponse.json({ ok: true });
});

export const DELETE = handle(async (request) => {
  const user_id = requireUser(request);
  const input = await body(request);
  const { affectedRows } = await run("deleteReview", { user_id, review_id: id(input.review_id, "Review") });
  if (affectedRows === 0) throw new UserFacingError("That review isn't yours, or it no longer exists.", 404);
  return NextResponse.json({ ok: true });
});
