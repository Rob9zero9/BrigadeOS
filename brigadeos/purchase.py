# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.11: the Bought-as row (count × pack of size for price), live cost preview,
inventory dollar totals, and automatic portions. purchase_weight in the file is
always the TOTAL the price buys, never the size of one. Opening an older item
divides that total by the pack count so the row is not multiplied twice."""
from . import costing, rules, units


def pack_unit_of(item):
    """The unit in the Bought-as pack box: 'bottle', 'can', 'bag'. A long older Pack Size
    like '750 mL bottle' or 'Case of 12 fl oz cans' is reduced to the container word."""
    label = " ".join((item.get("pack_size") or "").split())
    if not label:
        return item.get("unit") or "each"
    if label in rules.STANDARD_UNITS:
        return label
    low = " " + label.lower().replace("-", " ") + " "
    # Longer names first so 'half case' wins over 'case'.
    for word in ("half keg", "half case", "bottle", "dozen", "pack", "keg", "can",
                 "bag", "box", "case"):
        if f" {word} " in low or f" {word}s " in low:
            return word
    return item.get("unit") or "each"


def bought_as_from_item(item):
    """Map a stored item to the Bought-as row.

    Returns dict: count, pack_unit, each_size, each_unit, price,
    purchase_weight, weight_unit (the stored total, kept for a lossless resave).

    purchase_weight is the already-multiplied total (12 × 250 mL = 3,000 mL). The
    size of each is that total ÷ pack count. A purchase saved as '1 case' keeps
    the stored total if the size of one cannot be read, so the unit cost does
    not change.
    """
    raw_count = item.get("pack_count")
    count = int(raw_count) if raw_count and float(raw_count) == int(float(raw_count)) \
        else (int(raw_count) if raw_count else 1)
    if raw_count and raw_count != int(raw_count):
        count = raw_count
    if not count or count <= 0:
        count = 1
    pack_unit = pack_unit_of(item)
    pw, pu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    each_size = each_unit = None
    if pw and pu and pu not in units.CASES:
        each_size = pw / count
        each_unit = pu
    elif pw and pu in units.CASES:
        # Only an amount written into Pack Size itself (e.g. "355 mL can"), never the
        # Label Net Weight or Drained Weight: those belong to can-weight costing and
        # must not rewrite a case-priced item as a weight.
        each = rules.pack_size_each(item.get("pack_size")) or costing.size_from_text(
            item.get("pack_size"))
        if each:
            each_size, each_unit = each
    return {
        "count": count,
        "pack_unit": pack_unit,
        "each_size": each_size,
        "each_unit": each_unit,
        "price": item.get("price"),
        "purchase_weight": pw,
        "weight_unit": pu,
        "pack_count": item.get("pack_count"),
        "pack_size": item.get("pack_size"),
    }


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(a) - float(b)) <= max(1e-6, abs(float(b)) * 1e-9)
    except (TypeError, ValueError):
        return a == b


def _same_bought(prev, count, pack_unit, each_size, each_unit, price):
    """True when the row still shows what was opened, so the stored total is kept."""
    return (_close(prev["count"], count)
            and (units.normalize(pack_unit) or "") == (units.normalize(prev["pack_unit"]) or "")
            and _close(prev["each_size"], each_size)
            and (units.normalize(each_unit) or "") == (units.normalize(prev["each_unit"]) or "")
            and _close(prev["price"], price if price is not None else prev["price"]))


def store_bought_as(count, pack_unit, each_size, each_unit, price, original=None):
    """The four columns written to the file from the Bought-as row.

    purchase_weight = pack_count × size of each, so costing (price ÷ purchase_weight)
    stays correct and older files keep the same unit cost.

    If original is given and the row still represents the same purchase (the total
    matches the stored total, or the size of one could not be typed), the original
    pack_count / pack_size / purchase_weight / weight_unit are kept bit-for-bit.
    """
    try:
        count = float(count) if count not in ("", None) else 1.0
    except (TypeError, ValueError):
        # Leave the typed text so Save can say "Pack count must be a number".
        return {
            "pack_count": count, "pack_size": pack_unit,
            "purchase_weight": each_size, "weight_unit": each_unit, "price": price,
        }
    if count <= 0:
        count = 1.0
    pack_unit = units.normalize(pack_unit) if pack_unit else None
    each_unit = None if units.blank_unit(each_unit) else units.normalize(each_unit)
    try:
        each_size = float(each_size) if each_size not in ("", None) else None
    except (TypeError, ValueError):
        each_size = None
    if each_size is not None and each_size <= 0:
        each_size = None

    pack_count = count
    pack_size = pack_unit
    purchase_weight = weight_unit = None
    if each_size and each_unit:
        purchase_weight = count * each_size
        weight_unit = each_unit

    if original:
        prev = bought_as_from_item(original)
        if _same_bought(prev, count, pack_unit, each_size, each_unit, price):
            return {
                "pack_count": original.get("pack_count") if original.get("pack_count") else pack_count,
                "pack_size": original.get("pack_size") or pack_size,
                "purchase_weight": original.get("purchase_weight"),
                "weight_unit": original.get("weight_unit"),
                "price": original.get("price") if price is None else price,
            }

    return {
        "pack_count": pack_count,
        "pack_size": pack_size,
        "purchase_weight": purchase_weight,
        "weight_unit": weight_unit,
        "price": price,
    }


def _fmt_qty(v):
    return units.fmt(v)


def pretty_amount(amount, unit):
    """3,000 mL stays 3,000 mL (the preview names the unit you typed)."""
    if amount is None:
        return ""
    return f"{_fmt_qty(amount)} {unit}".strip()


def per_unit_pair(cost_per_base, dim, cur):
    """For a tiny per-g or per-mL cost: '$12.00/L ($0.0120/mL)'. Always names the
    bigger unit when two-decimal money would read as $0.00."""
    if cost_per_base is None or dim not in ("weight", "volume"):
        return ""
    small_u, big_u, k = (("g", "kg", 1000.0) if dim == "weight" else ("mL", "L", 1000.0))
    small = cost_per_base
    big = cost_per_base * k
    small_txt = rules.format_money(small, cur, small=True)
    two = rules.format_money(small, cur)
    # Looks free at 2 decimals, or we always show both so a tiny price is clear.
    if two.endswith("0.00") or abs(small) < 0.005:
        return f"{rules.format_money(big, cur)}/{big_u} ({small_txt}/{small_u})"
    return f"{rules.format_money(big, cur)}/{big_u} ({small_txt}/{small_u})"


def live_cost_text(item, cur="$"):
    """'Total: 3,000 mL · $3.00/bottle · $12.00/L ($0.0120/mL)'. '' when there is
    not yet enough typed to work a cost."""
    bought = bought_as_from_item(item)
    price = bought["price"]
    if price is None:
        return ""
    count = bought["count"] or 1
    parts = []
    total_amt, total_u = None, None
    if bought["each_size"] and bought["each_unit"]:
        total_amt = count * bought["each_size"]
        total_u = bought["each_unit"]
    elif bought["purchase_weight"] and bought["weight_unit"]:
        total_amt, total_u = bought["purchase_weight"], bought["weight_unit"]
    if total_amt and total_u:
        parts.append(f"Total: {pretty_amount(total_amt, total_u)}")
    pack_u = bought["pack_unit"] or "each"
    if count:
        parts.append(f"{rules.format_money(price / count, cur)}/{pack_u}")
    # $ per L and per mL, or per kg and per g, from the total bought.
    try:
        if total_amt and total_u and units.dimension(total_u) in ("weight", "volume"):
            dim, base = units.to_base(total_amt, total_u)
            if base:
                y = (item.get("yield_pct") or 100.0) / 100.0
                per = (price / base) / (y or 1)
                pair = per_unit_pair(per, dim, cur)
                if pair:
                    parts.append(pair)
    except units.UnitError:
        pass
    return " · ".join(parts)


def price_per_unit_text(item, cur="$"):
    """Inventory 'Price per unit': never $0.00/g. Uses the purchase unit, or kg/L
    when two-decimal money would look free."""
    ppu = rules.price_per_unit(item)
    unit = units.normalize(item.get("weight_unit")) if item.get("purchase_weight") \
        else units.normalize(item.get("unit"))
    if ppu is None or not unit:
        return ""
    two = rules.format_money(ppu, cur)
    if unit in rules._PER_BIG and (two.endswith("0.00") or abs(ppu) < 0.005
                                   or (cur or "") in rules.WHOLE_CURRENCIES):
        big, k = rules._PER_BIG[unit]
        return f"{rules.format_money(ppu * k, cur)}/{big}"
    return f"{rules.format_money(ppu, cur, small=True)}/{unit}"


def vendor_sells_text(item):
    """Inventory 'Vendor sells by': '12 bottle' or '1 case', never '1 case case'."""
    amt, u = item.get("vendor_case_amount"), item.get("vendor_case_unit")
    if not amt or not u:
        # 0.3.13: no typed case size: show the whole pack the Order Sheet orders
        info = rules.pack_order_info(item) if item.get("area") else None
        if not info:
            return ""
        return f"1 {info['word']} ({info['text']})"
    u = units.normalize(u) or u
    if u == "case":
        return f"{units.fmt(amt)} {rules.unit_label(amt, 'case')}"
    return f"{units.fmt(amt)} {u}"


def item_stock_value(db, item):
    """On-hand value at what you paid (purchased) or at the recipe/typed cost
    (House-Made). None when the item cannot be valued (no price, no amount, or
    the on-hand unit cannot be converted). Never raises."""
    try:
        on = item.get("on_hand") or 0
        unit = item.get("unit")
        if not unit:
            return None
        if rules.is_house_made(item["area"]):
            dim, per = costing.item_cost_per_base(db, item)
        else:
            price = item.get("price")
            if price is None:
                return None
            if item.get("purchase_weight") and item.get("weight_unit"):
                dim, base = units.to_base(item["purchase_weight"], item["weight_unit"],
                                          item.get("pack_count"))
            else:
                dim, base = units.to_base(1.0, unit, item.get("pack_count"))
            if not base:
                return None
            # AP: the shelf value is what you paid, not the EP after Yield %.
            per = price / base
        od, obase = units.to_base(on, unit, item.get("pack_count"))
        if od == dim:
            return per * obase
        k = costing.item_base_per(item, dim, od)
        if k is None:
            return None
        return per * k * obase
    except (costing.CostError, units.UnitError, ValueError, TypeError, KeyError):
        return None


def inventory_totals(db):
    """{area: dollars or 0, 'all': dollars}. Items that cannot be valued are skipped."""
    out = {a: 0.0 for a in rules.AREAS}
    out["all"] = 0.0
    for item in db.list_items():
        v = item_stock_value(db, item)
        if v is None:
            continue
        out[item["area"]] += v
        out["all"] += v
    return out


def auto_portions(yield_amt, yield_unit, serving_amt, serving_unit):
    """Batch yield ÷ serving size when both are a weight or both are a volume.
    None when they are missing, mixed, or not a weight/volume."""
    if not yield_amt or not serving_amt or units.blank_unit(yield_unit) \
            or units.blank_unit(serving_unit):
        return None
    try:
        ydim = units.dimension(yield_unit)
        sdim = units.dimension(serving_unit)
        if ydim != sdim or ydim not in ("weight", "volume"):
            return None
        n = units.convert(yield_amt, yield_unit, serving_unit) / serving_amt
        if n <= 0:
            return None
        # 44.0000001 -> 44; keep a little precision for odd sizes.
        rounded = round(n, 4)
        return int(rounded) if abs(rounded - int(rounded)) < 1e-9 else rounded
    except units.UnitError:
        return None


def cost_per_yield_text(card, cur="$"):
    """'$0.0068/g · $6.80/kg' from the batch cost (total after Q-factor) and yield.
    '' when there is no yield."""
    amt, unit = card.get("yield_amount"), card.get("yield_unit")
    total = card.get("total_after_q")
    if not amt or units.blank_unit(unit) or total is None:
        return ""
    try:
        dim, base = units.to_base(amt, unit)
    except units.UnitError:
        return ""
    if not base or dim not in ("weight", "volume"):
        return f"{rules.format_money(total / amt, cur, small=True)}/{unit}"
    per = total / base
    return per_unit_pair(per, dim, cur).replace(" (", " · ").replace(")", "")


def sync_auto_portions(db, recipe_id):
    """When portions are automatic, set them to batch yield ÷ serving size. Leaves a
    typed portion count alone. Returns True when the stored portions changed."""
    r = db.get_recipe(recipe_id)
    if not r or r.get("portions_is_manual"):
        return False
    amt, unit, _src = costing.effective_yield(db, recipe_id)
    n = auto_portions(amt, unit, r.get("serving_size"), r.get("serving_unit"))
    if n is None:
        return False
    if abs((r["portions"] or 0) - float(n)) > 1e-9:
        db.update_recipe(recipe_id, portions=n, portions_is_manual=0)
        return True
    return False
