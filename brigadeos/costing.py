# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Cost card math (spec sections 5, 7, 8). Nothing here is stored: costs are worked
out fresh from inventory prices every time, so a price change flows everywhere."""
from . import rules, units


class CostError(ValueError):
    pass


BASE_NAME = {"weight": "g", "volume": "mL", "count": "ea", "case": "cs"}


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
        # 0.3.8: or by a count (1 case of 24, 1 bottle): the price is for that many.
        dim, grams = units.to_base(item["purchase_weight"], item["weight_unit"],
                                   item.get("pack_count"))
        # 0.3.14: a drained weight per can turns the gross grams into what you serve
        # (#10 cn 2,840 g gross, 1,750 g drained for $7.00 = $7.00 / 1,750 g). Yield % is
        # applied on top of that.
        ratio = drained_ratio(item) if dim == "weight" else None
        if ratio:
            grams *= ratio
        return dim, item["price"] / grams / yield_frac
    # Otherwise the price covers one of the item's own unit (1 qt, 1 each, 1 case...).
    dim, base = units.to_base(1.0, item["unit"], item.get("pack_count"))
    return dim, item["price"] / base / yield_frac


def linked_cost_per_base(db, item, _seen=None):
    """House-Made item linked to a recipe: cost per L or kg = recipe food total / yield."""
    recipe = db.get_recipe(item["recipe_id"])
    if recipe is None:
        raise CostError(f"{item['description']}: linked recipe is missing.")
    amt, unit, _src = effective_yield(db, recipe["id"])
    if not amt or not unit:
        raise CostError(f"{item['description']}: set the batch yield on '{recipe['name']}' "
                        "(or add ingredients with a weight or a volume so it can be worked out).")
    try:
        dim, base = units.to_base(amt, unit)
    except units.UnitError:
        raise CostError(f"'{recipe['name']}' yield must be a weight or a volume.")
    if dim not in ("weight", "volume"):
        raise CostError(f"'{recipe['name']}' yield must be a weight or a volume (not {unit}).")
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


# ---- 0.3.14: three-tier Bought As (1 cs x 6 cn x 2890 g) and drained weight -------------
def outer_unit(item):
    """The Purchased Pack unit (cs, bg, blk ...) when it is a plain unit from the list, else
    None (an older free-text label like 'Case of 12 fl oz cans' is never guessed at)."""
    label = units.normalize(" ".join((item.get("pack_size") or "").split()))
    return label if label in units.COUNT or label in units.CASES else None


def containers(item):
    """How many inner containers the price buys: Purchased Pack x Case Ct (1 cs x 6 cn = 6)."""
    return (item.get("pack_count") or 1) * (item.get("case_count") or 1)


def drained_ratio(item):
    """Drained grams / gross grams for ONE container, when the Bought As total is a weight
    and a drained weight is typed (it is typed for one can). None otherwise, or when the
    drained weight is more than one container holds (that is refused on Save)."""
    d, du = item.get("drained_weight"), item.get("drained_weight_unit")
    pw, wu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    if not (d and du in units.GRAMS and pw and wu in units.GRAMS):
        return None
    per = pw * units.GRAMS[wu] / containers(item)
    drained = d * units.GRAMS[du]
    if per <= 0 or drained <= 0 or drained > per + 1e-6:
        return None
    return min(drained / per, 1.0)


def pack_tiers(item):
    """What the Bought As row says ONE of each tier holds, in the item's cost base (g, mL
    or ea). None when there is no total, or it is counted in older case units.
      dim         'weight', 'volume' or 'count'
      total       the total the price buys (base units, gross)
      per         {unit: base in one} for the Purchased Pack unit and the Case Ct unit
      outer, middle, middle_count, containers
    1 cs x 6 cn x 2890 g -> per = {'cs': 17340, 'cn': 2890};
    4 blk x 160 slc     -> per = {'blk': 160} (slc is the inner unit itself)."""
    pw, wu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    if not pw or not wu or wu in units.CASES:
        return None
    try:
        dim, total = units.to_base(pw, wu)
    except units.UnitError:
        return None
    if not total or total <= 0:
        return None
    pc = item.get("pack_count") or 1
    cc = item.get("case_count") or 1
    cu = units.normalize(item.get("case_unit")) or None
    outer = outer_unit(item)
    per = {}
    if outer and outer != wu:
        per[outer] = total / pc
    if cu and cu != wu and cu in units.COUNT:
        per[cu] = total / (pc * cc)
    return {"dim": dim, "total": total, "per": per, "outer": outer, "middle": cu,
            "middle_count": cc, "containers": pc * cc, "inner": wu}


def unit_base(item, unit, ep=True):
    """(dimension, base units in ONE `unit` of this item). A Bought As tier unit (the
    Purchased Pack or Case Ct unit) is read from the row: 1 bg of 3 kg -> ('weight', 3000).
    With ep=True, a drained weight is applied too (1 #10 cn = 1,750 g drained), matching
    item_cost_per_base. Anything else is the plain unit (1 kg = 1,000 g, 1 dz = 12 ea)."""
    unit = units.normalize(unit)
    if item and not rules.is_house_made(item.get("area")):
        tiers = pack_tiers(item)
        if tiers and unit in tiers["per"]:
            base = tiers["per"][unit]
            if ep and tiers["dim"] == "weight":
                base *= drained_ratio(item) or 1.0
            return tiers["dim"], base
    return units.to_base(1.0, unit, item.get("pack_count") if item else None)


def on_hand_fit_problem(item):
    """0.3.14: '' when On Hand can be counted in this unit (it is a Bought As tier unit, or
    converts to one: 1 bg of 3 kg, 1 btl of 1 L, 12 pk of 12 ea), else a plain message."""
    if rules.is_house_made(item.get("area")):
        return ""
    tiers = pack_tiers(item)
    unit = units.normalize(item.get("unit"))
    if not tiers or not unit:
        return ""
    try:
        dim, _b = unit_base(item, unit, ep=False)
    except units.UnitError:
        return ""
    if dim == tiers["dim"] or dim == "case" and item.get("pack_count"):
        return ""
    if dim != "case" and item_base_per(item, tiers["dim"], dim) is not None:
        return ""
    allowed = [u for u in (tiers["outer"], tiers["middle"]) if u]
    allowed += {"weight": ["g", "kg", "oz", "lb"], "volume": ["mL", "L", "fl oz", "gal"],
                "count": [tiers["inner"]]}[tiers["dim"]]
    seen = []
    for u in allowed:
        if u not in seen:
            seen.append(u)
    return (f"On Hand is counted in {unit}, but the Bought As row has nothing in {unit}. "
            f"Count On Hand in one of: {', '.join(seen)}.")


def weight_note(item):
    """One plain sentence naming the weight used to cost g, kg, oz and lb lines."""
    cw = can_weight(item)
    if not cw:
        return ""
    _, kind, amt, u = cw
    if kind == "drained":
        return f"Weights are costed from the drained weight: {units.fmt(amt)} {u} per can."
    return (f"Weights are costed from the label net weight: {units.fmt(amt)} {u} for one "
            "(no drained weight is entered, so the net weight is used).")


# ---- 0.3.8: weight <-> volume from the label ---------------------------------------------
def size_from_text(text):
    """'1 L bottle' -> (1.0, 'L'); '12 fl oz can' -> (12.0, 'fl oz'); '#10 can' -> None.
    Reads a typed Pack Size the same way as a picked one."""
    import re
    for m in re.finditer(r"(?<![#\d.])(\d+(?:\.\d+)?)\s*(fl\.?\s*oz|[a-zA-Z]+)\b", text or ""):
        unit = m.group(2)
        unit = "fl oz" if re.fullmatch(r"fl\.?\s*oz", unit, re.I) else units.normalize(unit)
        if unit in units.GRAMS or unit in units.MILLILITERS:
            return float(m.group(1)), unit
    return None


def one_size(item):
    """How much ONE of the item is (one bottle, can, jar or bag), from what is typed.
    Returns (grams or None, mL or None). Nothing is guessed:
      grams: the Label Net Weight; else a purchase by weight (÷ the Pack Count, if any);
             else a Pack Size with a weight in it (25 lb bag).
      mL:    a Pack Size with a volume in it (1 L bottle, 12 fl oz can); else a purchase by
             volume (÷ the Pack Count, if any)."""
    pack = item.get("pack_count") or 1
    size = rules.pack_size_each(item.get("pack_size")) or size_from_text(item.get("pack_size"))
    pw, pu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    grams = ml = None
    if item.get("net_weight") and item.get("net_weight_unit") in units.GRAMS:
        grams = item["net_weight"] * units.GRAMS[item["net_weight_unit"]]
    elif pw and pu in units.GRAMS:
        grams = pw * units.GRAMS[pu] / pack
    elif size and size[1] in units.GRAMS:
        grams = size[0] * units.GRAMS[size[1]]
    if size and size[1] in units.MILLILITERS:
        ml = size[0] * units.MILLILITERS[size[1]]
    elif pw and pu in units.MILLILITERS:
        ml = pw * units.MILLILITERS[pu] / pack
    return grams, ml


def grams_per_ml(item):
    """The item's own weight per mL, from its label: 1,150 g in a 1 L bottle = 1.15 g/mL.
    None unless BOTH a weight and a volume for one are typed. Never assumes 1 g = 1 mL."""
    grams, ml = one_size(item)
    if grams and ml:
        return grams / ml
    return None


def label_note(item):
    """'From the label: 1,150 g in 1 L (1.15 g per mL), so it can be used in g or mL.'"""
    grams, ml = one_size(item)
    if not (grams and ml):
        return ""
    w = f"{units.fmt(grams / 1000)} kg" if grams >= 1000 else f"{units.fmt(grams)} g"
    v = f"{units.fmt(ml / 1000)} L" if ml >= 1000 else f"{units.fmt(ml)} mL"
    return (f"From the label: {w} in {v} ({units.fmt(grams / ml)} g per mL), so it can be "
            "used in g or mL.")


def _no_bridge(item, have, want, unit):
    name = item["description"]
    if have == "volume" and want == "weight":
        return (f"{name} is stocked by volume, so {unit} can't be costed yet. Add its Label "
                "Net Weight in Inventory (what the label says it weighs, like 1,150 g for a "
                "1 L bottle). Or use a volume here: mL, L, fl oz ...")
    if have == "weight" and want == "volume":
        return (f"{name} is stocked by weight, so {unit} can't be costed yet. In Inventory, "
                "set its Pack Size to the volume on the label (like 1 L bottle) and add the "
                "Label Net Weight. Or use a weight here: g, kg, oz, lb.")
    if have == "count" and want == "weight":
        return (f"{name} is counted ({item.get('unit')}), so {unit} can't be costed yet. "
                "Add its Label Net Weight in Inventory (what one weighs, like 400 g), "
                "or use ea, cn, dz or cs here.")
    if have == "count" and want == "volume":
        return (f"{name} is counted ({item.get('unit')}), so {unit} can't be costed yet. "
                "Type the size of one in its Bought As row in Inventory (like 355 mL), "
                "or use ea, cn, dz or cs here.")
    need = {"weight": "a weight (g, kg, oz, lb)", "volume": "a volume (mL, L, fl oz...)",
            "count": "a count (ea, cn, dz, cs)", "case": "cs"}[have]
    return f"{name}: amount must be in {need}."


def item_base_per(item, have, want):
    """How much of the item's own base (g, mL or each) one base unit of `want` is, or None.
    have/want are 'weight', 'volume' or 'count'."""
    if have == want:
        return 1.0
    if have == "count":
        if want == "weight":
            cw = can_weight(item)
            return 1.0 / cw[0] if cw else None
        if want == "volume":
            ml = one_size(item)[1]
            return 1.0 / ml if ml else None
        return None
    if want == "count":                      # one each (one can, one bottle) of it
        if have == "weight":
            cw = can_weight(item)
            return cw[0] if cw else None
        if have == "volume":
            ml = one_size(item)[1]
            return ml if ml and item.get("pack_size") else None
        return None
    d = grams_per_ml(item)
    if not d:
        return None
    if have == "volume" and want == "weight":
        return 1.0 / d                       # 1 g of it is 1/d mL
    if have == "weight" and want == "volume":
        return d                             # 1 mL of it weighs d g
    return None


def line_cost(db, line, factor=1.0, _seen=None):
    """Cost one costed line. Returns dict with unit_cost (per entered unit) and total.

    A counted item with a label net weight can be used by weight: a case of 6 cans at $45 is
    $7.50 a can; with a 2 lb drained weight that is $3.75 per lb. 0.3.8: an item with BOTH a
    volume and a weight for one (1 L bottle, label 1,150 g) can be used in g OR mL."""
    item = db.get_item(line["item_id"])
    dim, per_base = item_cost_per_base(db, item, _seen)
    unit = units.normalize(line["unit"])
    # 0.3.14: a Bought As tier unit (1 bg, 1 cn, 1 blk) is read from the row first.
    ldim, lbase = unit_base(item, unit)
    if ldim != dim:
        k = item_base_per(item, dim, ldim) if "case" not in (dim, ldim) else None
        if k is None:
            raise CostError(_no_bridge(item, dim, ldim, unit))
        unit_cost = per_base * k * lbase
        return {"item": item, "unit_cost": unit_cost,
                "total": unit_cost * line["amount"] * factor}
    unit_cost = per_base * lbase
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


def recipe_allergens(db, recipe_id, _seen=None):
    """0.3.9: every allergen in a dish, rolled up from its ingredients' Allergens boxes,
    including inside House-Made items made from a linked recipe. Big 9 first in the
    standard order, then any of your own words A-Z: ['Milk', 'Wheat', 'Mustard']."""
    seen = set(_seen or ())
    if recipe_id in seen:
        return []
    seen.add(recipe_id)
    found = []
    for ln in db.list_lines(recipe_id, "costed"):
        item = db.get_item(ln["item_id"])
        found += rules.split_allergens(item.get("allergens"))
        if rules.is_house_made(item["area"]) and item.get("recipe_id"):
            found += recipe_allergens(db, item["recipe_id"], seen)
    joined = rules.join_allergens(found)
    return rules.split_allergens(joined)


def contains_text(names):
    """'Contains: Milk, Wheat', or '' when there is nothing to show."""
    return ("Contains: " + ", ".join(names)) if names else ""


def line_unit_choices(db, item):
    """The units a costed line of this item can use, plus (0.3.14) the Bought As tier units
    (cs, cn, bg ...) that the row says how much of the item they hold."""
    out = _line_unit_choices(db, item)
    tiers = pack_tiers(item) if not rules.is_house_made(item.get("area")) else None
    if tiers:
        for u in tiers["per"]:
            if u not in out:
                out.append(u)
    return out


def _line_unit_choices(db, item):
    """Units offered for a costed line of this item, all taken from the master unit list.
    Weight items: g, kg, oz, lb. Volume items: ml ... gal. Counted items: each, dozen, case
    (case only when the item has a pack count). A counted item with a can weight entered can
    also use 'can' (one pack unit) and the weight units g, kg, oz, lb."""
    try:
        dim = item_cost_per_base(db, item)[0]
    except (CostError, units.UnitError):
        dim = None
        if rules.is_house_made(item["area"]) and item.get("recipe_id"):
            r = db.get_recipe(item["recipe_id"])
            if r and r.get("yield_unit"):
                dim = units.dimension(r["yield_unit"])
        if dim is None:
            try:
                dim = units.dimension(item["unit"], item.get("pack_count"))
            except units.UnitError:
                dim = None
    both = dim in ("weight", "volume") and grams_per_ml(item)
    if dim == "weight":
        return list(units.WEIGHT_UNITS) + (list(units.VOLUME_UNITS) if both else [])
    if dim == "volume":
        return list(units.VOLUME_UNITS) + (list(units.WEIGHT_UNITS) if both else [])
    if dim == "count":
        out = ["ea", "dz"] + (["cs", "half cs"] if item.get("pack_count") else [])
        if item.get("unit") in units.COUNT:
            out.append(item["unit"])                 # its own container: bottle, bag, keg ...
        if can_weight(item):
            out += ["cn"] + units.WEIGHT_UNITS
        if one_size(item)[1]:
            out += units.VOLUME_UNITS
        return [u for u in units.MASTER_UNITS if u in out]
    if dim == "case":
        return ["cs", "half cs"]
    return list(units.MASTER_UNITS)


# ---- scaling (spec section 7) ---------------------------------------------------------
KIND_WORDS = {"weight": "a weight (g, kg, oz or lb)",
              "volume": "a volume (mL, cL, L, tsp, tbsp, cup, fl oz, pt, qt or gal)",
              "count": "a count (ea, cn, dz or cs)",
              "case": "cs"}


def parse_new_amount(raw):
    """The number typed in the New amount box, or a plain message that names the box."""
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise CostError("Type the new amount in the New amount box, like 5.")
    import re
    compact = text.replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", compact):
        compact = compact.replace(",", "")
    try:
        v = float(compact)
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError
    except ValueError:
        raise CostError(f"New amount must be a number, like 5. You typed '{text}'. "
                        "Type just the number: no units or words.")
    if v <= 0:
        raise CostError("New amount must be more than 0.")
    return v


def convert_for_scale(amount, from_unit, to_unit, item=None, name=""):
    """Convert `amount` between two units of the master list, for scaling.

    Weight converts to weight (g, kg, oz, lb), volume to volume (ml ... gal), counts to counts
    (each, can, dozen, case). A counted item that has a can weight also converts between
    cans and weights. Weight to volume needs the item's own label (0.3.8: a Label Net Weight
    and a volume for one); without both, BrigadeOS does not guess:
    that gets a plain message instead."""
    pack = item.get("pack_count") if item else None
    tiers = pack_tiers(item) if item and not rules.is_house_made(item.get("area")) else None
    if tiers and (units.normalize(from_unit) in tiers["per"]
                  or units.normalize(to_unit) in tiers["per"]):
        # 0.3.14: a Bought As tier unit (2 cn of 2890 g, 1 bg of 3 kg) converts through the row
        try:
            d1, b1 = unit_base(item, from_unit)
            d2, b2 = unit_base(item, to_unit)
        except units.UnitError as e:
            raise CostError(str(e))
        if d1 == d2:
            return amount * b1 / b2
        if "case" not in (d1, d2):
            k = item_base_per(item, d2, d1)
            if k is not None:
                return amount * b1 * k / b2
    try:
        d1 = units.dimension(from_unit, pack)
        d2 = units.dimension(to_unit, pack)
    except units.UnitError as e:
        raise CostError(str(e))
    if d1 == d2:
        return units.convert(amount, from_unit, to_unit, pack)
    if item and "case" not in (d1, d2):
        # amount in from_unit -> the item's own base of from's kind -> to_unit, through the
        # label (net weight per can, or weight per mL). Only with numbers typed on the item.
        k = item_base_per(item, d2, d1)      # one base of d1 is k base of d2
        if k is not None:
            base_from = units.to_base(amount, from_unit, pack)[1]
            return base_from * k / units.base_per_unit(to_unit, pack)
    who = f" for {name}" if name else ""
    if {d1, d2} == {"weight", "volume"}:
        raise CostError(f"A weight can't be turned into a volume (or the other way round){who}: "
                        "BrigadeOS doesn't know how heavy a cup of it is. Pick "
                        f"{KIND_WORDS[d1]} for the new amount, the same kind as the main item, "
                        "or add the Label Net Weight (and a Pack Size with the volume, like "
                        "1 L bottle) on the item in Inventory.")
    if {d1, d2} <= {"count", "case"} or "case" in (d1, d2):
        raise CostError(f"'{from_unit}' and '{to_unit}' can't be matched{who}: a case needs a "
                        "pack count on the inventory item. Pick "
                        f"{KIND_WORDS[d1]} for the new amount.")
    raise CostError(f"Use the same kind of unit as the main item{who}: pick "
                    f"{KIND_WORDS[d1]} for the new amount.")


def scalable_lines(db, recipe_id):
    """Lines of a dish that have an amount and a unit (costed lines, and uncosted lines that
    carry an amount): the lines that can be the main item and that scale."""
    out = []
    for ln in db.list_lines(recipe_id):
        if ln["kind"] == "costed":
            item = db.get_item(ln["item_id"])
            out.append(dict(line=ln, name=item["description"], amount=ln["amount"],
                            unit=ln["unit"], item=item, costed=True))
        elif ln.get("amount") and ln.get("unit"):
            out.append(dict(line=ln, name=ln["text"], amount=ln["amount"], unit=ln["unit"],
                            item=None, costed=False))
    return out


def scale_choices(db, line_dict):
    """Unit box for the New amount of this main item: same kind as the item's own unit."""
    if line_dict["item"] is not None:
        allowed = line_unit_choices(db, line_dict["item"])
        # what the line itself uses is always on offer
        if line_dict["unit"] not in allowed:
            allowed = allowed + [line_dict["unit"]]
        return [u for u in units.MASTER_UNITS if u in allowed]
    return [u for u in units.MASTER_UNITS if u in units.family_units(line_dict["unit"])
            or u == line_dict["unit"]]


