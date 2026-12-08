"use client";

import Link from "next/link";
import { DrinkCard } from "@/components/DrinkCard";
import { formatDate } from "@/lib/format";
import { useStore } from "@/lib/store";

export default function FavoritesPage() {
  const { db, look, user } = useStore();

  if (!user) {
    return (
      <div className="shell">
        <div className="page-head">
          <div>
            <h1>Favorites</h1>
            <p>Log in to see the drinks you’ve saved.</p>
          </div>
        </div>
        <Link className="btn primary" href="/login?next=/favorites">
          Log in
        </Link>
      </div>
    );
  }

  const saved = db.favorites
    .slice()
    .sort((a, b) => (a.date_saved < b.date_saved ? 1 : -1));

  return (
    <div className="shell">
      <div className="page-head">
        <div>
          <h1>Favorites</h1>
          <p>Drinks {user.username} has saved. Remove one with Saved on the card.</p>
        </div>
      </div>
      {saved.length === 0 ? (
        <div className="empty">
          <p>No favorites yet.</p>
          <p>
            <Link href="/">Browse drinks</Link>
          </p>
        </div>
      ) : (
        <div className="grid">
          {saved.map((favorite) => {
            const drink = look.drink(favorite.drink_id);
            if (!drink) return null;
            return (
              <div key={favorite.drink_id} className="stack">
                <p className="tiny muted">Saved {formatDate(favorite.date_saved)}</p>
                <DrinkCard drink={drink} />
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
