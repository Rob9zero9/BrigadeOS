# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Conversion Quick Reference data (read-only).

The numbers live in brigadeos/data/conversion_reference.csv: facts from Gisslen
(Professional Baking), The Book of Yields 8th Edition, and the developer's own sheet.
Where Gisslen and The Book of Yields disagree on the same item, the row holds the
average and says so in its Source. Nothing here feeds costing; it is a look-up only.

The Pans & Scoops tab reads brigadeos/data/pans_scoops.csv: hotel pan sizes and
capacities, full sheet tray cutting yields, and scoop (disher) sizes, all from The Book
of Yields, 8th Edition.
"""
import csv
from pathlib import Path

DATA_FILE = Path(__file__).with_name("data") / "conversion_reference.csv"

SECTIONS = ["Basics", "Baking & Dry Goods", "Herbs & Spices", "Fats & Oils",
            "Dairy & Eggs", "Starches & Grains"]

SOURCES = ("Gisslen", "Book of Yields 8e", "Average of Gisslen and Book of Yields",
           "Developer's sheet")

GRAMS_PER_OZ = 28.35

NUMBER_FIELDS = ("oz_cup", "cups_lb", "tbsp_oz", "oz_tbsp", "each_oz", "raw_oz_cup",
                 "raw_cups_lb", "cooked_oz_cup", "cooked_cups_per_raw_cup",
                 "cooked_cups_per_lb", "cooked_lb_per_lb")

# Book of Yields starch formulas, in plain kitchen words, with a worked example
# from the Starches & Grains table (white rice long grain, Developer's sheet).
STARCH_FORMULAS = [
    ("Formula 1 (cooked weight):",
     "cooked lb needed / lb cooked from 1 raw lb = raw lb to buy.",
     "Example: 10 lb cooked white rice, long grain; 1 raw lb gives 3.34 lb cooked; "
     "10 / 3.34 = 2.99, so buy about 3 lb raw."),
    ("Formula 1a (yield %):",
     "cooked lb needed / yield % with the decimal moved two places left (334% = 3.34) "
     "= raw lb to buy. A bit more exact, less rounding.",
     "Example: 10 / 3.34 = 2.99 lb raw."),
    ("Formula 2 (cooked cups):",
     "cooked cups needed / cups cooked from 1 raw lb = raw lb to buy.",
     "Example: 20 cups cooked white rice, long grain; 1 raw lb gives 7.40 cups cooked; "
     "20 / 7.40 = 2.70, so buy about 2.7 lb raw."),
    ("Formula 3 (raw cups or cold cereal cups):",
     "raw cups needed / cups in 1 raw lb = raw lb to buy.",
     "Example: 5 cups raw white rice, long grain; 1 lb is 2.46 cups; "
     "5 / 2.46 = 2.03, so buy about 2 lb raw."),
]


def _num(text):
    text = (text or "").strip()
    return float(text) if text else None


def load_rows(path=None):
    """Every row as a dict. Numbers become floats (or None when blank); grams per cup
    is worked out from oz per cup (x 28.35, rounded to the nearest gram)."""
    path = Path(path) if path else DATA_FILE
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            row = {k: (v or "").strip() for k, v in raw.items() if k is not None}
            for k in NUMBER_FIELDS:
                row[k] = _num(row.get(k))
            oz = row["oz_cup"] if row["oz_cup"] is not None else row["raw_oz_cup"]
            row["g_cup"] = round(oz * GRAMS_PER_OZ) if oz is not None else None
            if row["tbsp_oz"] is None and row["oz_cup"] and row["section"] == "Herbs & Spices":
                row["tbsp_oz"] = round(16 / row["oz_cup"], 2)
            rows.append(row)
    return rows


def fmt(v, places=2):
    """A number as shown on screen: up to 2 decimals (3 when the source gives 3), no trailing zeros."""
    if v is None or v == "":
        return ""
    if isinstance(v, str):
        return v
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s


def search(rows, query):
    """Rows whose item, group, equals text, notes or section contain every word typed."""
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return list(rows)
    out = []
    for r in rows:
        hay = " ".join(str(r.get(k, "") or "") for k in
                       ("section", "group", "item", "equals", "notes", "source")).lower()
        if all(w in hay for w in words):
            out.append(r)
    return out


# ---- Pans & Scoops tab -----------------------------------------------------------------
PANS_FILE = Path(__file__).with_name("data") / "pans_scoops.csv"
PANS_TAB = "Pans & Scoops"
PAN_SECTIONS = ["Hotel Pans", "Sheet Trays", "Scoops"]

PAN_SECTION_NOTES = {
    "Hotel Pans": "Stainless steam table pans. Nonspill capacity is the practical fill line. "
                  "Pan dimensions are rounded (a full shallow pan is actually 12.75 x 20.75 x "
                  "2.5 in). Hard plastic pans hold 5 to 20 percent less than stainless. "
                  "Source: Book of Yields 8e.",
    "Sheet Trays": "Full sheet tray 18 x 26 in (46 x 66 cm), area 468 sq in (3,036 sq cm). "
                   "Half sheet 13 x 18 in (33 x 46 cm). Cuts (width x length) = how the tray "
                   "is cut across and down. Source: Book of Yields 8e.",
    "Scoops": "The number on the scoop is how many level scoops fill one 32 fl oz quart. "
              "Level-scrape for accurate portions. Scoops measure volume, not weight; weigh "
              "a served scoop to know its weight. Source: Book of Yields 8e.",
}


def load_pans(path=None):
    """Every Pans & Scoops row as a dict of strings, exactly as printed (so 6.0 stays 6.0)."""
    path = Path(path) if path else PANS_FILE
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in raw.items() if k is not None}
                for raw in csv.DictReader(f)]


def pan_item_name(r):
    """The name a Pans & Scoops row goes by in search results."""
    if r["section"] == "Sheet Trays":
        return f"Sheet tray pieces {r['size_in']} in"
    if r["section"] == "Scoops":
        return f"Scoop {r['item']}"
    return r["item"]


def search_pans(rows, query):
    """Pans & Scoops rows whose section, name or any value contains every word typed."""
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return []
    out = []
    for r in rows:
        hay = " ".join([r["section"], pan_item_name(r)]
                       + [str(v) for v in r.values()]).lower()
        if all(w in hay for w in words):
            out.append(r)
    return out


# ---- Meat Cuts tab (0.3.19) ------------------------------------------------------------
# brigadeos/data/meat_cuts.csv: the IMPS item numbers meat purveyors use (Meat Buyer's
# Guide), typed in from the developer's meat chart: Beef 128, Pork 72, Lamb 62 rows.
# Item numbers stay text (109A, 1724). Lamb has weight ranges in pounds, columns A to E;
# an empty spot on the chart is an em dash, and words like "Random" stay as printed.
MEAT_FILE = Path(__file__).with_name("data") / "meat_cuts.csv"
MEAT_TAB = "Meat Cuts"
MEAT_SPECIES = ["Beef", "Pork", "Lamb"]
MEAT_WEIGHT_KEYS = ["wt_a", "wt_b", "wt_c", "wt_d", "wt_e"]
EMPTY_CELL = "\u2014"      # em dash, as the chart prints an empty spot

MEAT_SPECIES_NOTES = {
    "Beef": "Beef IMPS item numbers: give the number to your meat purveyor so you get "
            "the exact cut you mean. Source: IMPS / Meat Buyer's Guide.",
    "Pork": "Pork IMPS item numbers (the 400s and 4700s). Give the number to your meat "
            "purveyor so you get the exact cut you mean. Source: IMPS / Meat Buyer's Guide.",
    "Lamb": "Lamb IMPS item numbers. A to E are weight ranges in pounds: pick the range "
            "when you order. \u2014 means no range in that column. Source: IMPS / Meat "
            "Buyer's Guide.",
}


def load_meat(path=None):
    """Every Meat Cuts row as a dict of strings, exactly as printed on the chart."""
    path = Path(path) if path else MEAT_FILE
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in raw.items() if k is not None}
                for raw in csv.DictReader(f)]


def meat_item_name(r):
    """The name a Meat Cuts row goes by in search results: '109A Rib, Roast-Ready, Special'."""
    return f"{r['item']} {r['name']}"


def meat_weights(r):
    """'A 55–65, B 65–75, ...' for a lamb row (lb); '' when the row has no weight ranges."""
    parts = []
    for k in MEAT_WEIGHT_KEYS:
        v = r.get(k, "")
        if v and v != EMPTY_CELL:
            parts.append(f"{k[-1].upper()} {v}")
    return ", ".join(parts)


def search_meat(rows, query):
    """Meat Cuts rows whose species, item number, name or weights contain every word typed.
    The section heading is left out on purpose, or 'loin' would pull in a whole section."""
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return []
    out = []
    for r in rows:
        hay = " ".join([r["species"], r["item"], r["name"]]
                       + [r.get(k, "") for k in MEAT_WEIGHT_KEYS]).lower()
        if all(w in hay for w in words):
            out.append(r)
    return out


# ---- Poultry on the Meat Cuts tab (0.3.26) ---------------------------------------------
# brigadeos/data/poultry_cuts.csv: the locked poultry list, 33 rows. Kept apart from
# meat_cuts.csv so Beef, Pork and Lamb stay exactly as they were. The bird (Chicken,
# Turkey, Duck...) is the section. Item # is the P-code, or "-" when there is no P-code.
# USDA # is blank when that row has no USDA number.
POULTRY_FILE = Path(__file__).with_name("data") / "poultry_cuts.csv"
POULTRY = "Poultry"
POULTRY_NOTE = ("Poultry IMPS item numbers (the P-codes) for Chicken, Cornish Hen, Turkey, Duck, "
                "Goose, Squab, Quail and Pheasant: give the number to your meat purveyor so you "
                "get the exact cut you mean. USDA # is the other number printed beside it. "
                "Source: IMPS / Meat Buyer's Guide.")


def load_poultry(path=None):
    """Every Poultry row as a dict of strings, in the locked list order."""
    path = Path(path) if path else POULTRY_FILE
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in raw.items() if k is not None}
                for raw in csv.DictReader(f)]


def search_poultry(rows, query):
    """Poultry rows whose bird, P-code, USDA number or product name contain every word typed.
    The bird is the section, so 'chicken' and 'turkey' find those rows. Details stay out,
    the same way meat notes are not searched."""
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return []
    out = []
    for r in rows:
        hay = " ".join([r["species"], r["section"], r["item"], r.get("usda", ""),
                        r["name"]]).lower()
        if all(w in hay for w in words):
            out.append(r)
    return out
