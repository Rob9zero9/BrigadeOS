# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Fixed lists and the plain business rules from spec v0.3 (no GUI code here)."""

# Storage areas, in the order the spec fixes (section 5).
AREAS = ["Dry", "Cold", "Freezer", "House-Made", "Bar", "Chemical"]
HOUSE_MADE = "House-Made"

# Units: ONE master list lives in units.py; every unit box in the program draws from it.
from .units import (COUNT_UNITS, ITEM_UNITS as UNITS, MASTER_UNITS as LINE_UNITS,  # noqa: F401
                    PURCHASE_UNITS, STANDARD_UNITS, VOLUME_UNITS, WEIGHT_UNITS)

# 0.3.6: the Yields reference page (Inventory > Yields), in this order.
YIELD_CATEGORIES = ["Meats & Seafood", "Fruits & Vegetables", "Pastas & Grains"]

# Suggestions for the Source box on a Yields row. The box is not locked to this
# list: type anything (for example "My trim test").
YIELD_SOURCES = ["Chef's list", "USDA AH-102 (1975)", "USDA AH-102", "My kitchen"]

# House-Made items are costed per liter or per kilogram.
COST_BASES = ["L", "kg"]

CURRENCIES = ["$", "₩", "£", "€"]
# 0.3.7: what each sign is called in Settings. Won has no cents: it shows as whole won.
CURRENCY_NAMES = {"$": "US dollar (USD)", "₩": "Korean won (KRW), whole won",
                  "£": "British pound (GBP)", "€": "Euro (EUR)"}
WHOLE_CURRENCIES = {"₩"}

# 0.3.9: the currency list by code. CAD, AUD and NZD use the $ sign and 2 decimals, the
# same as USD; the code is kept with it so Settings can tell them apart.
#   code: (sign, name)
CURRENCY_CODES = {
    "USD": ("$", "US dollar"),
    "CAD": ("$", "Canadian dollar"),
    "AUD": ("$", "Australian dollar"),
    "NZD": ("$", "New Zealand dollar"),
    "KRW": ("₩", "Korean won"),
    "GBP": ("£", "British pound"),
    "EUR": ("€", "Euro"),
}
CURRENCY_ORDER = ["USD", "CAD", "AUD", "NZD", "KRW", "GBP", "EUR"]
_SIGN_CODE = {"$": "USD", "₩": "KRW", "£": "GBP", "€": "EUR"}   # a sign on its own


def currency_label(code):
    """What the Settings list shows: '$  CAD  Canadian dollar'."""
    sign, name = CURRENCY_CODES[code]
    return f"{sign}  {code}  {name}"


CURRENCY_LABELS = [currency_label(c) for c in CURRENCY_ORDER]


def currency_code(choice):
    """The code for a choice: 'CAD', a list label ('$  CAD  Canadian dollar') or a sign
    on its own ('$' = USD, from older files). None if it is not on the list."""
    text = " ".join((choice or "").split())
    if text in _SIGN_CODE:
        return _SIGN_CODE[text]
    for part in text.replace("(", " ").replace(")", " ").split():
        if part.upper() in CURRENCY_CODES and (part.isupper() or part == text):
            return part.upper()
    return None


def currency_name(code):
    """'Canadian dollar (CAD)'; won adds ', whole won'."""
    sign, name = CURRENCY_CODES[code]
    return f"{name} ({code})" + (", whole won" if sign in WHOLE_CURRENCIES else "")


def format_money(v, cur, small=False):
    """One place that writes a price or a cost. $ 1394.2 -> '$1,394.20'.
    Won (₩) is written in whole won with commas and NO decimals, always rounded UP to the
    next whole won so a plate is never under-costed: 1394.2 -> '₩1,395'. Display only: the
    number kept in the file keeps every decimal. A cost below 1 (like 0.0044 a gram) shows
    4 decimals when small=True (not for won). Returns '' for no value."""
    import math
    if v is None:
        return ""
    cur = cur or ""
    if cur in WHOLE_CURRENCIES:
        a = math.ceil(round(abs(v), 6))          # round(…, 6): 1395.0000001 stays 1395
        sign = "-" if v < 0 and a else ""
        return f"{sign}{cur}{a:,}"
    if small and abs(v) < 1:
        return f"{cur}{v:,.4f}"
    return f"{cur}{v:,.2f}"


