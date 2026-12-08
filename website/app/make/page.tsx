"use client";

import Link from "next/link";
import { useMemo } from "react";
import { DrinkCard } from "@/components/DrinkCard";
import { QueryNote } from "@/components/QueryNote";
import { cost, formatQty } from "@/lib/format";
import { missingIngredients } from "@/lib/queries";
import { useStore } from "@/lib/store";

const NEAR_LIMIT = 30; // how many "almost" drinks to list

export default function MakePage() {
  const { db, look, user } = useStore();

  const { ready, close } = useMemo(() => {
    const ranked = db.drinks
      .filter((drink) => look.lines(drink.drink_id).length > 0)
      .map((drink) => ({ drink, missing: missingIngredients(look, drink.drink_id) }))
      .sort((a, b) => a.missing.length - b.missing.length || a.drink.name.localeCompare(b.drink.name));
    return {
      ready: ranked.filter((row) => row.missing.length === 0),
      close: ranked.filter((row) => row.missing.length > 0 && row.missing.length <= 2),
    };
  }, [db.drinks, look]);

  if (!user) {
    return (
      <div className="shell">
        <div className="page-head">
          <div>
            <h1>What you can make</h1>
            <p>Log in to check every recipe against the ingredients on your shelf.</p>
          </div>
        </div>
        <Link className="btn primary" href="/login?next=/make">
          Log in
        </Link>
      </div>
    );
  }

  return (
    <div className="shell stack">
      <div className="page-head">
        <div>
          <h1>What {user.username} can make</h1>
          <p>
            A drink counts when your inventory covers every ingredient that isn’t optional. {ready.length} ready now,{" "}
            {close.length} one or two ingredients away.
          </p>
        </div>
      </div>
      <section>
        <h2>Ready now</h2>
        {ready.length === 0 ? (
          <div className="empty">
            <p>Nothing matches the shelf yet.</p>
            <p>
              <Link href="/inventory">Add ingredients</Link>
            </p>
          </div>
        ) : (
          <div className="grid">
            {ready.map(({ drink }) => (
              <DrinkCard key={drink.drink_id} drink={drink} />
            ))}
          </div>
        )}
      </section>
      <section className="stack">
        <h2>Almost</h2>
        {close.length === 0 ? <p className="muted">No near matches.</p> : null}
        {close.slice(0, NEAR_LIMIT).map(({ drink, missing }) => (
          <article className="panel" key={drink.drink_id}>
            <div className="row-actions">
              <h2 style={{ margin: 0 }}>
                <Link href={`/drinks/${drink.drink_id}`}>{drink.name}</Link>
              </h2>
              <span className="muted">{cost(drink.estimated_cost)}</span>
            </div>
            <ul className="missing">
              {missing.map((item) => (
                <li key={item.ingredient_id}>
                  {item.name}:{" "}
                  {item.need == null ? "the recipe gives no amount" : `need ${formatQty(item.need - item.have)} ${item.unit} more`}
                </li>
              ))}
            </ul>
          </article>
        ))}
        {close.length > NEAR_LIMIT ? <p className="muted">And {close.length - NEAR_LIMIT} more.</p> : null}
      </section>
      <QueryNote title="SQL behind this page" names={["listInventory", "listRecipeLines", "makeDrink"]} />
    </div>
  );
}
