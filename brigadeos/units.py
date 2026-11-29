# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Unit conversion. Exact legal definitions (US customary)."""

GRAMS = {"kg": 1000.0, "g": 1.0, "lb": 453.59237, "oz": 28.349523125}
# U.S. liquid measure, exact legal definitions: 1 fl oz = 29.5735295625 mL,
# 1 tbsp = 1/2 fl oz, 1 tsp = 1/6 fl oz, 1 cup = 8 fl oz, 1 pt = 16, 1 qt = 32, 1 gal = 128.
MILLILITERS = {"L": 1000.0, "mL": 1.0, "gal": 3785.411784, "qt": 946.352946,
               "pt": 473.176473, "cup": 236.5882365, "fl oz": 29.5735295625,
               "tbsp": 14.78676478125, "tsp": 4.92892159375}
# "can" is one pack unit, exactly the same as "each".
# 0.3.6 bar units: a bottle (btl), a keg and a half keg each count as ONE container. How much
# is in it (750 mL, 15.5 gal) goes in Purchase Weight or Volume, so pours can be costed.
COUNT = {"each": 1.0, "can": 1.0, "dozen": 12.0, "btl": 1.0, "keg": 1.0, "half keg": 1.0}

# THE one master unit list. Every unit box in the program draws from it, in this order.
WEIGHT_UNITS = ["g", "kg", "oz", "lb"]
VOLUME_UNITS = ["mL", "L", "tsp", "tbsp", "cup", "fl oz", "pt", "qt", "gal"]
COUNT_UNITS = ["each", "dozen", "case", "btl", "keg", "half keg"]
MASTER_UNITS = WEIGHT_UNITS + VOLUME_UNITS + COUNT_UNITS + ["can"]
# Boxes for an item's own unit (On hand, Vendor sells by, serving size, batch yield) leave
# out "can": a can only makes sense on a recipe line of a counted item with a can weight.
ITEM_UNITS = WEIGHT_UNITS + VOLUME_UNITS + COUNT_UNITS
WEIGHT_PICK = WEIGHT_UNITS              # the unit boxes for a can weight (weight units only)
# 0.3.6: what you can buy by: a weight, or a volume (L, mL, gal, fl oz ... for chemicals,
# liquor, wine and beer). The price is for that much.
PURCHASE_UNITS = WEIGHT_UNITS + VOLUME_UNITS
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


def normalize(unit):
    """The one spelling of a unit: 'ml' -> 'mL', 'l' -> 'L'; anything else as it is."""
    if not isinstance(unit, str):
        return unit
    u = unit.strip()
    if u.lower() == "ml":
        return "mL"
    if u == "l":
        return "L"
    return u


def dimension(unit, pack_count=None):
    unit = normalize(unit)
    if unit in GRAMS:
        return "weight"
    if unit in MILLILITERS:
        return "volume"
    if unit in COUNT or (unit == "case" and pack_count):
        return "count"
    if unit == "case":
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
        return dim, amount * (pack_count if unit == "case" else COUNT[unit])
    return dim, float(amount)


def base_per_unit(unit, pack_count=None):
    return to_base(1.0, unit, pack_count)[1]


def convert(amount, from_unit, to_unit, pack_count=None):
    d1, b = to_base(amount, from_unit, pack_count)
    d2, per = to_base(1.0, to_unit, pack_count)
    if d1 != d2:
        raise UnitError(f"Cannot convert {from_unit} to {to_unit}.")
    return b / per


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
        dim = dimension(unit, pack_count or 1 if unit == "case" else pack_count)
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