# 0.3.7: in whole won, a cost per gram or per mL is shown per kg or per L instead. ₩8.9 a
# gram would round up to ₩9/g, and 600 g × ₩9 is not the ₩5,340 the line really costs;
# ₩8,900/kg reads true. Display only.
_PER_BIG = {"g": ("kg", 1000.0), "mL": ("L", 1000.0), "ml": ("L", 1000.0)}


def unit_cost_text(v, unit, cur):
    """'$0.0089/g', or in won '₩8,900/kg'. '—' when there is no cost."""
    if v is None:
        return "—"
    if (cur or "") in WHOLE_CURRENCIES and unit in _PER_BIG:
        big, k = _PER_BIG[unit]
        return f"{format_money(v * k, cur)}/{big}"
    return f"{format_money(v, cur, small=True)}/{unit}"

# Home menu: (label, built yet?)
# 0.3.9: Cost Cards sits right under Recipe Manager (same dishes, two views).
# 0.3.12: Menu sits right under Cost Cards.
# 0.3.25: two-column Home screen with Nutrition on the right and How to Use across the bottom.
HOME_LEFT = [
    "Inventory",
    "Recipe Manager",
    "Cost Cards",
    "Menu",
    "Catering",
    "Prime Cost & P&L",
]
HOME_RIGHT = [
    "Inventory Count",
    "Order Sheet",
    "Nutrition",
    "Recipe Book",
    "Baker's Percentage",
    "Settings & Backup",
]
HOME_BOTTOM = "How to Use BrigadeOS"

MENU = [(label, True) for label in HOME_LEFT + HOME_RIGHT + [HOME_BOTTOM]]


def unit_label(qty, unit):
    """'case' becomes 'cases' for anything but exactly 1. Other units are written as they
    are (0.3.14: the short kitchen units read the same for one or many: 1 cs, 3 cs)."""
    if unit == "case" and qty != 1:
        return "cases"
    return unit


def is_house_made(area):
    return area == HOUSE_MADE


def has_par(item):
    """A par only counts on a purchased item, and only when one was typed in.
    A blank par is ignored. It is NOT treated as zero."""
    return (not is_house_made(item["area"])) and item.get("par") is not None


def is_low(item):
    """Low only when a par is set and on hand is below it. House-Made never."""
    return has_par(item) and item["on_hand"] < item["par"]


def order_quantity(item):
    """Order quantity = par - on hand, never below 0. None when there is no par."""
    if not has_par(item):
        return None
    return max(item["par"] - item["on_hand"], 0)


def price_per_unit(item):
    """Price per kg/lb/etc. = price / purchase weight, when both are set."""
    price, weight = item.get("price"), item.get("purchase_weight")
    if price is None or not weight:
        return None
    return price / weight


def ep_price_per_unit(item):
    """EP cost = AP price / yield percent (yield typed as 80 for 80%)."""
    ap = price_per_unit(item)
    y = item.get("yield_pct")
    if ap is None or not y:
        return None
    return ap / (y / 100.0)


def order_quantity_whole(item):
    """Order quantity rounded UP to a whole pack unit (spec section 10 / step 3).

    Par and on hand are both in the unit the vendor sells in (case, each, kg...),
    so par - on hand is rounded up to the next whole one of those. 0.3 cases -> 1 case.
    Never below zero. None when the item has no par (or is House-Made)."""
    import math
    q = order_quantity(item)
    if q is None:
        return None
    # tiny tolerance so 2.0000000001 does not become 3
    return max(int(math.ceil(q - 1e-9)), 0)


def needs_order(item):
    """On the order sheet: purchased, par set, on hand below par."""
    return is_low(item)


def _try_convert(amount, from_unit, to_unit, pack_count=None):
    """amount of from_unit expressed in to_unit, or None if the two do not convert."""
    from . import units
    try:
        out = units.convert(amount, from_unit, to_unit, pack_count)
    except (units.UnitError, TypeError, ValueError, KeyError, ZeroDivisionError):
        return None
    return out if out and out > 0 else None


