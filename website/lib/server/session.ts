// Server only: who is logged in. The cookie holds the user id plus a signature, so it can't be forged.
import { createHmac, timingSafeEqual } from "node:crypto";
import type { NextRequest, NextResponse } from "next/server";
import { NextResponse as Response } from "next/server";
import { UserFacingError } from "./db";

const COOKIE = "mt_session";
const WEEK = 60 * 60 * 24 * 7;

function secret(): string {
  const value = process.env.SESSION_SECRET;
  if (!value || value.length < 16) {
    throw new UserFacingError("SESSION_SECRET is missing from website/.env.local (see website/README.md).", 500);
  }
  return value;
}

function sign(userId: number): string {
  return createHmac("sha256", secret()).update(String(userId)).digest("hex");
}

/** The logged-in user's id, or null. */
export function sessionUserId(request: NextRequest): number | null {
  const raw = request.cookies.get(COOKIE)?.value;
  if (!raw) return null;
  const [id, signature] = raw.split(".");
  const userId = Number(id);
  if (!Number.isInteger(userId) || !signature) return null;
  const expected = Buffer.from(sign(userId));
  const given = Buffer.from(signature);
  return expected.length === given.length && timingSafeEqual(expected, given) ? userId : null;
}

export function requireUser(request: NextRequest): number {
  const userId = sessionUserId(request);
  if (userId == null) throw new UserFacingError("Log in first.", 401);
  return userId;
}

export function startSession(response: NextResponse, userId: number) {
  response.cookies.set(COOKIE, `${userId}.${sign(userId)}`, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: WEEK,
  });
}

export function endSession(response: NextResponse) {
  response.cookies.set(COOKIE, "", { httpOnly: true, sameSite: "lax", path: "/", maxAge: 0 });
}

/** Wraps a route so errors come back as { error } with the right status. */
export function handle(work: (request: NextRequest, context: { params: Promise<Record<string, string>> }) => Promise<NextResponse>) {
  return async (request: NextRequest, context: { params: Promise<Record<string, string>> }) => {
    try {
      return await work(request, context);
    } catch (error) {
      if (error instanceof UserFacingError) return Response.json({ error: error.message }, { status: error.status });
      console.error(error);
      return Response.json({ error: "Something went wrong on the server. See the terminal running npm run dev." }, { status: 500 });
    }
  };
}
