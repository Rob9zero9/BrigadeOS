# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.19 Portion Calculator math (no screen code here, so it is easy to test).

The question: "I have this many guests. How much do I make?" Three ways to portion:

* Each:            1 guest = 1 piece (cordon bleu, Salisbury steak, burgers).
                   batches = guests / portions one batch makes.
* Pan cuts:        cut a hotel pan into pieces. pans = guests / cuts per pan, rounded up.
                   Cuts per pan are editable defaults (full 24, half 12, third 8), not from
                   the book; any other pan starts blank and the cook types the cuts.
* Scoop or weight: portions per pan = net food in one pan / served weight, rounded DOWN
                   (part of a portion cannot be served); pans = guests / that, rounded UP.

Batches: when the served weight is known and the recipe's batch yield is a weight,
batches = guests x served weight / batch yield. Otherwise batches = guests / portions
per batch. Batches are not rounded: 2.5 batches means make the recipe x 2.5.

Cost is read live from the recipe's Cost Card (total after Q-factor for one batch):
food cost = batches x one batch's cost; per guest = food cost / guests. Nothing is saved;
the saved recipe never changes.

Not built (not confirmed yet): a cooked-yield factor, and grams auto-convert.
"""
import math
from pathlib import Path

from . import conversions, costing, units

EACH, PAN, SCOOP = "each", "pan", "scoop"
MODES = [EACH, PAN, SCOOP]
MODE_LABELS = {EACH: "Each  (1 guest = 1 piece)",
               PAN: "Pan cuts  (cut a hotel pan into pieces)",
               SCOOP: "Scoop or weight  (scoop, ladle, or weigh)"}
MODE_HINTS = {
    EACH: "A la carte items are easy: 1 guest = 1 piece. Good for cordon bleu, Salisbury "
          "steak, burgers, and anything served by the piece.",
    PAN: "Casseroles, lasagna, sheet cakes: anything you cut out of a pan.",
    SCOOP: "Mashed potatoes, mac and cheese, chili: anything scooped, ladled or weighed.",
}
# Editable defaults, NOT from the Book of Yields (the book has no cut counts).
DEFAULT_CUTS = {"Full": 24, "Half": 12, "Third": 8}
CUTS_NOTE = ("Editable default, not from the book. Defaults: full 24, half 12, third 8. "
             "Change it to match how you cut. For any other pan (long half, two-thirds, "
             "fourth, sixth, ninth), this box starts blank and you type the cuts.")


class PlanError(ValueError):
    """Something the cook still has to fill in. The message says what, in plain words."""


# ---- pans and scoops (read from the Conversion Quick Reference data) ---------------------
def hotel_pans(rows=None):
    rows = rows if rows is not None else conversions.load_pans()
    return [r for r in rows if r["section"] == "Hotel Pans"]


def scoops(rows=None):
    rows = rows if rows is not None else conversions.load_pans()
    return [r for r in rows if r["section"] == "Scoops"]


def pan_label(r):
    """'Full medium (12 x 20 x 4)'."""
    return f"{r['item']} ({r['size_in']})"


def scoop_label(r):
    """'#8 scoop = 4 fl oz'."""
    return f"{r['item']} scoop = {units.fmt(float(r['fl_oz']))} fl oz"


def pan_kind(r):
    """The pan's size word: 'Full', 'Half', 'Long half', 'Two-thirds', 'Third' ..."""
    name = r["item"].split(",")[0].split("(")[0].strip()
    for depth in (" shallow", " medium", " deep"):
        if name.endswith(depth):
            name = name[: -len(depth)]
    return name.strip()


def default_cuts(r):
    """24 / 12 / 8 for full, half and third pans; None (cook types it) for any other."""
    return DEFAULT_CUTS.get(pan_kind(r)) if r else None


def pan_words(r, n):
    """'5 half pans', '1 full pan'."""
    word = pan_kind(r).lower() if r else "hotel"
    return f"{units.fmt(n)} {word} pan" + ("" if n == 1 else "s")


