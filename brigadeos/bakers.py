# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: baker's percentage. No GUI code here.

Flour is always 100%. Every other ingredient is its weight divided by the flour weight,
times 100. With more than one flour (bread flour + whole wheat), all the flours together
are the 100%.

Worked example (also on the screen):
    Flour 1,000 g, Water 650 g, Salt 20 g, Yeast 10 g
    Water: 650 / 1,000 = 0.65, x 100 = 65%
    Salt:   20 / 1,000 = 0.02, x 100 = 2%
    Yeast:  10 / 1,000 = 0.01, x 100 = 1%
    Total: 100 + 65 + 2 + 1 = 168%
To make 5 kg (5,000 g) of that dough:
    Flour = 5,000 / 168 x 100 = 2,976.2 g, then Water = 2,976.2 x 65 / 100 = 1,934.5 g ..."""
from . import units

HOW_TO = """How baker's percentage works

1. Flour is always 100%. If there is more than one flour, tick Flour on each one: all the flours together are the 100%.
2. Every other ingredient = its weight ÷ the flour weight × 100.
3. Add every % together to get the total %. You need it to make a batch of any size.

Worked example: a simple bread
  Flour 1,000 g · Water 650 g · Salt 20 g · Yeast 10 g
  Water: 650 ÷ 1,000 = 0.65 → × 100 = 65%
  Salt:   20 ÷ 1,000 = 0.02 → × 100 = 2%
  Yeast:  10 ÷ 1,000 = 0.01 → × 100 = 1%
  Total: 100 + 65 + 2 + 1 = 168%

Make 5 kg of the same dough
  Flour = 5,000 g ÷ 168 × 100 = 2,976.2 g
  Water = 2,976.2 × 65 ÷ 100 = 1,934.5 g
  Salt  = 2,976.2 × 2 ÷ 100 = 59.5 g
  Yeast = 2,976.2 × 1 ÷ 100 = 29.8 g
  Check: 2,976.2 + 1,934.5 + 59.5 + 29.8 = 5,000 g

Use it two ways
  • Weights → %: just type the weights. The % works out as you type.
  • % → weights: type the %s, then the Flour Weight (Scale), press Work Out Weights.
