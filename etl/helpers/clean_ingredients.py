"""Rules for cleaning ingredient names and classifying ingredients.

clean_name()     strips descriptive words: "freshly squeezed lime juice" -> "lime juice"
canonical()      applies aliases:          "club soda" -> "soda water"
is_alcoholic()   keyword rules:            "triple sec" -> True, "ginger beer" -> False
ingredient_type() keyword rules:           "grenadine" -> "syrup"

These rules are part of your data-acquisition methodology. Describe them in the
overview PDF, and add to the alias list whenever the report shows near-duplicates.
"""

from __future__ import annotations

import csv
import re
import unicodedata

from helpers.settings import HAND_EDITED_DIR
from helpers.utils import match_key

# Lines whose ingredient is one of these are dropped entirely.
# "n a" is "N/A" after cleaning; "citruses" is too vague to measure or price.
SKIP = {"ice", "crushed ice", "ice cubes", "cubed ice", "ice cube", "shaved ice", "cracked ice", "",
        "n a", "na", "none", "citrus", "citruses"}

# Words that describe an ingredient without changing what it is.
_DESCRIPTORS = [
    r"100% agave", r"freshly squeezed", r"fresh squeezed", r"freshly", r"fresh", r"squeezed",
    r"chilled", r"cold", r"good quality", r"high quality", r"premium", r"homemade", r"home made",
    r"store bought", r"plain", r"large", r"small", r"ripe", r"organic", r"to taste", r"or more",
    r"approximately", r"about", r"sliced", r"chopped", r"diced", r"pitted", r"peeled",
    r"thin", r"quarter size", r"raw", r"whole", r"ground", r"up to taste", r"grated", r"if requested",
]
_DESCRIPTOR_PATTERN = re.compile(r"\b(" + "|".join(_DESCRIPTORS) + r")\b")

