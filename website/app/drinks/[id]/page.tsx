"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { DrinkArt } from "@/components/DrinkArt";
import { DrinkCard, PriceTag } from "@/components/DrinkCard";
import { QueryNote } from "@/components/QueryNote";
import { Stars } from "@/components/Stars";
import { cost, formatDate, formatQty, measure, money } from "@/lib/format";
import { alternatives, costLines, missingIngredients } from "@/lib/queries";
import { useStore } from "@/lib/store";

export default function DrinkPage() {
  const params = useParams<{ id: string }>();
  const drinkId = Number(params.id);
  const router = useRouter();
  const { db, look, user, toggleFavorite, deleteDrink, makeDrink, addReview, updateReview, deleteReview } = useStore();
  const drink = look.drink(drinkId);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editRating, setEditRating] = useState(5);
  const [editComment, setEditComment] = useState("");

  if (!drink) {
    return (
      <div className="shell">
        <div className="page-head">
          <h1>Recipe not found</h1>
        </div>
        <Link href="/">Back to drinks</Link>
      </div>
    );
  }

  // Runs one change, shows its error (or a confirmation), and blocks double clicks meanwhile.
  async function act(work: () => Promise<string | null>, done?: string) {
    setBusy(true);
    const message = await work();
    setBusy(false);
    setError(message);
    setNotice(message ? null : done ?? null);
    return message;
  }

  const lines = costLines(look, drink.drink_id);
  const saved = look.isFavorite(drink.drink_id);
  const missing = user ? missingIngredients(look, drink.drink_id) : [];
  const alts = alternatives(db, drink);
  const reviews = look.reviews(drink.drink_id);
  const owns = user != null && user.user_id === drink.created_by;
  const myReview = user ? reviews.find((review) => review.user_id === user.user_id) : undefined;
  const kind = drink.is_alcoholic ? "Cocktail" : "Mocktail";
  const loginHere = `/login?next=/drinks/${drink.drink_id}`;
  const perStar = [5, 4, 3, 2, 1].map((star) => ({ star, count: reviews.filter((review) => review.rating === star).length }));

  const save = () => {
    if (!user) {
      router.push(loginHere);
      return;
    }
    void act(() => toggleFavorite(drink.drink_id));
  };

  return (
    <div className="shell product">
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link href="/">Drinks</Link>
        <span aria-hidden="true">›</span>
        <Link href={`/?type=${kind}`}>{kind}s</Link>
        <span aria-hidden="true">›</span>
        <Link href={`/?category=${encodeURIComponent(drink.category)}`}>{drink.category}</Link>
      </nav>

      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="ok">{notice}</p> : null}

      <div className="product-top">
        <div className="product-art">
          <DrinkArt drink={drink} />
        </div>

        <div className="product-info">
          <h1>{drink.name}</h1>
          {drink.creator_username ? <p className="by">Recipe added by {drink.creator_username}</p> : null}
          <a className="rating-line" href="#reviews">
            <Stars value={Math.round(drink.avg_rating)} />
            {drink.review_count === 0 ? (
              <span>No ratings yet</span>
            ) : (
              <span>
                {drink.avg_rating.toFixed(1)} out of 5, {drink.review_count} rating{drink.review_count === 1 ? "" : "s"}
              </span>
            )}
          </a>
          <div className="price-line">
            {drink.estimated_cost == null ? (
              <p className="muted">
                Not priced yet. Some ingredient here has no store price or no amount, so the total is left blank.
              </p>
            ) : (
              <p>
                <PriceTag amount={drink.estimated_cost} />
                <span className="per">estimated cost per drink</span>
              </p>
            )}
          </div>
          <table className="facts">
            <tbody>
              <tr>
                <th>Type</th>
                <td>
                  <span className={drink.is_alcoholic ? "kind alc" : "kind"}>{kind}</span>
                </td>
              </tr>
              <tr>
                <th>Flavor</th>
                <td>{drink.flavor_profile}</td>
              </tr>
              <tr>
                <th>Difficulty</th>
                <td>{drink.make_difficulty}</td>
              </tr>
              <tr>
                <th>Category</th>
                <td>{drink.category}</td>
              </tr>
              <tr>
                <th>Glass</th>
                <td>{drink.glass ?? "Any glass"}</td>
              </tr>
              <tr>
                <th>Calories</th>
                <td>{drink.total_kcal == null ? <span className="muted">Not every ingredient has data</span> : `${Math.round(drink.total_kcal)} kcal`}</td>
              </tr>
              <tr>
                <th>Sugar</th>
                <td>{drink.total_sugar_g == null ? <span className="muted">Not every ingredient has data</span> : `${formatQty(drink.total_sugar_g)} g`}</td>
              </tr>
            </tbody>
          </table>
          <h2>How to make it</h2>
          <p>{drink.instructions}</p>
        </div>

        <aside className="buybox" aria-label="Make or save this drink">
          {drink.estimated_cost == null ? (
            <p className="buy-price none">Not priced yet</p>
          ) : (
            <p className="buy-price">
              <PriceTag amount={drink.estimated_cost} />
            </p>
          )}
          {!user ? (
            <p className="tiny">
              <Link href={loginHere}>Log in</Link> to check this recipe against your shelf.
            </p>
          ) : missing.length === 0 ? (
            <p className="stock">You have everything for this.</p>
          ) : (
            <>
              <p className="stock short">
                Short on {missing.length} ingredient{missing.length === 1 ? "" : "s"}
              </p>
              <ul className="missing tiny">
                {missing.map((item) => (
                  <li key={item.ingredient_id}>
                    {item.name}:{" "}
                    {item.need == null ? "the recipe gives no amount" : `need ${formatQty(item.need)} ${item.unit}, have ${formatQty(item.have)}`}
                  </li>
                ))}
              </ul>
              <Link className="tiny" href="/inventory">
                Update your inventory
              </Link>
            </>
          )}
          {user && missing.length === 0 ? (
            <button
              className="pill strong"
              type="button"
              disabled={busy}
              onClick={() => void act(() => makeDrink(drink.drink_id), "Done. The recipe amounts were taken out of your inventory.")}
            >
              I made this
            </button>
          ) : null}
          <button className={saved ? "pill saved" : "pill"} type="button" disabled={busy} aria-pressed={saved} onClick={save}>
            {saved ? "Saved to favorites" : "Save to favorites"}
          </button>
          {user && missing.length === 0 ? (
            <p className="tiny muted">“I made this” takes each amount out of your inventory in one transaction.</p>
          ) : null}
          {owns ? (
            <div className="owner">
              <Link className="btn small" href={`/drinks/${drink.drink_id}/edit`}>
                Edit recipe
              </Link>
              <button
                className="btn small danger"
                type="button"
                disabled={busy}
                onClick={async () => {
                  if (!window.confirm(`Delete ${drink.name}? Its reviews and favorites go too.`)) return;
                  if (!(await act(() => deleteDrink(drink.drink_id)))) router.push("/");
                }}
              >
                Delete
              </button>
            </div>
          ) : null}
        </aside>
      </div>

      <section className="section">
        <h2>Ingredients and cost</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Ingredient</th>
              <th>Amount</th>
              <th>Line cost</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((line) => (
              <tr key={line.ingredient_id}>
                <td>
                  {line.name}
                  {line.is_alcoholic ? <span className="badge alc" style={{ marginLeft: 8 }}>Alcohol</span> : null}
                  {line.is_optional ? <span className="badge" style={{ marginLeft: 8 }}>Optional</span> : null}
                </td>
                <td>
                  {measure(line.quantity, line.base_unit)}
                  {line.display_measure ? <div className="tiny muted">As written: {line.display_measure}</div> : null}
                </td>
                <td>{line.lineCost == null ? <span className="muted">-</span> : money(line.lineCost)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="total">
          <span>Estimated cost</span>
          <b className={drink.estimated_cost == null ? "none" : undefined}>{cost(drink.estimated_cost)}</b>
        </div>
        <QueryNote title="Where the cost comes from" names={["listDrinks", "listIngredients"]} />
      </section>

      <section className="section">
        <h2>{drink.is_alcoholic ? "Try it without alcohol" : "Versions with alcohol"}</h2>
        {alts.length === 0 ? (
          <p className="muted">Nothing else shares this flavor profile yet.</p>
        ) : (
          <div className="carousel">
            {alts.map((alt) => (
              <DrinkCard key={alt.drink_id} drink={alt} />
            ))}
          </div>
        )}
      </section>

      <section className="section reviews" id="reviews">
        <div className="review-summary">
          <h2>Customer reviews</h2>
          <p className="rating-line">
            <Stars value={Math.round(drink.avg_rating)} />
            <span>{drink.review_count === 0 ? "No ratings yet" : `${drink.avg_rating.toFixed(1)} out of 5`}</span>
          </p>
          <p className="tiny muted">
            {drink.review_count} rating{drink.review_count === 1 ? "" : "s"}
          </p>
          <table className="histogram">
            <tbody>
              {perStar.map(({ star, count }) => {
                const share = reviews.length ? Math.round((count / reviews.length) * 100) : 0;
                return (
                  <tr key={star}>
                    <th>{star} star</th>
                    <td>
                      <span className="hbar" role="img" aria-label={`${share}% of reviews`}>
                        <span style={{ width: `${share}%` }} />
                      </span>
                    </td>
                    <td className="share">{share}%</td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {!user ? (
            <p className="tiny">
              <Link href={loginHere}>Log in</Link> to rate this drink.
            </p>
          ) : myReview ? (
            <p className="tiny muted">You’ve reviewed this drink. Edit your review on the right.</p>
          ) : (
            <form
              className="stack review-form"
              onSubmit={async (event) => {
                event.preventDefault();
                if (!(await act(() => addReview(drink.drink_id, rating, comment)))) setComment("");
              }}
            >
              <h3>Review this drink</h3>
              <div className="inline">
                <span className="tiny muted">Your rating</span>
                <Stars value={rating} onChange={setRating} />
              </div>
              <div className="field">
                <label htmlFor="comment">Comment ({comment.length}/500)</label>
                <textarea id="comment" maxLength={500} value={comment} onChange={(event) => setComment(event.target.value)} />
              </div>
              <button className="pill strong" type="submit" disabled={busy}>
                Post review
              </button>
            </form>
          )}
        </div>

        <div className="review-list">
          {reviews.length === 0 ? <p className="muted">No reviews yet. Be the first to rate it.</p> : null}
          {reviews.map((review) => {
            const mine = user?.user_id === review.user_id;
            const editing = editingId === review.review_id;
            return (
              <article className="review" key={review.review_id}>
                <p className="reviewer">
                  <span className="avatar" aria-hidden="true">
                    {review.username.slice(0, 1).toUpperCase()}
                  </span>
                  <b>{review.username}</b>
                </p>
                <p className="inline">
                  {editing ? <Stars value={editRating} onChange={setEditRating} /> : <Stars value={review.rating} />}
                  <span className="muted tiny">Reviewed {formatDate(review.date_created)}</span>
                </p>
                {editing ? (
                  <form
                    className="stack"
                    onSubmit={async (event) => {
                      event.preventDefault();
                      if (!(await act(() => updateReview(review.review_id, editRating, editComment)))) setEditingId(null);
                    }}
                  >
                    <textarea maxLength={500} value={editComment} onChange={(event) => setEditComment(event.target.value)} />
                    <div className="row-actions">
                      <button className="btn small primary" type="submit" disabled={busy}>
                        Save review
                      </button>
                      <button className="btn small" type="button" onClick={() => setEditingId(null)}>
                        Cancel
                      </button>
                    </div>
                  </form>
                ) : (
                  <p>{review.comment || <span className="muted">No comment.</span>}</p>
                )}
                {mine && !editing ? (
                  <div className="row-actions">
                    <button
                      className="btn small"
                      type="button"
                      onClick={() => {
                        setEditingId(review.review_id);
                        setEditRating(review.rating);
                        setEditComment(review.comment ?? "");
                      }}
                    >
                      Edit
                    </button>
                    <button className="btn small danger" type="button" disabled={busy} onClick={() => void act(() => deleteReview(review.review_id))}>
                      Delete
                    </button>
                  </div>
                ) : null}
              </article>
            );
          })}
          <QueryNote title="SQL behind reviews" names={["listReviews", "addReview", "updateReview", "deleteReview"]} />
        </div>
      </section>
    </div>
  );
}
