# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Recipe and inventory nutrition (0.3.25-beta).

Nutrition math is completely separate from cost math:
- Uses USDA FoodData Central SR Legacy (April 2018) as an optional offline add-on.
- Blank (None) means not linked, NEVER zero.
- Tied to raw ingredient entries: does NOT use inventory yield_pct (costing yield)
  and does NOT apply cooked-yield percent on top of raw USDA numbers.
- House-Made items with a linked prep recipe calculate their per-100 g numbers from
  their prep recipe's ingredients divided by finished batch weight (typed yield
  overrides automatic yield). If any line cannot convert to weight or is unlinked,
  the House-Made item's nutrition stays incomplete rather than guessed.
- Recipe Book recipes (is_uncosted) stay out of nutrition.
"""
import os
from pathlib import Path
import re
import sqlite3

from . import costing, rules, units

USDA_SOURCE_LABEL = "USDA FoodData Central · SR Legacy (April 2018)"
USDA_DB_FILENAME = "usda_sr_legacy.db"
NUTRIENT_KEYS = ("kcal", "protein", "fat", "carbs", "sodium")

# Standard US/metric volume words as USDA food_portion.csv writes them -> mL
_USDA_VOLUME_ML = {
    "cup": 236.5882365,
    "cups": 236.5882365,
    "tbsp": 14.78676478125,
    "tablespoon": 14.78676478125,
    "tablespoons": 14.78676478125,
    "tsp": 4.92892159375,
    "teaspoon": 4.92892159375,
    "teaspoons": 4.92892159375,
    "fl oz": 29.5735295625,
    "fluid ounce": 29.5735295625,
    "fluid ounces": 29.5735295625,
    "ml": 1.0,
    "liter": 1000.0,
    "litre": 1000.0,
    "quart": 946.352946,
    "pint": 473.176473,
}

# Words in USDA portion modifiers that look like a single countable unit ("per each")
_EACH_WORDS = (
    "roll", "bun", "slice", "patty", "egg", "medium", "large", "small", "whole",
    "each", "item", "piece", "link", "strip", "clove", "leaf", "tortilla",
    "muffin", "bagel", "biscuit", "bread", "breast", "thigh", "drumstick",
    "wing", "fillet", "steak", "chop", "burger", "frankfurter", "sausage",
    "pickle", "spear", "tomato", "onion", "pepper", "carrot", "potato",
    "apple", "banana", "orange", "lemon", "lime", "avocado", "cookie",
)


# ---- Optional USDA add-on discovery & lookup ----------------------------------------

def addon_search_paths(db=None):
    """Candidate paths checked when looking for the optional USDA add-on file."""
    paths = []
    if db is not None and getattr(db, "path", None) and db.path != ":memory:":
        paths.append(os.path.join(os.path.dirname(os.path.abspath(db.path)), USDA_DB_FILENAME))
    paths.append(os.path.join(str(Path.home()), "BrigadeOS", USDA_DB_FILENAME))
    app_root = Path(__file__).resolve().parent.parent
    paths.append(os.path.join(str(app_root), "addons", USDA_DB_FILENAME))
    return paths


def find_usda_db(db=None):
    """Return path to the optional usda_sr_legacy.db add-on, or None if not installed.

    If BRIGADEOS_USDA_DB is set in the environment, that path is authoritative
    (setting it to '' or a missing path cleanly disables the add-on).
    """
    if "BRIGADEOS_USDA_DB" in os.environ:
        env_path = os.environ.get("BRIGADEOS_USDA_DB", "").strip()
        return env_path if env_path and os.path.isfile(env_path) else None
    for p in addon_search_paths(db):
        if os.path.isfile(p):
            return p
    return None


def usda_available(db=None):
    """True when the optional USDA SR Legacy add-on database is installed and readable."""
    path = find_usda_db(db)
    if not path:
        return False
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT COUNT(*) FROM foods").fetchone()
            return bool(row and row[0] > 0)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def _open_usda(db=None):
    path = find_usda_db(db)
    if not path:
        return None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error:
        return None


def search_usda(query, db=None, limit=80):
    """Search the optional USDA SR Legacy add-on by words. Returns [] if add-on is missing."""
    conn = _open_usda(db)
    if conn is None:
        return []
    try:
        q = (query or "").strip()
        if not q:
            rows = conn.execute(
                "SELECT fdc_id, description, category, kcal, protein, fat, carbs, sodium "
                "FROM foods ORDER BY description COLLATE NOCASE LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        tokens = [t for t in re.split(r"[\s,/]+", q.lower()) if t]
        if not tokens:
            return []
        where = " AND ".join("LOWER(description) LIKE ?" for _ in tokens)
        params = [f"%{t}%" for t in tokens]
        rows = conn.execute(
            f"SELECT fdc_id, description, category, kcal, protein, fat, carbs, sodium "
            f"FROM foods WHERE {where} LIMIT ?",
            params + [max(limit * 4, 250)],
        ).fetchall()
        results = [dict(r) for r in rows]
        first = tokens[0]
        qlow = q.lower()

        def rank(row):
            desc = row["description"].lower()
            exact = 0 if desc == qlow else 1
            starts = 0 if desc.startswith(first) else 1
            raw_pref = 0 if ("raw" in desc or "unprepared" in desc) else 1
            return (exact, starts, len(desc), raw_pref, desc)

        results.sort(key=rank)
        return results[:limit]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def get_usda_food(fdc_id, db=None):
    """Fetch one food row from the optional USDA add-on, or None."""
    if fdc_id is None:
        return None
    conn = _open_usda(db)
    if conn is None:
        return None
    try:
        row = conn.execute(
            "SELECT fdc_id, description, category, kcal, protein, fat, carbs, sodium "
            "FROM foods WHERE fdc_id = ?",
            (int(fdc_id),),
        ).fetchone()
        return dict(row) if row else None
    except (sqlite3.Error, ValueError, TypeError):
        return None
    finally:
        conn.close()


def get_usda_portions(fdc_id, db=None):
    """Return list of portion dicts for a USDA food, or [] if add-on missing."""
    if fdc_id is None:
        return []
    conn = _open_usda(db)
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT amount, unit, modifier, gram_weight FROM portions WHERE fdc_id = ? ORDER BY id",
            (int(fdc_id),),
        ).fetchall()
        return [dict(r) for r in rows]
    except (sqlite3.Error, ValueError, TypeError):
        return []
    finally:
        conn.close()


def infer_portion_weights(portions):
    """Inspect USDA food_portion rows and infer (grams_per_each, grams_per_ml).

    Returns (float_or_None, float_or_None). Only infers from explicit USDA portion rows;
    never invents a guess when no matching portion exists.
    """
    grams_per_ml = None
    grams_per_each = None
    for p in portions or ():
        amt = p.get("amount") or 1.0
        gw = p.get("gram_weight") or 0.0
        if amt <= 0 or gw <= 0:
            continue
        mod = (p.get("modifier") or "").strip().lower()
        unit = (p.get("unit") or "").strip().lower()
        label = f"{unit} {mod}".strip()

        # Check volume measures (e.g., "cup", "tbsp", "fl oz")
        if grams_per_ml is None:
            for word, ml in _USDA_VOLUME_ML.items():
                if re.search(rf"\b{re.escape(word)}\b", label):
                    grams_per_ml = gw / (amt * ml)
                    break

        # Check countable single-item measures (e.g., "roll", "bun", "slice", "large")
        if grams_per_each is None:
            is_vol = any(re.search(rf"\b{re.escape(w)}\b", label) for w in _USDA_VOLUME_ML)
            is_wt = any(re.search(rf"\b{w}\b", label) for w in ("oz", "ounce", "lb", "pound", "g", "gram"))
            if not is_vol and not is_wt:
                if any(re.search(rf"\b{re.escape(w)}\b", label) for w in _EACH_WORDS):
                    grams_per_each = gw / amt
    return grams_per_each, grams_per_ml


def default_basis_for_item(item, grams_per_each=None, grams_per_ml=None):
    """Choose display basis ('100g', '100mL', or 'ea') for an inventory item."""
    u = units.normalize(item.get("unit") or "")
    if u in units.COUNT and grams_per_each and grams_per_each > 0:
        return "ea"
    if u in units.MILLILITERS and ((grams_per_ml and grams_per_ml > 0) or costing.grams_per_ml(item)):
        return "100mL"
    return "100g"


# ---- Raw unit -> grams conversion (NEVER uses yield_pct or cooked_pct) --------------

def line_to_grams(item, amount, unit):
    """Convert one raw ingredient line (amount, unit) to grams, or None if not convertible.

    Rules:
    - Weight units convert directly via exact legal definitions.
    - Bought As weight tiers and can label weights convert directly (gross/raw, NO yield_pct).
    - Volume units convert ONLY when item has label density (grams_per_ml) or saved USDA
      nutr_grams_per_ml.
    - Count units convert ONLY when item has saved nutr_grams_per_each or physical weight per count.
    - Never guesses and never applies costing yield_pct or cooked_pct.
    """
    if amount is None or not unit:
        return None
    try:
        amt = float(amount)
    except (TypeError, ValueError):
        return None
    if amt <= 0:
        return None

    u = units.normalize(unit)

    # 1. Weight unit
    if u in units.GRAMS:
        return amt * units.GRAMS[u]

    if item is None:
        return None

    # 2. Bought As tier unit (gross/raw weight, ep=False)
    if not rules.is_house_made(item.get("area")):
        tiers = costing.pack_tiers(item)
        if tiers and tiers["dim"] == "weight" and u in tiers["per"]:
            return amt * tiers["per"][u]

    # 3. Can weight (net weight preferred for raw, else drained weight)
    if u in ("cn", "#10 cn"):
        nw, nwu = item.get("net_weight"), units.normalize(item.get("net_weight_unit") or "")
        if nw and nwu in units.GRAMS:
            return amt * nw * units.GRAMS[nwu]
        cw = costing.can_weight(item)
        if cw:
            return amt * cw[0]

    # 4. Volume unit -> grams via item label density or saved USDA volume density
    if u in units.MILLILITERS:
        ml = amt * units.MILLILITERS[u]
        g_per_ml = costing.grams_per_ml(item)
        if g_per_ml and g_per_ml > 0:
            return ml * g_per_ml
        u_g_per_ml = item.get("nutr_grams_per_ml")
        if u_g_per_ml and u_g_per_ml > 0:
            return ml * float(u_g_per_ml)
        return None

    # 5. Count unit -> grams via saved USDA per-each weight or physical weight per count
    if u in units.COUNT:
        cnt = amt * units.COUNT[u]
        g_per_each = item.get("nutr_grams_per_each")
        if g_per_each and g_per_each > 0:
            return cnt * float(g_per_each)
        # Check physical weight per count from item (can weight / net weight), never yield_pct
        k = costing.item_base_per(item, "weight", "count")
        if k and k > 0:
            return cnt * k
        return None

    return None


# ---- Item & Prep-Recipe Nutrition ---------------------------------------------------

def item_has_usda(item):
    """True if this item has a direct USDA food link saved on its row."""
    if not item:
        return False
    return (item.get("usda_fdc_id") is not None) or (item.get("nutr_kcal") is not None)


def _scale_macros(per_100g, factor):
    if per_100g is None:
        return None
    out = {}
    for k in NUTRIENT_KEYS:
        v = per_100g.get(k)
        out[k] = (v * factor) if v is not None else None
    return out


def item_nutrition(db, item, _seen=None):
    """Compute nutrition info for one inventory item.

    Returns dict:
      status:         'linked' | 'prep' | 'prep_incomplete' | 'unlinked'
      is_prep_linked: bool (True for House-Made item with a linked prep recipe)
      source_text:    USDA description, 'From prep recipe', or ''
      per_100g:       dict(kcal, protein, fat, carbs, sodium) or None
      display_basis:  'per 100 g' | 'per 100 mL' | 'per each' | ''
      display_values: dict(kcal, protein, fat, carbs, sodium) scaled to display_basis, or None
      missing_items:  list of item names missing/unconvertible inside a prep recipe
    """
    is_hm = rules.is_house_made(item.get("area"))
    rid = item.get("recipe_id") if is_hm else None

    if is_hm and rid:
        prep = prep_recipe_per_100g(db, rid, _seen=_seen)
        if prep["complete"] and prep["per_100g"] is not None:
            return {
                "status": "prep",
                "is_prep_linked": True,
                "source_text": "From prep recipe",
                "per_100g": prep["per_100g"],
                "display_basis": "per 100 g",
                "display_values": dict(prep["per_100g"]),
                "missing_items": [],
            }
        return {
            "status": "prep_incomplete",
            "is_prep_linked": True,
            "source_text": "From prep recipe",
            "per_100g": None,
            "display_basis": "per 100 g",
            "display_values": None,
            "missing_items": prep["missing_items"],
        }

    # Purchased item, OR House-Made item with NO prep recipe (USDA stand-in allowed)
    if item_has_usda(item):
        per_100g = {k: item.get(f"nutr_{k}") for k in NUTRIENT_KEYS}
        basis = item.get("nutr_basis") or "100g"
        if basis == "ea" and item.get("nutr_grams_per_each"):
            g_each = float(item["nutr_grams_per_each"])
            display_basis = "per each"
            display_values = _scale_macros(per_100g, g_each / 100.0)
        elif basis == "100mL":
            g_ml = costing.grams_per_ml(item) or item.get("nutr_grams_per_ml")
            if g_ml and float(g_ml) > 0:
                display_basis = "per 100 mL"
                display_values = _scale_macros(per_100g, float(g_ml))
            else:
                display_basis = "per 100 g"
                display_values = dict(per_100g)
        else:
            display_basis = "per 100 g"
            display_values = dict(per_100g)
        return {
            "status": "linked",
            "is_prep_linked": False,
            "source_text": item.get("usda_description") or "USDA food",
            "per_100g": per_100g,
            "display_basis": display_basis,
            "display_values": display_values,
            "missing_items": [],
        }

    return {
        "status": "unlinked",
        "is_prep_linked": False,
        "source_text": "",
        "per_100g": None,
        "display_basis": "",
        "display_values": None,
        "missing_items": [item.get("description") or ""],
    }


def prep_recipe_per_100g(db, recipe_id, _seen=None):
    """Calculate a prep recipe's nutrition per 100 g of finished batch weight.

    - Converts every costed ingredient line to grams (raw, no yield_pct).
    - Sums their nutrition.
    - Finished batch weight: typed yield (if yield_is_manual and weight unit) overrides
      automatic yield (sum of ingredient grams).
    - If ANY line is unlinked, has an incomplete prep recipe, or cannot convert to grams,
      or if the recipe has no costed lines or batch weight cannot be determined in grams,
      complete=False and per_100g=None (never guessed).
    """
    seen = set(_seen or ())
    if recipe_id in seen:
        return {"complete": False, "per_100g": None, "batch_grams": None, "missing_items": []}
    seen.add(recipe_id)

    recipe = db.get_recipe(recipe_id)
    if not recipe:
        return {"complete": False, "per_100g": None, "batch_grams": None, "missing_items": []}

    lines = db.list_lines(recipe_id, "costed")
    if not lines:
        return {"complete": False, "per_100g": None, "batch_grams": None, "missing_items": []}

    totals = {k: 0.0 for k in NUTRIENT_KEYS}
    has_val = {k: False for k in NUTRIENT_KEYS}
    auto_grams = 0.0
    missing = []
    complete = True

    for ln in lines:
        item = db.get_item(ln["item_id"])
        if not item:
            complete = False
            continue
        grams = line_to_grams(item, ln["amount"], ln["unit"])
        info = item_nutrition(db, item, _seen=seen)
        if grams is None or info["per_100g"] is None:
            complete = False
            name = item["description"]
            if name not in missing:
                missing.append(name)
            continue
        auto_grams += grams
        for k in NUTRIENT_KEYS:
            v = info["per_100g"].get(k)
            if v is not None:
                totals[k] += (grams / 100.0) * v
                has_val[k] = True

    # Determine finished batch weight in grams: typed yield overrides automatic yield.
    batch_grams = None
    if recipe.get("yield_is_manual") and recipe.get("yield_amount") and recipe.get("yield_unit"):
        yu = units.normalize(recipe["yield_unit"])
        if yu in units.GRAMS:
            batch_grams = float(recipe["yield_amount"]) * units.GRAMS[yu]
        else:
            # Typed yield is not a weight unit -> cannot compute per-100g weight accurately
            complete = False
    else:
        batch_grams = auto_grams if auto_grams > 0 else None

    if not complete or not batch_grams or batch_grams <= 0:
        return {
            "complete": False,
            "per_100g": None,
            "batch_grams": batch_grams,
            "missing_items": missing,
        }

    per_100g = {
        k: ((totals[k] / batch_grams) * 100.0 if has_val[k] else None)
        for k in NUTRIENT_KEYS
    }
    return {
        "complete": True,
        "per_100g": per_100g,
        "batch_grams": batch_grams,
        "missing_items": [],
    }


# ---- Recipe Per-Portion Nutrition ---------------------------------------------------

def recipe_nutrition(db, recipe_id):
    """Per-portion nutrition for a Recipe, Prep Recipe, or Batch / Catering recipe.

    Returns None for Recipe Book recipes (is_uncosted=1) or nonexistent recipes.
    Otherwise returns dict:
      has_any:             bool (True when at least one ingredient contributed macros)
      complete:            bool (True when every costed line was linked & converted)
      incomplete:          bool (not complete, when there is at least one costed line)
      per_portion:         dict(kcal, protein, fat, carbs, sodium) or None (when not has_any)
      portions:            float
      linked_count:        int
      total_count:         int
      missing_items:       list[str] (unlinked or unconvertible item names, in order)
      unlinked_items:      list[str] (items missing USDA/prep link)
      unconvertible_items: list[str] (linked items whose line unit couldn't convert to weight)
      incomplete_line_ids: set[int]
    """
    recipe = db.get_recipe(recipe_id)
    if not recipe or recipe.get("is_uncosted"):
        return None

    portions = recipe.get("portions") or 1.0
    try:
        portions = float(portions)
    except (TypeError, ValueError):
        portions = 1.0
    if portions <= 0:
        portions = 1.0

    lines = db.list_lines(recipe_id, "costed")
    totals = {k: 0.0 for k in NUTRIENT_KEYS}
    has_val = {k: False for k in NUTRIENT_KEYS}
    linked_count = 0
    missing_items = []
    unlinked_items = []
    unconvertible_items = []
    incomplete_line_ids = set()

    for ln in lines:
        item = db.get_item(ln["item_id"])
        if not item:
            incomplete_line_ids.add(ln["id"])
            continue
        name = item["description"]
        info = item_nutrition(db, item)
        if info["per_100g"] is None:
            incomplete_line_ids.add(ln["id"])
            if name not in missing_items:
                missing_items.append(name)
            if name not in unlinked_items:
                unlinked_items.append(name)
            continue
        grams = line_to_grams(item, ln["amount"], ln["unit"])
        if grams is None:
            incomplete_line_ids.add(ln["id"])
            if name not in missing_items:
                missing_items.append(name)
            if name not in unconvertible_items:
                unconvertible_items.append(name)
            continue
        linked_count += 1
        for k in NUTRIENT_KEYS:
            v = info["per_100g"].get(k)
            if v is not None:
                totals[k] += (grams / 100.0) * v
                has_val[k] = True

    total_count = len(lines)
    has_any = linked_count > 0
    complete = (total_count > 0) and (len(incomplete_line_ids) == 0)
    incomplete = (total_count > 0) and (len(incomplete_line_ids) > 0)
    per_portion = (
        {k: (totals[k] / portions if has_val[k] else None) for k in NUTRIENT_KEYS}
        if has_any else None
    )
    return {
        "has_any": has_any,
        "complete": complete,
        "incomplete": incomplete,
        "per_portion": per_portion,
        "portions": portions,
        "linked_count": linked_count,
        "total_count": total_count,
        "missing_items": missing_items,
        "unlinked_items": unlinked_items,
        "unconvertible_items": unconvertible_items,
        "incomplete_line_ids": incomplete_line_ids,
    }


# ---- Formatting helpers -------------------------------------------------------------

def fmt_kcal(v):
    """Whole number for calories, blank when None (blank is not zero)."""
    if v is None:
        return ""
    return str(int(round(v)))


def fmt_macro(v):
    """1 decimal for protein/fat/carbs, '0' when zero, blank when None."""
    if v is None:
        return ""
    r = round(float(v), 1)
    if r == 0:
        return "0"
    if abs(r - round(r)) < 1e-9 and r >= 100:
        return str(int(round(r)))
    return f"{r:.1f}"


def fmt_sodium(v):
    """Whole number for sodium mg, blank when None."""
    if v is None:
        return ""
    return str(int(round(v)))


def format_per_portion_line(nutr):
    """Single-line string for Recipe page and Cost Card.

    Returns '' if nutr is None (Recipe Book).
    When no ingredients are linked yet, returns 'Per portion: —' (blank is not zero).
    When incomplete, appends '*' to each number.
    """
    if nutr is None:
        return ""
    if not nutr["has_any"] or not nutr["per_portion"]:
        return "Per portion: —"
    p = nutr["per_portion"]
    star = "*" if nutr["incomplete"] else ""
    parts = [
        f"Calories {fmt_kcal(p['kcal'])}{star} kcal" if p["kcal"] is not None else f"Calories —",
        f"Protein {fmt_macro(p['protein'])}{star} g" if p["protein"] is not None else f"Protein —",
        f"Fat {fmt_macro(p['fat'])}{star} g" if p["fat"] is not None else f"Fat —",
        f"Carbs {fmt_macro(p['carbs'])}{star} g" if p["carbs"] is not None else f"Carbs —",
        f"Sodium {fmt_sodium(p['sodium'])}{star} mg" if p["sodium"] is not None else f"Sodium —",
    ]
    return "Per portion: " + ", ".join(parts)


def incomplete_note_text(nutr):
    """Short plain-English footnote for printed recipe PDF when nutrition is incomplete."""
    if not nutr or not nutr["incomplete"]:
        return ""
    unlinked = nutr.get("unlinked_items") or []
    unconv = nutr.get("unconvertible_items") or []
    parts = []
    if unlinked:
        names = ", ".join(unlinked)
        verb = "is" if len(unlinked) == 1 else "are"
        parts.append(f"{names} {verb} not linked to a USDA food yet")
    if unconv:
        names = ", ".join(unconv)
        parts.append(f"{names} could not be converted to weight")
    if not parts:
        return "* Incomplete: some ingredients could not be calculated, so these numbers are lower than the real ones."
    return f"* Incomplete: {'; '.join(parts)}, so these numbers are lower than the real ones."


# ---- Display-only USDA name shortener (never alters stored usda_description) ---------

def _match_case(word, short):
    """Preserve capitalization of the matched word when shortening."""
    if word.isupper():
        return short.upper()
    if word[:1].isupper():
        return short[:1].upper() + short[1:]
    return short


_USDA_SHORT_RULES = (
    # Drop verbose USDA catalog parentheticals when space is tight
    (re.compile(r"\s*\([^)]{10,}\)", re.IGNORECASE), lambda m: ""),
    (re.compile(r"\bwith added vitamin A and vitamin D\b", re.IGNORECASE), lambda m: "w/ vit A & D"),
    (re.compile(r"\bwithout added vitamin A and vitamin D\b", re.IGNORECASE), lambda m: "no added vit"),
    (re.compile(r"\bwith added vitamin D\b", re.IGNORECASE), lambda m: "w/ vit D"),
    (re.compile(r"\byear round average\b", re.IGNORECASE), lambda m: "yr-round avg"),
    (re.compile(r"\blean meat\s*/\s*", re.IGNORECASE), lambda m: "lean / "),
    (re.compile(r"\bdill or kosher dill\b", re.IGNORECASE), lambda m: "dill"),
    (re.compile(r"\ball-purpose\b", re.IGNORECASE), lambda m: "AP"),
    (re.compile(r"\bmayonnaise\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "mayo")),
    (re.compile(r"\bflour\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "flr")),
    (re.compile(r"\benriched\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "enr")),
    (re.compile(r"\bunbleached\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "unblch")),
    (re.compile(r"\bbleached\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "blch")),
    (re.compile(r"\bunprepared\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "unprep")),
    (re.compile(r"\bprepared\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "prep")),
    (re.compile(r"\bmilkfat\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "fat")),
    (re.compile(r"\bregular\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "reg")),
    (re.compile(r"\brefrigerated\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "refrig")),
    (re.compile(r"\bcommercial\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "comm")),
    (re.compile(r"\breduced/low sodium\b", re.IGNORECASE), lambda m: "low-sod"),
    (re.compile(r"\breduced sodium\b", re.IGNORECASE), lambda m: "red-sod"),
    (re.compile(r"\blow sodium\b", re.IGNORECASE), lambda m: "low-sod"),
    (re.compile(r"\bwithout salt\b", re.IGNORECASE), lambda m: "unsalted"),
    (re.compile(r"\blong-grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "lng-grn")),
    (re.compile(r"\blong grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "lng grn")),
    (re.compile(r"\bshort-grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "shrt-grn")),
    (re.compile(r"\bshort grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "shrt grn")),
    (re.compile(r"\bmedium-grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "med-grn")),
    (re.compile(r"\bmedium grain\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "med grn")),
    (re.compile(r"\bground\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "grd")),
    (re.compile(r"\bcheddar\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "chdr")),
    (re.compile(r"\bpork\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "prk")),
    (re.compile(r"\bolive\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "olv")),
    (re.compile(r"\bwhite\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "wht")),
    (re.compile(r"\bvegetable\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "veg")),
    (re.compile(r"\bchicken\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "chkn")),
    (re.compile(r"\bdressing\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "drsg")),
    (re.compile(r"\bcheese\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "chs")),
    (re.compile(r"\bshredded\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "shred")),
    (re.compile(r"\bsliced\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "slcd")),
    (re.compile(r"\bcooked\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "ckd")),
    (re.compile(r"\bseparable\b", re.IGNORECASE), lambda m: _match_case(m.group(0), "sep")),
)


def shorten_usda_display(desc, max_len=40):
    """Shorten a long USDA food description for table display using kitchen-style short forms.

    Display-only: never modifies the stored usda_description in the database.
    Returns desc unchanged when it already fits within max_len.
    """
    text = " ".join((desc or "").split())
    if not text or len(text) <= max_len:
        return text
    out = text
    for pat, repl in _USDA_SHORT_RULES:
        out = pat.sub(repl, out)
        out = re.sub(r"\s{2,}", " ", out).replace(" ,", ",").strip(" ,")
        if len(out) <= max_len:
            return out
    if len(out) <= max_len:
        return out
    # Last-resort clean word trim (no trailing dots)
    cut = out[:max_len].rstrip(" ,;-.")
    if " " in cut and len(cut) > max_len // 2:
        cut = cut.rsplit(" ", 1)[0].rstrip(" ,;-.")
    return cut