# Built-in aliases: messy name (after clean_name) -> canonical name.
# data/hand_edited/ingredient_aliases.csv adds to these, and wins when both list the same alias.
ALIASES = {
    # citrus juices
    "juice of lime": "lime juice", "lime juice cordial": "lime cordial",
    "lemon juice juice": "lemon juice", "juice of lemon": "lemon juice",
    # sodas and waters
    "club soda": "soda water", "soda": "soda water", "carbonated water": "soda water",
    "sparkling water": "soda water", "seltzer": "soda water", "seltzer water": "soda water",
    "tonic": "tonic water", "indian tonic water": "tonic water",
    "coca cola": "cola", "coca-cola": "cola", "coke": "cola",
    "sprite": "lemon-lime soda", "7up": "lemon-lime soda", "7-up": "lemon-lime soda",
    # sweeteners
    "sugar syrup": "simple syrup", "simple sugar syrup": "simple syrup", "gomme syrup": "simple syrup",
    "syrup": "simple syrup", "simple syrup syrup": "simple syrup", "rich simple syrup": "simple syrup",
    "white sugar": "sugar", "caster sugar": "sugar", "superfine sugar": "sugar",
    "granulated sugar": "sugar", "powdered sugar": "sugar", "cane sugar": "sugar",
    "sugar cubes": "sugar cube", "agave nectar": "agave syrup", "grenadine syrup": "grenadine",
    "orgeat": "orgeat syrup", "almond syrup": "orgeat syrup", "honey syrup": "honey syrup",
    # bitters
    "angostura": "angostura bitters", "aromatic bitters": "angostura bitters", "bitters": "angostura bitters",
    # spirits
    "light rum": "white rum", "silver rum": "white rum", "white cuban rum": "white rum", "rum": "white rum",
    "dark jamaican rum": "dark rum", "black rum": "dark rum", "jamaican rum": "dark rum",
    "tequila blanco": "tequila", "blanco tequila": "tequila", "silver tequila": "tequila",
    "tequila 100%": "tequila", "bourbon whiskey": "bourbon", "bourbon whisky": "bourbon",
    "rye": "rye whiskey", "rye whisky": "rye whiskey", "scotch": "scotch whisky",
    "dry gin": "gin", "london dry gin": "gin", "vodka citron": "citrus vodka", "citron vodka": "citrus vodka",
    "cognac brandy": "cognac",
    # liqueurs and wines
    "cointreau": "triple sec", "orange liqueur": "triple sec", "orange curacao": "triple sec",
    "kahlua": "coffee liqueur", "maraschino": "maraschino liqueur", "maraschino luxardo": "maraschino liqueur",
    "red vermouth": "sweet vermouth", "rosso vermouth": "sweet vermouth", "vermouth rosso": "sweet vermouth",
    "italian vermouth": "sweet vermouth", "french vermouth": "dry vermouth",
    "sparkling wine": "champagne", "brut champagne": "champagne",
    # dairy and eggs
    "heavy cream": "cream", "double cream": "cream", "light cream": "cream", "whipping cream": "cream",
    "cream of coconut": "coconut cream", "egg whites": "egg white", "egg yolks": "egg yolk",
    # herbs, garnishes, fruit
    "mint leaves": "mint", "mint leaf": "mint", "mint sprig": "mint", "mint sprigs": "mint",
    "sprig of mint": "mint", "basil leaves": "basil", "basil leaf": "basil",
    "maraschino cherries": "maraschino cherry", "cocktail cherry": "maraschino cherry",
    "cherry": "maraschino cherry", "cherries": "maraschino cherry",
    "orange zest": "orange peel", "orange twist": "orange peel", "zest of orange": "orange peel",
    "lemon zest": "lemon peel", "lemon twist": "lemon peel", "zest of lemon": "lemon peel",
    "lime wheel": "lime wedge", "lime slice": "lime wedge", "lime wedges": "lime wedge",
    "lemon wheel": "lemon wedge", "lemon slice": "lemon wedge", "lemon wedges": "lemon wedge",
    "orange wheel": "orange slice", "orange slices": "orange slice",
    "salt rim": "salt", "half salt rim": "salt", "pinch of salt": "salt",
    "strawberries": "strawberry", "blackberries": "blackberry", "raspberries": "raspberry",
    "espresso coffee": "espresso", "hot coffee": "coffee", "brewed coffee": "coffee",
    "water": "water", "plain water": "water",
    # brand names and spellings seen in the IBA list
    "smirnoff vodka": "vodka", "vodka vanilla": "vanilla vodka", "bitter campari": "campari",
    "sweet red vermouth": "sweet vermouth", "sweet vermouth cinzano rosso": "sweet vermouth",
    "white cuban ron": "white rum", "cuban rum": "white rum", "kahlúa": "coffee liqueur",
    "licor amaretto": "amaretto", "licor frangelico": "frangelico", "dom bénédictine": "bénédictine",
    "benedictine": "bénédictine", "fernet branca": "fernet", "egg white white": "egg white",
    "white cane sugar": "sugar", "monin honey syrup": "honey syrup", "honey mix": "honey syrup",
    "lime cut into wedges": "lime", "champagne to serve on the side": "champagne",
    "luxardo": "maraschino liqueur", "maraschino liqueur luxardo": "maraschino liqueur",
    "cherry brandy luxardo": "cherry brandy", "strong espresso": "espresso", "white smooth grappa": "grappa",
    "amber jamaican rum": "dark rum", "gold jamaican rum": "dark rum", "jamaican dark rum": "dark rum",
    "goslings rum": "dark rum", "gold puerto rican rum": "aged rum", "blended aged rum": "aged rum",
    "ron profundo havana club": "aged rum", "ron smoky havana club": "aged rum",
    "white peach puree": "peach puree", "cachaca": "cachaça", "pernod": "absinthe",
    "orange curaçao": "triple sec", "curaçao": "triple sec", "curacao": "triple sec",
    "red tawny port wine": "port wine", "gengibre slice": "ginger", "quarter ginger": "ginger",
    "cloves": "clove", "red chili pepper slice": "red chili pepper", "slices red chili pepper": "red chili pepper",
    "italian basil leaves": "basil", "pineapple chunks": "pineapple chunk", "mint sprigs": "mint",
    "lime juice cordial": "lime cordial", "demerara sugar syrup": "demerara syrup",
    # garnish spellings seen in the IBA garnish text
    "mint spring": "mint", "mint springs": "mint", "mint leave": "mint",
    "rind of one lemon spiral": "lemon peel", "lemon spiral": "lemon peel", "lemon rind": "lemon peel",
    "orange rind": "orange peel", "lime zest": "lime peel", "lime twist": "lime peel",
    "candied ginger slices": "candied ginger", "candied ginger slice": "candied ginger",
    "white grapes": "grape", "grapes": "grape", "celery stalk": "celery", "celery stick": "celery",
    "green olives": "olive", "green olive": "olive", "olives": "olive",
    "rectangular chunk of pineapple": "pineapple chunk", "chunk of pineapple": "pineapple chunk",
}


def _load_manual_aliases() -> dict[str, str]:
    path = HAND_EDITED_DIR / "ingredient_aliases.csv"
    if not path.exists():
        return {}
    out = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            alias = clean_name(row.get("alias", ""))
            target = clean_name(row.get("canonical", ""))
            if alias and target:
                out[alias] = target
    return out


