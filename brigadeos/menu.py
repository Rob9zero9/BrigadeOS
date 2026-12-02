# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Menu engineering: plate and batch cost, included sides, and BCG classes."""
from . import costing, rules, units
from .costing import CostError

SECTIONS_ALA = ["Mains", "Appetizers", "Sides", "Desserts", "Beverages"]
SECTION_BATCH = "Batch / Catering"
SECTIONS = SECTIONS_ALA + [SECTION_BATCH]
POPULARITY_FACTOR = 0.70
CLASSES = ("Star", "Plowhorse", "Puzzle", "Dog")


def is_batch_section(section):
    return section == SECTION_BATCH


def popularity_cutoff(n, total_units):
    """Units-sold threshold for 'high popularity' in a category: (1/N) × 0.70 × total.

    None when the 70% rule cannot be used (fewer than two items, or nobody has sold)."""
    if not n or n < 2 or not total_units or total_units <= 0:
        return None
    return (1.0 / n) * POPULARITY_FACTOR * total_units


def weighted_avg_margin(rows):
    """Average contribution margin, weighted by units sold, for priced items with sales."""
    num = den = 0.0
    for r in rows:
        sold = r.get("units_sold") or 0
        margin = r.get("margin")
        if margin is None or sold <= 0:
            continue
        num += margin * sold
        den += sold
    if den <= 0:
        return None
    return num / den


def classify(units_sold, margin, cutoff, avg_cm):
    """Star / Plowhorse / Puzzle / Dog, or '' when there is not enough to classify."""
    if cutoff is None or avg_cm is None or margin is None:
        return ""
    sold = units_sold or 0
    high_pop = sold >= cutoff
    high_cm = margin >= avg_cm
    if high_pop and high_cm:
        return "Star"
    if high_pop and not high_cm:
        return "Plowhorse"
    if not high_pop and high_cm:
        return "Puzzle"
    return "Dog"


def classify_category(rows):
    """Add class to each row in one A La Carte category. Never raises."""
    n = len(rows)
    total = sum((r.get("units_sold") or 0) for r in rows)
    cutoff = popularity_cutoff(n, total)
    avg = weighted_avg_margin(rows)
    out = []
    for r in rows:
        rec = dict(r)
        rec["class"] = classify(rec.get("units_sold"), rec.get("margin"), cutoff, avg)
        rec["popularity_cutoff"] = cutoff
        rec["avg_margin"] = avg
        out.append(rec)
    return out


def item_qty_cost(db, item, amount, unit):
    """Cost of this many of an inventory item, or None if it cannot be costed."""
    if not item or not amount or not unit:
        return None
    try:
        _dim, per_base = costing.item_cost_per_base(db, item)
        _qdim, base = units.to_base(float(amount), unit, item.get("pack_count"))
        return per_base * base
    except (CostError, units.UnitError, TypeError, ValueError, KeyError, ZeroDivisionError):
        return None


def item_unit_cost(db, item):
    """Cost of one of the item's own unit (1 bottle, 1 kg, …), or None."""
    if not item:
        return None
    return item_qty_cost(db, item, 1, item.get("unit"))


def recipe_portion_cost(db, recipe_id):
    try:
        return costing.cost_card(db, recipe_id)["portion_cost"]
    except (CostError, units.UnitError, TypeError, ValueError, ZeroDivisionError, KeyError):
        return None


def recipe_batch_cost(db, recipe_id):
    try:
        return costing.cost_card(db, recipe_id)["total_after_q"]
    except (CostError, units.UnitError, TypeError, ValueError, ZeroDivisionError, KeyError):
        return None


def side_cost(db, side, batch=False):
    """Cost of one included side. A recipe with no amount is one portion (or the
    whole batch, on a Batch / Catering item). Never raises."""
    if side.get("recipe_id"):
        card = None
        try:
            card = costing.cost_card(db, side["recipe_id"])
        except (CostError, units.UnitError, TypeError, ValueError, ZeroDivisionError, KeyError):
            return None
        amt, unit = side.get("amount"), side.get("unit")
        if not amt:
            return card["total_after_q"] if batch else card["portion_cost"]
        unit = (unit or "").strip()
        if not unit or unit.lower() in ("portion", "portions"):
            return (card["portion_cost"] or 0) * amt
        y_amt, y_unit = card.get("yield_amount"), card.get("yield_unit")
        if y_amt and y_unit:
            try:
                return card["total_after_q"] * (units.convert(amt, unit, y_unit) / y_amt)
            except (units.UnitError, TypeError, ValueError, ZeroDivisionError):
                pass
        return (card["portion_cost"] or 0) * amt
    if side.get("item_id"):
        item = db.get_item(side["item_id"])
        amt = side.get("amount") or 1
        unit = side.get("unit") or (item["unit"] if item else None)
        return item_qty_cost(db, item, amt, unit)
    return None


def main_cost(db, item, batch=False):
    """Cost of the main recipe (one portion, or the whole batch) or one inventory item."""
    if item.get("recipe_id"):
        return recipe_batch_cost(db, item["recipe_id"]) if batch \
            else recipe_portion_cost(db, item["recipe_id"])
    if item.get("item_id"):
        return item_unit_cost(db, db.get_item(item["item_id"]))
    return None


