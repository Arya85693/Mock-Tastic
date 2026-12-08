"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useStore } from "@/lib/store";

// The second row of the header: one link per part of the site.
const STRIP = [
  { href: "/", label: "All drinks" },
  { href: "/?type=Mocktail", label: "Mocktails" },
  { href: "/?type=Cocktail", label: "Cocktails" },
  { href: "/?sort=rating", label: "Top rated" },
  { href: "/make", label: "What I can make" },
  { href: "/compare", label: "Compare" },
  { href: "/drinks/new", label: "New recipe" },
];

function HeaderSearch() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [query, setQuery] = useState("");
  const [type, setType] = useState("");

  // Keep the box in step with the results page (back button, links in the strip).
  useEffect(() => {
    if (pathname !== "/") return;
    setQuery(params.get("q") ?? "");
    setType(params.get("type") ?? "");
  }, [params, pathname]);

  return (
    <form
      className="search"
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        const next = new URLSearchParams();
        if (query.trim()) next.set("q", query.trim());
        if (type) next.set("type", type);
        router.push(next.size ? `/?${next}` : "/");
      }}
    >
      <label className="sr-only" htmlFor="search-type">
        Search in
      </label>
      <select id="search-type" value={type} onChange={(event) => setType(event.target.value)}>
        <option value="">All</option>
        <option value="Cocktail">Cocktails</option>
        <option value="Mocktail">Mocktails</option>
      </select>
      <label className="sr-only" htmlFor="search-q">
        Search drinks
      </label>
      <input
        id="search-q"
        type="search"
        placeholder="Search drinks or ingredients"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      <button type="submit" aria-label="Search">
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2.4" />
          <path d="M15.5 15.5 L21 21" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
        </svg>
      </button>
    </form>
  );
}

function StripLinks() {
  const pathname = usePathname();
  const params = useSearchParams();
  const here = pathname === "/" && params.size ? `/?${params}` : pathname;
  return (
    <nav className="strip" aria-label="Sections">
      <div className="shell strip-inner">
        {STRIP.map((link) => {
          const active = link.href === here || (link.href !== "/" && !link.href.startsWith("/?") && pathname.startsWith(link.href));
          return (
            <Link key={link.href} href={link.href} className={active ? "active" : undefined} aria-current={active ? "page" : undefined}>
              {link.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

export function Nav() {
  const { user, logout, db } = useStore();

  return (
    <header className="masthead" id="top">
      <div className="bar">
        <div className="shell bar-inner">
          <Link href="/" className="brand">
            Mock-Tastic
          </Link>
          <Suspense fallback={<div className="search" />}>
            <HeaderSearch />
          </Suspense>
          <div className="account">
            {user ? (
              <>
                <span className="hello">
                  <small>Hello, {user.username}</small>
                  <button type="button" onClick={() => void logout()}>
                    Log out
                  </button>
                </span>
                <Link href="/inventory" className="count-link">
                  <small>Your shelf</small>
                  <b>Inventory ({db.inventory.length})</b>
                </Link>
                <Link href="/favorites" className="count-link fav">
                  <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
                    <path d="M3 4 H21 L12 13 Z M12 13 V20 M7.5 20 H16.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
                  </svg>
                  <span className="badge-count">{db.favorites.length}</span>
                  <b>Favorites</b>
                </Link>
              </>
            ) : (
              <>
                <Link href="/login" className="count-link">
                  <small>Hello, sign in</small>
                  <b>Log in</b>
                </Link>
                <Link href="/register" className="count-link">
                  <small>New here?</small>
                  <b>Create account</b>
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
      <Suspense fallback={<nav className="strip" />}>
        <StripLinks />
      </Suspense>
    </header>
  );
}