def pack_order_info(item):
    """0.3.13: what ONE whole pack from the vendor is, in the item's own unit. The Order
    Sheet always orders whole packs when this is known; there is no separate tick.

    Read from the Bought-as row: 1 case of 12 kg -> 12 kg (pack total = count x size of each
    in its unit); 12 bottle of 250 mL on a bottle item -> 12 bottle; 1 box of 5 lb -> 5 lb;
    1 case of 6 #10 can on a case item -> 1 case. An older item that still has a typed
    "Vendor sells by" case size keeps it. Returns None when the pack is simply one of the
    item's unit (order whole units) or nothing converts. A dict:
      size  the pack in the item's unit      word  what one pack is called (case, box ...)
      text  '12 kg' / '12 bottle'
    Never raises."""
    from . import units
    if is_house_made(item["area"]) or not item.get("unit"):
        return None
    unit, pc = item["unit"], item.get("pack_count")
    amt, cu = item.get("vendor_case_amount"), item.get("vendor_case_unit")
    if amt and cu:                                     # an older typed case size wins
        size = _try_convert(amt, cu, unit, pc)
        if size:
            return {"size": size, "word": "cs", "text": f"{units.fmt(amt)} {cu}"}
    if item.get("case_count") is not None:
        tiered = _tiered_pack_info(item)
        if tiered is not False:
            return tiered
    from . import purchase
    count = pc or 1
    pu = purchase.pack_unit_of(item)
    pw, wu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    size = None
    if pu in units.CASES and unit in units.CASES:
        # 1 case of 6 #10 can, counted in cases: the pack is the case(s) bought, whatever is
        # inside. (Pack Count here is how many cases, not how many cans.)
        size = count * units.CASES[pu] / units.CASES[unit]
    elif pw and wu and wu not in units.CASES:
        size = _try_convert(pw, wu, unit, pc)
        if size is None and units.COUNT.get(wu) and item.get("net_weight") \
                and item.get("net_weight_unit") in units.GRAMS:
            # 6 x #10 can with a 3 lb label weight each, counted in lb: 18 lb
            size = _try_convert(pw * units.COUNT[wu] * item["net_weight"],
                                item["net_weight_unit"], unit)
    if size is None:
        size = _try_convert(count, pu, unit, pc)
    if size is None or abs(size - 1) < 1e-9:
        return None                                    # one of the unit: order whole units
    if count > 1:
        text, word = f"{units.fmt(count)} {pu}", "cs"
    elif pw and wu:
        text, word = f"{units.fmt(pw)} {wu}", (pu if pu != "ea" else "cs")
    else:
        text, word = f"{units.fmt(count)} {pu}", (pu if pu != "ea" else "cs")
    return {"size": size, "word": word, "text": text}


def _tiered_pack_info(item):
    """0.3.14 three-tier row: ONE outer pack (1 cs of 6 cn x 2890 g) in the item's unit.
    The Order Sheet orders whole outer packs. Returns the pack dict, None (the item is
    counted in the outer pack itself, or nothing converts: order whole units), or False
    when there is no Bought As total to read (fall back to the older reading)."""
    from . import costing, units
    tiers = costing.pack_tiers(item)
    if not tiers:
        return False
    unit = units.normalize(item["unit"])
    count = item.get("pack_count") or 1
    one_outer = tiers["total"] / count
    try:
        idim, ibase = costing.unit_base(item, unit, ep=False)
    except units.UnitError:
        return None
    if idim == tiers["dim"]:
        size = one_outer / ibase if ibase else None
    elif "case" in (idim, tiers["dim"]):
        size = None
    else:
        k = costing.item_base_per(item, tiers["dim"], idim)
        size = one_outer / (ibase * k) if k and ibase else None
    if not size or abs(size - 1) < 1e-9:
        return None
    word = tiers["outer"] or "cs"
    cc, cu, wu = item.get("case_count") or 1, tiers["middle"], tiers["inner"]
    each = tiers["total"] / tiers["containers"]
    each_txt = f"{units.fmt(units.convert(each, units.BASE_OF[tiers['dim']], wu))} {wu}"
    if cu and cu == wu:
        text = f"{units.fmt(cc)} {cu}"
    elif cu or cc != 1:
        text = f"{units.fmt(cc)} {cu or ''} × {each_txt}".replace("  ", " ")
    else:
        text = each_txt
    return {"size": size, "word": word, "text": text}