def scale_factor_by_main(db, recipe_id, new_amount, new_unit, line_id=None):
    """Scale factor = new main-item amount / original main-item amount. The new amount may be
    in any unit of the same kind: a 2 lb main item can be scaled to 5 kg."""
    new = parse_new_amount(new_amount)
    recipe = db.get_recipe(recipe_id)
    line_id = line_id or recipe.get("main_line_id")
    if not line_id:
        raise CostError("Pick the main item first: the ingredient you size the batch on.")
    cands = {c["line"]["id"]: c for c in scalable_lines(db, recipe_id)}
    main = cands.get(line_id)
    if main is None:
        raise CostError("The main item needs an amount and a unit. Pick another ingredient.")
    new_unit = units.normalize(new_unit)
    if new_unit not in units.MASTER_UNITS:
        raise CostError("Pick a unit for the new amount.")
    new_in_orig = convert_for_scale(new, new_unit, main["unit"], main["item"], main["name"])
    return new_in_orig / main["amount"]


def scaled_lines(db, recipe_id, factor):
    """Every line with an amount, before and after scaling, each in its own unit.
    Counted lines scale by the factor too (3 each x 2.5 = 7.5 each)."""
    return [dict(name=c["name"], unit=c["unit"], amount=c["amount"],
                 scaled=c["amount"] * factor, costed=c["costed"])
            for c in scalable_lines(db, recipe_id)]


