# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Unit conversion. Exact legal definitions (US customary)."""

GRAMS = {"kg": 1000.0, "g": 1.0, "lb": 453.59237, "oz": 28.349523125}
# U.S. liquid measure, exact legal definitions: 1 fl oz = 29.5735295625 mL,
# 1 tbsp = 1/2 fl oz, 1 tsp = 1/6 fl oz, 1 cup = 8 fl oz, 1 pt = 16, 1 qt = 32, 1 gal = 128.
MILLILITERS = {"L": 1000.0, "cL": 10.0, "mL": 1.0, "gal": 3785.411784, "qt": 946.352946,
               "pt": 473.176473, "cup": 236.5882365, "fl oz": 29.5735295625,
               "tbsp": 14.78676478125, "tsp": 4.92892159375}
# 0.3.8: ONE standard list of item units, the same for every storage area. Counted
# containers (ea, cn, btl, bg, box, pk, keg ...) are ONE container each; what is in it
# (750 mL, 15.5 gal) goes in the Bought As row. A dozen is 12. A case (cs) is counted by what
# is typed on the item (Case Ct, or the older Pack Count), never guessed; a half case is half.
# 0.3.14: short kitchen names, the way a chef writes an order sheet. The older long names
# (each, case, can, bottle ...) still read and are rewritten once when an older file opens.
COUNT = {"ea": 1.0, "dz": 12.0, "cn": 1.0, "#10 cn": 1.0, "btl": 1.0, "pk": 1.0, "bg": 1.0,
         "jar": 1.0, "box": 1.0, "slc": 1.0, "ctn": 1.0, "pail": 1.0, "jug": 1.0, "blk": 1.0,
         "chb": 1.0, "keg": 1.0, "half keg": 1.0}
CASES = {"cs": 1.0, "half cs": 0.5}

WEIGHT_UNITS = ["g", "kg", "oz", "lb"]
# every volume a recipe line can use (tsp, tbsp, cup and pt stay for recipe lines)
VOLUME_UNITS = ["mL", "cL", "L", "tsp", "tbsp", "cup", "fl oz", "pt", "qt", "gal"]
STANDARD_VOLUMES = ["mL", "cL", "L", "fl oz", "qt", "gal"]
COUNT_UNITS = ["cs", "ea", "dz", "cn", "#10 cn", "btl", "pk", "bg", "jar", "box", "slc", "ctn",
               "pail", "jug", "blk", "chb", "half cs", "keg", "half keg"]
# What each short name stands for (How to Use, and the tooltips of a unit box).
LONG_NAMES = {"cs": "case", "ea": "each", "dz": "dozen", "cn": "can", "btl": "bottle",
              "pk": "pack", "bg": "bag", "jar": "jar", "box": "box", "slc": "slice",
              "ctn": "carton", "pail": "pail", "jug": "jug", "blk": "block", "chb": "chub",
              "#10 cn": "#10 can", "half cs": "half case", "keg": "keg", "half keg": "half keg",
              "cL": "centiliter (10 mL)"}
# 0.3.14: the Purchased Pack and Case Ct boxes list the containers first.
PACK_UNITS = list(COUNT_UNITS) + WEIGHT_UNITS + STANDARD_VOLUMES
CASE_CT_UNITS = [u for u in COUNT_UNITS if u in COUNT]
# THE standard unit list: On Hand and every Bought As box, in every storage area. No
# filtering by area: a can of tomatoes and a can of beer are both a cn.
STANDARD_UNITS = WEIGHT_UNITS + STANDARD_VOLUMES + COUNT_UNITS
# Recipe lines, serving size and batch yield: the standard list plus the kitchen measures.
MASTER_UNITS = WEIGHT_UNITS + VOLUME_UNITS + COUNT_UNITS
ITEM_UNITS = STANDARD_UNITS
PURCHASE_UNITS = STANDARD_UNITS
WEIGHT_PICK = WEIGHT_UNITS              # the unit box for the label net / drained weight
# Pour sizes for the bar: volumes only.
POUR_UNITS = ["fl oz", "mL"]
TEMP_UNITS = ["°C", "°F"]
TIME_UNITS = ["minutes", "hours"]
DISPLAY_SYSTEMS = ["Metric", "U.S."]