def case_size_in_item_unit(item):
    """One whole pack in the item's own unit (40 lb case on an item counted in lb -> 40;
    20 kg case on an item counted in lb -> 44.09), or None when it is simply one unit."""
    info = pack_order_info(item)
    return info["size"] if info else None


# 0.3.14: short kitchen units read the same for one or many (1 cs, 3 cs); the older long
# names keep their plurals for anything still written that way.
# 0.3.14: the Order Sheet writes the whole-word packs as plurals (3 boxes, 2 jars, 2 kegs);
# the short kitchen units stay the same for one or many (3 cs, 4 bg, 2 btl).
_PACK_PLURALS = {"case": "cases", "box": "boxes", "jar": "jars", "pail": "pails",
                 "jug": "jugs", "bag": "bags", "pack": "packs",
                 "bottle": "bottles", "can": "cans", "#10 can": "#10 cans", "keg": "kegs",
                 "half case": "half cases", "half keg": "half kegs", "dozen": "dozen"}


def order_plan(item):
    """What to order for one item, or None when there is nothing to order.

    0.3.13: whole packs whenever the pack is known (pack_order_info). Otherwise the
    shortfall (par - on hand) rounded up to a whole unit. Returns a dict:
      qty        number to order (packs when the pack is known, else whole units)
      unit       what qty is counted in ("case", "box" ... or the item's unit)
      by_case    True when rounded to packs
      case_text  '40 lb' (the pack, as the vendor sells it) or None
      text       '1 case (40 lb)', '2 cases (40 lb each)' or '3 gal'
      shortfall  raw par - on hand in the item's unit
    """
    import math
    from . import units
    short = order_quantity(item)
    if short is None or short <= 0:
        return None
    info = pack_order_info(item)
    if info:
        packs = max(int(math.ceil(short / info["size"] - 1e-9)), 0)
        if packs == 0:
            return None
        word = info["word"]
        name = word if packs == 1 else _PACK_PLURALS.get(word, word)
        text = (f"{packs} {name} ({info['text']})" if packs == 1
                else f"{packs} {name} ({info['text']} each)")
        return {"qty": packs, "unit": word, "by_case": True, "case_text": info["text"],
                "text": text, "shortfall": short}
    qty = order_quantity_whole(item)
    if not qty:
        return None
    return {"qty": qty, "unit": item["unit"], "by_case": False, "case_text": None,
            "text": f"{qty} {unit_label(qty, item['unit'])}", "shortfall": short}


# ---- pack size (0.3.6; 0.3.9: the one standard unit list) -------------------------------
# Pack Count = how many units come in what you buy (24). Pack Size = what each unit is
# (can, bottle, bag). The size or amount the price buys goes in Purchase Weight or Volume.
# 0.3.9: the Pack Size list is the SAME standard unit list as On Hand, Purchase Weight or
# Volume and Vendor Sells By. No sizes are built into the list. You can still type your
# own (750 mL bottle, 1 L bottle); a size typed like that is read for the weight/volume
# math and can suggest Purchase Weight or Volume, but it never locks anything.
PACK_SIZE_LABELS = list(STANDARD_UNITS)
# 0.3.14: the Purchased Pack box lists the containers first (cs, ea, dz, cn, btl ...)
from .units import PACK_UNITS as _PACK_UNITS  # noqa: E402
PACK_SIZE_LABELS = list(_PACK_UNITS)
PACK_SIZE_HELP = ("Pack Count = how many units come in what you buy. "
                  "Pack Size = what each unit is (can, bottle, bag). "
                  "The size or amount goes in Purchase Weight or Volume.")


def is_case_pack(label):
    """'Case of 750 mL bottles' (typed): the item is bought by the case."""
    return " ".join((label or "").split()).lower().startswith("case of")


def pack_size_each(label):
    """(amount, unit) in ONE unit when the Pack Size text has a size in it ('750 mL
    bottle' -> (750, 'mL'), 'Half keg (15.5 gal)' -> (15.5, 'gal')), else None. A unit
    word on its own ('can', 'bottle') or '#10 can' has no size: None."""
    import re
    from . import units
    for m in re.finditer(r"(?<![#\d.])(\d+(?:\.\d+)?)\s*(fl\.?\s*oz|[a-zA-Z]+)\b",
                         label or ""):
        unit = m.group(2)
        unit = "fl oz" if re.fullmatch(r"fl\.?\s*oz", unit, re.I) else units.normalize(unit)
        if unit in units.GRAMS or unit in units.MILLILITERS:
            return float(m.group(1)), unit
    return None