def auto_yield(db, recipe_id, to_unit=None):
    """The automatic batch yield: the sum of every ingredient (costed or uncosted) whose
    amount converts to the yield unit. Weight adds to weight, volume to volume. Counts are
    skipped (they are not a batch weight). Returns (amount, unit) or (None, unit-or-None)."""
    recipe = db.get_recipe(recipe_id)
    unit = to_unit or (recipe.get("yield_unit") if recipe else None)
    lines = scalable_lines(db, recipe_id)
    if not unit:
        for group, default in ((units.WEIGHT_UNITS, "g"), (units.VOLUME_UNITS, "mL")):
            if any(c["unit"] in group for c in lines):
                unit = default
                break
    if not unit:
        return None, None
    total, ok = 0.0, False
    for c in lines:
        try:
            total += convert_for_scale(c["amount"], c["unit"], unit, c["item"], c["name"])
            ok = True
        except (CostError, units.UnitError):
            continue
    return (total, unit) if ok else (None, unit)


def effective_yield(db, recipe_id):
    """The batch yield the program uses: the typed amount when the user has overridden it,
    otherwise the automatic sum. Returns (amount, unit, 'typed' or 'auto' or None)."""
    r = db.get_recipe(recipe_id)
    if r and r.get("yield_is_manual") and r.get("yield_amount") and r.get("yield_unit"):
        return r["yield_amount"], r["yield_unit"], "typed"
    amt, unit = auto_yield(db, recipe_id, r.get("yield_unit") if r else None)
    if amt and unit:
        return amt, unit, "auto"
    if r and r.get("yield_amount") and r.get("yield_unit"):
        return r["yield_amount"], r["yield_unit"], "typed"
    return None, (r.get("yield_unit") if r else None), None


