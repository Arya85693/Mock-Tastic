"""Reading Kroger product records: package size and price.

Used by fetch_kroger_prices.py (to pick products) and build_mysql_csvs.py (to make price rows).
"""

from __future__ import annotations

import re


def parse_size(text: str | None) -> tuple[float, str] | None:
    """Kroger's size text -> (amount, family), with family ml, g or each.

    '32 fl oz' -> (946.4, 'ml')   '1 gal' -> (3785.4, 'ml')   '16 oz' -> (453.6, 'g')
    '12 ct' -> (12, 'each')       '6 ct / 12 fl oz' -> (2129.4, 'ml')   '750 ml' -> (750, 'ml')
    On Kroger, "oz" alone is a weight and "fl oz" is a volume.
    """
    if not text:
        return None
    text = text.lower().replace(",", "").strip()
    multiplier = 1.0
    # Multipacks: "6 ct / 12 fl oz", "24 bottles / 16.9 fl oz", "12 cans / 12 fl oz", "8 - 14.9 fl oz"
    pack = re.match(r"^(\d+(?:\.\d+)?)\s*(?:ct|pk|pack|count|bottles?|cans?)?\s*[/-]\s*(.+)$", text)
    if pack:
        multiplier, text = float(pack.group(1)), pack.group(2)
    match = re.match(r"^(\d+(?:\.\d+)?|\.\d+)\s*([a-z. ]+)$", text)
    if not match:
        return None
    amount, unit = float(match.group(1)), match.group(2).strip().rstrip(".")
    factors = {
        "fl oz": ("ml", 29.5735), "fl. oz": ("ml", 29.5735), "floz": ("ml", 29.5735),
        "ml": ("ml", 1), "l": ("ml", 1000), "liter": ("ml", 1000), "lt": ("ml", 1000),
        "gal": ("ml", 3785.41), "qt": ("ml", 946.353), "pt": ("ml", 473.176),
        "oz": ("g", 28.3495), "lb": ("g", 453.592), "lbs": ("g", 453.592), "g": ("g", 1), "kg": ("g", 1000),
        "ct": ("each", 1), "each": ("each", 1), "count": ("each", 1), "pk": ("each", 1),
    }
    if unit not in factors:
        return None
    family, factor = factors[unit]
    return round(amount * factor * multiplier, 2), family


def regular_price(product: dict) -> tuple[float | None, float | None]:
    """(regular, promo) price of the product's first item at the chosen store."""
    for item in product.get("items") or []:
        price = item.get("price") or {}
        regular = price.get("regular") or None
        promo = price.get("promo") or None
        if regular:
            return float(regular), (float(promo) if promo else None)
    return None, None


def first_size(product: dict) -> str:
    for item in product.get("items") or []:
        if item.get("size"):
            return item["size"]
    return ""
