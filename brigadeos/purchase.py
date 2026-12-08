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
        return units.normalize(item.get("unit")) or "ea"
    if units.normalize(label) in rules.STANDARD_UNITS:
        return units.normalize(label)
    low = " " + label.lower().replace("-", " ") + " "
    # Longer names first so 'half case' wins over 'case'.
    for word in ("half keg", "half case", "#10 can", "bottle", "dozen", "pack", "keg", "can",
                 "bag", "box", "case", "jar", "carton", "jug", "pail", "block", "chub",
                 "slice"):
        if f" {word} " in low or f" {word}s " in low:
            return units.normalize(word)
    return units.normalize(item.get("unit")) or "ea"


def bought_as_from_item(item):
    """Map a stored item to the three-tier Bought As row (0.3.14):

        Purchased Pack  x  Case Ct  x  Unit Size   for  Price
        1 cs               6 cn        2890 g           $29.50

    Returns dict: count, pack_unit, case_count, case_unit, each_size, each_unit, price,
    plus the stored purchase_weight / weight_unit (kept for a lossless resave).

    purchase_weight is the already-multiplied total (1 x 6 x 2890 g = 17,340 g). The size
    of one is that total / (count x Case Ct). An older two-tier item (no Case Ct saved)
    reads as it always did: '12 bottle of 250 mL' -> 12 btl x 1 x 250 mL, and a count
    inside a pack ('1 case of 6 #10 can') -> 1 cs x 6 #10 cn with no Unit Size.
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
    cc_raw = item.get("case_count")
    case_unit = units.normalize(item.get("case_unit")) or None
    each_size = each_unit = None
    if cc_raw is not None:                        # 0.3.14 three-tier row
        case_count = _whole(cc_raw)
        if pw and pu and case_unit and pu == case_unit:
            pass                                  # 4 blk x 160 slc: no Unit Size
        elif pw and pu and pu not in units.CASES:
            each_size = pw / (count * (cc_raw or 1))
            each_unit = pu
    else:
        case_count = 1
        if pw and pu and pu not in units.CASES:
            each_size = pw / count
            each_unit = pu
            if pu in units.COUNT and pu != pack_unit:
                # older '1 case of 6 #10 can': the count sits in Case Ct
                case_count, case_unit = _whole(each_size), pu
                each_size = each_unit = None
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
        "case_count": case_count,
        "case_unit": case_unit,
        "each_size": each_size,
        "each_unit": each_unit,
        "price": item.get("price"),
        "purchase_weight": pw,
        "weight_unit": pu,
        "pack_count": item.get("pack_count"),
        "pack_size": item.get("pack_size"),
    }


def _whole(v):
    """6.0 -> 6 for the boxes; 0.5 stays 0.5."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    return int(f) if f == int(f) else f


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(a) - float(b)) <= max(1e-6, abs(float(b)) * 1e-9)
    except (TypeError, ValueError):
        return a == b


def _same_bought(prev, count, pack_unit, each_size, each_unit, price,
                 case_count=None, case_unit=None):
    """True when the row still shows what was opened, so the stored total is kept."""
    same = (_close(prev["count"], count)
            and (units.normalize(pack_unit) or "") == (units.normalize(prev["pack_unit"]) or "")
            and _close(prev["each_size"], each_size)
            and (each_size is None and prev["each_size"] is None
                 or (units.normalize(each_unit) or "") == (units.normalize(prev["each_unit"]) or ""))
            and _close(prev["price"], price if price is not None else prev["price"]))
    if same and case_count is not None:
        same = (_close(float(prev.get("case_count") or 1), float(case_count))
                and (units.normalize(case_unit) or "")
                == (units.normalize(prev.get("case_unit")) or ""))
    return same


