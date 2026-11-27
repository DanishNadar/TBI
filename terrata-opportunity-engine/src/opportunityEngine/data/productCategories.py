# Keyword taxonomy for merchandise categories and their documented HS chapter mapping. The retailer's descriptions are free text, so categories come from ordered keyword rules (first match wins). HS chapters are linked only where the category's goods clearly fall in that chapter; "mappingConfidence" records how defensible each link is. Categories without a defensible chapter get no trade features.

from __future__ import annotations

import re

import pandas as pd

# (category, keywords, hsChapters, mappingConfidence, rationale)
CATEGORY_RULES: list[tuple[str, list[str], list[str], str, str]] = [
    ("seasonal", ["CHRISTMAS", "XMAS", "ADVENT", "SANTA", "REINDEER", "EASTER", "SNOWMAN", "NATIVITY"],
     ["95"], "high", "HS 9505 covers festive, carnival and Christmas articles."),
    ("jewellery", ["NECKLACE", "BRACELET", "EARRING", "BROOCH", "DIAMANTE", "BEAD", "HAIR CLIP", "HAIRCLIP", "HAIR SLIDE", "BANGLE", "RING", "PENDANT", "CHARM BRACELET"],
     ["71"], "high", "HS 7117 covers imitation jewellery."),
    ("toys_games", ["TOY", "GAME", "DOLL", "PUZZLE", "JIGSAW", "HARMONICA", "DOMINO", "SKITTLES", "PLAYHOUSE", "BUILDING BLOCK", "ALPHABET BLOCK", "SOLDIER", "TEDDY", "GLIDER", "PAINT SET", "CRAYON", "SPINNING TOP", "MARBLES", "KITE", "BUBBLES"],
     ["95"], "high", "HS 9503-9504 cover toys and games."),
    ("lighting_candles", ["T-LIGHT", "TLIGHT", "T LIGHT", "LANTERN", "CANDLE", "LAMP", "NIGHT LIGHT", "LIGHTS", "LIGHT HOLDER", "CHANDELIER"],
     ["94"], "medium", "Lamps fall in HS 9405; candles (HS 3406) are not mapped, so the link is partial."),
    ("bags", ["BAG", "SHOPPER", "PURSE", "WASHBAG", "TOTE", "RUCKSACK", "BACKPACK"],
     ["42"], "medium", "Handbags and shopping bags fall in HS 4202; jute and cotton bags fall in HS 6305."),
    ("textiles", ["HOT WATER BOTTLE", "HOTTIE", "TOWEL", "FLANNEL", "CUSHION", "THROW", "BLANKET", "HAND WARMER", "SCARF", "TISSUES", "TEA COSY", "OVEN GLOVE", "QUILT", "CURTAIN"],
     ["63"], "medium", "HS 63 covers made-up textile articles; rubber hot-water bottles are HS 40 and are not mapped."),
    ("kitchen_dining", ["CAKE", "TEACUP", "TEA SET", "TEAPOT", "MUG", "CUP", "SAUCER", "BOWL", "PLATE", "CUTLERY", "BAKING", "JAR", "TIN", "JUG", "LUNCH BOX", "CAKESTAND", "KITCHEN", "POPCORN", "SNACK", "COOKIE", "BREAD", "EGG", "SPOON", "PANTRY", "RECIPE", "JAM ", "APRON", "TRAY", "COASTER", "BOTTLE", "GLASS", "STRAW", "NAPKIN", "TOAST", "MILK", "SUGAR", "COFFEE", "TEA "],
     ["69", "70"], "medium", "Ceramic (HS 6911-6912) and glass (HS 7013) tableware; metal and plastic kitchenware are not mapped."),
    ("stationery_party", ["PAPER", "CARD", "WRAP", "BUNTING", "PARTY", "NOTEBOOK", "NOTE BOOK", "PENCIL", "PEN ", "CALENDAR", "STICKER", "DOILIES", "DOILY", "ENVELOPE", "JOURNAL", "ERASER", "RUBBER", "TAPE", "GIFT TAG", "BALLOON", "CONFETTI"],
     ["48"], "medium", "HS 48 covers paper stationery and articles; printed cards (HS 49) are not mapped."),
    ("home_decor", ["HEART", "SIGN", "FRAME", "DOORMAT", "CLOCK", "MIRROR", "DECORATION", "ORNAMENT", "WICKER", "CABINET", "DRAWER", "HOOK", "KNOB", "RACK", "WALL", "CHALKBOARD", "MEMOBOARD", "MEMO BOARD", "PICTURE", "VASE", "BASKET", "TRINKET", "HANGING", "GARLAND", "WREATH", "BOX", "PARASOL", "UMBRELLA", "DOORSTOP", "PLAQUE", "BIRD", "CHEST", "STOOL", "SHELF"],
     ["94", "83"], "low", "Furniture and furnishing (HS 94) and base-metal ornaments (HS 8306) cover only part of this mixed group."),
    ("garden_outdoor", ["GARDEN", "PLANT", "WATERING", "PICNIC", "FLOWER POT", "HERB", "SEED", "BIRDHOUSE", "FEEDER", "BBQ"],
     [], "none", "Garden items span many HS chapters; no single defensible mapping."),
]

OTHER_CATEGORY = "other"


def _compilePatterns() -> list[tuple[str, re.Pattern]]:
    patterns = []
    for category, keywords, *_ in CATEGORY_RULES:
        # Keywords match at a word start, so "RING" does not match "SPRING" but does match "RINGS"
        escaped = "|".join(re.escape(keyword.strip()) for keyword in keywords)
        patterns.append((category, re.compile(r"\b(?:" + escaped + ")")))
    return patterns


_PATTERNS = _compilePatterns()


def categorizeDescription(description: str | None) -> str:
    if not isinstance(description, str):
        return OTHER_CATEGORY
    text = description.upper().strip()
    for category, pattern in _PATTERNS:
        if pattern.search(text):
            return category
    return OTHER_CATEGORY


def categorizeProducts(descriptions: pd.Series) -> pd.Series:
    # Categories for unique descriptions, broadcast back to the series.
    unique = pd.Series(descriptions.dropna().unique())
    lookup = dict(zip(unique, unique.map(categorizeDescription)))
    return descriptions.map(lookup).fillna(OTHER_CATEGORY)


def categoryHsTable() -> pd.DataFrame:
    rows = [{"category": category, "hsChapters": ",".join(chapters), "mappingConfidence": confidence, "rationale": rationale, "keywords": ", ".join(keywords)}
            for category, keywords, chapters, confidence, rationale in CATEGORY_RULES]
    rows.append({"category": OTHER_CATEGORY, "hsChapters": "", "mappingConfidence": "none", "rationale": "No keyword matched.", "keywords": ""})
    return pd.DataFrame(rows)


def categoryChapters() -> dict[str, list[str]]:
    return {category: chapters for category, _, chapters, _, _ in CATEGORY_RULES}