def why_unit_does_not_fit(db, item, unit, role="ingredient"):
    """None if this unit can be used for the role, else a plain message of what's needed."""
    if not unit or unit not in units.MASTER_UNITS:
        return "Pick a unit from the list."
    if role in ("purchase_weight", "can_weight"):
        if unit not in units.WEIGHT_UNITS:
            return (f"A {'purchase' if role == 'purchase_weight' else 'can'} weight needs a "
                    f"weight (g, kg, oz or lb), not '{unit}'. BrigadeOS doesn't know how to "
                    "turn a volume or a count into a weight.")
        return None
    if role == "vendor_case":
        try:
            units.convert(1.0, unit, item["unit"], item.get("pack_count"))
            return None
        except units.UnitError:
            return (f"The vendor case size ({unit}) has to convert to this item's unit "
                    f"({item['unit']}). Pick a unit of the same kind (weight with weight, "
                    "volume with volume, counts with counts).")
    # ingredient / scale
    try:
        line_cost(db, dict(item_id=item["id"], amount=1.0, unit=unit), 1.0)
        return None
    except CostError as e:
        return str(e)
    except units.UnitError as e:
        return str(e)


def line_yield_pct(item):
    """The Yield % the Cost Card shows for an ingredient (0.3.6). It is the item's own
    Yield % from Inventory: a blank Yield % counts as 100 (no waste), exactly as the costing
    does. House-Made items have no Yield % (their cost already comes from the recipe): None."""
    if rules.is_house_made(item["area"]):
        return None
    return item.get("yield_pct") or 100.0