def _num(v):
    """A typed number, commas allowed (2,890 -> 2890). None when blank or not a number."""
    if v in ("", None):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    import re
    text = str(v).strip().replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def store_bought_as(count, pack_unit, each_size, each_unit, price, original=None,
                    case_count=None, case_unit=None):
    """The columns written to the file from the Bought As row.

    purchase_weight = Purchased Pack x Case Ct x Unit Size (the TOTAL the price buys), so
    costing (price / purchase_weight) stays correct and older files keep the same unit
    cost. With no Unit Size, a counted Case Ct is the total: 4 blk x 160 slc = 640 slc;
    1 cs x 15 dz = 15 dz (180 ea).

    case_count=None is the older two-tier call (no Case Ct column is written). From the
    0.3.14 Edit Item window Case Ct is always passed ("1" when the pack holds one).

    If original is given and the row still represents the same purchase, the original
    pack_count / pack_size / case_count / case_unit / purchase_weight / weight_unit are
    kept bit-for-bit.
    """
    tiered = case_count is not None or bool(case_unit)
    raw_count = count
    try:
        count = _num(count) if count not in ("", None) else 1.0
        if count is None:
            raise ValueError
    except (TypeError, ValueError):
        count = raw_count
        # Leave the typed text so Save can say "Purchased pack must be a number".
        return {
            "pack_count": count, "pack_size": pack_unit,
            "purchase_weight": each_size, "weight_unit": each_unit, "price": price,
            "case_count": case_count, "case_unit": case_unit,
        }
    if count <= 0:
        count = 1.0
    pack_unit = units.normalize(pack_unit) if pack_unit else None
    each_unit = None if units.blank_unit(each_unit) else units.normalize(each_unit)
    case_unit = None if units.blank_unit(case_unit) else units.normalize(case_unit)
    each_size = _num(each_size)
    if each_size is not None and each_size <= 0:
        each_size = None
    cc = None
    if tiered:
        cc = _num(case_count)
        if case_count not in ("", None) and cc is None:
            # typed but not a number: let Save explain it
            return {"pack_count": count, "pack_size": pack_unit, "case_count": case_count,
                    "case_unit": case_unit, "purchase_weight": None, "weight_unit": None,
                    "price": price}
        if cc is None or cc <= 0:
            cc = 1.0 if cc is None else cc
    pack_count = count
    pack_size = pack_unit
    purchase_weight = weight_unit = None
    if each_size and each_unit:
        purchase_weight = count * (cc or 1.0) * each_size
        weight_unit = each_unit
    elif tiered and case_unit and cc and case_unit in units.COUNT:
        purchase_weight = count * cc
        weight_unit = case_unit

    if original:
        prev = bought_as_from_item(original)
        if _same_bought(prev, count, pack_unit, each_size, each_unit, price,
                        cc if tiered else None, case_unit if tiered else None):
            return {
                "pack_count": original.get("pack_count") if original.get("pack_count") else pack_count,
                "pack_size": original.get("pack_size") or pack_size,
                "case_count": original.get("case_count"),
                "case_unit": original.get("case_unit"),
                "purchase_weight": original.get("purchase_weight"),
                "weight_unit": original.get("weight_unit"),
                "price": original.get("price") if price is None else price,
            }

    out = {
        "pack_count": pack_count,
        "pack_size": pack_size,
        "purchase_weight": purchase_weight,
        "weight_unit": weight_unit,
        "price": price,
    }
    if tiered:
        out["case_count"], out["case_unit"] = cc, case_unit
    return out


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


_US_PAIR = {"weight": ("lb", "oz", 453.59237, 28.349523125),
            "volume": ("gal", "fl oz", 3785.411784, 29.5735295625)}
_US_UNITS = {"oz", "lb", "fl oz", "qt", "gal", "pt", "cup", "tbsp", "tsp"}


def us_unit_pair(cost_per_base, dim, cur):
    """'$0.77/lb ($0.0482/oz)' or '$45.42/gal ($0.3549/fl oz)'."""
    if cost_per_base is None or dim not in _US_PAIR:
        return ""
    big_u, small_u, big_k, small_k = _US_PAIR[dim]
    return (f"{rules.format_money(cost_per_base * big_k, cur)}/{big_u} "
            f"({rules.format_money(cost_per_base * small_k, cur, small=True)}/{small_u})")


def _count_parts(per_each, inner, cur, skip=()):
    """'$3.00/dz · $0.25/ea' for a dozen; '$0.04/slc' for slices."""
    out = []
    if inner and inner not in skip and inner in units.COUNT:
        out.append(f"{rules.format_money(per_each * units.COUNT[inner], cur, small=True)}"
                   f"/{inner}")
    if inner and units.COUNT.get(inner, 1) != 1 and "ea" not in skip:
        out.append(f"{rules.format_money(per_each, cur, small=True)}/ea")
    return out