class UnitError(ValueError):
    pass


# 0.3.7: milliliters are written mL everywhere (the metric way). "ml", "ML" and "Ml" typed or
# saved by an older BrigadeOS are read as mL, so nothing typed the old way breaks.
MILLILITERS["ml"] = MILLILITERS["mL"]     # an old "ml" still converts (never shown in a list)


# 0.3.14: every older or longer name an older BrigadeOS saved (or a person types) -> the one
# short kitchen name. "ml" -> "mL" and "l" -> "L" are handled in normalize().
OLD_NAMES = {
    "each": "ea", "eaches": "ea", "pc": "ea", "pcs": "ea", "piece": "ea", "pieces": "ea",
    "dozen": "dz", "dozens": "dz", "doz": "dz",
    "can": "cn", "cans": "cn", "cn": "cn", "cns": "cn",
    "#10 can": "#10 cn", "#10 cans": "#10 cn", "#10can": "#10 cn", "#10cn": "#10 cn",
    "#10 cn": "#10 cn", "#10 cns": "#10 cn", "no. 10 can": "#10 cn",
    "bottle": "btl", "bottles": "btl", "btls": "btl", "bt": "btl",
    "case": "cs", "cases": "cs", "css": "cs",
    "half case": "half cs", "half-case": "half cs", "half cases": "half cs", "half cs": "half cs",
    "pack": "pk", "packs": "pk", "pkg": "pk", "pkgs": "pk", "pks": "pk",
    "bag": "bg", "bags": "bg", "bgs": "bg",
    "jars": "jar", "boxes": "box", "bx": "box",
    "slice": "slc", "slices": "slc", "sl": "slc",
    "carton": "ctn", "cartons": "ctn", "ctns": "ctn",
    "pails": "pail", "bucket": "pail", "jugs": "jug",
    "block": "blk", "blocks": "blk", "blks": "blk",
    "chub": "chb", "chubs": "chb",
    "kegs": "keg", "half-keg": "half keg", "half kegs": "half keg",
    "cl": "cL", "centiliter": "cL", "centilitre": "cL",
}


def normalize(unit):
    """The one spelling of a unit: 'ml' -> 'mL', 'l' -> 'L', 'bottle' -> 'btl', 'case' -> 'cs'."""
    if not isinstance(unit, str):
        return unit
    u = " ".join(unit.split())
    if u.lower() == "ml":
        return "mL"
    if u == "l":
        return "L"
    return OLD_NAMES.get(u.lower(), u)


def long_name(unit):
    """'cs' -> 'case', 'slc' -> 'slice'; a unit with no long name is returned as it is."""
    return LONG_NAMES.get(normalize(unit), unit)


def dimension(unit, pack_count=None):
    unit = normalize(unit)
    if unit in GRAMS:
        return "weight"
    if unit in MILLILITERS:
        return "volume"
    if unit in COUNT or (unit in CASES and pack_count):
        return "count"
    if unit in CASES:
        return "case"
    raise UnitError(f"Unknown unit '{unit}'.")


def to_base(amount, unit, pack_count=None):
    """Weight -> grams, volume -> milliliters, count -> each, case (no pack count) -> case."""
    unit = normalize(unit)
    dim = dimension(unit, pack_count)
    if dim == "weight":
        return dim, amount * GRAMS[unit]
    if dim == "volume":
        return dim, amount * MILLILITERS[unit]
    if dim == "count":
        return dim, amount * (pack_count * CASES[unit] if unit in CASES else COUNT[unit])
    return dim, float(amount) * CASES[unit]        # no pack count: counted in cases


BASE_OF = {"weight": "g", "volume": "mL", "count": "ea"}


