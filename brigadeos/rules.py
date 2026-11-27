# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Fixed lists and the plain business rules from spec v0.3 (no GUI code here)."""

# Storage areas, in the order the spec fixes (section 5).
AREAS = ["Dry", "Cold", "Freezer", "House-Made", "Bar", "Chemical"]
HOUSE_MADE = "House-Made"

# Units, in the order the spec lists them (section 5, Units).
WEIGHT_UNITS = ["kg", "g", "lb", "oz"]
VOLUME_UNITS = ["L", "ml", "gal", "qt", "fl oz"]
COUNT_UNITS = ["each", "case", "dozen"]
UNITS = WEIGHT_UNITS + VOLUME_UNITS + COUNT_UNITS
# Units allowed on a recipe line. "can" is one pack unit, the same as "each".
LINE_UNITS = UNITS + ["can"]

# House-Made items are costed per liter or per kilogram.
COST_BASES = ["L", "kg"]

CURRENCIES = ["$", "£", "€"]

# Home menu: (label, built yet?)
MENU = [
    ("Inventory", True),
    ("Cost Cards", True),
    ("Recipe Manager", True),
    ("Inventory Count", True),
    ("Order Sheet", True),
    ("Settings & Backup", True),
    ("How to use BrigadeOS", True),
]


def unit_label(qty, unit):
    """'case' becomes 'cases' for anything but exactly 1. Other units are written as they are."""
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


def case_size_in_item_unit(item):
    """The vendor's case size expressed in the item's own unit (40 lb case on an item
    counted in lb -> 40; 20 kg case on an item counted in lb -> 44.09). None if no case
    size is set."""
    from . import units
    amt, cu = item.get("vendor_case_amount"), item.get("vendor_case_unit")
    if not amt or not cu or is_house_made(item["area"]):
        return None
    return units.convert(amt, cu, item["unit"], item.get("pack_count"))


def order_plan(item):
    """What to order for one item, or None when there is nothing to order.

    No case size set: shortfall (par - on hand) rounded up to a whole unit.
    Case size set ("Vendor sells by"): shortfall rounded up to WHOLE CASES, because the
    vendor will not break a case. Returns a dict:
      qty        number to order (cases when a case size is set, else whole units)
      unit       what qty is counted in ("case" or the item's unit)
      by_case    True when rounded to cases
      case_text  '40 lb' (the case size, as the vendor sells it) or None
      text       '1 case (40 lb)', '2 cases (40 lb each)' or '3 gal'
      shortfall  raw par - on hand in the item's unit
    """
    import math
    from . import units
    short = order_quantity(item)
    if short is None or short <= 0:
        return None
    size = case_size_in_item_unit(item)
    if size:
        cases = max(int(math.ceil(short / size - 1e-9)), 0)
        if cases == 0:
            return None
        case_text = f"{units.fmt(item['vendor_case_amount'])} {item['vendor_case_unit']}"
        text = (f"{cases} case ({case_text})" if cases == 1
                else f"{cases} cases ({case_text} each)")
        return {"qty": cases, "unit": "case", "by_case": True, "case_text": case_text,
                "text": text, "shortfall": short}
    qty = order_quantity_whole(item)
    if not qty:
        return None
    return {"qty": qty, "unit": item["unit"], "by_case": False, "case_text": None,
            "text": f"{qty} {unit_label(qty, item['unit'])}", "shortfall": short}