def plate_cost(db, item):
    """A La Carte EP cost: main portion (or item unit) + included sides. None if nothing costs."""
    parts = []
    c = main_cost(db, item, batch=False)
    if c is not None:
        parts.append(c)
    for side in item.get("sides") or db.list_menu_sides(item["id"]):
        sc = side_cost(db, side, batch=False)
        if sc is not None:
            parts.append(sc)
    return sum(parts) if parts else None


def batch_plate_cost(db, item):
    """Batch / Catering cost: Total After Q-Factor + included sides."""
    parts = []
    c = main_cost(db, item, batch=True)
    if c is not None:
        parts.append(c)
    for side in item.get("sides") or db.list_menu_sides(item["id"]):
        sc = side_cost(db, side, batch=True)
        if sc is not None:
            parts.append(sc)
    return sum(parts) if parts else None


def food_cost_pct(ep, price):
    if ep is None or not price:
        return None
    return ep / price * 100.0


def margin(price, ep):
    if price is None or ep is None:
        return None
    return price - ep


def rolled_allergens(db, item):
    """Allergens from the main recipe or item, included sides, and any extra names typed in."""
    found = []
    if item.get("recipe_id"):
        found += costing.recipe_allergens(db, item["recipe_id"])
    if item.get("item_id"):
        inv = db.get_item(item["item_id"])
        if inv:
            found += rules.split_allergens(inv.get("allergens"))
            if rules.is_house_made(inv.get("area")) and inv.get("recipe_id"):
                found += costing.recipe_allergens(db, inv["recipe_id"])
    for side in item.get("sides") or (db.list_menu_sides(item["id"]) if item.get("id") else []):
        if side.get("recipe_id"):
            found += costing.recipe_allergens(db, side["recipe_id"])
        if side.get("item_id"):
            inv = db.get_item(side["item_id"])
            if inv:
                found += rules.split_allergens(inv.get("allergens"))
    found += rules.split_allergens(item.get("extra_allergens"))
    text = rules.join_allergens(found)
    return rules.split_allergens(text)


def portions_of(db, item):
    if not item.get("recipe_id"):
        return None
    rec = db.get_recipe(item["recipe_id"])
    return rec["portions"] if rec else None


def row_for(db, item, period_id=None):
    """One Menu-list row: costs, margin, allergens, and (if a period is on) units sold."""
    batch = is_batch_section(item.get("section"))
    ep = batch_plate_cost(db, item) if batch else plate_cost(db, item)
    price = item.get("menu_price")
    sold = None
    if period_id and not batch:
        sold = db.get_units_sold(period_id, item["id"])
    return {
        "item": item,
        "id": item["id"],
        "name": item["name"],
        "section": item["section"],
        "allergens": rolled_allergens(db, item),
        "ep": ep,
        "price": price,
        "food_cost_pct": food_cost_pct(ep, price),
        "margin": margin(price, ep),
        "units_sold": sold,
        "portions": portions_of(db, item) if batch else None,
        "class": "",
    }


def preview_text(db, item, cur="$"):
    """Live line above Save on Add / Edit Menu Item."""
    batch = is_batch_section(item.get("section"))
    ep = batch_plate_cost(db, item) if batch else plate_cost(db, item)
    price = item.get("menu_price")
    money = lambda v: rules.format_money(v, cur) if v is not None else "—"
    if batch:
        parts = [f"Batch Cost: {money(ep)}"]
        n = portions_of(db, item)
        if ep is not None and n:
            parts[-1] += f" ({units.fmt(n)} portions · {money(ep / n)}/person)"
        parts.append(f"Selling Price: {money(price)}")
        pct = food_cost_pct(ep, price)
        parts.append(f"Cost: {pct:.1f}%" if pct is not None else "Cost: —")
        gp = margin(price, ep)
        parts.append(f"Profit: {money(gp)}")
        return " · ".join(parts)
    parts = [f"Plate Cost: {money(ep)}", f"Menu Price: {money(price)}"]
    pct = food_cost_pct(ep, price)
    parts.append(f"Food Cost: {pct:.1f}%" if pct is not None else "Food Cost: —")
    parts.append(f"Margin: {money(margin(price, ep))}")
    return " · ".join(parts)


def tab_summary(rows, batch=False, cur="$"):
    """Bottom-bar readout for the current tab, or '' when nothing is priced."""
    money = lambda v: rules.format_money(v, cur)
    if batch:
        priced = [r for r in rows if r.get("price") is not None and r.get("ep") is not None]
        if not priced:
            return ""
        profit = sum(margin(r["price"], r["ep"]) or 0 for r in priced)
        cost = sum(r["ep"] or 0 for r in priced)
        return f"Total Batch Cost: {money(cost)}    Total Profit: {money(profit)}"
    priced = [r for r in rows if r.get("food_cost_pct") is not None]
    if not priced:
        return ""
    avg = sum(r["food_cost_pct"] for r in priced) / len(priced)
    marg = sum(r["margin"] or 0 for r in priced if r.get("margin") is not None)
    return f"Avg Food Cost: {avg:.1f}%    Total Margin: {money(marg)}"


PRICE_NOTE_SIDES = "Includes sides—Menu Price is separate from the main recipe's Cost Card."
PRICE_NOTE_SYNCED = "No sides: this Menu Price stays the same as the Cost Card's Menu Price."


def price_sync_note(item):
    """The short helper under Menu Price on Edit Menu Item. '' when no recipe is linked."""
    if not item.get("recipe_id"):
        return ""
    return PRICE_NOTE_SIDES if item.get("sides") else PRICE_NOTE_SYNCED
