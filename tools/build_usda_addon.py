#!/usr/bin/env python3
# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Build the optional BrigadeOS USDA SR Legacy (April 2018) SQLite add-on database.

Usage:
    python3 tools/build_usda_addon.py <csv_dir> <output_db>

The resulting SQLite file is an optional add-on (default search locations:
~/BrigadeOS/usda_sr_legacy.db or <app>/addons/usda_sr_legacy.db, or BRIGADEOS_USDA_DB).
"""
import csv
import os
import sqlite3
import sys

# USDA FoodData Central nutrient IDs for the 5 tracked macros:
# Energy (KCAL), Protein (G), Total lipid/fat (G), Carbohydrate by difference (G), Sodium (MG)
NUTRIENT_MAP = {
    "1008": "kcal",
    "1003": "protein",
    "1004": "fat",
    "1005": "carbs",
    "1093": "sodium",
}


def build(csv_dir, out_path):
    csv_dir = os.path.abspath(csv_dir)
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    categories = {}
    cat_csv = os.path.join(csv_dir, "food_category.csv")
    if os.path.exists(cat_csv):
        with open(cat_csv, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                categories[r["id"]] = r["description"]

    measure_units = {}
    mu_csv = os.path.join(csv_dir, "measure_unit.csv")
    if os.path.exists(mu_csv):
        with open(mu_csv, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                measure_units[r["id"]] = r["name"]

    foods = {}
    with open(os.path.join(csv_dir, "food.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            fid = int(r["fdc_id"])
            foods[fid] = {
                "fdc_id": fid,
                "description": r["description"].strip(),
                "category": categories.get(r.get("food_category_id", ""), ""),
                "kcal": None,
                "protein": None,
                "fat": None,
                "carbs": None,
                "sodium": None,
            }

    with open(os.path.join(csv_dir, "food_nutrient.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            col = NUTRIENT_MAP.get(r["nutrient_id"])
            if not col:
                continue
            fid = int(r["fdc_id"])
            if fid not in foods:
                continue
            raw = (r.get("amount") or "").strip()
            if raw != "":
                foods[fid][col] = float(raw)

    portions = []
    por_csv = os.path.join(csv_dir, "food_portion.csv")
    if os.path.exists(por_csv):
        with open(por_csv, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                fid = int(r["fdc_id"])
                if fid not in foods:
                    continue
                gw = (r.get("gram_weight") or "").strip()
                if not gw:
                    continue
                try:
                    gram_weight = float(gw)
                except ValueError:
                    continue
                if gram_weight <= 0:
                    continue
                amt_raw = (r.get("amount") or "").strip()
                try:
                    amount = float(amt_raw) if amt_raw else 1.0
                except ValueError:
                    amount = 1.0
                unit_name = measure_units.get(r.get("measure_unit_id", ""), "")
                if unit_name == "undetermined":
                    unit_name = ""
                modifier = (r.get("modifier") or r.get("portion_description") or "").strip()
                portions.append((fid, amount, unit_name, modifier, gram_weight))

    conn = sqlite3.connect(out_path)
    conn.executescript("""
        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE foods (
            fdc_id INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '',
            kcal REAL,
            protein REAL,
            fat REAL,
            carbs REAL,
            sodium REAL
        );
        CREATE INDEX idx_foods_desc ON foods(description COLLATE NOCASE);
        CREATE TABLE portions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fdc_id INTEGER NOT NULL,
            amount REAL NOT NULL DEFAULT 1,
            unit TEXT NOT NULL DEFAULT '',
            modifier TEXT NOT NULL DEFAULT '',
            gram_weight REAL NOT NULL
        );
        CREATE INDEX idx_portions_fdc ON portions(fdc_id);
    """)
    conn.executemany(
        "INSERT INTO meta(key, value) VALUES(?, ?)",
        [
            ("source", "USDA FoodData Central · SR Legacy (April 2018)"),
            ("food_count", str(len(foods))),
            ("schema_version", "1"),
        ],
    )
    conn.executemany(
        "INSERT INTO foods(fdc_id, description, category, kcal, protein, fat, carbs, sodium) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (v["fdc_id"], v["description"], v["category"],
             v["kcal"], v["protein"], v["fat"], v["carbs"], v["sodium"])
            for v in foods.values()
        ],
    )
    conn.executemany(
        "INSERT INTO portions(fdc_id, amount, unit, modifier, gram_weight) VALUES(?, ?, ?, ?, ?)",
        portions,
    )
    conn.commit()
    conn.execute("VACUUM")
    conn.close()
    return len(foods), len(portions), os.path.getsize(out_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: build_usda_addon.py <csv_dir> <output_db>", file=sys.stderr)
        sys.exit(2)
    nf, np_, sz = build(sys.argv[1], sys.argv[2])
    print(f"Built {sys.argv[2]}: {nf} foods, {np_} portions, {sz / 1024:.1f} KB")
