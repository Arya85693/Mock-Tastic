"use client";

import { useEffect, useState } from "react";

// Length of the whole intro in ms. Keep in step with the CSS delays in globals.css (.pour-*).
const INTRO_MS = 3700;

// One period of the wine surface is 50 units wide; the path repeats it across 400 units
// so it can slide left by one period forever without showing an edge.
const WAVE =
  "M-100 0 q12.5 -3.5 25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 t25 0 V120 H-100 Z";

const BOWL = "M52 70 C48 120 60 175 100 190 C140 175 152 120 148 70 Z";

export function PourIntro() {
  const [done, setDone] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => setDone(true), INTRO_MS);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDone(true);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
    };
  }, []);

  if (done) return null;

  return (
    <div className="pour" onClick={() => setDone(true)}>
      <svg className="pour-art" viewBox="0 0 200 320" aria-hidden="true" focusable="false">
        <defs>
          <clipPath id="pour-bowl">
            <path d={BOWL} />
          </clipPath>
          <linearGradient id="pour-wine" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#9a2843" />
            <stop offset="1" stopColor="#4f1022" />
          </linearGradient>
          <linearGradient id="pour-fade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0.35" stopColor="#fff" />
            <stop offset="1" stopColor="#fff" stopOpacity="0" />
          </linearGradient>
          <mask id="pour-bottle-mask" maskUnits="userSpaceOnUse" x="-40" y="-10" width="80" height="200">
            <rect x="-40" y="-10" width="80" height="200" fill="url(#pour-fade)" />
          </mask>
        </defs>

        {/* The bottle: its lip sits at (104, 24) and it tilts around that point. */}
        <g transform="translate(104 24)">
          <g className="pour-bottle">
            <g mask="url(#pour-bottle-mask)">
              <path d="M-7 4 V70 C-7 86 -26 92 -26 112 V190 H26 V112 C26 92 7 86 7 70 V4 Z" fill="#1f3a2c" />
              <rect x="-9" y="0" width="18" height="7" rx="2" fill="#16291f" />
            </g>
          </g>
        </g>

        <path className="pour-tint" d={BOWL} />

        <path className="pour-stream" d="M104 24 Q100 70 100 190" pathLength={100} />

        <g clipPath="url(#pour-bowl)">
          <g className="pour-level">
            <g className="pour-wave">
              <path d={WAVE} fill="url(#pour-wine)" />
            </g>
          </g>
        </g>

        <g className="pour-glass">
          <path d="M52 70 C48 120 60 175 100 190 C140 175 152 120 148 70" />
          <ellipse cx="100" cy="70" rx="48" ry="5" />
          <path d="M100 190 V286" />
          <path d="M62 292 C80 284 120 284 138 292" />
          <path className="pour-shine" d="M64 86 C62 116 68 146 84 166" />
        </g>
      </svg>
      <p className="pour-name">Mock-Tastic</p>
      <button
        className="pour-skip"
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          setDone(true);
        }}
      >
        Skip intro
      </button>
    </div>
  );
}
