"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { QueryNote } from "@/components/QueryNote";
import { formatQty, money } from "@/lib/format";
import { pantryValue } from "@/lib/queries";
import { useStore } from "@/lib/store";
import type { Ingredient } from "@/lib/types";

function priceNote(ingredient: Ingredient): string {
  if (ingredient.package_price == null || ingredient.package_amount == null) return "no price yet";
  return `${money(ingredient.package_price)} for ${formatQty(ingredient.package_amount)} ${ingredient.base_unit}`;
}

export default function InventoryPage() {
  const { db, look, user, setInventory, removeInventory } = useStore();
  const [ingredientId, setIngredientId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [drafts, setDrafts] = useState<Record<number, string>>({});

  const ingredients = useMemo(() => db.ingredients.slice().sort((a, b) => a.name.localeCompare(b.name)), [db.ingredients]);
  const chosen = ingredientId ? look.ingredient(Number(ingredientId)) : undefined;

  async function act(work: () => Promise<string | null>) {
    setBusy(true);
    const message = await work();
    setBusy(false);
    setError(message);
    return message;
  }

  if (!user) {
    return (
      <div className="shell">
        <div className="page-head">
          <div>
            <h1>Inventory</h1>
            <p>Log in to keep track of the ingredients on your shelf.</p>
          </div>
        </div>
        <Link className="btn primary" href="/login?next=/inventory">
          Log in
        </Link>
      </div>
    );
  }

  const rows = db.inventory
    .map((row) => ({ ...row, ingredient: look.ingredient(row.ingredient_id) }))
    .filter((row): row is typeof row & { ingredient: Ingredient } => row.ingredient != null)
    .sort((a, b) => a.ingredient.name.localeCompare(b.ingredient.name));
  const owned = new Set(rows.map((row) => row.ingredient_id));

  return (
    <div className="shell stack">
      <div className="page-head">
        <div>
          <h1>Inventory</h1>
          <p>
            {rows.length} ingredient{rows.length === 1 ? "" : "s"} on {user.username}’s shelf, worth about{" "}
            <b>{money(pantryValue(db, look))}</b> at current prices.
          </p>
        </div>
      </div>
      {error ? <p className="error">{error}</p> : null}
      <form
        className="panel stack"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!(await act(() => setInventory(Number(ingredientId), Number(quantity))))) {
            setIngredientId("");
            setQuantity("");
          }
        }}
      >
        <h2>Add an ingredient</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="ingredient">Ingredient</label>
            <select id="ingredient" value={ingredientId} onChange={(event) => setIngredientId(event.target.value)} required>
              <option value="">Choose</option>
              {ingredients.map((ingredient) => (
                <option key={ingredient.ingredient_id} value={ingredient.ingredient_id} disabled={owned.has(ingredient.ingredient_id)}>
                  {ingredient.name}
                  {ingredient.is_alcoholic ? " (alcoholic)" : ""}
                </option>
              ))}
            </select>
            {chosen ? <span className="tiny muted">Counted in {chosen.base_unit}; {priceNote(chosen)}.</span> : null}
          </div>
          <div className="field">
            <label htmlFor="quantity">Amount{chosen ? ` (${chosen.base_unit})` : ""}</label>
            <input id="quantity" inputMode="decimal" placeholder="750" value={quantity} onChange={(event) => setQuantity(event.target.value)} required />
          </div>
        </div>
        <button className="btn primary" type="submit" disabled={busy}>
          Add to shelf
        </button>
      </form>

      <div className="panel">
        <h2>On hand</h2>
        {rows.length === 0 ? <p className="muted">Nothing stocked yet.</p> : null}
        <table className="table">
          <thead>
            <tr>
              <th>Ingredient</th>
              <th>On hand</th>
              <th>Value</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const { ingredient } = row;
              const draft = drafts[row.ingredient_id] ?? formatQty(row.quantity);
              return (
                <tr key={row.ingredient_id}>
                  <td>
                    {ingredient.name}{" "}
                    {ingredient.is_alcoholic ? <span className="badge alc">Alcohol</span> : <span className="badge">Nonalcoholic</span>}
                  </td>
                  <td>
                    <div className="inline">
                      <input
                        aria-label={`${ingredient.name} amount`}
                        style={{ width: 90 }}
                        inputMode="decimal"
                        value={draft}
                        onChange={(event) => setDrafts({ ...drafts, [row.ingredient_id]: event.target.value })}
                      />
                      <span className="muted">{ingredient.base_unit}</span>
                      <button
                        className="btn small"
                        type="button"
                        disabled={busy}
                        onClick={async () => {
                          if (!(await act(() => setInventory(row.ingredient_id, Number(draft))))) {
                            setDrafts(({ [row.ingredient_id]: _, ...rest }) => rest);
                          }
                        }}
                      >
                        Update
                      </button>
                    </div>
                  </td>
                  <td>{ingredient.price_per_unit == null ? <span className="muted">-</span> : money(row.quantity * ingredient.price_per_unit)}</td>
                  <td>
                    <button className="btn small danger" type="button" disabled={busy} onClick={() => void act(() => removeInventory(row.ingredient_id))}>
                      Remove
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <QueryNote title="SQL behind this page" names={["listInventory", "setInventory", "removeInventory"]} />
      </div>
    </div>
  );
}