# ---- the recipe side (live from Recipe Manager and the Cost Card) ------------------------
def recipe_facts(db, recipe_id):
    """What one batch makes and costs, read fresh every time (so AP price changes show)."""
    card = costing.cost_card(db, recipe_id)
    amt, unit, _src = costing.effective_yield(db, recipe_id)
    r = card["recipe"]
    return {"id": recipe_id, "name": r["name"], "portions": r["portions"] or 0,
            "yield_amount": amt, "yield_unit": unit, "batch_cost": card["total_after_q"],
            "cost_errors": list(card["errors"])}


def batch_hint(facts):
    """'One batch makes 15 lb (40 portions) (from Recipe Manager).'"""
    p = units.fmt(facts["portions"])
    if facts["yield_amount"] and facts["yield_unit"] and not units.blank_unit(facts["yield_unit"]):
        return (f"One batch makes {units.fmt(facts['yield_amount'])} {facts['yield_unit']} "
                f"({p} portions) (from Recipe Manager).")
    return f"One batch makes {p} portions (from Recipe Manager)."


# ---- reading what was typed ---------------------------------------------------------------
def number(text, what, whole=False):
    s = str(text if text is not None else "").replace(",", "").strip()
    if not s:
        raise PlanError(f"Type {what}.")
    try:
        v = float(s)
    except ValueError:
        raise PlanError(f"Check {what}: type a number, like 12.")
    if v <= 0:
        raise PlanError(f"Check {what}: it has to be more than 0.")
    if whole and v != int(v):
        raise PlanError(f"Check {what}: type a whole number, like 12.")
    return int(v) if whole else v


def optional_number(text, what):
    s = str(text if text is not None else "").strip()
    return number(s, what) if s else None


def _is_weight(unit):
    return unit in units.GRAMS


def money_text(v, cur):
    from . import rules
    return rules.format_money(v, cur)


