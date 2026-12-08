"use client";

// The pages' window onto MySQL: loads everything from GET /api/data, and sends each change to an
// API route, then reloads so the page shows what the database now holds (ratings from triggers etc.).
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { buildLookup, type Lookup } from "./queries";
import type { Database, DrinkDraft, User } from "./types";

type Result = string | null; // an error message, or null when it worked

type StoreValue = {
  db: Database;
  look: Lookup;
  user: User | null;
  reload: () => Promise<void>;
  register: (input: { username: string; email: string; password: string }) => Promise<Result>;
  login: (username: string, password: string) => Promise<Result>;
  logout: () => Promise<Result>;
  toggleFavorite: (drinkId: number) => Promise<Result>;
  saveDrink: (draft: DrinkDraft, drinkId?: number) => Promise<{ error: Result; drinkId?: number }>;
  deleteDrink: (drinkId: number) => Promise<Result>;
  makeDrink: (drinkId: number) => Promise<Result>;
  addReview: (drinkId: number, rating: number, comment: string) => Promise<Result>;
  updateReview: (reviewId: number, rating: number, comment: string) => Promise<Result>;
  deleteReview: (reviewId: number) => Promise<Result>;
  setInventory: (ingredientId: number, quantity: number) => Promise<Result>;
  removeInventory: (ingredientId: number) => Promise<Result>;
};

const StoreContext = createContext<StoreValue | null>(null);

async function call(method: string, url: string, payload?: unknown): Promise<{ error: Result; data: Record<string, unknown> }> {
  try {
    const response = await fetch(url, {
      method,
      headers: payload === undefined ? undefined : { "Content-Type": "application/json" },
      body: payload === undefined ? undefined : JSON.stringify(payload),
      cache: "no-store",
    });
    const data = (await response.json().catch(() => ({}))) as Record<string, unknown>;
    if (!response.ok) return { error: typeof data.error === "string" ? data.error : `Request failed (${response.status}).`, data };
    return { error: null, data };
  } catch {
    return { error: "Can't reach the website server. Is npm run dev still running?", data: {} };
  }
}

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [db, setDb] = useState<Database | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    const { error, data } = await call("GET", "/api/data");
    if (error) {
      setLoadError(error);
      return;
    }
    setLoadError(null);
    setDb(data.db as Database);
    setUser((data.user as User | null) ?? null);
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const look = useMemo(() => (db ? buildLookup(db) : null), [db]);

  if (loadError && !db) return <SetupProblem message={loadError} onRetry={reload} />;
  if (!db || !look) {
    return (
      <div className="boot">
        <p>Loading drinks from MySQL…</p>
      </div>
    );
  }

  // Runs a change, then reloads from MySQL when it worked.
  const change = async (method: string, url: string, payload: unknown): Promise<Result> => {
    const { error } = await call(method, url, payload);
    if (!error) await reload();
    return error;
  };
  const needUser = (action: string): Result => (user ? null : `Log in to ${action}.`);

  const value: StoreValue = {
    db,
    look,
    user,
    reload,
    register: (input) => change("POST", "/api/auth", { action: "register", ...input }),
    login: (username, password) => change("POST", "/api/auth", { action: "login", username, password }),
    logout: () => change("POST", "/api/auth", { action: "logout" }),
    toggleFavorite: async (drinkId) =>
      needUser("save favorites") ?? change("POST", "/api/favorites", { drink_id: drinkId, saved: !look.isFavorite(drinkId) }),
    saveDrink: async (draft, drinkId) => {
      const missing = needUser("save a recipe");
      if (missing) return { error: missing };
      const { error, data } = await call(drinkId ? "PUT" : "POST", "/api/drinks", { drink_id: drinkId, draft });
      if (error) return { error };
      await reload();
      return { error: null, drinkId: Number(data.drink_id) };
    },
    deleteDrink: async (drinkId) => needUser("delete a recipe") ?? change("DELETE", "/api/drinks", { drink_id: drinkId }),
    makeDrink: async (drinkId) => needUser("make a drink") ?? change("POST", "/api/make", { drink_id: drinkId }),
    addReview: async (drinkId, rating, comment) =>
      needUser("review a drink") ?? change("POST", "/api/reviews", { drink_id: drinkId, rating, comment }),
    updateReview: async (reviewId, rating, comment) =>
      needUser("edit a review") ?? change("PATCH", "/api/reviews", { review_id: reviewId, rating, comment }),
    deleteReview: async (reviewId) => needUser("delete a review") ?? change("DELETE", "/api/reviews", { review_id: reviewId }),
    setInventory: async (ingredientId, quantity) =>
      needUser("update your inventory") ?? change("PUT", "/api/inventory", { ingredient_id: ingredientId, quantity }),
    removeInventory: async (ingredientId) =>
      needUser("update your inventory") ?? change("DELETE", "/api/inventory", { ingredient_id: ingredientId }),
  };

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

/** Shown instead of the site when the first load from MySQL fails, with what to fix. */
function SetupProblem({ message, onRetry }: { message: string; onRetry: () => Promise<void> }) {
  return (
    <div className="shell stack setup">
      <div className="page-head">
        <div>
          <h1>The site can’t load its data yet</h1>
          <p>It reads everything from your MySQL database, and this step failed:</p>
        </div>
      </div>
      <p className="error">{message}</p>
      <p className="muted">Fix that, then try again. Setup steps are in website/README.md.</p>
      <p>
        <button className="btn primary" type="button" onClick={() => void onRetry()}>
          Try again
        </button>
      </p>
    </div>
  );
}

export function useStore(): StoreValue {
  const value = useContext(StoreContext);
  if (!value) throw new Error("useStore must be used within StoreProvider");
  return value;
}
