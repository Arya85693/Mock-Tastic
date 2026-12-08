"""Extract: the official IBA cocktail list (iba-world.com).

IBA has no API, so this reads its web pages: first the list pages (name, link,
category), then each cocktail's page (ingredients, method, garnish).
Pages are saved under data/raw_downloads/iba/ so the site is only read once.

Output: data/raw_downloads/iba_cocktails.json
Run:    python fetch_iba_cocktails.py
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, NavigableString, Tag

from helpers.http_cache import fetch, FetchError
from helpers.settings import DOWNLOADS_DIR
from helpers.utils import save_json, slug

LIST_URL = "https://iba-world.com/cocktails/all-cocktails/"
CACHE = DOWNLOADS_DIR / "iba"
POLITE_DELAY = 1.0  # seconds between requests to iba-world.com
MAX_PAGES = 30


def list_page_url(page: int) -> str:
    return LIST_URL if page == 1 else f"{LIST_URL}page/{page}/"


def read_list_pages() -> list[dict]:
    cocktails: dict[str, dict] = {}
    for page in range(1, MAX_PAGES + 1):
        try:
            html = fetch(list_page_url(page), cache_file=CACHE / f"list_page_{page}.html",
                         min_interval=POLITE_DELAY, as_json=False)
        except FetchError as exc:
            if exc.status == 404:
                break  # past the last page
            raise
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("div.cocktail")
        if not cards:
            break
        for card in cards:
            link = card.find("a", href=True)
            title = card.find("h2")
            category = card.select_one(".cocktail-category")
            if not link or not title:
                continue
            url = link["href"]
            cocktails[url] = {
                "name": title.get_text(" ", strip=True),
                "url": url,
                "category": category.get_text(" ", strip=True) if category else "",
            }
        print(f"  list page {page}: {len(cards)} cocktails")
    return list(cocktails.values())


HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
# IBA's own page sometimes runs two ingredients together: "7.5 ml Allspice15 ml Lime Juice".
_RUN_TOGETHER = re.compile(r"(?<=[a-zA-Z])(?=\d+(?:\.\d+)?\s*(?:ml|cl|oz)\b)")


def section_text(heading: Tag) -> list[str]:
    """Text after an <h4> heading, up to the next heading.
    List items (<li>) come back one per line; other text is grouped by string."""
    items: list[str] = []
    loose: list[str] = []
    for element in heading.next_elements:
        if isinstance(element, Tag):
            if element.name in HEADINGS:
                break
            if element.name == "li":
                items.append(element.get_text(" ", strip=True))
            continue
        if not isinstance(element, NavigableString) or heading in element.parents:
            continue
        if element.parent and element.parent.name in ("script", "style", "noscript"):
            continue
        if element.find_parent("li"):
            continue  # already captured with its <li>
        text = " ".join(str(element).split())
        if text:
            loose.append(text)
    lines = items or loose
    split_lines = []
    for line in lines:
        split_lines.extend(part.strip() for part in _RUN_TOGETHER.split(line) if part.strip())
    return split_lines


def read_cocktail_page(entry: dict) -> dict:
    html = fetch(entry["url"], cache_file=CACHE / f"{slug(entry['name'])}.html",
                 min_interval=POLITE_DELAY, as_json=False)
    soup = BeautifulSoup(html, "html.parser")
    sections: dict[str, list[str]] = {}
    for heading in soup.find_all("h4"):
        title = heading.get_text(" ", strip=True).lower()
        if title in ("ingredients", "method", "garnish", "note", "notes"):
            sections[title] = section_text(heading)
    garnish = " ".join(sections.get("garnish", []))
    return {
        **entry,
        "ingredients": sections.get("ingredients", []),
        "method": " ".join(sections.get("method", [])),
        "garnish": "" if garnish.strip().upper() in ("N/A", "NA", "NONE", "-") else garnish,
        "notes": " ".join(sections.get("notes", sections.get("note", []))),
    }


def main() -> None:
    print("IBA: reading list pages ...")
    entries = read_list_pages()
    print(f"IBA: {len(entries)} cocktails found, reading each page (about 1 per second, cached after the first run) ...")
    cocktails = []
    for i, entry in enumerate(entries, 1):
        cocktail = read_cocktail_page(entry)
        if not cocktail["ingredients"]:
            print(f"  ! no ingredients found for {entry['name']} ({entry['url']})")
        cocktails.append(cocktail)
        if i % 20 == 0:
            print(f"  {i}/{len(entries)}")
    save_json(DOWNLOADS_DIR / "iba_cocktails.json", cocktails)
    print(f"IBA: saved {len(cocktails)} cocktails to data/raw_downloads/iba_cocktails.json")


if __name__ == "__main__":
    main()