def base_per_unit(unit, pack_count=None):
    return to_base(1.0, unit, pack_count)[1]


def convert(amount, from_unit, to_unit, pack_count=None):
    d1, b = to_base(amount, from_unit, pack_count)
    d2, per = to_base(1.0, to_unit, pack_count)
    if d1 != d2:
        raise UnitError(f"Cannot convert {from_unit} to {to_unit}.")
    return b / per


def blank_unit(unit):
    """True for a unit that was never filled in: None, '' or the word 'None'."""
    return unit is None or str(unit).strip().lower() in ("", "none")


def display_safe(amount, unit, system="Metric", pack_count=None):
    """Fix after 0.3.9: display() for screens and printouts that never fails. A blank unit (None, ''
    or 'None') shows just the number; a unit the app does not know is shown as typed,
    unconverted."""
    if blank_unit(unit):
        return amount, ""
    try:
        return display(amount, unit, system, pack_count)
    except UnitError:
        return amount, normalize(unit)


def display(amount, unit, system="Metric", pack_count=None):
    """Display-only conversion. Never changes stored numbers."""
    if amount is None:
        return None, unit
    unit = normalize(unit)
    dim = dimension(unit, pack_count)
    if dim == "weight":
        g = amount * GRAMS[unit]
        if system == "Metric":
            return (g / 1000.0, "kg") if g >= 1000 else (g, "g")
        oz = g / GRAMS["oz"]
        return (oz / 16.0, "lb") if oz >= 16 else (oz, "oz")
    if dim == "volume":
        ml = amount * MILLILITERS[unit]
        if system == "Metric":
            return (ml / 1000.0, "L") if ml >= 1000 else (ml, "mL")
        floz = ml / MILLILITERS["fl oz"]
        if floz >= 128:
            return floz / 128.0, "gal"
        if floz >= 32:
            return floz / 32.0, "qt"
        return floz, "fl oz"
    return amount, unit


def family_units(unit, pack_count=None):
    """The part of the master list that converts to this unit: weight with weight, volume with
    volume, counts with counts. Used by every box that has to match another unit."""
    try:
        dim = dimension(unit, pack_count or 1 if unit in CASES else pack_count)
    except UnitError:
        return list(ITEM_UNITS)
    return list({"weight": WEIGHT_UNITS, "volume": VOLUME_UNITS, "count": COUNT_UNITS,
                 "case": COUNT_UNITS}[dim])


def fmt_amount(v):
    """A scaled amount rounded the way a cook reads it: whole numbers from 100 up, one
    decimal from 10 up, two decimals below that (three under 1). Trailing zeros dropped."""
    if v is None:
        return ""
    a = abs(v)
    v = round(v, 0 if a >= 100 else 1 if a >= 10 else 3 if a < 1 else 2)
    s = f"{v:,.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fmt(v):
    """Plain number: up to 2 decimals (3 under 1), trailing zeros dropped."""
    if v is None:
        return ""
    v = round(v, 3 if abs(v) < 1 else 2)
    s = f"{v:,.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fmt_input(v):
    """What a typing box should show: the same rounding as fmt, but no thousands commas,
    so typing '1085' never comes back as '1,085' (which used to fail when saved again)."""
    return fmt(v).replace(",", "")


def c_to_f(c):
    return c * 9.0 / 5.0 + 32.0


def f_to_c(f):
    return (f - 32.0) * 5.0 / 9.0


def both_temps(value, unit):
    """175 °C -> '175°C / 347°F' (the one you typed comes first)."""
    if value is None:
        return ""
    if unit == "°F":
        return f"{fmt(value)}°F / {round(f_to_c(value)):d}°C"
    return f"{fmt(value)}°C / {round(c_to_f(value)):d}°F"


def time_text(value, unit):
    if value is None:
        return ""
    return f"{fmt(value)} {'min' if unit == 'minutes' else ('hr' if value == 1 else 'hrs')}"
