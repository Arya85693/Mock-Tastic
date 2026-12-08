"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { QueryNote } from "@/components/QueryNote";
import { useStore } from "@/lib/store";
import { DIFFICULTIES, FLAVORS, type DrinkDraft } from "@/lib/types";

type LineInput = { ingredient_id: string; quantity: string; display_measure: string; is_optional: boolean };

const BLANK_LINE: LineInput = { ingredient_id: "", quantity: "", display_measure: "", is_optional: false };

export function DrinkForm({
  heading,
  submitLabel,
  initial,
  drinkId,
}: {
  heading: string;
  submitLabel: string;
  initial: DrinkDraft;
  drinkId?: number;
}) {
  const { db, look, saveDrink } = useStore();
  const router = useRouter();
  const [draft, setDraft] = useState(initial);
  const [lines, setLines] = useState<LineInput[]>(
    initial.lines.length
      ? initial.lines.map((line) => ({
          ingredient_id: String(line.ingredient_id),
          quantity: line.quantity == null ? "" : String(line.quantity),
          display_measure: line.display_measure,
          is_optional: line.is_optional === 1,
        }))
      : [{ ...BLANK_LINE }],
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ingredients = useMemo(() => db.ingredients.slice().sort((a, b) => a.name.localeCompare(b.name)), [db.ingredients]);
  const categories = useMemo(() => Array.from(new Set(db.drinks.map((drink) => drink.category))).sort(), [db.drinks]);
  const editLine = (index: number, change: Partial<LineInput>) =>
    setLines((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, ...change } : row)));

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    const result = await saveDrink(
      {
        ...draft,
        lines: lines
          .filter((line) => line.ingredient_id || line.quantity || line.display_measure)
          .map((line) => ({
            ingredient_id: Number(line.ingredient_id),
            quantity: line.quantity === "" ? null : Number(line.quantity),
            display_measure: line.display_measure,
            is_optional: line.is_optional ? 1 : 0,
          })),
      },
      drinkId,
    );
    setBusy(false);
    if (result.error) {
      setError(result.error);
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    router.push(`/drinks/${result.drinkId}`);
  }

  return (
    <form className="shell stack" onSubmit={submit}>
      <div className="page-head">
        <div>
          <h1>{heading}</h1>
          <p>The drink and all its ingredients are saved together. If one line is wrong, nothing is saved.</p>
        </div>
      </div>
      {error ? <p className="error">{error}</p> : null}
      <div className="panel stack">
        <div className="form-grid">
          <div className="field">
            <label htmlFor="name">Name</label>
            <input id="name" maxLength={150} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} required />
          </div>
          <div className="field">
            <label htmlFor="category">Category</label>
            <input
              id="category"
              list="categories"
              maxLength={100}
              value={draft.category}
              onChange={(event) => setDraft({ ...draft, category: event.target.value })}
              required
            />
            <datalist id="categories">
              {categories.map((category) => (
                <option key={category} value={category} />
              ))}
            </datalist>
          </div>
          <div className="field">
            <label htmlFor="flavor">Flavor profile</label>
            <select
              id="flavor"
              value={draft.flavor_profile}
              onChange={(event) => setDraft({ ...draft, flavor_profile: event.target.value as DrinkDraft["flavor_profile"] })}
            >
              {FLAVORS.map((flavor) => (
                <option key={flavor}>{flavor}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="difficulty">Difficulty</label>
            <select
              id="difficulty"
              value={draft.make_difficulty}
              onChange={(event) => setDraft({ ...draft, make_difficulty: event.target.value as DrinkDraft["make_difficulty"] })}
            >
              {DIFFICULTIES.map((difficulty) => (
                <option key={difficulty}>{difficulty}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="glass">Glass (optional)</label>
            <input id="glass" maxLength={100} placeholder="Highball" value={draft.glass} onChange={(event) => setDraft({ ...draft, glass: event.target.value })} />
          </div>
          <fieldset className="field" style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="label" style={{ marginBottom: 6 }}>
              Alcohol
            </legend>
            <div className="inline">
              <label className="checks">
                <input type="radio" name="alcohol" checked={draft.is_alcoholic === 1} onChange={() => setDraft({ ...draft, is_alcoholic: 1 })} />
                Cocktail
              </label>
              <label className="checks">
                <input type="radio" name="alcohol" checked={draft.is_alcoholic === 0} onChange={() => setDraft({ ...draft, is_alcoholic: 0 })} />
                Mocktail
              </label>
            </div>
          </fieldset>
          <div className="field span-2">
            <label htmlFor="instructions">Instructions</label>
            <textarea
              id="instructions"
              maxLength={4000}
              value={draft.instructions}
              onChange={(event) => setDraft({ ...draft, instructions: event.target.value })}
              required
            />
          </div>
        </div>
        <h2>Ingredients</h2>
        <p className="muted tiny">
          Amounts are in each ingredient’s own unit (ml, g or each), so the cost and your shelf can be checked. “As written” is
          the line shown to readers, like “1 1/2 oz gin”.
        </p>
        {lines.map((line, index) => {
          const unit = look.ingredient(Number(line.ingredient_id))?.base_unit;
          return (
            <div className="line" key={index}>
              <select aria-label={`Ingredient ${index + 1}`} value={line.ingredient_id} onChange={(event) => editLine(index, { ingredient_id: event.target.value })}>
                <option value="">Ingredient</option>
                {ingredients.map((ingredient) => (
                  <option key={ingredient.ingredient_id} value={ingredient.ingredient_id}>
                    {ingredient.name}
                    {ingredient.is_alcoholic ? " (alcoholic)" : ""}
                  </option>
                ))}
              </select>
              <input
                aria-label={`Amount ${index + 1}`}
                inputMode="decimal"
                placeholder={unit ? `Amount in ${unit}` : "Amount"}
                value={line.quantity}
                onChange={(event) => editLine(index, { quantity: event.target.value })}
              />
              <input
                aria-label={`As written ${index + 1}`}
                placeholder="As written (optional)"
                maxLength={100}
                value={line.display_measure}
                onChange={(event) => editLine(index, { display_measure: event.target.value })}
              />
              <label className="checks tiny">
                <input type="checkbox" checked={line.is_optional} onChange={(event) => editLine(index, { is_optional: event.target.checked })} />
                Optional
              </label>
              <button className="btn small danger" type="button" onClick={() => setLines((current) => current.filter((_, rowIndex) => rowIndex !== index))}>
                Remove
              </button>
            </div>
          );
        })}
        <div className="row-actions">
          <button className="btn small" type="button" onClick={() => setLines((current) => [...current, { ...BLANK_LINE }])}>
            Add ingredient
          </button>
          <button className="btn primary" type="submit" disabled={busy}>
            {busy ? "Saving…" : submitLabel}
          </button>
        </div>
        <QueryNote title="SQL behind saving" names={drinkId ? ["updateDrink", "clearRecipeLines", "addRecipeLine"] : ["createDrink", "addRecipeLine"]} />
      </div>
    </form>
  );
}
