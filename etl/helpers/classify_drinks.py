"""Work out the drink fields that no source provides:
category, flavor_profile and make_difficulty.

Each rule is simple and documented so you can explain it in the presentation.
Change the word lists or thresholds if the results look wrong.
"""

from __future__ import annotations

import re

FLAVORS = ["Creamy", "Bitter", "Spicy", "Herbal", "Sour", "Fruity", "Sweet", "Strong"]

# Keywords per flavor. "\b" marks a word boundary so "gin" does not match "ginger".
_FLAVOR_WORDS = {
    "Creamy": r"\b(cream|milk|egg|yogurt|ice cream|coconut cream|irish cream|baileys|advocaat)\b",
    "Bitter": r"\b(bitters|campari|aperol|tonic|fernet|cynar|amaro|vermouth|grapefruit|bitter lemon)\b",
    "Spicy": r"\b(ginger|pepper|chili|chile|jalape\w+|tabasco|cinnamon|nutmeg|clove|horseradish|hot sauce)\b",
    "Herbal": r"\b(mint|basil|rosemary|thyme|sage|chartreuse|absinthe|elderflower|cucumber|gin|benedictine|lavender|green tea)\b",
    "Sour": r"\b(lime juice|lemon juice|grapefruit juice|sour mix|yuzu|lime|lemon)\b",
    "Fruity": r"\b(pineapple|cranberry|orange juice|peach|strawberr\w*|raspberr\w*|blackberr\w*|blueberr\w*|"
              r"mango|passion|apple|cherry|watermelon|pomegranate|banana|berry|melon|guava|lychee)\b",
    "Sweet": r"\b(syrup|grenadine|sugar|honey|agave|liqueur|cola|lemonade|ginger ale|chocolate|vanilla|"
             r"amaretto|orgeat|triple sec|cream soda|lemon-lime soda|nectar)\b",
}
_FLAVOR_PATTERNS = {flavor: re.compile(words) for flavor, words in _FLAVOR_WORDS.items()}


def flavor_profile(lines: list[dict], alcoholic: bool) -> str:
    """Score each flavor by the ingredients that suggest it; bigger pours count double.
    Ties go to the flavor listed first in FLAVORS (the more distinctive one)."""
    scores = {flavor: 0.0 for flavor in FLAVORS}
    for line in lines:
        weight = 2.0 if (line["family"] == "ml" and (line["quantity"] or 0) >= 15) else 1.0
        if line["optional"]:
            weight = 0.5
        for flavor, pattern in _FLAVOR_PATTERNS.items():
            if pattern.search(line["ingredient"]):
                scores[flavor] += weight
    best = max(FLAVORS, key=lambda f: (scores[f], -FLAVORS.index(f)))
    if scores[best] == 0:
        return "Strong" if alcoholic else "Sweet"
    return best


_TECHNIQUES = [
    (r"\bmuddl", 1), (r"\bblend", 1), (r"double strain|fine strain|fine-strain", 1), (r"\brim\b", 1),
    (r"egg white|dry shake|dry-shake", 2), (r"\blayer|\bfloat", 2), (r"\bflam|\bignite|\btorch", 2),
    (r"\binfuse", 2), (r"\brinse", 1),
]


def make_difficulty(lines: list[dict], instructions: str) -> str:
    """Score = number of required ingredients + points for harder techniques.
    Easy: 4 or less, Medium: 5-6, Hard: 7 or more."""
    score = sum(1 for line in lines if not line["optional"])
    text = (instructions or "").lower()
    score += sum(points for pattern, points in _TECHNIQUES if re.search(pattern, text))
    if score <= 4:
        return "Easy"
    if score <= 6:
        return "Medium"
    return "Hard"


_LONG_MIXERS = re.compile(r"\b(soda water|tonic water|ginger beer|ginger ale|cola|lemon-lime soda|lemonade|"
                          r"soda|sparkling|seltzer)\b")
_SPARKLING_WINE = re.compile(r"\b(champagne|prosecco|cava|sparkling wine)\b")
_CREAM = re.compile(r"\b(cream|milk|egg|ice cream|irish cream|baileys)\b")
_CITRUS = re.compile(r"\b(lime juice|lemon juice|grapefruit juice)\b")
_SWEET = re.compile(r"\b(syrup|grenadine|sugar|honey|agave|liqueur|triple sec|orgeat)\b")


def style_category(lines: list[dict], instructions: str, alcoholic: bool) -> str:
    """Category for drinks that have no official one (API Ninjas drinks)."""
    if not alcoholic:
        return "Mocktail"
    names = " | ".join(line["ingredient"] for line in lines)
    total_ml = sum(line["quantity"] or 0 for line in lines if line["family"] == "ml")
    if _SPARKLING_WINE.search(names):
        return "Sparkling"
    if _CREAM.search(names):
        return "Creamy"
    if "blend" in (instructions or "").lower():
        return "Frozen"
    if _LONG_MIXERS.search(names):
        return "Highball"
    if _CITRUS.search(names) and _SWEET.search(names):
        return "Sour"
    if 0 < total_ml <= 60:
        return "Shooter"
    return "Spirit-forward"


def iba_category(text: str) -> str:
    """'The unforgettables' -> 'The Unforgettables'."""
    words = text.strip().split()
    return " ".join(w[:1].upper() + w[1:].lower() for w in words) if words else "IBA"