def cost_card(db, recipe_id, factor=1.0):
    """Everything the Cost Card shows. factor != 1 gives a scaled (print-only) copy."""
    r = db.get_recipe(recipe_id)
    lines, errors, food = [], [], 0.0
    for ln in db.list_lines(recipe_id):
        if ln["kind"] != "costed":
            # Uncosted lines (for example Water) still show on the Cost Card so you can see
            # they are in the dish. They cost $0.00 and are covered by the Q-factor.
            amt = (ln["amount"] * factor) if ln.get("amount") else None
            lines.append({
                "line": ln, "name": ln["text"], "amount": amt, "unit": ln.get("unit"),
                "unit_cost": 0.0 if amt else None, "total": 0.0 if amt else 0.0,
                "pack_count": None, "yield_pct": None, "main": False, "costed": False,
                "note": "covered by Q-factor",
            })
            continue
        item = db.get_item(ln["item_id"])
        row = {"line": ln, "name": item["description"], "amount": ln["amount"] * factor,
               "unit": ln["unit"], "unit_cost": None, "total": None,
               "pack_count": item.get("pack_count"),
               "yield_pct": line_yield_pct(item),
               "main": ln["id"] == r.get("main_line_id"), "costed": True, "note": ""}
        try:
            c = line_cost(db, ln, factor, {recipe_id})
            row["unit_cost"], row["total"] = c["unit_cost"], c["total"]
            food += c["total"]
        except (CostError, units.UnitError) as e:   # an odd unit in an old file: not costed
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
    ey = effective_yield(db, recipe_id)
    return {
        "recipe": r, "lines": lines, "errors": errors, "factor": factor,
        "food_total": food, "q_pct": r["q_factor_pct"], "q_money": q_money,
        "total_after_q": total_after_q, "portions": portions, "portion_cost": portion_cost,
        "cogs_pct": r["cogs_pct"], "selling_price": selling,
        "gross_profit": selling - portion_cost,
        "menu_price": menu,
        "actual_food_cost_pct": actual_pct,
        "actual_gross_profit": actual_gp,
        "yield_amount": (ey[0] * factor) if ey[0] else None,
        "yield_unit": ey[1],
        "yield_source": ey[2],
        "allergens": sorted(allergen_items(db, recipe_id)),
        "contains": recipe_allergens(db, recipe_id),          # 0.3.9
        "cross_contact": (r.get("cross_contact") or "").strip(),  # 0.3.9
    }


