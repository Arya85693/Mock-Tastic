import { useId } from "react";
import type { Drink } from "@/lib/types";

// A drawing of the drink in its glass, standing in for a product photo.
// The glass comes from Drinks.glass (or the category when that is empty), the color from the flavor.

type Shape = {
  bowl: string; // closed outline of the part that holds the drink
  level: number; // y where the drink starts
  stem?: string;
  base?: [number, number]; // foot ellipse: cx width
  handle?: string;
  ice?: boolean;
  solid?: string; // mugs: the body is filled with this color instead
};

const SHAPES: Record<string, Shape> = {
  martini: { bowl: "M16 24 L84 24 L50 64 Z", level: 31, stem: "M50 64 L50 104", base: [50, 19] },
  coupe: { bowl: "M15 30 L85 30 Q84 60 50 62 Q16 60 15 30 Z", level: 36, stem: "M50 62 L50 104", base: [50, 19] },
  wine: {
    bowl: "M29 14 L71 14 Q79 42 70 57 Q62 69 50 69 Q38 69 30 57 Q21 42 29 14 Z",
    level: 38,
    stem: "M50 69 L50 104",
    base: [50, 19],
  },
  flute: { bowl: "M40 8 L60 8 L57 70 Q50 77 43 70 Z", level: 20, stem: "M50 75 L50 104", base: [50, 15] },
  highball: { bowl: "M30 12 L70 12 L67 108 L33 108 Z", level: 30, ice: true },
  rocks: { bowl: "M23 50 L77 50 L74 108 L26 108 Z", level: 63, ice: true },
  hurricane: {
    bowl: "M33 8 L67 8 Q76 38 63 60 Q57 72 64 94 L36 94 Q43 72 37 60 Q24 38 33 8 Z",
    level: 24,
    stem: "M50 94 L50 104",
    base: [50, 17],
  },
  shot: { bowl: "M36 66 L64 66 L61 108 L39 108 Z", level: 74 },
  mug: { bowl: "M27 30 L73 30 L71 108 L29 108 Z", level: 30, handle: "M73 46 Q91 47 89 68 Q87 88 71 89" },
};

const FLAVOR_COLOR: Record<string, string> = {
  Bitter: "#b9472f",
  Sour: "#e8d06d",
  Sweet: "#d9718b",
  Herbal: "#93b26c",
  Fruity: "#c43a52",
  Spicy: "#d8692d",
  Creamy: "#efe3c8",
  Strong: "#ba7a31",
  Refreshing: "#a8d4b4",
  Balanced: "#d7a75a",
  Other: "#c8a56c",
};

function shapeFor(drink: Pick<Drink, "glass" | "category">): Shape {
  const glass = (drink.glass ?? "").toLowerCase();
  if (glass) {
    if (glass.includes("flute")) return SHAPES.flute;
    if (glass.includes("copper")) return { ...SHAPES.mug, solid: "#b8743c" };
    if (glass.includes("julep")) return { ...SHAPES.mug, solid: "#c4c9cc", handle: undefined };
    if (glass.includes("tiki mug")) return { ...SHAPES.mug, solid: "#8a5b3c", handle: undefined };
    if (glass.includes("mug")) return SHAPES.mug;
    if (/coupe|champagne glass|sour|cocktail cup/.test(glass)) return SHAPES.coupe;
    if (/cocktail glass|martini|margarita/.test(glass)) return SHAPES.martini;
    if (/wine|goblet/.test(glass)) return SHAPES.wine;
    if (/hurricane|tiki/.test(glass)) return SHAPES.hurricane;
    if (glass.includes("shot")) return SHAPES.shot;
    if (/rocks|old.fashioned|tumbler/.test(glass)) return SHAPES.rocks;
    if (/highball|collins|pint/.test(glass)) return SHAPES.highball;
  }
  switch (drink.category) {
    case "Highball":
    case "Mocktail":
      return SHAPES.highball;
    case "Sour":
    case "Creamy":
      return SHAPES.coupe;
    case "Spirit-forward":
      return SHAPES.rocks;
    case "Sparkling":
      return SHAPES.flute;
    case "Shooter":
      return SHAPES.shot;
    case "Frozen":
      return SHAPES.hurricane;
    default:
      return SHAPES.martini;
  }
}

export function DrinkArt({ drink, className }: { drink: Drink; className?: string }) {
  const clip = `glass${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const shape = shapeFor(drink);
  const liquid = FLAVOR_COLOR[drink.flavor_profile] ?? FLAVOR_COLOR.Other;

  return (
    <svg className={className ?? "art"} viewBox="0 0 100 116" role="img" aria-label={`${drink.name} in a ${drink.glass ?? "glass"}`}>
      <defs>
        <clipPath id={clip}>
          <path d={shape.bowl} />
        </clipPath>
      </defs>
      {shape.solid ? (
        <path d={shape.bowl} fill={shape.solid} />
      ) : (
        <g clipPath={`url(#${clip})`}>
          <path d={shape.bowl} fill="#ffffff" opacity="0.55" />
          <rect x="0" y={shape.level} width="100" height="116" fill={liquid} />
          <rect x="0" y={shape.level} width="100" height="2.2" fill="#ffffff" opacity="0.35" />
          {shape.ice ? (
            <>
              <rect x="38" y={shape.level + 4} width="13" height="13" rx="2.5" fill="#ffffff" opacity="0.45" transform={`rotate(-12 44 ${shape.level + 10})`} />
              <rect x="51" y={shape.level + 14} width="12" height="12" rx="2.5" fill="#ffffff" opacity="0.35" transform={`rotate(10 57 ${shape.level + 20})`} />
            </>
          ) : null}
          <path d="M0 0 L22 0 L14 116 L0 116 Z" fill="#ffffff" opacity="0.18" transform="translate(18 0)" />
        </g>
      )}
      <g className="art-line">
        <path d={shape.bowl} />
        {shape.stem ? <path d={shape.stem} /> : null}
        {shape.base ? <ellipse cx={shape.base[0]} cy="106" rx={shape.base[1]} ry="3.4" /> : null}
        {shape.handle ? <path d={shape.handle} /> : null}
      </g>
    </svg>
  );
}
