// POST /api/auth  { action: "login" | "register" | "logout", ... }
import bcrypt from "bcryptjs";
import { NextResponse } from "next/server";
import { rows, run, UserFacingError } from "@/lib/server/db";
import { body, text } from "@/lib/server/input";
import { endSession, handle, startSession } from "@/lib/server/session";

export const POST = handle(async (request) => {
  const input = await body(request);

  if (input.action === "logout") {
    const response = NextResponse.json({ ok: true });
    endSession(response);
    return response;
  }

  if (input.action === "login") {
    const username = text(input.username, "Username", 45)!;
    const password = typeof input.password === "string" ? input.password : "";
    const [user] = await rows<{ user_id: number; password_hash: string }>("findUserByUsername", { username });
    // Same message either way, so the page doesn't reveal which usernames exist.
    if (!user || !(await bcrypt.compare(password, user.password_hash))) {
      throw new UserFacingError("Wrong username or password.", 401);
    }
    const response = NextResponse.json({ ok: true });
    startSession(response, user.user_id);
    return response;
  }

  if (input.action === "register") {
    const username = text(input.username, "Username", 45)!;
    const email = text(input.email, "Email", 100)!;
    const password = typeof input.password === "string" ? input.password : "";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new UserFacingError("Enter a valid email address.");
    if (password.length < 8) throw new UserFacingError("Use a password of at least 8 characters.");
    const password_hash = await bcrypt.hash(password, 10);
    const { insertId } = await run("createUser", { username, email, password_hash }).catch((error) => {
      if (error instanceof UserFacingError && error.status === 409) {
        throw new UserFacingError("That username or email is already registered.", 409);
      }
      throw error;
    });
    const response = NextResponse.json({ ok: true });
    startSession(response, insertId);
    return response;
  }

  throw new UserFacingError("Unknown action.");
});