# ---- the plan ---------------------------------------------------------------------------
def plan(facts, guests, mode, pan=None, cuts=None, served=None, served_unit="oz",
         net=None, net_unit="lb", scoop=None, cur="$"):
    """Work out the whole answer. guests, cuts, served and net are what the cook typed (text
    or numbers). Raises PlanError with a plain message when something is missing."""
    if facts is None:
        raise PlanError("Pick a recipe.")
    g = number(guests, "how many guests", whole=True)
    per_batch = facts["portions"] or 0
    out = {"guests": g, "mode": mode, "headline": [], "explain": [], "steps": [],
           "fit": None, "pans": None, "per_pan": None, "notes": []}
    steps = out["steps"]

    served_v = None
    if mode == SCOOP:
        served_v = number(served, "the weight of one served portion")
    elif mode == PAN:
        served_v = optional_number(served, "how much one piece weighs")

    # 1) pans (pan cuts / scoop modes)
    if mode == PAN:
        if pan is None:
            raise PlanError("Pick a pan.")
        c = number(cuts, "the cuts per pan", whole=True)
        pans = math.ceil(g / c)
        out["pans"], out["per_pan"] = pans, c
        out["headline"].append(f"You need {pan_words(pan, pans)}.")
        out["explain"].append(f"{g} guests / {c} cuts per {pan_kind(pan).lower()} pan = "
                              + (pan_words(pan, pans) if g % c == 0 else
                                 f"{units.fmt(g / c)}, rounded up to {pan_words(pan, pans)}")
                              + ".")
        lines = [f"{g} guests / {c} cuts per pan = {units.fmt(g / c)}."]
        if g % c:
            lines.append(f"Round up to {pan_words(pan, pans)}, because "
                         f"{pan_words(pan, pans - 1)} give only {(pans - 1) * c} pieces.")
        lines.append(f"{pans} pans x {c} = {pans * c} pieces, enough for {g} guests.")
        steps.append(("Pans.", lines))
    elif mode == SCOOP:
        if pan is None:
            raise PlanError("Pick a pan.")
        net_v = number(net, "the net food weight in one pan")
        if not (_is_weight(served_unit) and _is_weight(net_unit)):
            raise PlanError("Use a weight (oz, lb, g or kg) for both weights.")
        net_in_served = units.convert(net_v, net_unit, served_unit)
        raw = net_in_served / served_v
        per_pan = math.floor(raw + 1e-9)
        if per_pan < 1:
            raise PlanError("One pan holds less than one portion. Check the two weights.")
        pans = math.ceil(g / per_pan)
        out["pans"], out["per_pan"] = pans, per_pan
        kind = pan_kind(pan).lower()
        same = net_unit == served_unit
        conv = "" if same else f" = {units.fmt(net_in_served)} {served_unit}"
        out["headline"].append(f"Each {kind} pan gives {per_pan} portions.")
        out["headline"].append(f"You need {pan_words(pan, pans)}.")
        out["explain"].append(
            f"{units.fmt(net_v)} {net_unit} of food in a {kind} pan{conv}. "
            f"{units.fmt(net_in_served)} {served_unit} / {units.fmt(served_v)} {served_unit} = "
            f"{units.fmt(raw)}" + ("" if raw == per_pan else f", rounded down to {per_pan}")
            + " portions per pan.")
        out["explain"].append(f"{g} guests / {per_pan} portions per pan = {units.fmt(g / per_pan)}"
                              + ("" if g % per_pan == 0 else f", rounded up to {pans_text(pan, pans)}")
                              + ".")
        s1 = [f"Net food in one {kind} pan: {units.fmt(net_v)} {net_unit}{conv}.",
              f"{units.fmt(net_in_served)} {served_unit} / {units.fmt(served_v)} {served_unit} "
              f"per portion = {units.fmt(raw)}."
              + (f" Round down to {per_pan}, because part of a portion cannot be served."
                 if raw != per_pan else "")]
        steps.append(("Portions per pan.", s1))
        s2 = [f"{g} guests / {per_pan} portions per pan = {units.fmt(g / per_pan)}."]
        if g % per_pan:
            s2.append(f"Round up to {pan_words(pan, pans)}, because {pan_words(pan, pans - 1)} "
                      f"give only {(pans - 1) * per_pan} portions.")
        s2.append(f"{pans} pans x {per_pan} = {pans * per_pan} portions, enough for {g} guests.")
        steps.append(("Pans.", s2))

    # 2) batches
    by_weight = (served_v is not None and facts["yield_amount"] and _is_weight(facts["yield_unit"])
                 and _is_weight(served_unit))
    if by_weight:
        yu = facts["yield_unit"]
        ep = g * served_v
        ep_y = units.convert(ep, served_unit, yu)
        factor = ep_y / facts["yield_amount"]
        conv = "" if served_unit == yu else f" = {units.fmt(ep_y)} {yu}"
        steps.append(("Food on the plates (EP).",
                      [f"{g} guests x {units.fmt(served_v)} {served_unit} = "
                       f"{units.fmt(ep)} {served_unit}{conv}."]))
        steps.append(("Batches.",
                      [f"One batch makes {units.fmt(facts['yield_amount'])} {yu}. "
                       f"{units.fmt(ep_y)} {yu} / {units.fmt(facts['yield_amount'])} {yu} = "
                       f"{batches_text(factor)}."]))
        out["explain"].append(f"That is {units.fmt(ep_y)} {yu} of food on the plates. One batch "
                              f"makes {units.fmt(facts['yield_amount'])} {yu}, so you make "
                              f"{batches_text(factor)}.")
    else:
        if per_batch <= 0:
            raise PlanError("This recipe has no portions per batch yet. Set Portions on the "
                            "recipe first.")
        factor = g / per_batch
        if mode == EACH:
            out["headline"].append(f"You need {g} pieces.")
            out["explain"].append(f"{g} guests, 1 piece each. One batch makes "
                                  f"{units.fmt(per_batch)}, so you make {batches_text(factor)}.")
            steps.append(("Pieces.", [f"{g} guests x 1 piece each = {g} pieces."]))
        else:
            out["explain"].append(f"One batch makes {units.fmt(per_batch)} portions, so "
                                  f"{g} guests is {batches_text(factor)}.")
            if served_v is not None and not by_weight:
                out["notes"].append("The batch yield on this recipe is not a weight, so "
                                    "batches come from portions per batch.")
        steps.append(("Batches.", [f"One batch makes {units.fmt(per_batch)}. {g} / "
                                   f"{units.fmt(per_batch)} = {batches_text(factor)}."]))
    out["factor"] = factor
    out["headline"].append(f"Make {batches_text(factor)}.")

    # 3) will it fit (scoop mode): book nonspill quarts, checked by eye
    if mode == SCOOP:
        kind = pan_item_lower(pan)
        q = pan["nonspill_qt"]
        out["fit"] = (f"Will it fit? A {kind} pan holds {q} qt without spilling (Book of "
                      f"Yields 8e). If {units.fmt(number(net, 'the net food weight'))} "
                      f"{net_unit} of food piles above that line, use a deeper pan or split it.")
        steps.append(("Will it fit?",
                      [f"A {kind} pan holds {q} qt without spilling (Book of Yields 8e). "
                       "Pounds do not turn into quarts without knowing the food, so check the "
                       "filled pan by eye: if the food sits above the safe line, use a deeper "
                       "pan or split it."]))
    if mode == SCOOP and scoop is not None:
        out["notes"].append(f"Scoop: {scoop_label(scoop)}. Scoops measure volume, not weight; "
                            "weigh one served scoop to check the portion weight.")

    # 4) cost, live from the Cost Card
    bc = facts["batch_cost"] or 0.0
    total = factor * bc
    per = total / g
    out["total_cost"], out["per_guest"], out["batch_cost"] = total, per, bc
    out["cost_line"] = f"Food cost: {money_text(total, cur)} for {g} guests"
    out["per_guest_line"] = f"({money_text(per, cur)} per guest)"
    steps.append(("Food cost.",
                  [f"One batch costs {money_text(bc, cur)} (from the recipe's Cost Card). "
                   f"{batches_text(factor)} x {money_text(bc, cur)} = "
                   f"{money_text(total, cur)}.",
                   f"{money_text(total, cur)} / {g} guests = {money_text(per, cur)} per guest."]))
    if facts.get("cost_errors"):
        out["notes"].append("Some lines on the Cost Card have no cost yet, so the food cost "
                            "is low. Fix them on the Cost Card.")
    for i, (title, lines) in enumerate(steps, 1):
        steps[i - 1] = (f"Step {i}. {title}", lines)
    return out


def pan_item_lower(pan):
    """'half medium' for the sentence 'A half medium pan holds ...'."""
    return pan["item"].split("(")[0].replace(",", "").strip().lower()


def pans_text(pan, n):
    return pan_words(pan, n)


def batches_text(factor):
    """'3 batches', '1 batch', '2.5 batches'."""
    return f"{units.fmt(factor)} batch" + ("" if abs(factor - 1) < 1e-9 else "es")


def pdf_plan_lines(facts, result, mode, pan=None, scoop=None, day=None):
    """The PORTION PLAN block printed at the top of the scaled recipe PDF."""
    import datetime
    day = day or datetime.date.today()
    lines = [f"Made {day:%b} {day.day}, {day.year} for {result['guests']} guests  \u00b7  "
             f"{MODE_LABELS[mode].split('  ')[0]}"
             + (f"  \u00b7  {pan_label(pan)}" if pan is not None and mode != EACH else "")
             + (f"  \u00b7  {scoop_label(scoop)}" if scoop is not None and mode == SCOOP else "")]
    lines += result["headline"]
    lines.append(result["cost_line"] + " " + result["per_guest_line"])
    return lines
