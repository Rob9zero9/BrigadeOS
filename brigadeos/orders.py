# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Order Sheet and Inventory Count data (spec sections 9 and 10). No GUI here."""
from . import rules

NO_VENDOR = "No vendor entered"


def order_lines(db):
    """Purchased items with a par set and on hand below it, grouped by vendor.

    Returns [(vendor_name, [line, ...]), ...]. Vendors A-Z (ignoring case); items with
    no vendor go last under 'No vendor entered'. Lines are A-Z by description.
    Each line: description, unit, par, on_hand, qty (whole units, or whole cases when the
    item has a "Vendor sells by" case size) and qty_text ('1 case (40 lb)').
    House-Made items, items with no par, and items at or above par are left out."""
    groups = {}
    for item in db.list_items():
        if rules.is_house_made(item["area"]) or not rules.needs_order(item):
            continue
        plan = rules.order_plan(item)
        if not plan:
            continue
        vendor = (item.get("vendor") or "").strip() or None
        key = vendor.casefold() if vendor else None
        g = groups.setdefault(key, [vendor, []])
        if vendor and vendor < g[0]:      # same vendor typed two ways: show one spelling
            g[0] = vendor                 # (the one that sorts first, so it never flips)
        g[1].append({
            "id": item["id"], "description": item["description"], "unit": item["unit"],
            "par": item["par"], "on_hand": item["on_hand"], "qty": plan["qty"],
            "order_unit": plan["unit"], "by_case": plan["by_case"],
            "qty_text": plan["text"], "area": item["area"]})
    named = sorted((g for k, g in groups.items() if k is not None),
                   key=lambda g: g[0].casefold())
    out = [(v, sorted(lines, key=lambda l: (l["description"].casefold(), l["id"])))
           for v, lines in named]
    if None in groups:
        out.append((NO_VENDOR, sorted(groups[None][1],
                                      key=lambda l: (l["description"].casefold(), l["id"]))))
    return out


def count_sheet(db):
    """Items by storage area in spec order. Each row carries its low flag and order qty."""
    areas = []
    for area in rules.AREAS:
        rows = []
        for item in db.list_items(area):
            rows.append({
                "id": item["id"], "description": item["description"], "unit": item["unit"],
                "par": None if rules.is_house_made(area) else item["par"],
                "on_hand": item["on_hand"], "low": rules.is_low(item),
                "order_qty": (rules.order_plan(item) or {}).get("qty"),
                "order_text": (rules.order_plan(item) or {}).get("text"),
                "vendor": item.get("vendor"),
                "allergen": bool(item.get("allergen"))})
        areas.append((area, rows))
    return areas
