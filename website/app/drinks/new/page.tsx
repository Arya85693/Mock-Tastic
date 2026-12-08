"use client";

import Link from "next/link";
import { DrinkForm } from "@/components/DrinkForm";
import { useStore } from "@/lib/store";

export default function NewDrinkPage() {
  const { user } = useStore();
  if (!user) {
    return (
      <div className="shell">
        <div className="page-head">
          <div>
            <h1>New recipe</h1>
            <p>Log in to add your own recipe. You’ll be the only one who can edit or delete it.</p>
          </div>
        </div>
        <Link className="btn primary" href="/login?next=/drinks/new">
          Log in
        </Link>
      </div>
    );
  }

  return (
    <DrinkForm
      heading="New recipe"
      submitLabel="Create recipe"
      initial={{
        name: "",
        category: "Mocktail",
        flavor_profile: "Refreshing",
        make_difficulty: "Easy",
        is_alcoholic: 0,
        glass: "",
        instructions: "",
        lines: [],
      }}
    />
  );
}
