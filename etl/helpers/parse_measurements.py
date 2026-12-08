"""Turn free-text ingredient lines into (ingredient name, quantity, unit family).

Examples:
    "1 1/2 oz gin"                -> gin,          45 ml
    "50 ml Tequila 100% Agave"    -> tequila 100% agave (cleaned later), 50 ml
    "2 dashes Angostura bitters"  -> angostura bitters, 2 ml
    "juice of 1/2 lemon"          -> lemon juice,  22.5 ml
    "Soda water to top"           -> soda water,   90 ml (TOP_UP_ML)
    "Lime wedge (garnish)"        -> lime wedge,   no quantity, optional

Every quantity is converted to one of three base families: ml, g or each.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

# Assumed volume for "top up with soda" style lines.
TOP_UP_ML = 90.0

# unit word -> (family, how many base units one of it is)
UNITS: dict[str, tuple[str, float]] = {}


def _add(family: str, factor: float, *words: str) -> None:
    for word in words:
        UNITS[word] = (family, factor)


_add("ml", 1, "ml", "mls", "milliliter", "milliliters", "millilitre", "millilitres")
_add("ml", 10, "cl", "centiliter", "centiliters", "centilitre", "centilitres")
_add("ml", 100, "dl", "deciliter", "decilitre")
_add("ml", 1000, "l", "liter", "liters", "litre", "litres")
_add("ml", 30, "oz", "ounce", "ounces", "fl oz", "fluid ounce", "fluid ounces", "us fluid ounce", "us fluid ounces")
_add("ml", 30, "part", "parts", "pt", "q")  # "1 part" is treated as 1 oz; API Ninjas writes "pt" and "q" for it too
_add("ml", 30, "measure", "measures")  # "1/2 measure" is treated as half an oz
_add("ml", 45, "shot", "shots", "jigger", "jiggers")
# API Ninjas writes "bsp" for bar spoon; "1 t" / "1 T" are turned into tsp / tbsp in parse_line.
_add("ml", 5, "tsp", "tsps", "teaspoon", "teaspoons", "bar spoon", "bar spoons", "barspoon", "barspoons", "bsp")
_add("ml", 15, "tbsp", "tbsps", "tbs", "tblsp", "tablespoon", "tablespoons")
_add("ml", 240, "cup", "cups", "c")
_add("ml", 750, "bottle", "bottles")
_add("ml", 473, "pint", "pints")
_add("ml", 946, "quart", "quarts", "qt")
_add("ml", 3785, "gallon", "gallons", "gal")
_add("ml", 1, "dash", "dashes", "ds")
_add("ml", 15, "splash", "splashes", "spl")
_add("ml", 2, "rinse", "rinses")  # rinsing the glass leaves a couple of ml behind
_add("ml", 0.05, "drop", "drops", "dr")
_add("ml", 355, "can", "cans")
_add("g", 1, "g", "gr", "gram", "grams")
_add("g", 1000, "kg", "kilogram", "kilograms")
_add("g", 454, "lb", "lbs", "pound", "pounds")
_add("g", 0.5, "pinch", "pinches", "pn")
# Count words: "2 slices orange" -> 2 each of "orange slice"
COUNT_WORDS = {
    "slice", "slices", "wedge", "wedges", "wheel", "wheels", "twist", "twists",
    "sprig", "sprigs", "leaf", "leaves", "piece", "pieces", "cube", "cubes",
    "stick", "sticks", "stalk", "stalks", "pod", "pods", "scoop", "scoops", "whole", "pc", "pcs",
    "lf", "sli", "spg", "twst", "wdg",  # API Ninjas: "8 lf Mint", "1 twst Orange peel"
}
for _w in COUNT_WORDS:
    _add("each", 1, _w)
SINGULAR = {
    "slices": "slice", "wedges": "wedge", "wheels": "wheel", "twists": "twist", "sprigs": "sprig",
    "leaves": "leaf", "pieces": "piece", "cubes": "cube", "sticks": "stick", "stalks": "stalk",
    "pods": "pod", "scoops": "scoop",
    "lf": "leaf", "sli": "slice", "spg": "sprig", "twst": "twist", "wdg": "wedge",
}

# Longest unit names first, so "fl oz" wins over "oz" and "bar spoon" over "bar".
_UNIT_PATTERN = re.compile(
    r"^(" + "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + r")\.?(?=\s|$|\b)"
)

WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "half": 0.5, "couple": 2, "few": 2, "several": 3,
}

UNICODE_FRACTIONS = {
    "½": " 1/2", "⅓": " 1/3", "⅔": " 2/3", "¼": " 1/4", "¾": " 3/4",
    "⅛": " 1/8", "⅜": " 3/8", "⅝": " 5/8", "⅞": " 7/8",
}

_NUM = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?|\.\d+)"
# "1 T Sugar" is a tablespoon and "1 t Sugar" a teaspoon, so this check runs before lowercasing.
_CAP_T = re.compile(r"^([\d./+ ]*\d)\s*T\b")
_SMALL_T = re.compile(r"^([\d./+ ]*\d)\s*t\b")
_QTY_PATTERN = re.compile(rf"^({_NUM})(?:\s*(?:-|\u2013|to)\s*({_NUM}))?\s*")
_JUICE_OF = re.compile(rf"^juice of\s+(?:({_NUM})|(half|a|an|one|two|three))?\s*(?:a\s+)?(lime|lemon|orange|grapefruit)s?\b")
_TOP_UP = re.compile(r"\b(top(?:\s*up)?|to top|topped|fill(?:\s*up)?|to fill)\b")
_OPTIONAL = re.compile(r"\b(garnish|garnished|optional|to taste|decorat\w*)\b")

# Approximate juice yield of one fruit, in ml.
JUICE_PER_FRUIT = {"lime": 30.0, "lemon": 45.0, "orange": 80.0, "grapefruit": 150.0}


@dataclass
class Line:
    raw: str                # the original text
    name: str               # ingredient name, lowercased, before alias cleanup
    quantity: float | None  # amount in the family's base unit, or None
    family: str | None      # "ml", "g", "each" or None when no amount was given
    optional: bool          # garnish / optional
    display: str            # short text to show on the website


def _to_number(text: str) -> float:
    text = text.replace(",", ".").strip()
    if " " in text:  # mixed number "1 1/2"
        whole, frac = text.split()
        return float(whole) + float(Fraction(frac))
    return float(Fraction(text)) if "/" in text else float(text)


def parse_line(raw: str) -> Line:
    original = " ".join(raw.split())
    text = _CAP_T.sub(r"\1 tbsp", original)
    text = _SMALL_T.sub(r"\1 tsp", text).lower()
    text = re.sub(r"(\d)\s*\+\s*(\d+/\d+)", r"\1 \2", text)  # "1+1/4 oz" -> "1 1/4 oz"
    text = re.sub(r"\b7[\s-]?up\b", "lemon-lime soda", text)  # 7 Up, so neither the 7 nor the "up" is misread
    text = re.sub(r"\b\d\s*:\s*\d\b", " ", text)  # "rich demerara syrup 2:1" -> the ratio is not part of the name
    text = re.sub(r"^sprinkle\s+", "", text)
    text = re.sub(r"\[\d+\]", " ", text)  # footnote marks: "gin[1]"
    for char, repl in UNICODE_FRACTIONS.items():
        text = text.replace(char, repl)
    text = text.replace("fl.", "fl").replace("fluid oz", "fl oz")

    optional = bool(_OPTIONAL.search(text))
    # Drop anything in parentheses: "(12 ounce)", "(optional)", "(garnish)".
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"^\s*(for\s+)?garnish(ed)?\s*(with)?\s*[:\-]?\s*", "", text)
    text = re.sub(r"\b(for|to)\s+garnish\b", " ", text)
    text = " ".join(text.split())

    quantity: float | None = None
    family: str | None = None

    juice = _JUICE_OF.match(text)
    if juice:
        count = _to_number(juice.group(1)) if juice.group(1) else WORD_NUMBERS.get(juice.group(2) or "one", 1)
        fruit = juice.group(3)
        rest = text[juice.end():].strip(" ,")
        name = f"{fruit} juice" + (f" {rest}" if rest else "")
        return Line(original, name.strip(), round(count * JUICE_PER_FRUIT[fruit], 2), "ml", optional, original[:50])

    rest = text
    match = _QTY_PATTERN.match(rest)
    if match:
        low = _to_number(match.group(1))
        high = _to_number(match.group(2)) if match.group(2) else low
        quantity = (low + high) / 2
        rest = rest[match.end():]
    else:
        first = rest.split(" ", 1)
        if first[0] in WORD_NUMBERS and len(first) > 1:
            quantity = float(WORD_NUMBERS[first[0]])
            rest = first[1]
            upto = re.match(r"(?:to|-)\s+(\w+)\s+", rest)  # "two to four parts gin"
            if upto and upto.group(1) in WORD_NUMBERS:
                quantity = (quantity + WORD_NUMBERS[upto.group(1)]) / 2
                rest = rest[upto.end():]
            if rest.startswith("a "):  # "half a lime"
                rest = rest[2:]

    unit = _UNIT_PATTERN.match(rest)
    if unit and quantity is None and unit.group(1) in ("dash", "dashes", "splash", "pinch", "drop", "drops"):
        quantity = 1.0  # "dash of bitters"
    if unit and quantity is not None:
        family, factor = UNITS[unit.group(1)]
        word = unit.group(1)
        quantity *= factor
        rest = rest[unit.end():]
        if family == "each" and word not in ("whole", "pc", "pcs", "piece", "pieces"):
            # "2 slices orange" -> "orange slice", "6 leaves mint" -> "mint leaf"
            singular = SINGULAR.get(word, word)
            rest = rest.strip()
            if singular == "twist" and re.search(r"\b(peel|zest)\b", rest):
                pass  # "1 twist orange peel" is just "orange peel"
            elif rest and singular not in rest:
                rest = f"{rest} {singular}"
    elif quantity is not None:
        family = "each"  # "2 strawberries", "1 egg white"

    name = re.sub(r"^\s*(of|x)\s+", "", rest).strip(" ,.;:-")
    name = re.sub(r"^[\d.]+\s*(liters?|l)\s+of\s+", "", name)  # "1 bottle, 0.75 liter of cava"
    name = re.sub(r"\bto taste\b", " ", name)

    if quantity is None and _TOP_UP.search(name):
        quantity, family = TOP_UP_ML, "ml"
    name = _TOP_UP.sub(" ", name)
    name = re.sub(r"^\s*with\s+", "", name)
    name = re.sub(r"\b(with|up)\s*$", "", name)
    name = " ".join(name.split()).strip(" ,.;:-")

    if quantity is not None and quantity <= 0:
        quantity, family = None, None
    if quantity is not None:
        quantity = round(quantity, 2)
    return Line(original, name, quantity, family, optional, original[:50])
