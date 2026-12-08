// Server only: checks what the browser sent before it reaches MySQL.
import type { NextRequest } from "next/server";
import { UserFacingError } from "./db";

export async function body(request: NextRequest): Promise<Record<string, unknown>> {
  try {
    const value = await request.json();
    if (value && typeof value === "object") return value as Record<string, unknown>;
  } catch {
    /* fall through */
  }
  throw new UserFacingError("The request was not valid JSON.");
}

export function id(value: unknown, label: string): number {
  const number = Number(value);
  if (!Number.isInteger(number) || number <= 0) throw new UserFacingError(`${label} is missing or not a whole number.`);
  return number;
}

export function text(value: unknown, label: string, max: number, { required = true } = {}): string | null {
  const trimmed = typeof value === "string" ? value.trim() : "";
  if (!trimmed) {
    if (required) throw new UserFacingError(`${label} is required.`);
    return null;
  }
  if (trimmed.length > max) throw new UserFacingError(`${label} can be at most ${max} characters.`);
  return trimmed;
}

export function amount(value: unknown, label: string, { allowZero = false } = {}): number {
  const number = Number(value);
  if (!Number.isFinite(number) || number < 0 || (!allowZero && number === 0)) {
    throw new UserFacingError(`${label} must be a number above ${allowZero ? "or equal to " : ""}0.`);
  }
  return Math.round(number * 1000) / 1000; // DECIMAL(12,3)
}

export function oneOf<T extends string>(value: unknown, label: string, options: readonly T[]): T {
  if (typeof value === "string" && (options as readonly string[]).includes(value)) return value as T;
  throw new UserFacingError(`${label} must be one of: ${options.join(", ")}.`);
}
