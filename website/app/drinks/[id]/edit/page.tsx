"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { DrinkForm } from "@/components/DrinkForm";
import { useStore } from "@/lib/store";

export default function EditDrinkPage() {
  const params = useParams<{ id: string }>();
  const { look, user } = useStore();
  const drink = look.drink(Number(params.id));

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

  if (!user || user.user_id !== drink.created_by) {
    return (
      <div className="shell">
        <div className="page-head">
          <div>
            <h1>You can’t edit this recipe</h1>
            <p>Only the person who added a recipe can change it.</p>
          </div>
        </div>
        <Link className="btn" href={`/drinks/${drink.drink_id}`}>
          Back to {drink.name}
        </Link>
      </div>
    );
  }

  const lines = look.lines(drink.drink_id).map((line) => ({
    ingredient_id: line.ingredient_id,
    quantity: line.quantity,
    display_measure: line.display_measure ?? "",
    is_optional: line.is_optional,
  }));

  return (
    <DrinkForm
      key={drink.drink_id}
      heading={`Edit ${drink.name}`}
      submitLabel="Save changes"
      drinkId={drink.drink_id}
      initial={{
        name: drink.name,
        category: drink.category,
        flavor_profile: drink.flavor_profile,
        make_difficulty: drink.make_difficulty,
        is_alcoholic: drink.is_alcoholic,
        glass: drink.glass ?? "",
        instructions: drink.instructions,
        lines,
      }}
    />
  );
}