def pack_size_amount(label, unit=None, pack_count=None):
    """(amount, unit) a typed pack size suggests for Purchase Weight or Volume, or None (a
    plain unit word like 'can', '#10 can', or a case with no Pack Count yet). A case is one
    size x the Pack Count (12 x 750 mL = 9,000 mL); a half case is half."""
    each = pack_size_each(label)
    if not each:
        return None
    amt, u = each
    from . import units as _u
    unit = _u.normalize(unit)
    if is_case_pack(label) or unit in ("cs", "half cs"):
        if not pack_count:
            return None if is_case_pack(label) else (amt, u)
        return amt * pack_count * (0.5 if unit == "half cs" else 1.0), u
    return amt, u


# ---- 0.3.9: allergens -----------------------------------------------------------------
# The U.S. "Big 9". The Allergens box takes any of these, or your own words, comma-separated.
BIG_9 = ["Milk", "Eggs", "Fish", "Shellfish", "Tree Nuts", "Peanuts", "Wheat", "Soy",
         "Sesame"]
_BIG_9_KEYS = {a.lower(): a for a in BIG_9}
_BIG_9_KEYS.update({"egg": "Eggs", "dairy": "Milk", "tree nut": "Tree Nuts",
                    "peanut": "Peanuts", "crustacean shellfish": "Shellfish"})


def split_allergens(text):
    """'milk, Wheat,, tree nuts' -> ['Milk', 'Wheat', 'Tree Nuts']. Big 9 names are written
    the standard way; your own words are kept as typed. No repeats."""
    out, seen = [], set()
    for part in (text or "").replace(";", ",").split(","):
        word = " ".join(part.split())
        if not word:
            continue
        word = _BIG_9_KEYS.get(word.lower(), word)
        if word.lower() not in seen:
            seen.add(word.lower())
            out.append(word)
    return out


def join_allergens(names):
    """Big 9 first, in the standard order, then your own words A-Z: 'Milk, Wheat, Mustard'."""
    names = split_allergens(", ".join(names))
    big = [a for a in BIG_9 if a in names]
    own = sorted((a for a in names if a not in BIG_9), key=str.lower)
    return ", ".join(big + own)


# ---- 0.3.16: Recipe Manager / Recipe Book tabs --------------------------------------
# Section is a one-pick dropdown (Menu page names). Prep / Sub-Recipe and Batch / Catering are
# the existing tick boxes; a ticked box wins over Section (Prep first if somehow both).
RECIPE_SECTIONS = ["Mains", "Appetizers", "Sides", "Sauces", "Desserts", "Beverages", "Other"]
TAB_BATCH = "Batch / Catering"
TAB_PREP = "Prep"
RECIPE_TABS = ["Mains", "Appetizers", "Sides", "Sauces", "Desserts", "Beverages", TAB_BATCH, TAB_PREP,
               "Other"]
# Dec 8 2026 (developer): "Chicken" is now "Poultry" and "Bread" is now "Bread/Pastry"; Pasta,
# Sandwich and Breakfast/Brunch were added. Saved recipes are renamed once (db.py).
RECIPE_CATEGORIES = ["Beef", "Poultry", "Pork", "Lamb", "Seafood", "Vegetable", "Starch",
                     "Pasta", "Soup", "Sauce", "Salad", "Bread/Pastry", "Sandwich",
                     "Breakfast/Brunch", "Holiday", "Vegetarian", "Vegan"]


def recipe_tab(recipe):
    """The Recipe Manager / Cost Cards tab a recipe sits on. A Recipe Book (uncosted) recipe
    has no tick boxes: its Section decides. Otherwise Prep wins, then Batch / Catering, then
    Section (a blank or unknown Section counts as Other)."""
    if recipe.get("is_uncosted"):
        pass
    elif recipe.get("is_prep"):
        return TAB_PREP
    elif recipe.get("is_batch"):
        return TAB_BATCH
    sec = (recipe.get("section") or "").strip()
    return sec if sec in RECIPE_SECTIONS else "Other"
