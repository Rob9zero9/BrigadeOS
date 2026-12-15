# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Conversion Quick Reference data (read-only).

The numbers live in brigadeos/data/conversion_reference.csv: facts from Gisslen
(Professional Baking), The Book of Yields 8th Edition, and the developer's own sheet.
Where Gisslen and The Book of Yields disagree on the same item, the row holds the
average and says so in its Source. Nothing here feeds costing; it is a look-up only.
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