_UNIT_OF = re.compile(r"^(sprigs?|slices?|wedges?|wheels?|twists?|pieces?|leaves|leaf|cubes?|sticks?) of (?:a |an )?(.+)$")
_UNIT_SINGULAR = {"sprigs": "sprig", "slices": "slice", "wedges": "wedge", "wheels": "wheel", "twists": "twist",
                  "pieces": "piece", "leaves": "leaf", "cubes": "cube", "sticks": "stick"}


# Words in front of a garnish that are not part of its name: "optionally use a lemon zest".
_LEADING_FILLER = re.compile(
    r"^(?:\s*(?:optionally|optional|ly garnish(?:\s+with)?|garnish(?:ed)?(?:\s+with)?|use|with|a|an|one|some)\b)+\s*")


def clean_name(raw: str) -> str:
    """Lowercase, drop descriptive words and notes, keep the ingredient itself."""
    text = unicodedata.normalize("NFC", raw).lower().strip()
    text = text.replace("’", "'")
    text = re.sub(r"\([^)]*\)", " ", text)
    text = text.split(",")[0]          # "lemonade, chilled" -> "lemonade"
    text = re.split(r"\s+or\s+", text)[0]  # "lime or lemon juice" -> "lime"
    text = _DESCRIPTOR_PATTERN.sub(" ", text)
    text = re.sub(r"^\s*(of|the)\s+", "", text)
    text = re.sub(r"[^\w\s%'&-]", " ", text)
    text = " ".join(text.split())
    text = _LEADING_FILLER.sub("", text)  # "optionally a lemon zest" -> "lemon zest"
    unit_of = _UNIT_OF.match(text)  # "slice of lime" -> "lime slice"
    if unit_of:
        word = unit_of.group(1)
        text = f"{unit_of.group(2)} {_UNIT_SINGULAR.get(word, word)}"
    return text


_MANUAL_ALIASES: dict[str, str] | None = None


def canonical(cleaned: str) -> str:
    global _MANUAL_ALIASES
    if _MANUAL_ALIASES is None:
        _MANUAL_ALIASES = _load_manual_aliases()
    seen = set()
    name = cleaned
    while name not in seen:  # follow alias chains: "lime" -> "lime juice"
        seen.add(name)
        name = _MANUAL_ALIASES.get(name, ALIASES.get(name, name))
    return name


# ---------------------------------------------------------------- alcohol

_ALCOHOL_WORDS = [
    r"vodka", r"gin", r"rum", r"tequila", r"mezcal", r"whisk(?:e)?y", r"bourbon", r"scotch", r"rye whiskey",
    r"brandy", r"cognac", r"armagnac", r"calvados", r"applejack", r"pisco", r"grappa", r"cacha[cç]a",
    r"aquavit", r"akvavit", r"kirsch", r"sake", r"soju", r"absinthe", r"pastis", r"ouzo", r"sambuca",
    r"liqueur", r"schnapps", r"triple sec", r"curacao", r"cointreau", r"grand marnier", r"amaretto",
    r"campari", r"aperol", r"chartreuse", r"benedictine", r"b[ée]n[ée]dictine", r"drambuie", r"galliano",
    r"frangelico", r"chambord", r"midori", r"malibu", r"j[aä]germeister", r"fernet", r"cynar", r"amaro",
    r"lillet", r"pimm'?s", r"limoncello", r"falernum", r"st[- ]germain", r"cr[eè]me de", r"irish cream",
    r"baileys", r"advocaat", r"punsch", r"vermouth", r"sherry", r"port", r"madeira", r"marsala",
    r"wine", r"champagne", r"prosecco", r"cava", r"beer", r"lager", r"stout", r"porter", r"ale",
    r"hard cider", r"bitters", r"alcohol", r"spirit",
    # Less common spirits, liqueurs and fortified wines found in the sources
    r"eau[- ]de[- ]vie", r"herbsaint", r"pineau", r"suze", r"aguardiente", r"licor", r"crispin",
]
_ALCOHOL_PATTERN = re.compile(r"\b(" + "|".join(_ALCOHOL_WORDS) + r")\b")
_NOT_ALCOHOL_PATTERN = re.compile(
    r"\b(non[- ]?alcoholic|alcohol[- ]free|zero[- ]proof|virgin|maraschino cherry|ginger beer|ginger ale|"
    r"root beer|birch beer|wine vinegar|rum extract|bitter lemon|sherry vinegar)\b"
)


def is_alcoholic(name: str) -> bool:
    text = name.lower()
    if _NOT_ALCOHOL_PATTERN.search(text):
        return False
    # Check the accent-free form too, so "cachaça" and "cachaca" both match.
    return bool(_ALCOHOL_PATTERN.search(text)) or bool(_ALCOHOL_PATTERN.search(match_key(name)))


