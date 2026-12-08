"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { money } from "@/lib/format";
import { canMake } from "@/lib/queries";
import { useStore } from "@/lib/store";
import type { Drink } from "@/lib/types";
import { DrinkArt } from "./DrinkArt";
import { Stars } from "./Stars";

// One drink in a results grid, laid out like a product: picture, name, rating, price, one action.
export function DrinkCard({ drink, note }: { drink: Drink; note?: string }) {
  const { look, user, toggleFavorite } = useStore();
  const router = useRouter();
  const pathname = usePathname();
  const [busy, setBusy] = useState(false);
  const saved = look.isFavorite(drink.drink_id);
  const ready = user ? canMake(look, drink.drink_id) : false;
  const href = `/drinks/${drink.drink_id}`;

  return (
    <article className="card">
      <Link href={href} className="card-art" tabIndex={-1} aria-hidden="true">
        <DrinkArt drink={drink} />
      </Link>
      <div className="card-body">
        {note ? <p className="card-note">{note}</p> : null}
        <h3 className="card-title">
          <Link href={href}>{drink.name}</Link>
        </h3>
        <p className="card-sub">
          <span className={drink.is_alcoholic ? "kind alc" : "kind"}>{drink.is_alcoholic ? "Cocktail" : "Mocktail"}</span>
          {drink.flavor_profile}, {drink.make_difficulty.toLowerCase()}
        </p>
        <p className="card-rating">
          <Stars value={Math.round(drink.avg_rating)} />
          <span>{drink.review_count === 0 ? "No reviews" : `${drink.avg_rating.toFixed(1)} (${drink.review_count})`}</span>
        </p>
        {drink.estimated_cost == null ? (
          <p className="card-price none">Not priced yet</p>
        ) : (
          <p className="card-price">
            <PriceTag amount={drink.estimated_cost} />
            <span className="per">per drink</span>
          </p>
        )}
        {ready ? <p className="card-ready">You can make this now</p> : null}
        <button
          className={saved ? "pill saved" : "pill"}
          type="button"
          aria-pressed={saved}
          disabled={busy}
          onClick={async () => {
            if (!user) {
              router.push(`/login?next=${encodeURIComponent(pathname)}`);
              return;
            }
            setBusy(true);
            const message = await toggleFavorite(drink.drink_id);
            setBusy(false);
            if (message) window.alert(message);
          }}
        >
          {saved ? "Saved to favorites" : "Save to favorites"}
        </button>
      </div>
    </article>
  );
}

/** "$2.34" with the cents set small, the way store prices are printed. */
export function PriceTag({ amount }: { amount: number }) {
  const [dollars, cents] = money(amount).replace("$", "").split(".");
  return (
    <span className="tag" aria-label={money(amount)}>
      <sup>$</sup>
      {dollars}
      <sup>{cents}</sup>
    </span>
  );
}
