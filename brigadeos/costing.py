# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Cost card math (spec sections 5, 7, 8). Nothing here is stored: costs are worked
out fresh from inventory prices every time, so a price change flows everywhere."""
from . import rules, units


class CostError(ValueError):
    pass


BASE_NAME = {"weight": "g", "volume": "ml", "count": "each", "case": "case"}


def item_cost_per_base(db, item, _seen=None):
    """Return (dimension, EP cost per base unit: per g, per ml, per each or per case)."""
    if rules.is_house_made(item["area"]):
        if item.get("recipe_id"):
            return linked_cost_per_base(db, item, _seen)
        if item.get("cost_per") is None or item.get("cost_basis") not in rules.COST_BASES:
            raise CostError(f"{item['description']}: no cost per L or kg yet.")
        dim, per = units.to_base(1.0, item["cost_basis"])
        return dim, item["cost_per"] / per
    if item.get("price") is None:
        raise CostError(f"{item['description']}: no price in inventory.")
    yield_frac = (item.get("yield_pct") or 100.0) / 100.0
    if item.get("purchase_weight"):
        # Bought by weight: EP cost per gram = price / grams bought / yield.
        dim, grams = units.to_base(item["purchase_weight"], item["weight_unit"])
        return dim, item["price"] / grams / yield_frac
    # Otherwise the price covers one of the item's own unit (1 qt, 1 each, 1 case...).
    dim, base = units.to_base(1.0, item["unit"], item.get("pack_count"))
    return dim, item["price"] / base / yield_frac


def linked_cost_per_base(db, item, _seen=None):
    """House-Made item linked to a recipe: cost per L or kg = recipe food total / yield."""
    recipe = db.get_recipe(item["recipe_id"])
    if recipe is None:
        raise CostError(f"{item['description']}: linked recipe is missing.")
    if not recipe.get("yield_amount") or not recipe.get("yield_unit"):
        raise CostError(f"{item['description']}: set the yield on '{recipe['name']}'.")
    dim, base = units.to_base(recipe["yield_amount"], recipe["yield_unit"])
    if dim not in ("weight", "volume"):
        raise CostError(f"'{recipe['name']}' yield must be a weight or a volume.")
    total = food_total(db, recipe["id"], _seen)
    return dim, total / base


def linked_cost_display(db, item):
    """(cost per L or kg, 'L' or 'kg') for a linked House-Made item, or raises CostError."""
    dim, per_base = linked_cost_per_base(db, item)
    return (per_base * 1000.0, "L") if dim == "volume" else (per_base * 1000.0, "kg")


def effective_house_cost(db, item):
    """What the inventory list shows for a House-Made item: (cost, basis, linked?)."""
    if item.get("recipe_id"):
        try:
            c, b = linked_cost_display(db, item)
            return c, b, True
        except CostError:
            return None, None, True
    return item.get("cost_per"), item.get("cost_basis"), False


def can_weight(item):
    """Weight of ONE can (one pack unit) for costing by weight, or None.

    Uses the drained weight when it is entered (that is what you actually serve), else the
    net weight. Returns (grams, 'drained' or 'net', amount, unit) so the screen can say
    which one it used."""
    for kind in ("drained", "net"):
        amt, u = item.get(kind + "_weight"), item.get(kind + "_weight_unit")
        if amt and u in units.GRAMS:
            return amt * units.GRAMS[u], kind, amt, u
    return None


def weight_note(item):
    """One plain sentence naming the can weight used to cost g, kg, oz and lb lines."""
    cw = can_weight(item)
    if not cw:
        return ""
    _, kind, amt, u = cw
    other = ("" if kind == "drained" else
             " (no drained weight is entered, so the net weight is used)")
    return f"Weights are costed from the {kind} weight: {units.fmt(amt)} {u} per can{other}."


def line_cost(db, line, factor=1.0, _seen=None):
    """Cost one costed line. Returns dict with unit_cost (per entered unit) and total.

    A counted item (case with a pack count, or each) that has a can weight entered can also
    be used by weight: cost per gram = cost per can / grams in the can. Example: a case of 6
    cans at $45 is $7.50 a can; with a 2 lb drained weight that is $3.75 per lb."""
    item = db.get_item(line["item_id"])
    dim, per_base = item_cost_per_base(db, item, _seen)
    ldim = units.dimension(line["unit"], item.get("pack_count"))
    if dim == "count" and ldim == "weight":
        cw = can_weight(item)
        if cw is None:
            raise CostError(f"{item['description']}: enter the can net or drained weight on the "
                            "item (with its unit) to use it by weight, or use each, can, "
                            "dozen or case.")
        per_gram = per_base / cw[0]       # per_base is the cost of one can (one each)
        unit_cost = per_gram * units.GRAMS[line["unit"]]
        return {"item": item, "unit_cost": unit_cost,
                "total": unit_cost * line["amount"] * factor}
    ldim, base_amt = units.to_base(line["amount"] * factor, line["unit"], item.get("pack_count"))
    if ldim != dim:
        need = {"weight": "a weight (g, kg, oz, lb)", "volume": "a volume (ml, L, fl oz...)",
                "count": "a count (each, can, dozen, case)", "case": "case"}[dim]
        raise CostError(f"{item['description']}: amount must be in {need}.")
    unit_cost = per_base * units.base_per_unit(line["unit"], item.get("pack_count"))
    return {"item": item, "unit_cost": unit_cost, "total": unit_cost * line["amount"] * factor}


def food_total(db, recipe_id, _seen=None):
    """Sum of costed line totals. Uncosted text lines never count. Raises on loops."""
    seen = set(_seen or ())
    if recipe_id in seen:
        raise CostError("A House-Made item ends up using itself. Check the linked recipes.")
    seen.add(recipe_id)
    return sum(line_cost(db, ln, 1.0, seen)["total"]
               for ln in db.list_lines(recipe_id, "costed"))


def allergen_items(db, recipe_id, _seen=None):
    """Names of flagged House-Made items used in this dish, including inside linked ones."""
    seen = set(_seen or ())
    if recipe_id in seen:
        return set()
    seen.add(recipe_id)
    found = set()
    for ln in db.list_lines(recipe_id, "costed"):
        item = db.get_item(ln["item_id"])
        if rules.is_house_made(item["area"]):
            if item.get("allergen"):
                found.add(item["description"])
            if item.get("recipe_id"):
                found |= allergen_items(db, item["recipe_id"], seen)
    return found


def scale_factor_by_main(db, recipe_id, new_amount, new_unit):
    """Scale factor = new main-item weight / original main-item weight (spec section 7)."""
    recipe = db.get_recipe(recipe_id)
    if not recipe.get("main_line_id"):
        raise CostError("Pick the main item first (the ingredient you size the batch on).")
    main = db.get_line(recipe["main_line_id"])
    item = db.get_item(main["item_id"])
    d1, orig = units.to_base(main["amount"], main["unit"], item.get("pack_count"))
    d2, new = units.to_base(float(new_amount), new_unit, item.get("pack_count"))
    if d1 != d2:
        raise CostError("Use the same kind of unit as the main item (weight with weight).")
    if new <= 0:
        raise CostError("The new amount must be more than 0.")
    return new / orig


def scale_factor_by_batch(db, recipe_id, new_amount, new_unit):
    """Second option: new batch (yield) / original batch."""
    recipe = db.get_recipe(recipe_id)
    if not recipe.get("yield_amount") or not recipe.get("yield_unit"):
        raise CostError("Set the batch yield first.")
    d1, orig = units.to_base(recipe["yield_amount"], recipe["yield_unit"])
    d2, new = units.to_base(float(new_amount), new_unit)
    if d1 != d2:
        raise CostError("Use the same kind of unit as the batch yield.")
    if new <= 0:
        raise CostError("The new amount must be more than 0.")
    return new / orig


def cost_card(db, recipe_id, factor=1.0):
    """Everything the Cost Card shows. factor != 1 gives a scaled (print-only) copy."""
    r = db.get_recipe(recipe_id)
    lines, errors, food = [], [], 0.0
    for ln in db.list_lines(recipe_id, "costed"):
        item = db.get_item(ln["item_id"])
        row = {"line": ln, "name": item["description"], "amount": ln["amount"] * factor,
               "unit": ln["unit"], "unit_cost": None, "total": None,
               "pack_count": item.get("pack_count"),
               "main": ln["id"] == r.get("main_line_id")}
        try:
            c = line_cost(db, ln, factor, {recipe_id})
            row["unit_cost"], row["total"] = c["unit_cost"], c["total"]
            food += c["total"]
        except CostError as e:
            errors.append(str(e))
        lines.append(row)
    q_money = food * r["q_factor_pct"] / 100.0
    total_after_q = food + q_money
    portions = r["portions"] * factor
    portion_cost = total_after_q / portions
    selling = portion_cost / (r["cogs_pct"] / 100.0)
    menu = r.get("menu_price")
    actual_pct = actual_gp = None
    if menu is not None:
        actual_pct = portion_cost / menu * 100.0
        actual_gp = menu - portion_cost
    return {
        "recipe": r, "lines": lines, "errors": errors, "factor": factor,
        "food_total": food, "q_pct": r["q_factor_pct"], "q_money": q_money,
        "total_after_q": total_after_q, "portions": portions, "portion_cost": portion_cost,
        "cogs_pct": r["cogs_pct"], "selling_price": selling,
        "gross_profit": selling - portion_cost,
        "menu_price": menu,
        "actual_food_cost_pct": actual_pct,
        "actual_gross_profit": actual_gp,
        "yield_amount": (r["yield_amount"] * factor) if r.get("yield_amount") else None,
        "yield_unit": r.get("yield_unit"),
        "allergens": sorted(allergen_items(db, recipe_id)),
    }