# ---------------------------------------------------------------- types

_TYPE_RULES = [
    # (type, pattern) checked in order; alcoholic ingredients are handled first.
    ("garnish", r"\b(peel|twist|wedge|wheel|zest|cherry|olive|rim|garnish|slice|spear|celery|candied)\b"),
    ("juice", r"\b(juice|nectar|puree|purée)\b"),
    ("syrup", r"\b(syrup|grenadine|honey|agave|orgeat|cordial|sugar|molasses)\b"),
    ("soda", r"\b(soda|tonic|ginger ale|ginger beer|cola|sparkling|lemonade|seltzer|water|kombucha)\b"),
    ("dairy", r"\b(cream|milk|egg|butter|yogurt|yoghurt|half and half)\b"),
    ("herb", r"\b(mint|basil|rosemary|thyme|sage|cilantro|lavender|leaf|leaves)\b"),
    ("spice", r"\b(pepper|cinnamon|nutmeg|clove|chili|chile|tabasco|worcestershire|salt|cardamom|vanilla|hot sauce)\b"),
    ("fruit", r"\b(lime|lemon|orange|grapefruit|berry|berries|strawberr\w*|raspberr\w*|blackberr\w*|blueberr\w*|"
              r"pineapple|apple|peach|mango|banana|passion|watermelon|melon|cucumber|kiwi|pomegranate|grape|coconut)\b"),
    ("coffee & tea", r"\b(coffee|espresso|tea|matcha|cocoa|chocolate)\b"),
]
_LIQUEUR = re.compile(r"\b(liqueur|schnapps|triple sec|curacao|amaretto|campari|aperol|chartreuse|benedictine|"
                      r"drambuie|galliano|frangelico|chambord|midori|malibu|limoncello|falernum|st[- ]germain|"
                      r"cr[eè]me de|irish cream|baileys|j[aä]germeister|fernet|cynar|amaro|bitters|pimm'?s|"
                      r"absinthe|pastis|ouzo|sambuca|advocaat|punsch)\b")
_WINE = re.compile(r"\b(wine|vermouth|champagne|prosecco|cava|sherry|port|madeira|marsala|lillet|sake)\b")
_BEER = re.compile(r"\b(beer|lager|stout|porter|ale|hard cider)\b")


def ingredient_type(name: str, alcoholic: bool) -> str:
    text = name.lower()
    if alcoholic:
        if _LIQUEUR.search(text):
            return "liqueur"
        if _WINE.search(text):
            return "wine"
        if _BEER.search(text):
            return "beer"
        return "spirit"
    if "coconut cream" in text or "coconut milk" in text:
        return "mixer"
    for kind, pattern in _TYPE_RULES:
        if re.search(pattern, text):
            return kind
    return "other"


# Approximate weight of one item, used to turn per-100 g nutrition and prices into
# "per 100 items" for ingredients counted with base unit "each". Rough averages.
EACH_WEIGHT_G = {
    "maraschino cherry": 5, "lime wedge": 8, "lemon wedge": 8, "orange slice": 15, "orange peel": 3,
    "lemon peel": 3, "lime peel": 3, "grapefruit peel": 4, "mint": 0.5, "basil": 0.5, "sugar cube": 4,
    "egg": 50, "egg white": 30, "egg yolk": 17, "strawberry": 12, "blackberry": 5, "raspberry": 4,
    "blueberry": 1.5, "olive": 4, "cucumber slice": 7, "lime": 67, "lemon": 84, "orange": 130,
    "banana": 118, "pineapple wedge": 30, "pineapple chunk": 15, "cinnamon stick": 3,
    "pineapple spear": 30, "pineapple slice": 30, "dehydrated pineapple slice": 5, "celery": 40,
    "grape": 5, "candied ginger": 5, "lemon slice": 15, "lime slice": 10,
    "ginger slice": 5, "basil sprig": 2, "rosemary sprig": 1.5, "mint sprig": 1, "thyme sprig": 0.5,
    "cranberry": 1.2, "clove": 0.1,
    # whole fruits use USDA's "1 medium" weight; wedges and slices are a share of it
    "apple": 182, "apple slice": 15, "peach": 150, "peach slice": 15, "plum": 66, "passion fruit": 18,
    "pear wedge": 22, "orange wedge": 16, "grapefruit slice": 30, "kiwi wedge": 12, "cantaloupe cube": 10,
    "brandied cherry": 5, "ginger": 5, "cilantro leaf": 0.1, "coriander leaf": 0.1, "jalapeno slice": 3,
    "green bell pepper slice": 10, "red chili pepper": 45, "red hot chili pepper slice": 2,
}