Loaf/Rolls ÷ dough: type how many loaves or rolls, and Weight of Each shows the dough ÷ that number.
Nothing is saved until you press Export to Recipes."""

EXAMPLE = [("Bread flour", True, 1000.0), ("Water", False, 650.0), ("Salt", False, 20.0),
           ("Yeast", False, 10.0)]    # used by the tests (the Load Example button is gone in 0.3.15)


class BakersError(ValueError):
    pass


def _n(v):
    return units.fmt(round(v, 1)) if v is not None else ""


def pct_text(v):
    """A baker's % to 2 decimals, trailing zeros dropped: 77 -> '77', 0.6667 -> '0.67',
    179.6667 -> '179.67'."""
    if v is None:
        return ""
    s = f"{round(v, 2):,.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _ratio(v):
    """weight ÷ flour, to 4 decimals: 0.77, 0.02, 0.0067."""
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s or "0"


def pick_flour(rows):
    """0.3.7: find the flour line(s) when none is ticked. Ticked lines always win. Otherwise
    every line whose name has 'flour' in it (Bread flour, Whole wheat flour...), and if no
    name does, the first line. Returns (rows, how): how is 'ticked', 'name' or 'first'.
    The rows are copied; nothing typed is changed."""
    rows = [dict(r, flour=bool(r.get("flour"))) for r in rows]
    if not rows or any(r["flour"] for r in rows):
        return rows, "ticked"
    named = [r for r in rows if "flour" in (r.get("name") or "").lower()]
    if named:
        for r in named:
            r["flour"] = True
        return rows, "name"
    rows[0]["flour"] = True
    return rows, "first"


def percentages(rows):
    """rows: list of dicts {name, flour (bool), weight}. Returns (rows with 'pct' added,
    flour_total, dough_total, total_pct, steps) where steps is the math in plain words."""
    rows = [dict(r, flour=bool(r.get("flour"))) for r in rows
            if (r.get("name") or "").strip() or r.get("weight")]
    if not rows:
        raise BakersError("Type at least the flour and its weight.")
    if not any(r.get("flour") for r in rows):
        raise BakersError("Tick Flour on the flour line (or lines). Flour is the 100%.")
    for r in rows:
        if r.get("weight") is None or r["weight"] < 0:
            raise BakersError(f"Type a weight for {r.get('name') or 'every line'} "
                              "(0 is fine, a blank is not).")
    flour = sum(r["weight"] for r in rows if r["flour"])
    if flour <= 0:
        raise BakersError("The flour weight must be more than 0.")
    steps = []
    flours = [r for r in rows if r["flour"]]
    if len(flours) > 1:
        steps.append("Flour total = " + " + ".join(_n(r["weight"]) for r in flours) +
                     f" = {_n(flour)}  (this is the 100%)")
    else:
        steps.append(f"Flour = {_n(flour)}  (this is the 100%)")
    for r in rows:
        r["pct"] = r["weight"] / flour * 100.0
        if r["flour"] and len(flours) == 1:
            continue
        steps.append(f"{r['name'] or 'Line'}: {_n(r['weight'])} ÷ {_n(flour)} = "
                     f"{_ratio(r['weight'] / flour)} → × 100 = {pct_text(r['pct'])}%")
    total_pct = sum(r["pct"] for r in rows)
    dough = sum(r["weight"] for r in rows)
    steps.append("Total = " + " + ".join(pct_text(r["pct"]) for r in rows) +
                 f" = {pct_text(total_pct)}%")
    return rows, flour, dough, total_pct, steps


def weights(rows, flour_weight=None, dough_weight=None):
    """rows: list of dicts {name, flour (bool), pct}. Give the flour weight OR the dough
    weight wanted. Returns (rows with 'weight' added, flour_weight, dough_weight, steps)."""
    rows = [dict(r, flour=bool(r.get("flour"))) for r in rows
            if (r.get("name") or "").strip() or r.get("pct")]
    if not rows:
        raise BakersError("Type the ingredients and their %.")
    for r in rows:
        if r.get("flour"):
            r["pct"] = r.get("pct") or (100.0 if sum(1 for x in rows if x.get("flour")) == 1
                                       else None)
        if r.get("pct") is None or r["pct"] < 0:
            raise BakersError(f"Type a % for {r.get('name') or 'every line'}.")
    flour_lines = [r for r in rows if r.get("flour")]
    if not flour_lines:
        raise BakersError("Tick Flour on the flour line (or lines). Flour is the 100%.")
    flour_pct = sum(r["pct"] for r in flour_lines)
    if abs(flour_pct - 100.0) > 0.01:
        raise BakersError(f"The flour lines add up to {pct_text(flour_pct)}%. Together they must "
                          "be 100%.")
    total_pct = sum(r["pct"] for r in rows)
    steps = [f"Total = " + " + ".join(pct_text(r["pct"]) for r in rows) +
             f" = {pct_text(total_pct)}%"]
    if flour_weight:
        if flour_weight <= 0:
            raise BakersError("The flour weight must be more than 0.")
        flour = flour_weight
        steps.append(f"Flour = {_n(flour)} (you typed it)")
    elif dough_weight:
        if dough_weight <= 0:
            raise BakersError("The dough weight must be more than 0.")
        flour = dough_weight / total_pct * 100.0
        steps.append(f"Flour = {_n(dough_weight)} ÷ {pct_text(total_pct)} × 100 = {_n(flour)}")
    else:
        raise BakersError("Type the flour weight, or the dough weight you want to make.")
    for r in rows:
        r["weight"] = flour * r["pct"] / 100.0
        if r.get("flour") and len(flour_lines) == 1:
            continue
        steps.append(f"{r['name'] or 'Line'} = {_n(flour)} × {pct_text(r['pct'])} ÷ 100 = "
                     f"{_n(r['weight'])}")
    dough = sum(r["weight"] for r in rows)
    steps.append("Check: " + " + ".join(_n(r["weight"]) for r in rows) + f" = {_n(dough)}")
    return rows, flour, dough, steps


# ---- 0.3.15: the portion divider and Export to Recipes ------------------------------------
def weight_each(dough, count):
    """Dough ÷ Loaf/Rolls: the straight divider. None when either is missing or count <= 0.
    Nothing is rescaled behind the scenes: when the flour is scaled, the baker types the new
    Loaf/Rolls count."""
    if dough is None or count is None or count <= 0:
        return None
    return dough / count


def _inventory_match(items, name):
    key = (name or "").strip().casefold()
    for it in items:
        if (it["description"] or "").strip().casefold() == key:
            return it
    return None


def missing_items(db, names):
    """The typed ingredient names that are not an Inventory item (any storage area)."""
    items = db.list_items()
    seen, out = set(), []
    for n in names:
        n = (n or "").strip()
        if n and n.casefold() not in seen and _inventory_match(items, n) is None:
            out.append(n)
        seen.add(n.casefold())
    return out


def export_recipe(db, name, rows, unit, count=None):
    """Save the formula as a House-Made recipe (prep, linked to a House-Made inventory item) so
    it can be used inside loaves, rolls, burgers, sandwiches ... Cost Card prices come from
    Inventory. rows: dicts {name, weight}. Hard block (BakersError, nothing saved) when the
    name is blank or already used, a line has no weight, or any ingredient is not in
    Inventory (the message lists every missing one). Returns the new recipe id."""
    from . import rules, units as _u
    name = (name or "").strip()
    if not name:
        raise BakersError("Type a recipe name in the preview box first.")
    rows = [r for r in rows if (r.get("name") or "").strip() or r.get("weight")]
    if not rows:
        raise BakersError("Type the ingredients and their weights first.")
    missing = missing_items(db, [r.get("name") for r in rows])
    if missing:
        raise BakersError(
            "These ingredients are not in Inventory yet:\n\n  • " + "\n  • ".join(missing) +
            "\n\nAdd them in Inventory first (no price needed here), then export again. "
            "Nothing was saved.")
    for r in rows:
        if not (r.get("name") or "").strip():
            raise BakersError("A line has a weight but no ingredient name. Nothing was saved.")
        if not r.get("weight") or r["weight"] <= 0:
            raise BakersError(f"Type a weight for {r['name']}. Nothing was saved.")
    if any(x["name"].strip().casefold() == name.casefold() for x in db.list_recipes()):
        raise BakersError(f"A recipe called '{name}' already exists. Pick another name. "
                          "Nothing was saved.")
    items = db.list_items()
    for r in rows:
        it = _inventory_match(items, r["name"])
        try:
            _u.dimension(unit, it.get("pack_count"))
        except _u.UnitError:
            raise BakersError(f"{it['description']} cannot be used in {unit}. Nothing was saved.")
    dough = sum(r["weight"] for r in rows)
    rid = db.add_recipe(name)
    try:
        for r in rows:
            db.add_costed_line(rid, _inventory_match(items, r["name"])["id"], r["weight"], unit)
        fields = dict(is_prep=1, yield_amount=dough, yield_unit=unit, yield_is_manual=0)
        if count:
            fields["portions"] = count            # Loaf/Rolls
        db.update_recipe(rid, **fields)
        basis = "kg"
        db.add_item(dict(area=rules.HOUSE_MADE, description=name, on_hand=0, unit=basis,
                         recipe_id=rid))
    except Exception:
        db.delete_recipe(rid)
        raise
    return rid
