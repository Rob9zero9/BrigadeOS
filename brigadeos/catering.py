# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.17: Catering event costing (Event | Cost Card | Checklist). Math only, no screens.

The method: add up each dish's cost per portion BEFORE Q (recipe Food Total / portions),
times how much each guest gets, plus fixed items (2 sheet cakes) spread over the headcount.
Apply the event Q% once, divide by the target food cost %, and ALWAYS round the price per person
UP to the step ($0.50, or 1000 for won). Charges, tax and the deposit come after. The prep
buffer changes how much to make, never what the customer pays."""
import copy
import math
from decimal import ROUND_CEILING, Decimal

from . import costing, menu, nutrition, rules, units

LINE_TYPES = ("recipe", "item", "manual")
TYPE_LABELS = {"recipe": "Recipe", "item": "Inventory", "manual": "Manual"}
MODE_LABELS = {"per_guest": "Per guest", "fixed": "Fixed qty"}
BILLING_LABELS = {"included": "Included", "separate": "Charged separately"}
SERVICE_STYLES = ("Buffet", "Plated", "Reception")
CHARGE_MODES = {"flat": "Flat Amount", "pct": "% of Subtotal"}
DEFAULT_CHARGES = ("Labor", "Delivery / fuel", "Rentals")

EVENT_FIELDS = ("customer", "event_name", "date", "address", "final_count_due", "dietary",
                "bar_times", "service_style", "client_budget", "deposit", "over_under_pct",
                "client_provides")
# When an event is reused from a template, these belong to the old customer and start blank.
CUSTOMER_FIELDS = ("customer", "date", "address", "final_count_due", "deposit",
                   "client_budget")


def default_step(cur):
    """Round-up step for the price per person: $0.50, or ₩1,000 for whole won."""
    return 1000.0 if cur in rules.WHOLE_CURRENCIES else 0.5


def new_event(cur=None):
    return {
        "customer": "", "event_name": "", "date": "", "address": "", "final_count_due": "",
        "dietary": "", "bar_times": "", "service_style": "", "client_budget": "",
        "deposit": 0.0, "over_under_pct": None, "client_provides": "",
        "headcount": 0, "q_pct": 8.0, "fc_pct": 32.0, "buffer_pct": 0.0,
        "step": default_step(cur), "tax_pct": 0.0, "show_item_prices": False,
        "lines": [],
        "charges": [new_charge(n) for n in DEFAULT_CHARGES],
    }


def new_line(kind="manual", ref_id=None, name="", cost=None, unit=None, mode="per_guest",
             qty=1.0, billing="included", price=None):
    if kind not in LINE_TYPES:
        raise ValueError("A line is a Recipe, an Inventory item or a Manual line.")
    return {"type": kind, "ref_id": ref_id, "name": name, "cost": cost, "unit": unit,
            "mode": mode, "qty": qty, "billing": billing, "price": price}


def new_charge(name, mode="flat", amount=0.0, markup_pct=0.0):
    return {"name": name, "mode": mode, "amount": amount, "markup_pct": markup_pct}


def from_template(data):
    """A fresh event from a template: same menu, numbers and charges; customer fields blank."""
    ev = copy.deepcopy(data)
    blank = new_event()
    for k in CUSTOMER_FIELDS:
        ev[k] = blank[k]
    return ev


def round_up(value, step):
    """Always UP to the next step. 14.5733 -> 15.00 (step 0.50); 3230 -> 4000 (step 1000).
    A value already on a step stays (15.00 stays 15.00)."""
    if value is None:
        return None
    if not step or step <= 0:
        return value
    d = (Decimal(repr(float(value))) / Decimal(repr(float(step)))).quantize(Decimal("1e-9"))
    return float(d.to_integral_value(rounding=ROUND_CEILING) * Decimal(repr(float(step))))


def ceil_count(x):
    """Whole portions to make, always up (63.63 -> 64). round(…, 6) keeps 64.0000001 at 64."""
    return int(math.ceil(round(x, 6)))


# ---- what one line costs (before Q) -------------------------------------------------------
def recipe_portion_cost_pre_q(db, recipe_id):
    """Recipe Food Total / portions. This is BEFORE the recipe's own Q-factor, so the event Q
    is the only Q added (no double Q). Returns (cost, portions)."""
    r = db.get_recipe(recipe_id)
    if not r:
        raise LookupError("This recipe was deleted.")
    portions = r.get("portions") or 0
    if portions <= 0:
        raise LookupError(f"{r['name']} has no portions set.")
    return costing.food_total(db, recipe_id) / portions, portions


def line_info(db, line):
    """Name, cost each (before Q), yield portions (recipes), unit and any problem."""
    kind = line.get("type")
    out = {"name": line.get("name") or "", "cost": None, "portions": None,
           "unit": line.get("unit") or "", "error": ""}
    try:
        if kind == "recipe":
            r = db.get_recipe(line.get("ref_id")) if line.get("ref_id") else None
            if r:
                out["name"] = r["name"]
                out["unit"] = r.get("serving_unit") or "portion"
            out["cost"], out["portions"] = recipe_portion_cost_pre_q(db, line.get("ref_id"))
        elif kind == "item":
            it = db.get_item(line.get("ref_id")) if line.get("ref_id") else None
            if not it:
                raise LookupError("This inventory item was deleted.")
            out["name"] = it["description"]
            unit = line.get("unit") or it.get("unit")
            out["unit"] = unit
            c = menu.item_qty_cost(db, it, 1, unit)
            if c is None:
                raise LookupError(f"{it['description']} has no cost per {unit} yet.")
            out["cost"] = c
        else:
            if line.get("cost") is None:
                raise LookupError("Type a cost each.")
            out["cost"] = float(line["cost"])
            out["unit"] = line.get("unit") or "ea"
    except (LookupError, costing.CostError, units.UnitError, TypeError, ValueError,
            ZeroDivisionError) as e:
        out["error"] = str(e) or "Could not cost this line."
    return out


def suggested_price(cost, q_pct, fc_pct, step):
    """Charged separately: cost x (1 + Q) / food cost %, rounded UP. Pepsi 0.43 -> 1.50."""
    if cost is None or not fc_pct:
        return None
    return round_up(cost * (1 + q_pct / 100.0) / (fc_pct / 100.0), step)


def charge_amount(charge, base):
    """A flat amount, or a % of the subtotal before % lines; then the line's own markup %
    (a $300 DJ + 10% = $330)."""
    amt = float(charge.get("amount") or 0)
    if charge.get("mode") == "pct":
        amt = base * amt / 100.0
    return amt * (1 + float(charge.get("markup_pct") or 0) / 100.0)


def _num(v, default=0.0):
    try:
        return float(v) if v not in (None, "") else default
    except (TypeError, ValueError):
        return default


def compute(db, ev):
    """Everything the Cost Card, Totals box, prep list and quote show."""
    hc = int(_num(ev.get("headcount"), 0))
    q = _num(ev.get("q_pct"), 0)
    fc = _num(ev.get("fc_pct"), 0)
    buf = _num(ev.get("buffer_pct"), 0)
    step = _num(ev.get("step"), 0)
    rows, problems = [], []
    per_guest = 0.0
    for i, ln in enumerate(ev.get("lines") or []):
        info = line_info(db, ln)
        qty = _num(ln.get("qty"), 0)
        cost = info["cost"]
        mode = ln.get("mode") or "per_guest"
        row = {"index": i, "line": ln, "name": info["name"], "type": ln.get("type"),
               "mode": mode, "qty": qty, "cost": cost, "unit": info["unit"],
               "billing": ln.get("billing") or "included", "error": info["error"],
               "per_guest_cost": None, "suggested": None, "price": None, "waived": False,
               "make": None, "batches": None, "yield_portions": info["portions"]}
        if info["error"]:
            problems.append(f"{info['name'] or 'A line'}: {info['error']}")
        if mode == "per_guest":
            row["make"] = ceil_count(hc * qty * (1 + buf / 100.0)) if hc else 0
        else:
            row["make"] = ceil_count(qty)          # a fixed count (2 cakes): no buffer
        if info["portions"]:
            row["batches"] = row["make"] / info["portions"]
        if cost is not None:
            if row["billing"] == "included":
                if mode == "per_guest":
                    row["per_guest_cost"] = cost * qty
                else:
                    row["per_guest_cost"] = (cost * qty / hc) if hc else 0.0
                per_guest += row["per_guest_cost"]
            else:
                row["suggested"] = suggested_price(cost, q, fc, step)
        if row["billing"] == "separate":
            p = ln.get("price")
            row["price"] = float(p) if p not in (None, "") else row["suggested"]
            row["waived"] = row["price"] is not None and row["price"] == 0
        rows.append(row)
    after_q = per_guest * (1 + q / 100.0)
    raw_price = after_q / (fc / 100.0) if fc else 0.0
    price_pp = round_up(raw_price, step) if per_guest else 0.0
    multiplier = (price_pp / per_guest) if per_guest else None
    food_total = price_pp * hc
    flat = [c for c in ev.get("charges") or [] if c.get("mode") != "pct"]
    base = food_total + sum(charge_amount(c, 0) for c in flat)
    charge_rows = []
    for c in ev.get("charges") or []:
        charge_rows.append({"charge": c, "name": c.get("name") or "",
                            "total": charge_amount(c, base)})
    charges = sum(c["total"] for c in charge_rows)
    subtotal = food_total + charges
    tax_pct = _num(ev.get("tax_pct"), 0)
    tax = round(subtotal * tax_pct / 100.0 + 1e-9, 2)
    total = subtotal + tax
    deposit = _num(ev.get("deposit"), 0)
    return {
        "headcount": hc, "q_pct": q, "fc_pct": fc, "buffer_pct": buf, "step": step,
        "rows": rows, "problems": problems,
        "cost_pp": per_guest, "after_q": after_q, "raw_price": raw_price,
        "price_pp": price_pp, "multiplier": multiplier, "food_total": food_total,
        "charge_rows": charge_rows, "charges": charges, "subtotal": subtotal,
        "tax_pct": tax_pct, "tax": tax, "total": total, "deposit": deposit,
        "balance": total - deposit,
    }


def item_price_pp(row, calc):
    """Quote option 'Show per-item prices': what one Included dish adds per person after Q
    and food cost % (not rounded). Never a cost."""
    if row.get("per_guest_cost") is None or not calc["fc_pct"]:
        return None
    return row["per_guest_cost"] * (1 + calc["q_pct"] / 100.0) / (calc["fc_pct"] / 100.0)


def over_under_text(pct):
    if pct in (None, ""):
        return ""
    p = units.fmt(float(pct)) if hasattr(units, "fmt") else str(pct)
    return (f"Over/under range: ±{p}%. The final bill may move up or down by up to {p}% "
            "for small changes in count or menu without a new approval.")


# ---- 0.3.27: Client Menu sheet (standing takeaway catering menu) --------------------------
def new_client_menu_data():
    return {"menus": []}


def new_client_menu_section(name="Menu 1"):
    return {
        "name": (name or "").strip() or "Menu 1",
        "price": None,
        "price_source": "typed",
        "template_id": None,
        "template_name": "",
        "dishes": [],
    }


def new_client_menu_dish(recipe_id=None, text=""):
    return {
        "recipe_id": recipe_id,
        "text": (text or "").strip(),
    }


def template_price_pp(db, template_id):
    """Price per person computed from a saved catering template, or None if missing."""
    if not template_id:
        return None
    row = db.get_event(template_id)
    if not row:
        return None
    calc = compute(db, row.get("data") or {})
    return calc.get("price_pp")


def client_menu_dish_nutrition(db, dish):
    """Per-serving macros for one dish on the Client Menu sheet.

    Editor rule: complete dishes show plain numbers; incomplete dishes flag each value
    with '*' (or '—*' when no ingredients are linked yet) so the operator can finish
    linking ingredients in Inventory before printing.

    Client printout rule (locked): clients only get a finished product. If a dish's
    nutrition is incomplete or unlinked, print_cells are all blank — no asterisks and
    no partial numbers.
    """
    blank5 = ("", "", "", "", "")
    rid = (dish or {}).get("recipe_id")
    if not rid:
        return {
            "complete": False,
            "incomplete": False,
            "has_any": False,
            "per_portion": None,
            "missing_items": [],
            "editor_cells": blank5,
            "print_cells": blank5,
        }
    nutr = nutrition.recipe_nutrition(db, rid)
    if not nutr:
        return {
            "complete": False,
            "incomplete": False,
            "has_any": False,
            "per_portion": None,
            "missing_items": [],
            "editor_cells": blank5,
            "print_cells": blank5,
        }

    complete = bool(nutr["complete"] and nutr["per_portion"])
    incomplete = bool(nutr["incomplete"])
    has_any = bool(nutr["has_any"] and nutr["per_portion"])
    p = nutr["per_portion"] or {}

    if complete:
        ed = (
            nutrition.fmt_kcal(p.get("kcal")),
            nutrition.fmt_macro(p.get("protein")),
            nutrition.fmt_macro(p.get("fat")),
            nutrition.fmt_macro(p.get("carbs")),
            nutrition.fmt_sodium(p.get("sodium")),
        )
        pr = (
            f"{ed[0]} kcal" if ed[0] != "" else "",
            f"{ed[1]} g" if ed[1] != "" else "",
            f"{ed[2]} g" if ed[2] != "" else "",
            f"{ed[3]} g" if ed[3] != "" else "",
            f"{ed[4]} mg" if ed[4] != "" else "",
        )
        return {
            "complete": True,
            "incomplete": False,
            "has_any": True,
            "per_portion": p,
            "missing_items": [],
            "editor_cells": ed,
            "print_cells": pr,
        }

    # Not complete -> client printout is ALWAYS blank (no asterisks, no partial numbers).
    if incomplete:
        if has_any:
            raw = (
                nutrition.fmt_kcal(p.get("kcal")),
                nutrition.fmt_macro(p.get("protein")),
                nutrition.fmt_macro(p.get("fat")),
                nutrition.fmt_macro(p.get("carbs")),
                nutrition.fmt_sodium(p.get("sodium")),
            )
            ed = tuple(f"{v}*" if v != "" else "—*" for v in raw)
        else:
            ed = ("—*", "—*", "—*", "—*", "—*")
    else:
        ed = blank5

    return {
        "complete": False,
        "incomplete": incomplete,
        "has_any": has_any,
        "per_portion": p if has_any else None,
        "missing_items": list(nutr.get("missing_items") or []),
        "editor_cells": ed,
        "print_cells": blank5,
    }