# ---- 0.3.6: bar cost per pour, and per beer from a keg --------------------------------
def pour_cost(db, item, pour_size=None, pour_unit=None):
    """Cost of one pour and how many pours you get, for a Bar item.

    Step by step, for a 750 mL bottle at $30.00 and a 1.5 fl oz pour (44.36 mL):
      1. cost per mL   = $30.00 / 750 mL        = $0.04 a mL
      2. cost per pour = $0.04 x 44.36 mL       = $1.77
      3. pours         = 750 mL / 44.36 mL      = 16.9 pours
    A keg works the same way: a half keg is 15.5 gal (58,674 mL); a 16 fl oz beer is 473 mL,
    so it holds 124 beers. A Yield % under 100 (foam, line loss) gives fewer, dearer pours.
    Returns dict(cost, pours, pour_ml, per_ml) or raises CostError with a plain reason."""
    size = pour_size if pour_size is not None else item.get("pour_size")
    unit = pour_unit if pour_unit is not None else item.get("pour_unit")
    if not size or unit not in units.MILLILITERS:
        raise CostError(f"{item['description']}: type a pour size (for example 1.5 fl oz, "
                        "or 16 fl oz for a beer).")
    dim, per_ml = item_cost_per_base(db, item)
    if dim != "volume":
        raise CostError(f"{item['description']}: type how much is in what you buy, as a "
                        "volume, in Purchase Weight or Volume (for example 750 mL for a "
                        "bottle, or 15.5 gal for a half keg).")
    pour_ml = size * units.MILLILITERS[unit]
    pours = None
    if item.get("purchase_weight") and item.get("weight_unit") in units.MILLILITERS:
        bought_ml = item["purchase_weight"] * units.MILLILITERS[item["weight_unit"]]
        pours = bought_ml * ((item.get("yield_pct") or 100.0) / 100.0) / pour_ml
    return {"cost": per_ml * pour_ml, "pours": pours, "pour_ml": pour_ml, "per_ml": per_ml}


def pour_text(db, item, money=None):
    """'$1.77 a pour (16.9 pours)' for the Inventory list, or '' when it can't be worked out."""
    try:
        p = pour_cost(db, item)
    except (CostError, units.UnitError):
        return ""
    if money is None:
        money = lambda v: rules.format_money(v, db.currency())  # noqa: E731
    txt = f"{money(p['cost'])}/pour"
    if p["pours"]:
        txt += f" ({units.fmt(round(p['pours'], 1))})"
    return txt
