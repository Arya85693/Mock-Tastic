"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { DrinkArt } from "@/components/DrinkArt";
import { DrinkCard } from "@/components/DrinkCard";
import { QueryNote } from "@/components/QueryNote";
import { Stars } from "@/components/Stars";
import { canMake } from "@/lib/queries";
import { useStore } from "@/lib/store";
import type { Drink } from "@/lib/types";

const PAGE_SIZE = 48;
const DIFFICULTY_RANK: Record<Drink["make_difficulty"], number> = { Easy: 1, Medium: 2, Hard: 3 };

// Cost bands for the sidebar: [key, label, lowest, highest)
const COST_BANDS: [string, string, number, number][] = [
  ["u1", "Under $1", 0, 1],
  ["1-2", "$1 to $2", 1, 2],
  ["2-4", "$2 to $4", 2, 4],
  ["4p", "$4 and up", 4, Number.POSITIVE_INFINITY],
];

const byRating = (a: Drink, b: Drink) =>
  (b.review_count === 0 ? -1 : b.avg_rating) - (a.review_count === 0 ? -1 : a.avg_rating) ||
  b.review_count - a.review_count ||
  a.name.localeCompare(b.name);

function Browse() {
  const { db, look, user } = useStore();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const get = (key: string) => params.get(key) ?? "";
  const [showFilters, setShowFilters] = useState(false); // phones only: the sidebar folds away

  // Every filter lives in the address, so links, the header search and the back button all work.
  function set(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!("page" in changes)) next.delete("page");
    router.push(next.size ? `${pathname}?${next}` : pathname, { scroll: false });
  }

  const q = get("q");
  const type = get("type");
  const minRating = Number(get("rating")) || 0;
  const band = COST_BANDS.find(([key]) => key === get("cost"));
  const flavor = get("flavor");
  const difficulty = get("difficulty");
  const category = get("category");
  const ingredientId = get("ing");
  const onlyReady = get("ready") === "1" && user != null;
  const sort = get("sort") || "name";
  const filtered = [q, type, get("rating"), get("cost"), flavor, difficulty, category, ingredientId, get("ready")].some(Boolean);

  const flavors = useMemo(() => Array.from(new Set(db.drinks.map((drink) => drink.flavor_profile))).sort(), [db.drinks]);
  const categories = useMemo(() => Array.from(new Set(db.drinks.map((drink) => drink.category))).sort(), [db.drinks]);
  const ingredients = useMemo(() => db.ingredients.slice().sort((a, b) => a.name.localeCompare(b.name)), [db.ingredients]);

  const drinks = useMemo(() => {
    const query = q.trim().toLowerCase();
    const rows = db.drinks.filter((drink) => {
      if (type === "Cocktail" && drink.is_alcoholic !== 1) return false;
      if (type === "Mocktail" && drink.is_alcoholic !== 0) return false;
      if (minRating && (drink.review_count === 0 || drink.avg_rating < minRating)) return false;
      // A drink with an unknown cost can't be placed in a price band
      if (band && (drink.estimated_cost == null || drink.estimated_cost < band[2] || drink.estimated_cost >= band[3])) return false;
      if (flavor && drink.flavor_profile !== flavor) return false;
      if (difficulty && drink.make_difficulty !== difficulty) return false;
      if (category && drink.category !== category) return false;
      const lines = look.lines(drink.drink_id);
      if (ingredientId && !lines.some((line) => String(line.ingredient_id) === ingredientId)) return false;
      if (onlyReady && !canMake(look, drink.drink_id)) return false;
      if (!query) return true;
      const names = lines.map((line) => look.ingredient(line.ingredient_id)?.name ?? "");
      return [drink.name, drink.category, drink.flavor_profile, drink.instructions, ...names].join(" ").toLowerCase().includes(query);
    });
    const costOf = (drink: Drink) => drink.estimated_cost ?? Number.POSITIVE_INFINITY; // unpriced drinks last
    return rows.sort((a, b) => {
      if (sort === "cost") return costOf(a) - costOf(b) || a.name.localeCompare(b.name);
      if (sort === "rating") return byRating(a, b);
      if (sort === "difficulty") return DIFFICULTY_RANK[a.make_difficulty] - DIFFICULTY_RANK[b.make_difficulty] || a.name.localeCompare(b.name);
      return a.name.localeCompare(b.name);
    });
  }, [band, category, db.drinks, difficulty, flavor, ingredientId, look, minRating, onlyReady, q, sort, type]);

  const pages = Math.max(1, Math.ceil(drinks.length / PAGE_SIZE));
  const page = Math.min(pages, Math.max(1, Number(get("page")) || 1));
  const shown = drinks.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const goTo = (number: number) => {
    set({ page: number === 1 ? "" : String(number) });
    window.scrollTo({ top: 0 });
  };

  const shelves = useMemo(() => {
    // Four per shelf, and no drink on two shelves.
    const used = new Set<number>();
    const top = (rows: Drink[]) => {
      const picked = rows.filter((drink) => !used.has(drink.drink_id)).sort(byRating).slice(0, 4);
      picked.forEach((drink) => used.add(drink.drink_id));
      return picked;
    };
    return [
      { title: "Mocktails to try", link: "/?type=Mocktail", more: "See all mocktails", drinks: top(db.drinks.filter((d) => d.is_alcoholic === 0)) },
      {
        title: "Under $1 a drink",
        link: "/?cost=u1&sort=rating",
        more: "See all under $1",
        drinks: top(db.drinks.filter((d) => d.estimated_cost != null && d.estimated_cost < 1)),
      },
      { title: "Highest rated", link: "/?sort=rating", more: "See the top rated", drinks: top(db.drinks) },
      { title: "Easy to make", link: "/?difficulty=Easy&sort=rating", more: "See all easy drinks", drinks: top(db.drinks.filter((d) => d.make_difficulty === "Easy")) },
    ];
  }, [db.drinks]);

  const option = (key: string, value: string, label: React.ReactNode) => {
    const on = get(key) === value;
    return (
      <li key={value}>
        <button type="button" className={on ? "opt on" : "opt"} aria-pressed={on} onClick={() => set({ [key]: on ? "" : value })}>
          {label}
        </button>
      </li>
    );
  };

  const first = drinks.length === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const last = Math.min(page * PAGE_SIZE, drinks.length);

  return (
    <>
      {!filtered && sort === "name" && page === 1 ? (
        <section className="welcome">
          <div className="shell">
            <h1>Drinks you can make with what you already have.</h1>
            <p>
              {db.drinks.length} recipes, {db.drinks.filter((drink) => drink.is_alcoholic === 0).length} of them without alcohol, each
              priced from real store prices and checked against your own shelf.
            </p>
            <div className="shelves">
              {shelves.map((shelf) => (
                <section className="shelf" key={shelf.title}>
                  <h2>{shelf.title}</h2>
                  <div className="shelf-grid">
                    {shelf.drinks.map((drink) => (
                      <Link key={drink.drink_id} href={`/drinks/${drink.drink_id}`} className="shelf-item">
                        <span className="shelf-art">
                          <DrinkArt drink={drink} />
                        </span>
                        <span className="shelf-name">{drink.name}</span>
                      </Link>
                    ))}
                  </div>
                  <Link href={shelf.link} className="more">
                    {shelf.more}
                  </Link>
                </section>
              ))}
            </div>
          </div>
        </section>
      ) : null}

      <div className="results-bar">
        <div className="shell results-bar-inner">
          <p aria-live="polite">
            {drinks.length === 0 ? "No results" : `${first}-${last} of ${drinks.length} results`}
            {q ? (
              <>
                {" "}
                for <b className="query">“{q}”</b>
              </>
            ) : null}
          </p>
          <button
            type="button"
            className="filters-toggle"
            aria-expanded={showFilters}
            aria-controls="filters"
            onClick={() => setShowFilters((open) => !open)}
          >
            {showFilters ? "Hide filters" : "Filters"}
          </button>
          <div className="inline-field">
            <label htmlFor="sort">Sort by</label>
            <select id="sort" value={sort} onChange={(event) => set({ sort: event.target.value === "name" ? "" : event.target.value })}>
              <option value="name">Name</option>
              <option value="cost">Price: low to high</option>
              <option value="rating">Customer rating</option>
              <option value="difficulty">Easiest first</option>
            </select>
          </div>
        </div>
      </div>

      <div className="shell browse">
        <aside id="filters" className={showFilters ? "filters open" : "filters"} aria-label="Filter drinks">
          {filtered ? (
            <button type="button" className="clear" onClick={() => router.push(sort === "name" ? "/" : `/?sort=${sort}`)}>
              Clear all filters
            </button>
          ) : null}
          <section>
            <h2>Type</h2>
            <ul>
              {option("type", "Cocktail", "Cocktails")}
              {option("type", "Mocktail", "Mocktails")}
            </ul>
          </section>
          <section>
            <h2>Customer reviews</h2>
            <ul>
              {[4, 3].map((stars) =>
                option(
                  "rating",
                  String(stars),
                  <span className="opt-stars">
                    <Stars value={stars} /> and up
                  </span>,
                ),
              )}
            </ul>
          </section>
          <section>
            <h2>Cost per drink</h2>
            <ul>{COST_BANDS.map(([key, label]) => option("cost", key, label))}</ul>
          </section>
          <section>
            <h2>Flavor</h2>
            <ul>{flavors.map((item) => option("flavor", item, item))}</ul>
          </section>
          <section>
            <h2>Difficulty</h2>
            <ul>{["Easy", "Medium", "Hard"].map((item) => option("difficulty", item, item))}</ul>
          </section>
          <section>
            <h2>Category</h2>
            <ul>{categories.map((item) => option("category", item, item))}</ul>
          </section>
          <section>
            <h2>
              <label htmlFor="ingredient">Contains</label>
            </h2>
            <select id="ingredient" value={ingredientId} onChange={(event) => set({ ing: event.target.value })}>
              <option value="">Any ingredient</option>
              {ingredients.map((ingredient) => (
                <option key={ingredient.ingredient_id} value={ingredient.ingredient_id}>
                  {ingredient.name}
                </option>
              ))}
            </select>
          </section>
          <section>
            <h2>Your shelf</h2>
            {user ? (
              <label className="checks">
                <input type="checkbox" checked={onlyReady} onChange={(event) => set({ ready: event.target.checked ? "1" : "" })} />
                Only drinks I can make now
              </label>
            ) : (
              <p className="tiny">
                <Link href="/login">Log in</Link> to filter by what you have.
              </p>
            )}
          </section>
        </aside>

        <section className="results" aria-label="Drinks">
          {shown.length === 0 ? (
            <div className="empty">
              <p>No recipes match those filters.</p>
              <p>Try another price band or flavor, or clear the filters.</p>
            </div>
          ) : (
            <div className="grid">
              {shown.map((drink) => (
                <DrinkCard key={drink.drink_id} drink={drink} />
              ))}
            </div>
          )}

          {pages > 1 ? (
            <nav className="pager" aria-label="Pages">
              <button type="button" disabled={page === 1} onClick={() => goTo(page - 1)}>
                Previous
              </button>
              {Array.from({ length: pages }, (_, index) => index + 1).map((number) => (
                <button
                  key={number}
                  type="button"
                  className={number === page ? "on" : undefined}
                  aria-current={number === page ? "page" : undefined}
                  onClick={() => goTo(number)}
                >
                  {number}
                </button>
              ))}
              <button type="button" disabled={page === pages} onClick={() => goTo(page + 1)}>
                Next
              </button>
            </nav>
          ) : null}

          <QueryNote title="SQL behind this page" names={["listDrinks", "listRecipeLines"]} />
        </section>
      </div>
    </>
  );
}

export default function HomePage() {
  return (
    <Suspense fallback={<p className="shell boot">Loading drinks…</p>}>
      <Browse />
    </Suspense>
  );
}
