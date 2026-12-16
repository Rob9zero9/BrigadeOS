# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.21: Daily Pull Sheet (Inventory > Tools > Daily Pull Sheet...).

A daily record of what was pulled from storage, typed back in from the printed sheet. It
is a LOG ONLY: it never changes Inventory on hand, the Order Sheet, Inventory Count, any
cost or any recipe. It is for storeroom items; directs (produce, dairy, eggs, fresh fish)
are costed off the invoice and stay off the sheet. The printed sheet has no prices.

Each line: Shift, Station, Location, Item, Unit (the item's base unit or a case, so a
partial case is fine), Qty Pulled, Qty Returned, Transfer (house-made, kept out of food
cost so nothing counts twice), Staff Meal (an optional mark) and Initials. Net = Qty Pulled
- Qty Returned (shown in the app only).

Planned P&L check (not built; shown as a note only): expected ending = beginning +
purchases - net pulls; variance = actual count - expected. The kitchen sets its own
variance target. It never replaces the count.
"""
import datetime

from . import rules, units

SHEET_LINES = 24                       # lines on the printed sheet
SHIFTS = ["AM", "PM"]
SHIFT_FILTERS = ["All"] + SHIFTS
STATIONS = ["Line", "Grill", "Saute", "Fry", "Garde Manger", "Pastry", "Banquet", "Prep"]
# Storeroom areas. Chemical is not food, so it is never on the sheet.
STORE_AREAS = [a for a in rules.AREAS if a != "Chemical"]
CASE_UNIT = "cs"
PREFILL_KEY = "pull_prefill"           # settings key: the chef's pre-filled item ids (JSON)

PLAN_NOTE = ("Expected ending = beginning + purchases - net pulls.   Variance = actual "
             "count - expected.   The variance target is set by each kitchen.   This is a "
             "check only and never replaces the count.")


def parse_day(text):
    """'2026-12-17' -> date. Raises a plain ValueError."""
    try:
        return datetime.date.fromisoformat(str(text).strip())
    except (TypeError, ValueError):
        raise ValueError("Type the date like 2026-12-17 (year-month-day).")


def day_text(day):
    if isinstance(day, datetime.date):
        return day.isoformat()
    return parse_day(day).isoformat()


def store_items(db):
    """Items that can go on the sheet: every storage area except Chemical, A to Z."""
    return [i for i in db.list_items() if i["area"] in STORE_AREAS]


def unit_choices(item):
    """The Unit picker for one line: the item's own (base) unit, or a case."""
    if not item:
        return list(units.MASTER_UNITS)
    base = item.get("unit") or ""
    out = [base] if base else []
    if CASE_UNIT not in out:
        out.append(CASE_UNIT)
    return out


def net(line):
    """Qty Pulled - Qty Returned (a blank counts as 0). None when both are blank."""
    p, r = line.get("qty_pulled"), line.get("qty_returned")
    if p is None and r is None:
        return None
    return (p or 0.0) - (r or 0.0)


def fmt_qty(v):
    return "" if v is None else units.fmt(v)


def shift_matches(line, shift_filter):
    return shift_filter in (None, "", "All") or line.get("shift") == shift_filter


def used_text(n_used):
    if n_used <= SHEET_LINES:
        return f"{n_used} of {SHEET_LINES} lines used"
    return f"{n_used} lines used (the printed sheet has {SHEET_LINES})"