def cost_breakdown(item, cur="$", system="Metric"):
    """0.3.14 live preview: [AP line, EP line or ''].

    0.3.15: only the Settings display system's units are shown (system "Metric" or "U.S.").
    Metric: 'Total: 17,340 g · $29.50/cs · $4.92/cn · $1.70/kg ($0.0017/g)'; U.S. swaps the
    last part for '$0.77/lb ($0.0482/oz)' (volumes: L / mL or gal / fl oz). The Total amount
    is shown as typed. EP (only when Yield % is under 100 or a drained weight is typed):
    'EP (drained 1,750 g per cn): $2.81/kg ($0.0028/g)' in the same system."""
    bought = bought_as_from_item(item)
    price = bought["price"]
    if price is None:
        return ["", ""]
    count = bought["count"] or 1
    parts = []
    pw, wu = item.get("purchase_weight"), units.normalize(item.get("weight_unit"))
    if pw and wu:
        total_amt, total_u = pw, wu
    elif bought["each_size"] and bought["each_unit"]:
        total_amt, total_u = count * bought["each_size"], bought["each_unit"]
    else:
        total_amt = total_u = None
    if total_amt and total_u:
        txt = f"Total: {pretty_amount(total_amt, total_u)}"
        if units.COUNT.get(total_u, 1) != 1:
            txt += f" ({_fmt_qty(total_amt * units.COUNT[total_u])} ea)"
        parts.append(txt)
    pack_u = bought["pack_unit"] or "ea"
    shown = {pack_u}
    parts.append(f"{rules.format_money(price / count, cur)}/{pack_u}")
    cc, cu = bought.get("case_count") or 1, bought.get("case_unit")
    if cu and cu not in shown:
        parts.append(f"{rules.format_money(price / count / cc, cur, small=True)}/{cu}")
        shown.add(cu)
    ep_line = ""
    try:
        dim = units.dimension(total_u) if total_amt and total_u else None
    except units.UnitError:
        dim = None
    if dim in ("weight", "volume"):
        _d, base = units.to_base(total_amt, total_u)
        if base:
            ap = price / base
            us = system == "U.S."   # 0.3.15: only the Settings system's units are shown
            parts.append(us_unit_pair(ap, dim, cur) if us else per_unit_pair(ap, dim, cur))
            y = (item.get("yield_pct") or 100.0) / 100.0
            ratio = costing.drained_ratio(item) if dim == "weight" else None
            if (y and y < 1.0) or ratio:
                ep = ap / (ratio or 1.0) / (y or 1.0)
                why = []
                if ratio:
                    d, du = item.get("drained_weight"), item.get("drained_weight_unit")
                    one = cu or ("cn" if pack_u in units.CASES else pack_u)
                    why.append(f"drained {_fmt_qty(d)} {du} per {one}")
                if y and y < 1.0:
                    why.append(f"Yield {_fmt_qty(y * 100)}%")
                ep_line = (f"EP ({', '.join(why)}): "
                           + (us_unit_pair(ep, dim, cur) if us else per_unit_pair(ep, dim, cur)))
    elif dim == "count":
        _d, base = units.to_base(total_amt, total_u)
        if base:
            per_each = price / base
            parts += _count_parts(per_each, total_u, cur, skip=shown)
            y = (item.get("yield_pct") or 100.0) / 100.0
            if y and y < 1.0:
                ep_line = (f"EP (Yield {_fmt_qty(y * 100)}%): "
                           + " · ".join(_count_parts(per_each / y, total_u, cur)
                                        or [f"{rules.format_money(per_each / y, cur, small=True)}/ea"]))
    return [" · ".join(p for p in parts if p), ep_line]


def live_cost_text(item, cur="$", system="Metric"):
    """The live preview under Bought As: the AP line, and the EP line under it when Yield %
    is under 100 or a drained weight is typed. '' when there is not enough typed yet."""
    ap, ep = cost_breakdown(item, cur, system)
    return ap + ("\n" + ep if ep else "")


def small_unit_cost(db, item):
    """0.3.14 Inventory 'Unit Cost': the EP cost of the smallest everyday unit, as
    (cost, unit): per g or mL (per oz or fl oz when the item is bought in US units), per ea
    for a dozen, per slc / btl / cn for counted containers. Yield % and drained weight are
    in it. None when it can't be worked out."""
    try:
        dim, per = costing.item_cost_per_base(db, item)
    except (costing.CostError, units.UnitError, ZeroDivisionError, TypeError):
        return None
    wu = units.normalize(item.get("weight_unit")) if item.get("purchase_weight") else None
    if rules.is_house_made(item.get("area")):
        wu = item.get("cost_basis")
    us = wu in _US_UNITS
    if dim == "weight":
        return (per * units.GRAMS["oz"], "oz") if us else (per, "g")
    if dim == "volume":
        return (per * units.MILLILITERS["fl oz"], "fl oz") if us else (per, "mL")
    if dim == "count":
        inner = wu if wu in units.COUNT else units.normalize(item.get("unit"))
        if inner not in units.COUNT or units.COUNT[inner] != 1:
            inner = "ea"
        return per * units.COUNT[inner], inner
    if dim == "case":
        return per, "cs"
    return None


def small_unit_text(db, item, cur="$"):
    """'$0.0017/g', '$0.25/ea', '$1.46/btl', or '' (see small_unit_cost)."""
    got = small_unit_cost(db, item)
    if not got:
        return ""
    v, u = got
    return rules.unit_cost_text(v, u, cur)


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
    if u == "cs":
        return f"{units.fmt(amt)} {rules.unit_label(amt, 'cs')}"
    return f"{units.fmt(amt)} {u}"


def item_stock_value(db, item):
    """On-hand value at what you paid (purchased) or at the recipe/typed cost
    (House-Made). None when the item cannot be valued (no price, no amount, or
    the on-hand unit cannot be converted). Never raises. 0.3.14: On Hand counted in a
    Bought As tier unit (2 bg of 3 kg, 5 cn of a 6-cn case) is valued from the row."""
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
        od, one = costing.unit_base(item, unit, ep=False)
        obase = on * one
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
