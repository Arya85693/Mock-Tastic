"use client";

import { useMemo, useState } from "react";
import { QueryNote } from "@/components/QueryNote";
import { cost, measure } from "@/lib/format";
import { canMake, costLines } from "@/lib/queries";
import { useStore } from "@/lib/store";

export default function ComparePage() {
  const { db, look, user } = useStore();
  const drinks = useMemo(() => db.drinks.slice().sort((a, b) => a.name.localeCompare(b.name)), [db.drinks]);
  const [leftId, setLeftId] = useState(String(drinks[0]?.drink_id ?? ""));
  const [rightId, setRightId] = useState(String(drinks[1]?.drink_id ?? drinks[0]?.drink_id ?? ""));
  const left = db.drinks.find((drink) => String(drink.drink_id) === leftId) ?? null;
  const right = db.drinks.find((drink) => String(drink.drink_id) === rightId) ?? null;

  const column = (drink: NonNullable<typeof left>) => ({ drink, lines: costLines(look, drink.drink_id) });
  const a = left ? column(left) : null;
  const b = right ? column(right) : null;
  const cheaper = (x: number | null, y: number | null) => x != null && y != null && x < y;
  const rating = (drink: NonNullable<typeof left>) =>
    drink.review_count === 0 ? "-" : `${drink.avg_rating.toFixed(1)} (${drink.review_count})`;

  return (
    <div className="shell stack">
      <div className="page-head">
        <div>
          <h1>Compare recipes</h1>
          <p>Set two drinks side by side on cost, rating, difficulty, and whether your shelf can cover them.</p>
        </div>
      </div>
      <div className="form-grid">
        <div className="field">
          <label htmlFor="left">First drink</label>
          <select id="left" value={leftId} onChange={(event) => setLeftId(event.target.value)}>
            {drinks.map((drink) => (
              <option key={drink.drink_id} value={drink.drink_id}>
                {drink.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="right">Second drink</label>
          <select id="right" value={rightId} onChange={(event) => setRightId(event.target.value)}>
            {drinks.map((drink) => (
              <option key={drink.drink_id} value={drink.drink_id}>
                {drink.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {a && b ? (
        <section className="panel">
          <div className="compare-grid">
            <div className="label">Name</div>
            <div>{a.drink.name}</div>
            <div>{b.drink.name}</div>
            <div className="label">Type</div>
            <div>{a.drink.is_alcoholic ? "Cocktail" : "Mocktail"}</div>
            <div>{b.drink.is_alcoholic ? "Cocktail" : "Mocktail"}</div>
            <div className="label">Flavor</div>
            <div>{a.drink.flavor_profile}</div>
            <div>{b.drink.flavor_profile}</div>
            <div className="label">Difficulty</div>
            <div>{a.drink.make_difficulty}</div>
            <div>{b.drink.make_difficulty}</div>
            <div className="label">Est. cost</div>
            <div className={cheaper(a.drink.estimated_cost, b.drink.estimated_cost) ? "cheaper" : undefined}>{cost(a.drink.estimated_cost)}</div>
            <div className={cheaper(b.drink.estimated_cost, a.drink.estimated_cost) ? "cheaper" : undefined}>{cost(b.drink.estimated_cost)}</div>
            <div className="label">Rating</div>
            <div>{rating(a.drink)}</div>
            <div>{rating(b.drink)}</div>
            <div className="label">Calories</div>
            <div>{a.drink.total_kcal == null ? "-" : `${Math.round(a.drink.total_kcal)} kcal`}</div>
            <div>{b.drink.total_kcal == null ? "-" : `${Math.round(b.drink.total_kcal)} kcal`}</div>
            <div className="label">Ingredients</div>
            {[a, b].map((side) => (
              <div key={side.drink.drink_id}>
                {side.lines.map((line) => (
                  <div key={line.ingredient_id}>
                    {line.display_measure || `${measure(line.quantity, line.base_unit)} ${line.name}`}
                  </div>
                ))}
              </div>
            ))}
            <div className="label">Your shelf</div>
            <div>{user ? (canMake(look, a.drink.drink_id) ? "Ready to make" : "Missing something") : "Log in to check"}</div>
            <div>{user ? (canMake(look, b.drink.drink_id) ? "Ready to make" : "Missing something") : "Log in to check"}</div>
          </div>
          <QueryNote title="SQL behind this page" names={["listDrinks", "listRecipeLines"]} />
        </section>
      ) : null}
    </div>
  );
}
