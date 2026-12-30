# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Local SQLite storage. Every change is committed right away (auto-save)."""
import os
from pathlib import Path
import sqlite3
import sys

from . import rules
from . import units as _unitsmod

SCHEMA_VERSION = 15       # 0.3.7: "ml" saved as "mL"; 0.3.8: "btl" saved as "bottle";
                          # 0.3.9: item allergens, recipe cross-contact note;
                          # 0.3.11: portions automatic vs typed, prep / sub-recipe flag;
                          # 0.3.12: batch / catering flag, menu items, sales periods
                          # 0.3.14: Case Ct (items.case_count / case_unit, the middle
                          #   tier of Bought As) and short kitchen units (cs, ea, btl ...)
                          # 0.3.16: recipes.section / category / is_uncosted (Recipe Book)

def items_sql(name="items"):
    """The items table. (0.3.2: the unit list is checked in code, not by the file, so the one
    master unit list can grow without rebuilding data; older files are rebuilt on open.)"""
    areas = ",".join("'%s'" % a for a in rules.AREAS)
    return f"""
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area TEXT NOT NULL CHECK (area IN ({areas})),
    description TEXT NOT NULL,
    vendor TEXT,
    on_hand REAL NOT NULL DEFAULT 0 CHECK (on_hand >= 0),
    unit TEXT NOT NULL,
    pack_count REAL,
    pack_size TEXT,
    case_count REAL,
    case_unit TEXT,
    purchase_weight REAL,
    weight_unit TEXT,
    price REAL,
    net_weight REAL,
    drained_weight REAL,
    net_weight_unit TEXT,
    drained_weight_unit TEXT,
    par REAL,
    yield_pct REAL,
    cost_per REAL,
    cost_basis TEXT,
    allergen INTEGER NOT NULL DEFAULT 0,
    vendor_case_amount REAL,
    vendor_case_unit TEXT,
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    pour_size REAL,
    pour_unit TEXT,
    sds TEXT,
    allergens TEXT,
    usda_fdc_id INTEGER,
    usda_description TEXT,
    nutr_kcal REAL,
    nutr_protein REAL,
    nutr_fat REAL,
    nutr_carbs REAL,
    nutr_sodium REAL,
    nutr_basis TEXT,
    nutr_grams_per_each REAL,
    nutr_grams_per_ml REAL,
    nutr_source TEXT,
    label_serving_mode TEXT,
    label_serving_text TEXT,
    label_serving_weight REAL,
    label_serving_unit TEXT,
    label_kcal REAL,
    label_protein REAL,
    label_fat REAL,
    label_carbs REAL,
    label_sodium REAL
);
"""


SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
""" + items_sql()

# Step 2: dish records (one record, two views), their lines and method steps.
SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    station TEXT,
    notes TEXT,
    portions REAL NOT NULL DEFAULT 1,
    serving_size REAL,
    serving_unit TEXT,
    prepared_by TEXT,
    q_factor_pct REAL NOT NULL DEFAULT 8,
    cogs_pct REAL NOT NULL DEFAULT 32,
    menu_price REAL,
    yield_amount REAL,
    yield_unit TEXT,
    yield_is_manual INTEGER NOT NULL DEFAULT 0,
    holding_temp REAL,
    holding_temp_unit TEXT,
    main_line_id INTEGER,
    cross_contact TEXT,
    portions_is_manual INTEGER NOT NULL DEFAULT 1,
    is_prep INTEGER NOT NULL DEFAULT 0,
    is_batch INTEGER NOT NULL DEFAULT 0,
    section TEXT NOT NULL DEFAULT 'Other',
    category TEXT,
    is_uncosted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS recipe_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('costed', 'text')),
    item_id INTEGER REFERENCES items(id) ON DELETE RESTRICT,
    amount REAL,
    unit TEXT,
    text TEXT
);
CREATE TABLE IF NOT EXISTS method_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    text TEXT NOT NULL,
    temp REAL,
    temp_unit TEXT,
    time REAL,
    time_unit TEXT
);
"""

# 0.3.6: the Yields reference page (Inventory > Yields). Trim yield is AP -> EP and is never
# over 100%. Cooked yield (dry pasta, rice, beans -> cooked weight) can be over 100%, so it
# lives in its own column and never goes into an item's Yield %.
SCHEMA_YIELDS = """
CREATE TABLE IF NOT EXISTS yields (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    item TEXT NOT NULL,
    trim_pct REAL,
    cooked_pct REAL,
    source TEXT,
    notes TEXT
);
"""

# 0.3.12: the Menu page, included sides, and sales periods used for BCG classes.
SCHEMA_MENU = """
CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    section TEXT NOT NULL DEFAULT 'Mains',
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
    menu_price REAL,
    extra_allergens TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS menu_sides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
    amount REAL,
    unit TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sales_periods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS sales_units (
    period_id INTEGER NOT NULL REFERENCES sales_periods(id) ON DELETE CASCADE,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    units_sold REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (period_id, menu_item_id)
);
"""
# 0.3.17: Catering. One row per saved event (or template); the event's fields, cost card
# lines and charge lines are kept together as JSON so a whole event saves and opens as one.
# Saved checklists (Drop-off, Full Service, Bar ...) keep their rows the same way.
SCHEMA_CATERING = """
CREATE TABLE IF NOT EXISTS catering_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT '',
    is_template INTEGER NOT NULL DEFAULT 0,
    data TEXT NOT NULL DEFAULT '{}',
    updated TEXT
);
CREATE TABLE IF NOT EXISTS catering_checklists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rows TEXT NOT NULL DEFAULT '[]',
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS catering_client_menus (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}',
    position INTEGER NOT NULL DEFAULT 0
);
"""
# 0.3.21: Daily Pull Sheet. One row per typed-back line of one day's sheet (line_no = the
# line on the paper). A log only: nothing here changes items.on_hand or any cost. item_id is
# a soft link (no foreign key): when an item is deleted, the line keeps its item_name.
SCHEMA_PULLS = """
CREATE TABLE IF NOT EXISTS pull_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,
    line_no INTEGER NOT NULL,
    shift TEXT NOT NULL DEFAULT 'AM',
    station TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    item_id INTEGER,
    item_name TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    qty_pulled REAL,
    qty_returned REAL,
    is_transfer INTEGER NOT NULL DEFAULT 0,
    is_staff_meal INTEGER NOT NULL DEFAULT 0,
    initials TEXT NOT NULL DEFAULT '',
    UNIQUE (day, line_no)
);
CREATE INDEX IF NOT EXISTS pull_lines_day ON pull_lines(day);
CREATE TABLE IF NOT EXISTS pull_days (
    day TEXT PRIMARY KEY,
    pulled_by TEXT NOT NULL DEFAULT '',
    checked_by TEXT NOT NULL DEFAULT ''
);
"""

# 0.3.23: Prime Cost & P&L tables (Sales, Invoices, Labor, Schedule, Expenses, Snapshots).
SCHEMA_PL = """
CREATE TABLE IF NOT EXISTS pl_daily_sales (
    day TEXT PRIMARY KEY,
    food_sales REAL NOT NULL DEFAULT 0,
    bev_sales REAL NOT NULL DEFAULT 0,
    direct_food_invoices REAL NOT NULL DEFAULT 0,
    bev_invoices REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS pl_month_meta (
    month_key TEXT PRIMARY KEY,
    beg_food_inv REAL,
    end_food_inv REAL,
    beg_bev_inv REAL,
    end_bev_inv REAL,
    staff_meals REAL NOT NULL DEFAULT 0,
    comp_meals REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS pl_week_meta (
    week_start TEXT PRIMARY KEY,
    food_cost_override REAL,
    schedule_locked INTEGER NOT NULL DEFAULT 0,
    schedule_notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS pl_employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    position TEXT NOT NULL DEFAULT '',
    role_group TEXT NOT NULL DEFAULT 'Staff',
    pay_type TEXT NOT NULL DEFAULT 'Hourly',
    pay_rate REAL NOT NULL DEFAULT 0,
    salary_period TEXT NOT NULL DEFAULT 'month',
    active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pl_schedule_shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES pl_employees(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    shift_text TEXT NOT NULL DEFAULT '',
    hours REAL NOT NULL DEFAULT 0,
    UNIQUE (employee_id, day)
);
CREATE INDEX IF NOT EXISTS pl_shifts_day ON pl_schedule_shifts(day);
CREATE TABLE IF NOT EXISTS pl_expense_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section TEXT NOT NULL,
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    active_from TEXT NOT NULL DEFAULT '1900-01',
    deleted_from TEXT
);
CREATE TABLE IF NOT EXISTS pl_expense_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL REFERENCES pl_expense_groups(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    active_from TEXT NOT NULL DEFAULT '1900-01',
    deleted_from TEXT
);
CREATE TABLE IF NOT EXISTS pl_expense_values (
    line_id INTEGER NOT NULL REFERENCES pl_expense_lines(id) ON DELETE CASCADE,
    month_key TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (line_id, month_key)
);
CREATE TABLE IF NOT EXISTS pl_inventory_snapshots (
    month_key TEXT PRIMARY KEY,
    food_value REAL NOT NULL DEFAULT 0,
    bev_value REAL NOT NULL DEFAULT 0,
    captured_at TEXT NOT NULL DEFAULT ''
);
"""

# 0.3.24: Purchase Log. Each invoice or receipt is logged once (prime vendor, Coca-Cola,
# local/specialty, grocery run...). category: food_direct (feeds Week and Month food cost),
# food_storeroom (feeds Month food cost only), beverage.
SCHEMA_PL_PURCHASES = """
CREATE TABLE IF NOT EXISTS pl_purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_date TEXT NOT NULL,
    vendor TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0.0,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS pl_purchases_date ON pl_purchases(purchase_date);
"""

PL_PURCHASE_CATEGORIES = ("food_direct", "food_storeroom", "beverage")

# 0.3.31: Contacts (Inventory > Tools > Contacts...). One list for vendors, supervisors,
# staff, service companies and others. New table only: older files get an empty list, and
# nothing already saved is changed. pinned: 1 = shown in the Pinned group at the top.
# order_days / delivery_days: a JSON list of weekday codes (Mon ... Sun).
SCHEMA_CONTACTS = """
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'Vendor',
    company_role TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    pinned INTEGER NOT NULL DEFAULT 0,
    account_number TEXT NOT NULL DEFAULT '',
    order_days TEXT NOT NULL DEFAULT '[]',
    delivery_days TEXT NOT NULL DEFAULT '[]',
    order_cutoff TEXT NOT NULL DEFAULT '',
    minimum_order REAL,
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
"""

PL_IMPORTED_VENDOR = "Imported daily total"

YIELD_FIELDS = ["category", "item", "trim_pct", "cooked_pct", "source", "notes"]


def clean_yield(data):
    """Check one Yields row. Trim Yield % is more than 0 and no more than 100. Cooked Yield %
    is more than 0 and can be over 100 (1 kg dry rice -> about 3 kg cooked = 300%)."""
    row = {k: data.get(k) for k in YIELD_FIELDS}
    row["item"] = (row["item"] or "").strip()
    if not row["item"]:
        raise ValueError("Please type the item name.")
    if row["category"] not in rules.YIELD_CATEGORIES:
        raise ValueError("Pick a category from the list.")
    for k in ("trim_pct", "cooked_pct"):
        v = row[k]
        row[k] = None if v in ("", None) or (isinstance(v, str) and not v.strip()) \
            else friendly_number(k, v)
    if row["trim_pct"] is None and row["cooked_pct"] is None:
        raise ValueError("Type a Trim Yield % or a Cooked Yield % (or both).")
    if row["trim_pct"] is not None and not (0 < row["trim_pct"] <= 100):
        raise ValueError("Trim Yield % must be more than 0 and no more than 100. Type 80 for "
                         "80%. For a weight that goes UP when cooked (rice, pasta, beans), "
                         "use Cooked Yield % instead.")
    if row["cooked_pct"] is not None and not (0 < row["cooked_pct"] <= 1000):
        raise ValueError("Cooked Yield % must be more than 0 and no more than 1000. "
                         "Type 300 when 1 kg dry cooks up to 3 kg.")
    for k in ("source", "notes"):
        row[k] = (row[k] or "").strip() or None
    return row


def seed_rows():
    """The starting Yields list shipped with BrigadeOS (brigadeos/data/yields_seed.csv)."""
    import csv
    path = Path(__file__).with_name("data") / "yields_seed.csv"
    with open(path, newline="", encoding="utf-8") as fh:
        out = []
        for r in csv.DictReader(fh):
            out.append({"category": r["Category"], "item": r["Item"],
                        "trim_pct": float(r["Trim Yield %"]) if r["Trim Yield %"] else None,
                        "cooked_pct": float(r["Cooked Yield %"]) if r["Cooked Yield %"] else None,
                        "source": r["Source"] or None, "notes": r["Notes"] or None})
        return out


# Fields a purchased item stores / fields a House-Made item stores.
PURCHASED_ONLY = ["vendor", "pack_count", "pack_size", "case_count", "case_unit",
                  "purchase_weight", "weight_unit",
                  "price", "net_weight", "net_weight_unit", "drained_weight",
                  "drained_weight_unit", "par", "yield_pct",
                  "vendor_case_amount", "vendor_case_unit",
                  "pour_size", "pour_unit", "sds"]          # 0.3.6: bar pours, chemical SDS
HOUSE_ONLY = ["cost_per", "cost_basis", "allergen", "recipe_id"]
NUMERIC = ["on_hand", "pack_count", "case_count", "purchase_weight", "price", "net_weight",
           "drained_weight", "par", "yield_pct", "cost_per", "vendor_case_amount",
           "pour_size"]
# 0.3.9: allergens (a comma-separated list, e.g. "Milk, Wheat") is kept for every item.
ALL_FIELDS = (["area", "description", "allergens", "on_hand", "unit"] + PURCHASED_ONLY +
              HOUSE_ONLY)

# Plain names and an example for each number box, used in the error messages.
FIELD_LABELS = {
    "on_hand": ("On hand", "3"), "pack_count": ("Purchased pack", "1"),
    "case_count": ("Case Ct", "6"), "each_size": ("Unit size", "2890"),
    "purchase_weight": ("Purchase weight", "18"), "price": ("Price", "45.00"),
    "net_weight": ("Label net weight", "1150"), "drained_weight": ("Drained weight", "2"),
    "par": ("Par", "3"), "yield_pct": ("Yield %", "80"), "cost_per": ("Cost per", "4.50"),
    "vendor_case_amount": ("Vendor sells by", "40"), "pour_size": ("Pour size", "1.5"),
    # Yields page
    "trim_pct": ("Trim Yield %", "80"), "cooked_pct": ("Cooked Yield %", "250"),
    # dish boxes
    "portions": ("Portions", "10"), "serving_size": ("Serving size", "150"),
    "q_factor_pct": ("Q-factor %", "8"), "cogs_pct": ("COGS %", "32"),
    "menu_price": ("Menu price", "12.50"), "yield_amount": ("Batch yield", "5"),
    "holding_temp": ("Hold at", "63"), "amount": ("Amount", "2"),
    "new_amount": ("New amount", "5"),
}


def friendly_number(key, raw, allow_negative=False):
    """Turn what was typed into a number, or raise a plain-language ValueError."""
    import math
    label, example = FIELD_LABELS.get(key, (key.replace("_", " ").capitalize(), "5"))
    text = str(raw).strip()
    # Accept 1,085 or 1 085 (thousands separators). "1,5" is not a thousands group and is
    # refused, so a typo is not silently turned into 15.
    import re
    compact = text.replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", compact):
        compact = compact.replace(",", "")
    try:
        v = float(compact)
        if not math.isfinite(v):
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a number, like {example}. You typed '{text}'. "
                         "Type just the number: no $, %, units or words.")
    if v < 0 and not allow_negative:
        raise ValueError(f"{label} cannot be negative.")
    return v


def default_db_path():
    """~/BrigadeOS/brigadeos.db on Linux, Mac and Windows. Override with BRIGADEOS_DB."""
    env = os.environ.get("BRIGADEOS_DB")
    if env:
        return env
    return str(Path.home() / "BrigadeOS" / "brigadeos.db")


def clean_item(data):
    """Check and tidy one item before saving. Raises ValueError with a plain message."""
    item = {k: data.get(k) for k in ALL_FIELDS}
    from . import units as _units
    for k in ("unit", "weight_unit", "vendor_case_unit", "pour_unit", "net_weight_unit",
              "drained_weight_unit", "cost_basis", "case_unit"):
        item[k] = _units.normalize(item[k])         # 0.3.7: "ml" typed -> "mL"
    item["description"] = (item["description"] or "").strip()
    # 0.3.9: "milk, wheat" -> "Milk, Wheat" (Big 9 names written the standard way)
    item["allergens"] = rules.join_allergens(rules.split_allergens(item["allergens"])) or None
    if not item["description"]:
        raise ValueError("Please enter a description.")
    if item["area"] not in rules.AREAS:
        raise ValueError("Pick a storage area from the list.")
    if item["unit"] not in rules.LINE_UNITS:
        raise ValueError("Pick a unit from the list.")
    for k in NUMERIC:
        v = item[k]
        if v in ("", None) or (isinstance(v, str) and not v.strip()):
            item[k] = None
            continue
        item[k] = friendly_number(k, v)
    if item["on_hand"] is None:
        item["on_hand"] = 0.0
    if item["yield_pct"] is not None and not (0 < item["yield_pct"] <= 100):
        raise ValueError("Yield % must be more than 0 and no more than 100. "
                         "Type 80 for 80%, or 100 for no waste.")
    if item["pack_count"] is not None and (item["pack_count"] <= 0 or
                                           item["pack_count"] != int(item["pack_count"])):
        raise ValueError("Purchased pack must be a whole number more than 0, like 1 "
                         "(1 cs) or 4 (4 blk).")
    # 0.3.14: Case Ct, the middle tier of Bought As (1 cs x 6 cn x 2890 g).
    item["case_unit"] = (item["case_unit"] or "").strip() or None
    if item["case_count"] is not None and item["case_count"] <= 0:
        raise ValueError("Case Ct must be more than 0, like 6 (6 cn in the case), "
                         "or 1 when the pack holds just one.")
    if item["case_unit"] is not None:
        from . import units as _u
        if item["case_unit"] not in _u.COUNT:
            raise ValueError(f"Case Ct needs a count unit (cn, btl, pk, bg, slc, dz ...), "
                             f"not '{item['case_unit']}'.")
        if item["case_count"] is None:
            item["case_count"] = 1.0
    if item["case_count"] is None:
        item["case_unit"] = None
    # Can weights: each needs its own unit, and the drained weight cannot be more than the net.
    for k, label in (("net_weight", "Label net weight"), ("drained_weight", "Drained weight")):
        if item[k] is None:
            item[k + "_unit"] = None
        elif item[k + "_unit"] not in rules.WEIGHT_UNITS:
            raise ValueError(f"{label} needs a weight (g, kg, oz or lb), not "
                             f"'{item[k + '_unit']}'. Type what the label says it weighs, "
                             "like 1,150 g.")
    if item["net_weight"] is not None and item["drained_weight"] is not None:
        from . import units
        if (units.convert(item["drained_weight"], item["drained_weight_unit"], "g") >
                units.convert(item["net_weight"], item["net_weight_unit"], "g") + 1e-9):
            raise ValueError("The drained weight cannot be more than the net weight. "
                             "Check the two numbers and their units.")
    # "Vendor sells by": a case size = amount + unit, convertible to the item's own unit.
    if item["vendor_case_amount"] is None:
        item["vendor_case_unit"] = None
    elif not rules.is_house_made(item["area"]):
        from . import units
        if item["vendor_case_amount"] <= 0:
            raise ValueError("The vendor case size must be more than 0.")
        if item["vendor_case_unit"] not in rules.LINE_UNITS:
            raise ValueError("Pick a unit for the vendor case size.")
        try:
            units.convert(1.0, item["vendor_case_unit"], item["unit"], item["pack_count"])
        except units.UnitError:
            # 0.3.13: a pack word (case, box ...) is fine when the Bought-as row says what
            # is in it: 1 case of 12 kg on a kg item. Only a size that really cannot be
            # turned into this item's unit is refused.
            probe = dict(item)
            probe["vendor_case_amount"] = probe["vendor_case_unit"] = None
            # 0.3.15: when the item is counted in the outer pack itself (Sea Salt, On Hand in
            # bg, Bought As 1 bg x 1 x 20 kg) pack_order_info is None, but the Bought As row
            # still covers the item's unit. A stale hidden vendor case from before 0.3.13 is
            # then cleared instead of blocking Save.
            from . import costing as _costing
            covered = bool(rules.pack_order_info(probe)) or (
                _costing.pack_tiers(probe) is not None
                and not _costing.on_hand_fit_problem(probe))
            if not covered:
                raise ValueError(
                    f"The vendor case size ({item['vendor_case_unit']}) has to convert "
                    f"to this item's unit ({item['unit']}). Pick a matching unit.")
            item["vendor_case_amount"] = item["vendor_case_unit"] = None
    for k in ("vendor", "pack_size"):
        item[k] = (item[k] or "").strip() or None
    if item["pack_size"]:
        from . import units as _u
        if _u.normalize(item["pack_size"]) in rules.STANDARD_UNITS:
            item["pack_size"] = _u.normalize(item["pack_size"])
    if item["purchase_weight"] is None:
        item["weight_unit"] = None
    elif item["weight_unit"] not in rules.LINE_UNITS:
        # 0.3.8: any unit from the standard list: a weight, a volume or a count (a case
        # of 24, a bottle, a bag). The price is for that much.
        raise ValueError("Unit Size needs a unit from the list (g, kg, mL, L, ea, btl ...), "
                         f"not '{item['weight_unit'] or 'a blank unit'}'.")
    # 0.3.14: drained weight is typed for ONE inner container (one #10 cn), so it cannot be
    # more than what one container holds.
    if item["drained_weight"] is not None and item["purchase_weight"] is not None:
        from . import units as _u
        if _u.dimension(item["weight_unit"]) == "weight" and item["pack_count"]:
            per = (_u.convert(item["purchase_weight"], item["weight_unit"], "g")
                   / (item["pack_count"] * (item["case_count"] or 1)))
            if _u.convert(item["drained_weight"], item["drained_weight_unit"], "g") > per + 1e-6:
                raise ValueError(
                    "Drained weight is for ONE container and cannot be more than what one "
                    f"holds ({_u.fmt(per)} g). Type the drained weight of one can.")
    # 0.3.6 bar pours: a pour size is a volume, and only Bar items keep one.
    if item["pour_size"] is None or item["area"] != "Bar":
        item["pour_size"], item["pour_unit"] = None, None
    else:
        if item["pour_size"] <= 0:
            raise ValueError("Pour size must be more than 0, like 1.5 (fl oz) or 44 (mL).")
        if item["pour_unit"] not in rules.VOLUME_UNITS:
            raise ValueError("Pour size needs a volume (fl oz, mL ...), not "
                             f"'{item['pour_unit'] or 'a blank unit'}'.")
    # 0.3.6 SDS: only Chemical items keep a safety data sheet (a file or a web link).
    item["sds"] = ((item["sds"] or "").strip() or None) if item["area"] == "Chemical" else None
    if rules.is_house_made(item["area"]):
        # House-Made: no vendor/pack/price/par/yield. Never a par (spec section 5).
        for k in PURCHASED_ONLY:
            item[k] = None
        if item["recipe_id"] in ("", None):
            item["recipe_id"] = None
        else:
            item["recipe_id"] = int(item["recipe_id"])
        if item["cost_per"] is not None and item["cost_basis"] not in rules.COST_BASES:
            raise ValueError("Pick L or kg for the House-Made cost.")
        if item["cost_per"] is None:
            item["cost_basis"] = None
        # the older House-Made allergen box still counts; any named allergen sets it too
        item["allergen"] = 1 if (item["allergen"] or item["allergens"]) else 0
    else:
        for k in HOUSE_ONLY:
            item[k] = None
        item["allergen"] = 1 if item["allergens"] else 0   # 0.3.9: from the Allergens box
    return item



def _time_range(text):
    """0.3.18: '10-15', '10 - 15' or '10–15' -> '10-15'. None if it is not a range."""
    import re
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[-\u2013\u2014]\s*(\d+(?:[.,]\d+)?)\s*",
                     text or "")
    if not m:
        return None
    a, b = (x.replace(",", ".") for x in m.groups())
    return f"{a}-{b}"


class Database:
    def __init__(self, path=None):
        self.path = path or default_db_path()
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.migrate()

    def migrate(self):
        """Create missing tables and bring an older file up to the current layout.
        Safe to run again (also used right after a restore)."""
        # 0.3.14: one safety copy per upgrade. A file that needs several steps (new columns
        # AND new unit names) keeps the copy made before the FIRST change; a later step in
        # the same second used to overwrite it with a half-upgraded copy.
        self._upgrade_copy = None
        self.conn.executescript(SCHEMA_V2)
        self.conn.executescript(SCHEMA)
        cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(items)")]
        if "recipe_id" not in cols:  # upgrade a step-1 file in place
            self.conn.execute("ALTER TABLE items ADD COLUMN recipe_id INTEGER "
                              "REFERENCES recipes(id) ON DELETE SET NULL")
        if "vendor_case_amount" not in cols:  # upgrade a step-3 file in place
            self.conn.execute("ALTER TABLE items ADD COLUMN vendor_case_amount REAL")
            self.conn.execute("ALTER TABLE items ADD COLUMN vendor_case_unit TEXT")
        if "net_weight_unit" not in cols:  # upgrade a 0.3.0 file in place (can weight units)
            self.conn.execute("ALTER TABLE items ADD COLUMN net_weight_unit TEXT")
            self.conn.execute("ALTER TABLE items ADD COLUMN drained_weight_unit TEXT")
        rcols = [r["name"] for r in self.conn.execute("PRAGMA table_info(recipes)")]
        if rcols and "menu_price" not in rcols:  # upgrade a step-2 file in place
            self.conn.execute("ALTER TABLE recipes ADD COLUMN menu_price REAL")
        if "pour_size" not in cols:  # 0.3.6: bar pours and chemical SDS sheets
            self.conn.execute("ALTER TABLE items ADD COLUMN pour_size REAL")
            self.conn.execute("ALTER TABLE items ADD COLUMN pour_unit TEXT")
            self.conn.execute("ALTER TABLE items ADD COLUMN sds TEXT")
        self.conn.executescript(SCHEMA_YIELDS)
        if rcols and "yield_is_manual" not in rcols:  # 0.3.3: auto vs typed batch yield
            self.conn.execute("ALTER TABLE recipes ADD COLUMN yield_is_manual INTEGER "
                              "NOT NULL DEFAULT 0")
            # Keep a yield that was already typed: do not overwrite it with a new automatic sum.
            self.conn.execute("UPDATE recipes SET yield_is_manual=1 WHERE yield_amount IS NOT NULL")
        self.add_allergen_columns()
        self.add_prep_columns()
        self.add_menu_columns()
        self.add_case_columns()
        self.add_section_columns()
        self.rename_recipe_categories_once()
        self.rebuild_items_if_old()
        self.add_nutrition_columns()
        self.write_unit_names()
        self.seed_yields_once()
        self.conn.executescript(SCHEMA_CATERING)   # 0.3.17
        self.conn.executescript(SCHEMA_PULLS)      # 0.3.21: Daily Pull Sheet (new tables only)
        self.conn.executescript(SCHEMA_PL)         # 0.3.23: Prime Cost & P&L (new tables only)
        self.conn.executescript(SCHEMA_PL_PURCHASES)   # 0.3.24: Purchase Log (new table only)
        self.conn.executescript(SCHEMA_CONTACTS)     # 0.3.31: Contacts (new table only)
        self.split_contact_company_role()             # 0.3.31: Company and Job title
        self.migrate_pl_daily_invoices_once()     # 0.3.24: 0.3.23 daily invoice totals -> Purchase Log
        self.seed_pl_expenses_once()
        self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.conn.commit()

    # 0.3.7: every unit column that can hold "ml", and the 0.3.6 pack size label that had it.
    # 0.3.14: plus the Bought As pack word, the Case Ct unit and the Menu side unit.
    ML_COLUMNS = (("items", "unit"), ("items", "weight_unit"), ("items", "vendor_case_unit"),
                  ("items", "pour_unit"), ("recipes", "serving_unit"),
                  ("recipes", "yield_unit"), ("recipe_lines", "unit"),
                  ("items", "pack_size"), ("items", "case_unit"), ("menu_sides", "unit"))

    def safety_copy(self, prefix="before-upgrade-"):
        """A copy of the whole file in snapshots/, made right before an upgrade changes it."""
        if self.path == ":memory:":
            return None
        if prefix == "before-upgrade-" and getattr(self, "_upgrade_copy", None):
            return self._upgrade_copy           # already copied before this upgrade began
        import datetime
        folder = os.path.join(os.path.dirname(os.path.abspath(self.path)), "snapshots")
        os.makedirs(folder, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        path = os.path.join(folder, f"{prefix}{stamp}.db")
        out = sqlite3.connect(path)
        try:
            self.conn.backup(out)
        finally:
            out.close()
        if prefix == "before-upgrade-":
            self._upgrade_copy = path
        return path

    # 0.3.8: the old names an older file can hold, and the one name each is saved as now.
    # 0.3.14: the older long names (each, case, bottle ...) -> the short kitchen names.
    # Only an exact whole-cell match is renamed; a free-text pack label is left as typed.
    UNIT_RENAMES = (("ml", "mL"), ("ML", "mL"), ("Ml", "mL")) + tuple(sorted(
        (old, new) for old, new in _unitsmod.OLD_NAMES.items() if old != new))

    def write_unit_names(self):
        """0.3.7 / 0.3.8: a file from an older BrigadeOS that has an old unit name in it ("ml",
        "btl") is changed to the one name used now ("mL", "bottle"): same amount, same thing,
        only the name. A safety copy of the file is saved in snapshots/
        (before-upgrade-<date>.db) first. Runs in one transaction: any problem undoes all of
        it. A file with nothing old in it is not touched (and no copy is made)."""
        have = {t: {r["name"] for r in self.conn.execute(f"PRAGMA table_info({t})")}
                for t in ("items", "recipes", "recipe_lines", "menu_sides")}
        cols = [(t, c) for t, c in self.ML_COLUMNS if c in have.get(t, ())]
        olds = [o for o, _n in self.UNIT_RENAMES]
        marks = ",".join("?" * len(olds))
        found = any(self.conn.execute(f"SELECT 1 FROM {t} WHERE {c} IN ({marks}) LIMIT 1",
                                      olds).fetchone() for t, c in cols)
        if not found and "pack_size" in have["items"]:
            found = self.conn.execute("SELECT 1 FROM items WHERE pack_size GLOB '* ml bottle' "
                                      "LIMIT 1").fetchone() is not None
        if not found:
            return False
        self.conn.commit()
        self.safety_copy()
        try:
            for t, c in cols:
                for old, new in self.UNIT_RENAMES:
                    self.conn.execute(f"UPDATE {t} SET {c}=? WHERE {c}=?", (new, old))
            if "pack_size" in have["items"]:
                self.conn.execute("UPDATE items SET pack_size=REPLACE(pack_size, ' ml ', "
                                  "' mL ') WHERE pack_size GLOB '* ml bottle'")
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return True

    write_ml_as_mL = write_unit_names        # the 0.3.7 name

    def add_case_columns(self):
        """0.3.14: an older file gets items.case_count and items.case_unit (the Case Ct
        middle tier of Bought As: 1 cs x 6 cn x 2890 g). Every existing item keeps its
        Bought As exactly as it was (both start empty). A safety copy is saved first when
        the file has data, and it all runs in one transaction. Returns True when changed."""
        icols = {r["name"] for r in self.conn.execute("PRAGMA table_info(items)")}
        if "case_count" in icols and "case_unit" in icols:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            if "case_count" not in icols:
                self.conn.execute("ALTER TABLE items ADD COLUMN case_count REAL")
            if "case_unit" not in icols:
                self.conn.execute("ALTER TABLE items ADD COLUMN case_unit TEXT")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    # 0.3.9: what an older House-Made item with the allergen box ticked (but no names) shows.
    UNNAMED_ALLERGEN = "Allergen (not named yet)"

    def add_allergen_columns(self):
        """0.3.9: an older file gets items.allergens and recipes.cross_contact. A file with
        data in it is copied to snapshots/ (before-upgrade-<date>.db) first, and it all runs
        in one transaction: any problem undoes all of it. A House-Made item that had the old
        allergen box ticked gets "Allergen (not named yet)" so it still shows on its dishes
        until the real names are typed. Returns True when the file was changed."""
        icols = {r["name"] for r in self.conn.execute("PRAGMA table_info(items)")}
        rcols = {r["name"] for r in self.conn.execute("PRAGMA table_info(recipes)")}
        if "allergens" in icols and "cross_contact" in rcols:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            if "allergens" not in icols:
                self.conn.execute("ALTER TABLE items ADD COLUMN allergens TEXT")
                if "allergen" in icols:
                    self.conn.execute("UPDATE items SET allergens=? WHERE allergen=1 AND "
                                      "(allergens IS NULL OR allergens='')",
                                      (self.UNNAMED_ALLERGEN,))
            if "cross_contact" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN cross_contact TEXT")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    def add_prep_columns(self):
        """0.3.11: an older file gets recipes.portions_is_manual and recipes.is_prep.
        Existing dishes keep the portions already typed (the flag starts on, so opening
        a file does not rewrite portion cost). A safety copy is saved first when the
        file has data. Returns True when the file was changed."""
        rcols = {r["name"] for r in self.conn.execute("PRAGMA table_info(recipes)")}
        if "portions_is_manual" in rcols and "is_prep" in rcols:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            if "portions_is_manual" not in rcols:
                # DEFAULT 1: every existing dish keeps the portions the chef already typed.
                self.conn.execute("ALTER TABLE recipes ADD COLUMN portions_is_manual INTEGER "
                                  "NOT NULL DEFAULT 1")
            if "is_prep" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN is_prep INTEGER "
                                  "NOT NULL DEFAULT 0")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    def add_section_columns(self):
        """0.3.16: recipes.section (Mains ... Other), recipes.category (free text) and
        recipes.is_uncosted (Recipe Book). Every existing recipe gets Section Other, a blank
        Category and is_uncosted 0, so nothing moves or is lost (a ticked Prep / Batch box
        already decides its tab). A safety copy is saved first when the file has data."""
        rcols = {r["name"] for r in self.conn.execute("PRAGMA table_info(recipes)")}
        if {"section", "category", "is_uncosted"} <= rcols:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            if "section" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN section TEXT NOT NULL "
                                  "DEFAULT 'Other'")
            if "category" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN category TEXT")
            if "is_uncosted" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN is_uncosted INTEGER "
                                  "NOT NULL DEFAULT 0")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    CATEGORY_RENAMES = {"chicken": "Poultry", "bread": "Bread/Pastry"}

    def rename_recipe_categories_once(self):
        """Dec 8 2026: the Category list says "Poultry" instead of "Chicken" and
        "Bread/Pastry" instead of "Bread". Saved recipes whose Category is exactly one of the
        old names (any case, spaces around it ignored) get the new name, once per file. A
        "Chicken" typed again later is left alone, and no other Category is touched."""
        if self.get_setting("recipe_categories_renamed"):
            return 0
        changed = 0
        for old, new in self.CATEGORY_RENAMES.items():
            cur = self.conn.execute(
                "UPDATE recipes SET category=? WHERE lower(trim(category))=?", (new, old))
            changed += cur.rowcount
        self.conn.execute("INSERT INTO settings(key, value) VALUES('recipe_categories_renamed', '1') "
                          "ON CONFLICT(key) DO UPDATE SET value='1'")
        self.conn.commit()
        return changed

    def add_menu_columns(self):
        """0.3.12: recipes.is_batch plus the Menu and sales tables.
        Existing dishes stay a-la-carte (the flag starts off). A safety copy is
        saved first when the file has data. Returns True when the file was changed."""
        rcols = {r["name"] for r in self.conn.execute("PRAGMA table_info(recipes)")}
        tables = {r[0] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        have_all = ("is_batch" in rcols and "menu_items" in tables
                    and "menu_sides" in tables and "sales_periods" in tables
                    and "sales_units" in tables)
        if have_all:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            if "is_batch" not in rcols:
                self.conn.execute("ALTER TABLE recipes ADD COLUMN is_batch INTEGER "
                                  "NOT NULL DEFAULT 0")
            self.conn.executescript(SCHEMA_MENU)
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    NUTRITION_COLUMNS = (
        ("usda_fdc_id", "INTEGER"),
        ("usda_description", "TEXT"),
        ("nutr_kcal", "REAL"),
        ("nutr_protein", "REAL"),
        ("nutr_fat", "REAL"),
        ("nutr_carbs", "REAL"),
        ("nutr_sodium", "REAL"),
        ("nutr_basis", "TEXT"),
        ("nutr_grams_per_each", "REAL"),
        ("nutr_grams_per_ml", "REAL"),
        ("nutr_source", "TEXT"),
        ("label_serving_mode", "TEXT"),
        ("label_serving_text", "TEXT"),
        ("label_serving_weight", "REAL"),
        ("label_serving_unit", "TEXT"),
        ("label_kcal", "REAL"),
        ("label_protein", "REAL"),
        ("label_fat", "REAL"),
        ("label_carbs", "REAL"),
        ("label_sodium", "REAL"),
    )

    def add_nutrition_columns(self):
        """0.3.25: optional nutrition link and per-100 g values on items. Blank (NULL) means
        not linked, never zero. Uses ALTER TABLE on existing files after a safety copy."""
        icols = {r["name"] for r in self.conn.execute("PRAGMA table_info(items)")}
        missing = [(col, typ) for col, typ in self.NUTRITION_COLUMNS if col not in icols]
        if not missing:
            return False
        self.conn.commit()
        if self.has_data():
            self.safety_copy()
        try:
            self.conn.execute("BEGIN")
            for col, typ in missing:
                self.conn.execute(f"ALTER TABLE items ADD COLUMN {col} {typ}")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        return True

    def rebuild_items_if_old(self):
        """Files made before 0.3.2 lock the unit column to the old unit list. Rebuild the items
        table without that lock (every row, id and link kept), after saving a safety copy of
        the file. Nothing is lost: it all runs in one transaction that is undone on any error."""
        import re
        row = self.conn.execute("SELECT sql FROM sqlite_master WHERE type='table' "
                                "AND name='items'").fetchone()
        if not row or not re.search(r"unit\s+IN\s*\(", row["sql"] or "", re.I):
            return
        self.conn.commit()
        self.safety_copy()
        have = [r["name"] for r in self.conn.execute("PRAGMA table_info(items)")]
        new_cols = [c for c in ["id"] + ALL_FIELDS if c in have]
        cols = ",".join(new_cols)
        broken_before = len(self.conn.execute("PRAGMA foreign_key_check").fetchall())
        self.conn.execute("PRAGMA foreign_keys = OFF")
        try:
            # one transaction: any problem undoes all of it and the old table stays as it was
            self.conn.executescript(
                "BEGIN;" + items_sql("items_new") +
                f"INSERT INTO items_new({cols}) SELECT {cols} FROM items;"
                "DROP TABLE items; ALTER TABLE items_new RENAME TO items;")
            if len(self.conn.execute("PRAGMA foreign_key_check").fetchall()) > broken_before:
                raise sqlite3.IntegrityError("The upgrade would have broken a link between "
                                             "a dish and an item, so nothing was changed.")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        finally:
            self.conn.execute("PRAGMA foreign_keys = ON")

    def close(self):
        self.conn.close()

    def has_data(self):
        """True once there is anything worth backing up."""
        n = self.conn.execute("SELECT (SELECT COUNT(*) FROM items) + "
                              "(SELECT COUNT(*) FROM recipes)").fetchone()[0]
        if n:
            return True
        tables = {r[0] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "menu_items" in tables:
            return self.conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0] > 0
        return False

    # ---- settings -------------------------------------------------------
    def get_setting(self, key, default=None):
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute("INSERT INTO settings(key, value) VALUES(?, ?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.conn.commit()

    def currency(self):
        return self.get_setting("currency")

    def set_currency(self, choice):
        """Pick a currency: a code (USD, CAD, AUD, NZD, KRW, GBP, EUR), a line from the
        Settings list, or a sign on its own ($ = USD). It can be changed any time in Settings.
        Existing prices are NOT converted: they stay the numbers that were typed, so they must
        be re-entered. 0.3.9: the sign is kept as "currency" (what prices show) and the code
        as "currency_code", so CAD, AUD and NZD ($ too) are told apart."""
        code = rules.currency_code(choice)
        if code is None:
            raise ValueError("Pick a currency from the list (USD, CAD, AUD, NZD, KRW, GBP "
                             "or EUR).")
        self.set_setting("currency", rules.CURRENCY_CODES[code][0])
        self.set_setting("currency_code", code)

    def currency_code(self):
        """'CAD'. A file from before 0.3.9 has only the sign: $ reads as USD."""
        code = self.get_setting("currency_code")
        if code in rules.CURRENCY_CODES and \
                rules.CURRENCY_CODES[code][0] == self.currency():
            return code
        return rules.currency_code(self.currency()) if self.currency() else None

    def restaurant_name(self):
        return (self.get_setting("restaurant_name", "") or "").strip()

    def set_restaurant_name(self, name):
        self.set_setting("restaurant_name", (name or "").strip())

    def chef_notes(self):
        """0.3.19: the Chef's Notes pad (Conversion Quick Reference), kept exactly as typed.
        It lives in settings, so it is in every backup and comes back with a restore."""
        return self.get_setting("chef_notes", "") or ""

    def set_chef_notes(self, text):
        self.set_setting("chef_notes", text or "")

    def business_contact(self):
        """0.3.17: phone and email (one line) printed under the name on catering printouts."""
        return (self.get_setting("business_contact", "") or "").strip()

    def set_business_contact(self, text):
        self.set_setting("business_contact", (text or "").strip())

    def display_system(self):
        """0.3.15: 'Metric' (default) or 'U.S.'. Chosen in Settings. It sets which units the
        Edit Item Total line shows and where each dish's Show units box starts. Display only."""
        from . import units as _u
        v = self.get_setting("display_system", _u.DISPLAY_SYSTEMS[0])
        return v if v in _u.DISPLAY_SYSTEMS else _u.DISPLAY_SYSTEMS[0]

    def set_display_system(self, name):
        from . import units as _u
        if name not in _u.DISPLAY_SYSTEMS:
            raise ValueError("Pick Metric or U.S.")
        self.set_setting("display_system", name)

    def page_size(self):
        """A4 or Letter. Default A4. Saved so every PDF and printout uses it."""
        v = self.get_setting("page_size", "A4")
        return v if v in ("A4", "Letter") else "A4"

    def set_page_size(self, name):
        if name not in ("A4", "Letter"):
            raise ValueError("Pick A4 or Letter.")
        self.set_setting("page_size", name)

    # ---- items ----------------------------------------------------------
    def add_item(self, data):
        item = clean_item(data)
        cols = ",".join(ALL_FIELDS)
        marks = ",".join("?" for _ in ALL_FIELDS)
        cur = self.conn.execute(f"INSERT INTO items({cols}) VALUES({marks})",
                                [item[k] for k in ALL_FIELDS])
        self.conn.commit()
        return cur.lastrowid

    def update_item(self, item_id, data):
        item = clean_item(data)
        sets = ",".join(f"{k}=?" for k in ALL_FIELDS)
        cur = self.conn.execute(f"UPDATE items SET {sets} WHERE id=?",
                                [item[k] for k in ALL_FIELDS] + [item_id])
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That item no longer exists.")

    def set_item_nutrition(self, item_id, fdc_id, description, kcal, protein, fat, carbs, sodium,
                           basis="100g", grams_per_each=None, grams_per_ml=None):
        """Save a USDA food match and its per-100 g numbers on an inventory item."""
        cur = self.conn.execute(
            "UPDATE items SET usda_fdc_id=?, usda_description=?, "
            "nutr_kcal=?, nutr_protein=?, nutr_fat=?, nutr_carbs=?, nutr_sodium=?, "
            "nutr_basis=?, nutr_grams_per_each=?, nutr_grams_per_ml=?, "
            "nutr_source='usda', "
            "label_serving_mode=NULL, label_serving_text=NULL, "
            "label_serving_weight=NULL, label_serving_unit=NULL, "
            "label_kcal=NULL, label_protein=NULL, label_fat=NULL, "
            "label_carbs=NULL, label_sodium=NULL WHERE id=?",
            (fdc_id, description, kcal, protein, fat, carbs, sodium,
             basis, grams_per_each, grams_per_ml, item_id),
        )
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That item no longer exists.")

    def set_item_label_nutrition(
        self, item_id, serving_mode, serving_text, serving_weight, serving_unit,
        label_kcal, label_protein, label_fat, label_carbs, label_sodium,
        per100_kcal, per100_protein, per100_fat, per100_carbs, per100_sodium,
        basis="100g", grams_per_each=None,
    ):
        """Save nutrition entered from a package label (both raw inputs and per-100 values)."""
        cur = self.conn.execute(
            "UPDATE items SET usda_fdc_id=NULL, usda_description=NULL, "
            "nutr_kcal=?, nutr_protein=?, nutr_fat=?, nutr_carbs=?, nutr_sodium=?, "
            "nutr_basis=?, nutr_grams_per_each=?, nutr_grams_per_ml=NULL, "
            "nutr_source='label', "
            "label_serving_mode=?, label_serving_text=?, "
            "label_serving_weight=?, label_serving_unit=?, "
            "label_kcal=?, label_protein=?, label_fat=?, "
            "label_carbs=?, label_sodium=? WHERE id=?",
            (
                per100_kcal, per100_protein, per100_fat, per100_carbs, per100_sodium,
                basis, grams_per_each,
                serving_mode, serving_text, serving_weight, serving_unit,
                label_kcal, label_protein, label_fat, label_carbs, label_sodium,
                item_id,
            ),
        )
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That item no longer exists.")

    def clear_item_nutrition(self, item_id):
        """Clear an item's USDA link or label nutrition back to blank (not zero)."""
        cur = self.conn.execute(
            "UPDATE items SET usda_fdc_id=NULL, usda_description=NULL, "
            "nutr_kcal=NULL, nutr_protein=NULL, nutr_fat=NULL, nutr_carbs=NULL, "
            "nutr_sodium=NULL, nutr_basis=NULL, nutr_grams_per_each=NULL, "
            "nutr_grams_per_ml=NULL, nutr_source=NULL, "
            "label_serving_mode=NULL, label_serving_text=NULL, "
            "label_serving_weight=NULL, label_serving_unit=NULL, "
            "label_kcal=NULL, label_protein=NULL, label_fat=NULL, "
            "label_carbs=NULL, label_sodium=NULL WHERE id=?",
            (item_id,),
        )
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That item no longer exists.")

    def set_on_hand(self, item_id, value):
        """Inventory Count: typing an on-hand amount updates the item. Blank is refused."""
        if value is None or str(value).strip() == "":
            raise ValueError("Type the amount on hand (0 if there is none).")
        # Decimal commas follow the friendly_number rule (Dec 8 2026): "1,085" is a
        # thousands comma, "4,00" or "1,5" is refused instead of being read as 400 or 15.
        v = friendly_number("on_hand", value)
        cur = self.conn.execute("UPDATE items SET on_hand=? WHERE id=?", (v, item_id))
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That item no longer exists.")

    def delete_item(self, item_id):
        n = self.conn.execute("SELECT COUNT(DISTINCT recipe_id) FROM recipe_lines "
                              "WHERE item_id=?", (item_id,)).fetchone()[0]
        if n:
            raise ValueError(f"This item is used in {n} dish(es). Take it off those "
                             "dishes first, then delete it.")
        self.conn.execute("DELETE FROM items WHERE id=?", (item_id,))
        self.conn.commit()

    def get_item(self, item_id):
        row = self.conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return dict(row) if row else None

    def list_items(self, area=None):
        """Alphabetical by description (spec section 5)."""
        sql = "SELECT * FROM items"
        args = []
        if area:
            sql += " WHERE area=?"
            args.append(area)
        sql += " ORDER BY description COLLATE NOCASE, id"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def house_item_for_recipe(self, recipe_id):
        row = self.conn.execute("SELECT * FROM items WHERE recipe_id=? ORDER BY id",
                                (recipe_id,)).fetchone()
        return dict(row) if row else None

    # ---- yields reference page (0.3.6) -------------------------------------
    def seed_yields_once(self):
        """Fill the Yields page with the starting list the first time only. A row the user
        deleted or changed is never put back, even after an upgrade."""
        if self.get_setting("yields_seeded"):
            return
        for r in seed_rows():
            self.conn.execute("INSERT INTO yields(category, item, trim_pct, cooked_pct, source, "
                              "notes) VALUES(?,?,?,?,?,?)", [r[k] for k in YIELD_FIELDS])
        self.conn.execute("INSERT INTO settings(key, value) VALUES('yields_seeded', '1') "
                          "ON CONFLICT(key) DO UPDATE SET value='1'")

    def list_yields(self, category=None):
        sql, args = "SELECT * FROM yields", []
        if category:
            sql += " WHERE category=?"
            args.append(category)
        sql += " ORDER BY item COLLATE NOCASE, id"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def get_yield(self, yield_id):
        row = self.conn.execute("SELECT * FROM yields WHERE id=?", (yield_id,)).fetchone()
        return dict(row) if row else None

    def add_yield(self, data):
        row = clean_yield(data)
        cur = self.conn.execute(f"INSERT INTO yields({','.join(YIELD_FIELDS)}) VALUES"
                                f"({','.join('?' for _ in YIELD_FIELDS)})",
                                [row[k] for k in YIELD_FIELDS])
        self.conn.commit()
        return cur.lastrowid

    def update_yield(self, yield_id, data):
        row = clean_yield(data)
        cur = self.conn.execute(f"UPDATE yields SET {','.join(k + '=?' for k in YIELD_FIELDS)} "
                                "WHERE id=?", [row[k] for k in YIELD_FIELDS] + [yield_id])
        self.conn.commit()
        if cur.rowcount == 0:
            raise ValueError("That yield row no longer exists.")

    def delete_yield(self, yield_id):
        self.conn.execute("DELETE FROM yields WHERE id=?", (yield_id,))
        self.conn.commit()

    # ---- recipes (one record, two views) ---------------------------------
    RECIPE_FIELDS = ["name", "station", "notes", "portions", "serving_size", "serving_unit",
                     "prepared_by", "q_factor_pct", "cogs_pct", "menu_price", "yield_amount",
                     "yield_unit", "yield_is_manual", "holding_temp", "holding_temp_unit",
                     "main_line_id", "cross_contact", "portions_is_manual", "is_prep",
                     "is_batch", "section", "category", "is_uncosted"]

    # ---- 0.3.20: Copy as New Dish ------------------------------------------
    @staticmethod
    def name_key(name):
        """A recipe name for comparing: capitals and extra spaces do not count."""
        return " ".join((name or "").split()).casefold()

    def recipe_name_taken(self, name, book=False):
        """The saved recipe whose name matches 'name' (any capitals, any extra spaces), or
        None. Looks in Recipe Manager / Cost Cards, or in the Recipe Book when book=True."""
        key = self.name_key(name)
        rows = self.list_book_recipes() if book else self.list_recipes()
        for r in rows:
            if self.name_key(r["name"]) == key:
                return r
        return None

    def copy_name_for(self, recipe_id):
        """The name a copy starts with: '<name> (copy)', or '<name> (copy 2)', '(copy 3)'...
        when that name is already used."""
        r = self.get_recipe(recipe_id)
        book = bool(r.get("is_uncosted"))
        if self.recipe_name_taken(f"{r['name']} (copy)", book) is None:
            return f"{r['name']} (copy)"
        n = 2
        while self.recipe_name_taken(f"{r['name']} (copy {n})", book) is not None:
            n += 1
        return f"{r['name']} (copy {n})"

    def copy_recipe(self, recipe_id, new_name):
        """Copy a recipe into a new recipe called new_name. Copies the ingredient lines
        (in order), the method steps, and the recipe's settings (portions, yields, Station,
        Category, Section, Prep and Batch ticks, Q-factor, COGS, menu price, notes...).
        The Scale main item is pointed at the matching line of the copy. NOT copied: the
        House-Made inventory link, Menu items and catering lines, which stay with the
        original. The original is not changed. Returns the new recipe id.
        Raises ValueError for a blank name or a name already used."""
        src = self.get_recipe(recipe_id)
        if src is None:
            raise ValueError("That recipe no longer exists.")
        name = (new_name or "").strip()
        if not name:
            raise ValueError("Please enter a dish name.")
        book = bool(src.get("is_uncosted"))
        taken = self.recipe_name_taken(name, book)
        if taken is not None:
            where = "the Recipe Book" if book else "Recipe Manager"
            raise ValueError(f"A recipe called '{taken['name']}' is already in {where}.\n"
                             "Pick another name.")
        fields = {k: src[k] for k in self.RECIPE_FIELDS if k not in ("name", "main_line_id")}
        new_id = self.add_recipe(name, **fields)
        try:
            line_map = {}
            for ln in self.list_lines(recipe_id):
                cur = self.conn.execute(
                    "INSERT INTO recipe_lines(recipe_id, position, kind, item_id, amount, unit, "
                    "text) VALUES(?,?,?,?,?,?,?)",
                    (new_id, ln["position"], ln["kind"], ln["item_id"], ln["amount"],
                     ln["unit"], ln["text"]))
                line_map[ln["id"]] = cur.lastrowid
            for st in self.list_steps(recipe_id):
                self.conn.execute(
                    "INSERT INTO method_steps(recipe_id, position, text, temp, temp_unit, time, "
                    "time_unit) VALUES(?,?,?,?,?,?,?)",
                    (new_id, st["position"], st["text"], st["temp"], st["temp_unit"],
                     st["time"], st["time_unit"]))
            if src.get("main_line_id") in line_map:
                self.conn.execute("UPDATE recipes SET main_line_id=? WHERE id=?",
                                  (line_map[src["main_line_id"]], new_id))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            self.delete_recipe(new_id)
            raise
        return new_id

    def add_recipe(self, name="New dish", default="New dish", **fields):
        cur = self.conn.execute("INSERT INTO recipes(name) VALUES(?)", ((name or "").strip()
                                                                        or default,))
        self.conn.commit()
        # 0.3.11: a new dish starts on automatic portions, unless the caller already
        # typed a portion count (those keep what was passed).
        fields = dict(fields)
        if "portions_is_manual" not in fields:
            fields["portions_is_manual"] = 1 if "portions" in fields else 0
        if fields:
            self.update_recipe(cur.lastrowid, **fields)
        return cur.lastrowid

    def update_recipe(self, recipe_id, **fields):
        clean = {}
        for k, v in fields.items():
            if k not in self.RECIPE_FIELDS:
                raise KeyError(k)
            if k in ("portions", "serving_size", "q_factor_pct", "cogs_pct", "menu_price",
                     "yield_amount", "holding_temp"):
                if v in ("", None) or (isinstance(v, str) and not v.strip()):
                    v = None
                else:
                    v = friendly_number(k, v, allow_negative=(k == "holding_temp"))
                if k == "portions" and (v is None or v <= 0):
                    raise ValueError("Portions must be more than 0.")
                if k == "q_factor_pct" and (v is None or v < 0):
                    raise ValueError("Q-factor % cannot be blank or negative.")
                if k == "cogs_pct" and (v is None or not 0 < v <= 100):
                    raise ValueError("COGS % must be more than 0 and no more than 100.")
                if k in ("serving_size", "yield_amount", "menu_price") and v is not None and v <= 0:
                    raise ValueError(f"{FIELD_LABELS[k][0]} must be more than 0.")
            elif k == "name":
                v = (v or "").strip()
                if not v:
                    raise ValueError("Please enter a dish name.")
            elif k in ("station", "notes", "prepared_by"):
                v = v if (v or "").strip() else None
            elif k == "category":                       # 0.3.16: free text, any case
                v = (v or "").strip() or None
            elif k == "section":                        # 0.3.16: one of the Section names
                v = (v or "").strip() or "Other"
                match = [x for x in rules.RECIPE_SECTIONS if x.casefold() == v.casefold()]
                if not match:
                    raise ValueError("Pick a Section from the list: "
                                     + ", ".join(rules.RECIPE_SECTIONS) + ".")
                v = match[0]
            elif k in ("serving_unit", "yield_unit"):
                from . import units as _units
                v = None if _units.blank_unit(v) else _units.normalize(v)
                if v is not None and v not in rules.LINE_UNITS:
                    raise ValueError("Pick a unit from the list.")
            elif k in ("yield_is_manual", "portions_is_manual", "is_prep", "is_batch",
                       "is_uncosted"):
                v = 1 if v else 0
            clean[k] = v
        if not clean:
            return
        # Prep and Batch / Catering are mutually exclusive.
        if clean.get("is_prep"):
            clean["is_batch"] = 0
        elif clean.get("is_batch"):
            clean["is_prep"] = 0
        # A yield amount typed through older callers (or the API) is a typed yield, unless
        # this same call set yield_is_manual itself (the screens always pass both).
        if "yield_amount" in clean and "yield_is_manual" not in clean:
            clean["yield_is_manual"] = 0 if clean["yield_amount"] is None else 1
        sets = ",".join(f"{k}=?" for k in clean)
        self.conn.execute(f"UPDATE recipes SET {sets} WHERE id=?",
                          list(clean.values()) + [recipe_id])
        if "menu_price" in clean:
            self.sync_menu_price_from_recipe(recipe_id, clean["menu_price"])
        self.conn.commit()

    def sync_menu_price_from_recipe(self, recipe_id, price):
        """0.3.13: the Cost Card's Menu Price is also the Menu price of every Menu item made
        from that recipe that has NO included sides. A combo (with sides) keeps its own price."""
        self.conn.execute(
            "UPDATE menu_items SET menu_price=? WHERE recipe_id=? AND menu_price IS NOT ? "
            "AND id NOT IN (SELECT menu_item_id FROM menu_sides)", (price, recipe_id, price))

    def sync_recipe_price_from_menu(self, menu_item_id, price):
        """0.3.13: the other way. A Menu item with a recipe and no included sides passes its
        Menu Price back to that recipe's Cost Card, and on to any other side-less Menu item
        made from the same recipe. Returns True when the recipe was changed."""
        row = self.conn.execute("SELECT recipe_id FROM menu_items WHERE id=?",
                                (menu_item_id,)).fetchone()
        if not row or not row["recipe_id"]:
            return False
        if self.conn.execute("SELECT 1 FROM menu_sides WHERE menu_item_id=? LIMIT 1",
                             (menu_item_id,)).fetchone():
            return False
        rid = row["recipe_id"]
        self.conn.execute("UPDATE recipes SET menu_price=? WHERE id=?", (price, rid))
        self.sync_menu_price_from_recipe(rid, price)
        self.conn.commit()
        return True

    def get_recipe(self, recipe_id):
        row = self.conn.execute("SELECT * FROM recipes WHERE id=?", (recipe_id,)).fetchone()
        return dict(row) if row else None

    def list_recipes(self):
        """The costed recipes (Recipe Manager, Cost Cards, Menu). 0.3.16: Recipe Book
        (uncosted) recipes are never in this list; see list_book_recipes."""
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM recipes WHERE is_uncosted=0 ORDER BY name COLLATE NOCASE, id")]

    def list_book_recipes(self):
        """0.3.16: the Recipe Book (uncosted) recipes."""
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM recipes WHERE is_uncosted=1 ORDER BY name COLLATE NOCASE, id")]

    def delete_recipe(self, recipe_id):
        self.conn.execute("DELETE FROM recipes WHERE id=?", (recipe_id,))
        self.conn.commit()

    # lines: costed lines are shared by both views; text lines are Recipe view only.
    def _next_pos(self, table, recipe_id):
        return self.conn.execute(f"SELECT COALESCE(MAX(position), 0) + 1 FROM {table} "
                                 "WHERE recipe_id=?", (recipe_id,)).fetchone()[0]

    def _clean_costed(self, recipe_id, item_id, amount, unit):
        from . import units
        item = self.get_item(item_id)
        if item is None:
            raise ValueError("Pick an inventory item.")
        if item.get("recipe_id") == recipe_id:
            raise ValueError("A dish cannot use its own House-Made item.")
        if amount is None or str(amount).strip() == "":
            raise ValueError("Type the amount, like 2.")
        amount = friendly_number("amount", amount)
        if amount <= 0:
            raise ValueError("Amount must be more than 0.")
        if unit not in rules.LINE_UNITS:
            raise ValueError("Pick a unit from the list.")
        units.dimension(unit, item.get("pack_count"))
        return amount

    def add_costed_line(self, recipe_id, item_id, amount, unit):
        from . import units as _units
        unit = _units.normalize(unit)
        amount = self._clean_costed(recipe_id, item_id, amount, unit)
        cur = self.conn.execute(
            "INSERT INTO recipe_lines(recipe_id, position, kind, item_id, amount, unit) "
            "VALUES(?,?,?,?,?,?)",
            (recipe_id, self._next_pos("recipe_lines", recipe_id), "costed", item_id,
             amount, unit))
        self.conn.commit()
        return cur.lastrowid

    @staticmethod
    def _clean_text_amount(amount, unit):
        """An uncosted line may carry an amount and a unit (both or neither)."""
        from . import units as _units
        blank = amount is None or (isinstance(amount, str) and not amount.strip())
        unit = _units.normalize((unit or "").strip()) or None
        if blank:
            if unit:
                raise ValueError("Type the amount that goes with the unit, or clear the unit.")
            return None, None
        amount = friendly_number("amount", amount)
        if amount <= 0:
            raise ValueError("Amount must be more than 0.")
        if unit not in rules.LINE_UNITS:
            raise ValueError("Pick a unit for the amount from the list.")
        return amount, unit

    def add_text_line(self, recipe_id, text, amount=None, unit=None):
        text = (text or "").strip()
        if not text:
            raise ValueError("Type the line, for example 'salt and pepper to taste'.")
        amount, unit = self._clean_text_amount(amount, unit)
        cur = self.conn.execute(
            "INSERT INTO recipe_lines(recipe_id, position, kind, text, amount, unit) "
            "VALUES(?,?,?,?,?,?)",
            (recipe_id, self._next_pos("recipe_lines", recipe_id), "text", text, amount, unit))
        self.conn.commit()
        return cur.lastrowid

    def update_line(self, line_id, item_id=None, amount=None, unit=None, text=None):
        line = self.get_line(line_id)
        if line["kind"] == "costed":
            item_id = item_id if item_id is not None else line["item_id"]
            amount = amount if amount is not None else line["amount"]
            from . import units as _units
            unit = _units.normalize(unit or line["unit"])
            amount = self._clean_costed(line["recipe_id"], item_id, amount, unit)
            self.conn.execute("UPDATE recipe_lines SET item_id=?, amount=?, unit=? WHERE id=?",
                              (item_id, amount, unit, line_id))
        else:
            text = (text or "").strip()
            if not text:
                raise ValueError("The line cannot be blank.")
            if amount is None and unit is None:       # old callers: keep the amount as it is
                amount, unit = line["amount"], line["unit"]
            else:
                amount, unit = self._clean_text_amount(amount, unit)
            self.conn.execute("UPDATE recipe_lines SET text=?, amount=?, unit=? WHERE id=?",
                              (text, amount, unit, line_id))
        self.conn.commit()

    def get_line(self, line_id):
        row = self.conn.execute("SELECT * FROM recipe_lines WHERE id=?", (line_id,)).fetchone()
        return dict(row) if row else None

    def delete_line(self, line_id):
        line = self.get_line(line_id)
        if line:
            self.conn.execute("UPDATE recipes SET main_line_id=NULL WHERE main_line_id=?",
                              (line_id,))
            self.conn.execute("DELETE FROM recipe_lines WHERE id=?", (line_id,))
            self.conn.commit()

    def list_lines(self, recipe_id, kind=None):
        sql = "SELECT * FROM recipe_lines WHERE recipe_id=?"
        args = [recipe_id]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY position, id", args)]

    def move(self, table, row_id, delta):
        """Swap a line or step with its neighbour (delta -1 up, +1 down)."""
        assert table in ("recipe_lines", "method_steps")
        row = self.conn.execute(f"SELECT * FROM {table} WHERE id=?", (row_id,)).fetchone()
        rows = [dict(r) for r in self.conn.execute(
            f"SELECT id, position FROM {table} WHERE recipe_id=? ORDER BY position, id",
            (row["recipe_id"],))]
        ids = [r["id"] for r in rows]
        i = ids.index(row_id)
        j = i + delta
        if not 0 <= j < len(ids):
            return
        ids[i], ids[j] = ids[j], ids[i]
        for pos, rid in enumerate(ids, 1):
            self.conn.execute(f"UPDATE {table} SET position=? WHERE id=?", (pos, rid))
        self.conn.commit()

    def set_main_line(self, recipe_id, line_id):
        line = self.get_line(line_id) if line_id else None
        if line_id and (not line or line["recipe_id"] != recipe_id or line["kind"] != "costed"):
            raise ValueError("The main item must be a costed ingredient of this dish.")
        self.conn.execute("UPDATE recipes SET main_line_id=? WHERE id=?", (line_id, recipe_id))
        self.conn.commit()

    # method steps
    def _clean_step(self, text, temp, temp_unit, time, time_unit):
        from . import units
        text = (text or "").strip()
        if not text:
            raise ValueError("Type the step.")
        out = []
        for name, v, u, allowed in (("Temperature", temp, temp_unit, units.TEMP_UNITS),
                                    ("Time", time, time_unit, units.TIME_UNITS)):
            if v in ("", None):
                out += [None, None]
                continue
            if name == "Time" and isinstance(v, str):
                rng = _time_range(v)
                if rng is not None:
                    # 0.3.18: a range like 10-15 is kept as typed text (the time column
                    # holds text as well as numbers). Display only, like a plain time.
                    if u not in allowed:
                        raise ValueError(f"Pick a unit for the {name.lower()}.")
                    out += [rng, u]
                    continue
            try:
                v = float(v)
            except (TypeError, ValueError):
                if name == "Time":
                    raise ValueError("Time must be a number or a range like 10-15.")
                raise ValueError(f"{name} must be a number.")
            if name == "Time" and v < 0:
                raise ValueError("Time cannot be negative.")
            if u not in allowed:
                raise ValueError(f"Pick a unit for the {name.lower()}.")
            out += [v, u]
        return [text] + out

    def add_step(self, recipe_id, text, temp=None, temp_unit=None, time=None, time_unit=None):
        vals = self._clean_step(text, temp, temp_unit, time, time_unit)
        cur = self.conn.execute(
            "INSERT INTO method_steps(recipe_id, position, text, temp, temp_unit, time, "
            "time_unit) VALUES(?,?,?,?,?,?,?)",
            [recipe_id, self._next_pos("method_steps", recipe_id)] + vals)
        self.conn.commit()
        return cur.lastrowid

    def insert_step(self, recipe_id, ref_step_id, where, text, temp=None, temp_unit=None,
                    time=None, time_unit=None):
        """Add a step directly above or below an existing one ("above" / "below")."""
        if where not in ("above", "below"):
            raise ValueError("Insert above or below.")
        ids = [s["id"] for s in self.list_steps(recipe_id)]
        if ref_step_id not in ids:
            raise ValueError("That step no longer exists.")
        new_id = self.add_step(recipe_id, text, temp, temp_unit, time, time_unit)
        ids.insert(ids.index(ref_step_id) + (0 if where == "above" else 1), new_id)
        for pos, sid in enumerate(ids, 1):
            self.conn.execute("UPDATE method_steps SET position=? WHERE id=?", (pos, sid))
        self.conn.commit()
        return new_id

    def place_line(self, line_id, ref_line_id, where):
        """0.3.8: move a recipe line to directly above or below another one (Insert Above /
        Insert Below on the right-click menu)."""
        if where not in ("above", "below"):
            raise ValueError("Insert above or below.")
        row = self.conn.execute("SELECT recipe_id FROM recipe_lines WHERE id=?",
                                (line_id,)).fetchone()
        if row is None:
            raise ValueError("That line no longer exists.")
        ids = [r["id"] for r in self.conn.execute(
            "SELECT id FROM recipe_lines WHERE recipe_id=? ORDER BY position, id",
            (row["recipe_id"],))]
        if ref_line_id not in ids or ref_line_id == line_id:
            return
        ids.remove(line_id)
        ids.insert(ids.index(ref_line_id) + (0 if where == "above" else 1), line_id)
        for pos, lid in enumerate(ids, 1):
            self.conn.execute("UPDATE recipe_lines SET position=? WHERE id=?", (pos, lid))
        self.conn.commit()

    def update_step(self, step_id, text, temp=None, temp_unit=None, time=None, time_unit=None):
        vals = self._clean_step(text, temp, temp_unit, time, time_unit)
        self.conn.execute("UPDATE method_steps SET text=?, temp=?, temp_unit=?, time=?, "
                          "time_unit=? WHERE id=?", vals + [step_id])
        self.conn.commit()

    def delete_step(self, step_id):
        self.conn.execute("DELETE FROM method_steps WHERE id=?", (step_id,))
        self.conn.commit()

    def list_steps(self, recipe_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM method_steps WHERE recipe_id=? ORDER BY position, id", (recipe_id,))]

    # ---- menu items and sales periods (0.3.12) --------------------------
    MENU_FIELDS = ["name", "section", "recipe_id", "item_id", "menu_price", "extra_allergens",
                   "position"]

    def _clean_menu(self, fields, require_name=True):
        from . import menu as _menu, units as _units
        clean = {}
        for k, v in fields.items():
            if k not in self.MENU_FIELDS:
                raise KeyError(k)
            if k == "name":
                v = (v or "").strip()
                if require_name and not v:
                    raise ValueError("Please enter a menu name.")
            elif k == "section":
                v = (v or "").strip()
                if v not in _menu.SECTIONS:
                    raise ValueError("Pick a menu section from the list.")
            elif k in ("recipe_id", "item_id", "position"):
                if v in ("", None):
                    v = None if k != "position" else 0
                else:
                    v = int(v)
            elif k == "menu_price":
                if v in ("", None) or (isinstance(v, str) and not v.strip()):
                    v = None
                else:
                    v = friendly_number("menu_price", v)
                    if v is not None and v <= 0:
                        raise ValueError("Menu price must be more than 0.")
            elif k == "extra_allergens":
                v = rules.join_allergens(rules.split_allergens(v or ""))
            clean[k] = v
        if "recipe_id" in clean and "item_id" not in clean and clean.get("recipe_id"):
            clean["item_id"] = None
        if "item_id" in clean and "recipe_id" not in clean and clean.get("item_id"):
            clean["recipe_id"] = None
        if clean.get("recipe_id") and clean.get("item_id"):
            raise ValueError("Pick a main recipe or an inventory item, not both.")
        return clean

    def add_menu_item(self, name="New menu item", **fields):
        fields = dict(fields)
        fields["name"] = (name or fields.get("name") or "").strip() or "New menu item"
        if "section" not in fields:
            fields["section"] = "Mains"
        if "extra_allergens" not in fields:
            fields["extra_allergens"] = ""
        if "position" not in fields:
            last = self.conn.execute(
                "SELECT COALESCE(MAX(position), 0) FROM menu_items WHERE section=?",
                (fields.get("section") or "Mains",)).fetchone()[0]
            fields["position"] = last + 1
        clean = self._clean_menu(fields)
        cols = ",".join(clean)
        marks = ",".join("?" * len(clean))
        cur = self.conn.execute(f"INSERT INTO menu_items({cols}) VALUES({marks})",
                                list(clean.values()))
        self.conn.commit()
        # a new item has no sides yet: its price and its recipe's price go together
        if clean.get("recipe_id") and clean.get("menu_price") is not None:
            self.sync_recipe_price_from_menu(cur.lastrowid, clean["menu_price"])
        return cur.lastrowid

    def update_menu_item(self, menu_item_id, **fields):
        clean = self._clean_menu(fields, require_name="name" in fields)
        if not clean:
            return
        before = self.get_menu_item(menu_item_id)
        sets = ",".join(f"{k}=?" for k in clean)
        self.conn.execute(f"UPDATE menu_items SET {sets} WHERE id=?",
                          list(clean.values()) + [menu_item_id])
        self.conn.commit()
        # 0.3.13: a changed Menu Price on an item with a recipe and no sides goes to the
        # Cost Card too (see sync_recipe_price_from_menu). An unchanged price never does.
        if before and "menu_price" in clean and clean["menu_price"] != before.get("menu_price"):
            self.sync_recipe_price_from_menu(menu_item_id, clean["menu_price"])

    def get_menu_item(self, menu_item_id):
        row = self.conn.execute("SELECT * FROM menu_items WHERE id=?", (menu_item_id,)).fetchone()
        return dict(row) if row else None

    def list_menu_items(self, section=None):
        if section:
            rows = self.conn.execute(
                "SELECT * FROM menu_items WHERE section=? ORDER BY position, name, id",
                (section,))
        else:
            rows = self.conn.execute(
                "SELECT * FROM menu_items ORDER BY section, position, name, id")
        return [dict(r) for r in rows]

    def delete_menu_item(self, menu_item_id):
        self.conn.execute("DELETE FROM menu_items WHERE id=?", (menu_item_id,))
        self.conn.commit()

    def add_menu_side(self, menu_item_id, recipe_id=None, item_id=None, amount=None, unit=""):
        if recipe_id and item_id:
            raise ValueError("A side is a recipe or an inventory item, not both.")
        if not recipe_id and not item_id:
            raise ValueError("Pick a side from Cost Cards or Inventory.")
        unit = _unitsmod.normalize(unit or "")
        if amount in ("", None) or (isinstance(amount, str) and not str(amount).strip()):
            amount = None
        else:
            amount = friendly_number("amount", amount)
            if amount is not None and amount <= 0:
                raise ValueError("Amount must be more than 0.")
        unit = (unit or "").strip()
        last = self.conn.execute(
            "SELECT COALESCE(MAX(position), 0) FROM menu_sides WHERE menu_item_id=?",
            (menu_item_id,)).fetchone()[0]
        cur = self.conn.execute(
            "INSERT INTO menu_sides(menu_item_id, position, recipe_id, item_id, amount, unit) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            (menu_item_id, last + 1, recipe_id, item_id, amount, unit))
        self.conn.commit()
        return cur.lastrowid

    def update_menu_side(self, side_id, **fields):
        allowed = {"recipe_id", "item_id", "amount", "unit", "position"}
        clean = {}
        for k, v in fields.items():
            if k not in allowed:
                raise KeyError(k)
            if k == "amount":
                if v in ("", None) or (isinstance(v, str) and not str(v).strip()):
                    v = None
                else:
                    v = friendly_number("amount", v)
                    if v is not None and v <= 0:
                        raise ValueError("Amount must be more than 0.")
            elif k == "unit":
                v = _unitsmod.normalize((v or "").strip())
            elif k in ("recipe_id", "item_id", "position"):
                v = None if v in ("", None) else int(v)
            clean[k] = v
        if not clean:
            return
        sets = ",".join(f"{k}=?" for k in clean)
        self.conn.execute(f"UPDATE menu_sides SET {sets} WHERE id=?",
                          list(clean.values()) + [side_id])
        self.conn.commit()

    def list_menu_sides(self, menu_item_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM menu_sides WHERE menu_item_id=? ORDER BY position, id",
            (menu_item_id,))]

    def delete_menu_side(self, side_id):
        self.conn.execute("DELETE FROM menu_sides WHERE id=?", (side_id,))
        self.conn.commit()

    def add_sales_period(self, name):
        name = (name or "").strip()
        if not name:
            raise ValueError("Please enter a sales period name, like Dec 2026.")
        existing = self.conn.execute(
            "SELECT id FROM sales_periods WHERE name=?", (name,)).fetchone()
        if existing:
            return existing["id"]
        cur = self.conn.execute("INSERT INTO sales_periods(name) VALUES(?)", (name,))
        self.conn.commit()
        return cur.lastrowid

    def list_sales_periods(self):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM sales_periods ORDER BY id DESC")]

    def get_sales_period(self, period_id):
        if not period_id:
            return None
        row = self.conn.execute("SELECT * FROM sales_periods WHERE id=?", (period_id,)).fetchone()
        return dict(row) if row else None

    def delete_sales_period(self, period_id):
        self.conn.execute("DELETE FROM sales_periods WHERE id=?", (period_id,))
        if str(self.get_setting("sales_period_id") or "") == str(period_id):
            self.set_setting("sales_period_id", "")
        self.conn.commit()

    def set_units_sold(self, period_id, menu_item_id, units_sold):
        if units_sold in ("", None) or (isinstance(units_sold, str) and not str(units_sold).strip()):
            units_sold = 0
        else:
            units_sold = friendly_number("units_sold", units_sold)
            if units_sold < 0:
                raise ValueError("Units sold cannot be negative.")
        self.conn.execute(
            "INSERT INTO sales_units(period_id, menu_item_id, units_sold) VALUES(?, ?, ?) "
            "ON CONFLICT(period_id, menu_item_id) DO UPDATE SET units_sold=excluded.units_sold",
            (period_id, menu_item_id, units_sold))
        self.conn.commit()

    def get_units_sold(self, period_id, menu_item_id):
        if not period_id:
            return None
        row = self.conn.execute(
            "SELECT units_sold FROM sales_units WHERE period_id=? AND menu_item_id=?",
            (period_id, menu_item_id)).fetchone()
        return row["units_sold"] if row else None

    def list_sales(self, period_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM sales_units WHERE period_id=?", (period_id,))]

    def active_sales_period_id(self):
        raw = self.get_setting("sales_period_id")
        if not raw:
            return None
        try:
            pid = int(raw)
        except (TypeError, ValueError):
            return None
        return pid if self.get_sales_period(pid) else None

    def set_active_sales_period(self, period_id):
        self.set_setting("sales_period_id", "" if not period_id else str(int(period_id)))

    # ---- 0.3.17: catering events and checklists ---------------------------
    def save_event(self, data, event_id=None, is_template=None):
        """Insert or update one catering event (data is the event dict). Returns its id."""
        import datetime
        import json
        name = (data.get("event_name") or "").strip() or "Untitled event"
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        blob = json.dumps(data, ensure_ascii=False)
        if event_id and self.get_event(event_id):
            if is_template is None:
                self.conn.execute("UPDATE catering_events SET name=?, data=?, updated=? "
                                  "WHERE id=?", (name, blob, now, event_id))
            else:
                self.conn.execute("UPDATE catering_events SET name=?, data=?, updated=?, "
                                  "is_template=? WHERE id=?",
                                  (name, blob, now, 1 if is_template else 0, event_id))
            self.conn.commit()
            return event_id
        cur = self.conn.execute(
            "INSERT INTO catering_events(name, is_template, data, updated) VALUES(?,?,?,?)",
            (name, 1 if is_template else 0, blob, now))
        self.conn.commit()
        return cur.lastrowid

    def get_event(self, event_id):
        import json
        row = self.conn.execute("SELECT * FROM catering_events WHERE id=?",
                                (event_id,)).fetchone()
        if not row:
            return None
        out = dict(row)
        try:
            out["data"] = json.loads(row["data"] or "{}")
        except ValueError:
            out["data"] = {}
        return out

    def list_events(self, templates=None):
        """Saved events, newest change first. templates=True/False narrows the list."""
        sql = "SELECT id FROM catering_events"
        args = ()
        if templates is not None:
            sql += " WHERE is_template=?"
            args = (1 if templates else 0,)
        sql += " ORDER BY updated DESC, id DESC"
        return [self.get_event(r["id"]) for r in self.conn.execute(sql, args)]

    def delete_event(self, event_id):
        self.conn.execute("DELETE FROM catering_events WHERE id=?", (event_id,))
        self.conn.commit()

    def add_checklist(self, name, rows=None):
        import json
        name = (name or "").strip()
        if not name:
            raise ValueError("Give the checklist a name, like Drop-off or Full Service.")
        pos = self.conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM "
                                "catering_checklists").fetchone()[0]
        cur = self.conn.execute("INSERT INTO catering_checklists(name, rows, position) "
                                "VALUES(?,?,?)", (name, json.dumps(rows or []), pos))
        self.conn.commit()
        return cur.lastrowid

    def get_checklist(self, checklist_id):
        import json
        row = self.conn.execute("SELECT * FROM catering_checklists WHERE id=?",
                                (checklist_id,)).fetchone()
        if not row:
            return None
        out = dict(row)
        try:
            out["rows"] = json.loads(row["rows"] or "[]")
        except ValueError:
            out["rows"] = []
        return out

    def list_checklists(self):
        return [self.get_checklist(r["id"]) for r in self.conn.execute(
            "SELECT id FROM catering_checklists ORDER BY position, id")]

    def update_checklist(self, checklist_id, name=None, rows=None):
        import json
        if name is not None:
            name = name.strip()
            if not name:
                raise ValueError("Give the checklist a name, like Drop-off or Full Service.")
            self.conn.execute("UPDATE catering_checklists SET name=? WHERE id=?",
                              (name, checklist_id))
        if rows is not None:
            self.conn.execute("UPDATE catering_checklists SET rows=? WHERE id=?",
                              (json.dumps(rows, ensure_ascii=False), checklist_id))
        self.conn.commit()

    def delete_checklist(self, checklist_id):
        self.conn.execute("DELETE FROM catering_checklists WHERE id=?", (checklist_id,))
        self.conn.commit()

    # ---- 0.3.27: Catering Client Menu sheets (standing takeaway menus) --------------
    def add_client_menu(self, name, data=None):
        import json
        name = (name or "").strip()
        if not name:
            raise ValueError("Give the menu sheet a name, like Catering Menu.")
        pos = self.conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM "
                                "catering_client_menus").fetchone()[0]
        blob = json.dumps(data if data is not None else {"menus": []}, ensure_ascii=False)
        cur = self.conn.execute(
            "INSERT INTO catering_client_menus(name, data, position) VALUES(?,?,?)",
            (name, blob, pos))
        self.conn.commit()
        return cur.lastrowid

    def get_client_menu(self, menu_id):
        import json
        row = self.conn.execute("SELECT * FROM catering_client_menus WHERE id=?",
                                (menu_id,)).fetchone()
        if not row:
            return None
        out = dict(row)
        try:
            parsed = json.loads(row["data"] or "{}")
            out["data"] = parsed if isinstance(parsed, dict) else {"menus": []}
        except ValueError:
            out["data"] = {"menus": []}
        out["data"].setdefault("menus", [])
        return out

    def list_client_menus(self):
        return [self.get_client_menu(r["id"]) for r in self.conn.execute(
            "SELECT id FROM catering_client_menus ORDER BY position, id")]

    def update_client_menu(self, menu_id, name=None, data=None):
        import json
        if name is not None:
            name = name.strip()
            if not name:
                raise ValueError("Give the menu sheet a name, like Catering Menu.")
            self.conn.execute("UPDATE catering_client_menus SET name=? WHERE id=?",
                              (name, menu_id))
        if data is not None:
            self.conn.execute("UPDATE catering_client_menus SET data=? WHERE id=?",
                              (json.dumps(data, ensure_ascii=False), menu_id))
        self.conn.commit()

    def delete_client_menu(self, menu_id):
        self.conn.execute("DELETE FROM catering_client_menus WHERE id=?", (menu_id,))
        self.conn.commit()

    # ---- 0.3.21: Daily Pull Sheet (a log only; never touches items.on_hand) -----------
    PULL_FIELDS = ["shift", "station", "location", "item_id", "item_name", "unit",
                   "qty_pulled", "qty_returned", "is_transfer", "is_staff_meal", "initials"]

    def clean_pull_line(self, data):
        """Check one pull line. Item and a Qty Pulled or Qty Returned are needed."""
        from . import pulls
        row = {k: data.get(k) for k in self.PULL_FIELDS}
        shift = (row["shift"] or "").strip().upper()
        if shift not in pulls.SHIFTS:
            raise ValueError("Pick the shift: AM or PM.")
        row["shift"] = shift
        item = None
        if row["item_id"] not in (None, ""):
            item = self.get_item(int(row["item_id"]))
        name = " ".join((row["item_name"] or "").split())
        if item is None and name:
            # a typed name that matches a storeroom item links to it
            low = " ".join(name.lower().split())
            for it in pulls.store_items(self):
                if " ".join(it["description"].lower().split()) == low:
                    item = it
                    name = it["description"]
                    break
        if item is not None and not name:
            name = item["description"]
        if not name:
            raise ValueError("Pick or type the item.")
        row["item_id"] = item["id"] if item is not None else None
        row["item_name"] = name
        for k in ("station", "location", "initials", "unit"):
            row[k] = " ".join((row[k] or "").split())
        if not row["unit"]:
            raise ValueError("Pick the unit.")
        for k, label in (("qty_pulled", "Qty Pulled"), ("qty_returned", "Qty Returned")):
            v = row[k]
            if v is None or (isinstance(v, str) and not v.strip()):
                row[k] = None
                continue
            try:
                row[k] = friendly_number(k, v, allow_negative=True)
            except ValueError:
                raise ValueError(f"{label} must be a number, like 4 or 0.5. "
                                 "Type just the number.")
            if row[k] < 0:
                raise ValueError(f"{label} cannot be negative. Put a return in Qty Returned.")
        if not (row["qty_pulled"] or row["qty_returned"]):
            raise ValueError("Type the Qty Pulled (or the Qty Returned for a return).")
        row["is_transfer"] = 1 if row["is_transfer"] else 0
        row["is_staff_meal"] = 1 if row["is_staff_meal"] else 0
        return row

    def save_pull_line(self, day, line_no, data):
        """Add or replace line line_no of one day's sheet. Returns the row id."""
        from . import pulls
        day = pulls.day_text(day)
        line_no = int(line_no)
        if line_no < 1:
            raise ValueError("Line numbers start at 1.")
        row = self.clean_pull_line(data)
        cols = ", ".join(self.PULL_FIELDS)
        marks = ", ".join("?" * len(self.PULL_FIELDS))
        sets = ", ".join(f"{k}=excluded.{k}" for k in self.PULL_FIELDS)
        self.conn.execute(
            f"INSERT INTO pull_lines(day, line_no, {cols}) VALUES(?, ?, {marks}) "
            f"ON CONFLICT(day, line_no) DO UPDATE SET {sets}",
            [day, line_no] + [row[k] for k in self.PULL_FIELDS])
        self.conn.commit()
        return self.conn.execute("SELECT id FROM pull_lines WHERE day=? AND line_no=?",
                                 (day, line_no)).fetchone()[0]

    def list_pull_lines(self, day, shift=None):
        """One day's saved lines, by line number. shift 'AM' or 'PM' narrows it."""
        from . import pulls
        sql = "SELECT * FROM pull_lines WHERE day=?"
        args = [pulls.day_text(day)]
        if shift in pulls.SHIFTS:
            sql += " AND shift=?"
            args.append(shift)
        sql += " ORDER BY line_no"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def get_pull_line(self, day, line_no):
        from . import pulls
        row = self.conn.execute("SELECT * FROM pull_lines WHERE day=? AND line_no=?",
                                (pulls.day_text(day), int(line_no))).fetchone()
        return dict(row) if row else None

    def delete_pull_line(self, day, line_no):
        from . import pulls
        self.conn.execute("DELETE FROM pull_lines WHERE day=? AND line_no=?",
                          (pulls.day_text(day), int(line_no)))
        self.conn.commit()

    def next_free_pull_line(self, day):
        """The first line number on that day with nothing saved on it."""
        used = {r["line_no"] for r in self.list_pull_lines(day)}
        n = 1
        while n in used:
            n += 1
        return n

    def get_pull_day(self, day):
        from . import pulls
        row = self.conn.execute("SELECT pulled_by, checked_by FROM pull_days WHERE day=?",
                                (pulls.day_text(day),)).fetchone()
        return dict(row) if row else {"pulled_by": "", "checked_by": ""}

    def set_pull_day(self, day, pulled_by=None, checked_by=None):
        from . import pulls
        cur = self.get_pull_day(day)
        pb = cur["pulled_by"] if pulled_by is None else " ".join(pulled_by.split())
        cb = cur["checked_by"] if checked_by is None else " ".join(checked_by.split())
        self.conn.execute("INSERT INTO pull_days(day, pulled_by, checked_by) VALUES(?,?,?) "
                          "ON CONFLICT(day) DO UPDATE SET pulled_by=excluded.pulled_by, "
                          "checked_by=excluded.checked_by", (pulls.day_text(day), pb, cb))
        self.conn.commit()

    def pull_prefill_ids(self):
        """The chef's pre-filled high-cost items, in sheet order (deleted items dropped)."""
        import json
        from . import pulls
        try:
            ids = json.loads(self.get_setting(pulls.PREFILL_KEY) or "[]")
        except ValueError:
            ids = []
        out = []
        for i in ids if isinstance(ids, list) else []:
            try:
                item = self.get_item(int(i))
            except (TypeError, ValueError):
                continue
            if item and item["area"] in pulls.STORE_AREAS and item["id"] not in out:
                out.append(item["id"])
        return out[:pulls.SHEET_LINES]

    def pull_prefill_items(self):
        return [self.get_item(i) for i in self.pull_prefill_ids()]

    def set_pull_prefill(self, item_ids):
        """Save the pre-filled lines. At most 24; storeroom items only."""
        import json
        from . import pulls
        out = []
        for i in item_ids:
            item = self.get_item(int(i))
            if item is None or item["area"] not in pulls.STORE_AREAS:
                raise ValueError("Only storeroom items (not Chemical) can be pre-filled.")
            if item["id"] not in out:
                out.append(item["id"])
        if len(out) > pulls.SHEET_LINES:
            raise ValueError(f"The sheet has {pulls.SHEET_LINES} lines. Pick "
                             f"{pulls.SHEET_LINES} items or fewer.")
        self.set_setting(pulls.PREFILL_KEY, json.dumps(out))

    # ---- 0.3.23: Prime Cost & P&L ---------------------------------------------
    def seed_pl_expenses_once(self):
        """Seed starter restaurant expense groups and lines on first run."""
        if self.get_setting("pl_expenses_seeded"):
            return
        cnt = self.conn.execute("SELECT COUNT(*) FROM pl_expense_groups").fetchone()[0]
        if cnt > 0:
            self.set_setting("pl_expenses_seeded", "1")
            return
        from . import pl
        for section, groups in pl.STARTER_EXPENSES.items():
            for gi, (gname, lines) in enumerate(groups):
                cur = self.conn.execute(
                    "INSERT INTO pl_expense_groups(section, name, sort_order, active_from) "
                    "VALUES(?, ?, ?, '1900-01')",
                    (section, gname, gi),
                )
                gid = cur.lastrowid
                for li, lname in enumerate(lines):
                    self.conn.execute(
                        "INSERT INTO pl_expense_lines(group_id, name, sort_order, active_from) "
                        "VALUES(?, ?, ?, '1900-01')",
                        (gid, lname, li),
                    )
        self.set_setting("pl_expenses_seeded", "1")

    def list_pull_lines_range(self, start_day, end_day):
        rows = self.conn.execute(
            "SELECT * FROM pull_lines WHERE day >= ? AND day <= ? ORDER BY day, line_no",
            (start_day, end_day),
        ).fetchall()
        return [dict(r) for r in rows]

    # -- Daily Sales & Invoices (Sun-Sat) --
    def save_pl_daily_sale(self, day, food_sales=0.0, bev_sales=0.0,
                           direct_food_invoices=0.0, bev_invoices=0.0, notes=""):
        self.conn.execute(
            "INSERT INTO pl_daily_sales(day, food_sales, bev_sales, direct_food_invoices, "
            "bev_invoices, notes) VALUES(?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(day) DO UPDATE SET food_sales=excluded.food_sales, "
            "bev_sales=excluded.bev_sales, direct_food_invoices=excluded.direct_food_invoices, "
            "bev_invoices=excluded.bev_invoices, notes=excluded.notes",
            (str(day), float(food_sales or 0.0), float(bev_sales or 0.0),
             float(direct_food_invoices or 0.0), float(bev_invoices or 0.0),
             (notes or "").strip()),
        )
        self.conn.commit()

    def list_pl_daily_sales(self, start_day, end_day):
        rows = self.conn.execute(
            "SELECT * FROM pl_daily_sales WHERE day >= ? AND day <= ? ORDER BY day",
            (str(start_day), str(end_day)),
        ).fetchall()
        return {r["day"]: dict(r) for r in rows}

    def sum_pl_daily_sales(self, start_day, end_day):
        row = self.conn.execute(
            "SELECT COALESCE(SUM(food_sales), 0) AS food_sales, "
            "COALESCE(SUM(bev_sales), 0) AS bev_sales, "
            "COALESCE(SUM(direct_food_invoices), 0) AS direct_food_invoices, "
            "COALESCE(SUM(bev_invoices), 0) AS bev_invoices "
            "FROM pl_daily_sales WHERE day >= ? AND day <= ?",
            (str(start_day), str(end_day)),
        ).fetchone()
        return {
            "food_sales": round(float(row["food_sales"]), 2),
            "bev_sales": round(float(row["bev_sales"]), 2),
            "direct_food_invoices": round(float(row["direct_food_invoices"]), 2),
            "bev_invoices": round(float(row["bev_invoices"]), 2),
        }

    # -- Month Meta (Inventory & Staff/Comp Meals) --
    def get_pl_month_meta(self, month_key):
        row = self.conn.execute(
            "SELECT * FROM pl_month_meta WHERE month_key=?", (str(month_key),)
        ).fetchone()
        if row:
            return dict(row)
        return {
            "month_key": str(month_key),
            "beg_food_inv": None,
            "end_food_inv": None,
            "beg_bev_inv": None,
            "end_bev_inv": None,
            "staff_meals": 0.0,
            "comp_meals": 0.0,
            "notes": "",
        }

    def save_pl_month_meta(self, month_key, beg_food_inv=None, end_food_inv=None,
                           beg_bev_inv=None, end_bev_inv=None,
                           staff_meals=0.0, comp_meals=0.0, notes=""):
        def _opt(v):
            return None if v in ("", None) else float(v)
        self.conn.execute(
            "INSERT INTO pl_month_meta(month_key, beg_food_inv, end_food_inv, "
            "beg_bev_inv, end_bev_inv, staff_meals, comp_meals, notes) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(month_key) DO UPDATE SET beg_food_inv=excluded.beg_food_inv, "
            "end_food_inv=excluded.end_food_inv, beg_bev_inv=excluded.beg_bev_inv, "
            "end_bev_inv=excluded.end_bev_inv, staff_meals=excluded.staff_meals, "
            "comp_meals=excluded.comp_meals, notes=excluded.notes",
            (str(month_key), _opt(beg_food_inv), _opt(end_food_inv),
             _opt(beg_bev_inv), _opt(end_bev_inv),
             float(staff_meals or 0.0), float(comp_meals or 0.0), (notes or "").strip()),
        )
        self.conn.commit()

    # -- Week Meta (Food Cost Override, Schedule Lock & Notes) --
    def get_pl_week_meta(self, week_start):
        row = self.conn.execute(
            "SELECT * FROM pl_week_meta WHERE week_start=?", (str(week_start),)
        ).fetchone()
        if row:
            return dict(row)
        return {
            "week_start": str(week_start),
            "food_cost_override": None,
            "schedule_locked": 0,
            "schedule_notes": "",
        }

    def save_pl_week_meta(self, week_start, food_cost_override=None,
                          schedule_locked=None, schedule_notes=None):
        cur = self.get_pl_week_meta(week_start)
        fco = cur["food_cost_override"] if food_cost_override is False else (
            None if food_cost_override in ("", None) else float(food_cost_override)
        )
        locked = cur["schedule_locked"] if schedule_locked is None else int(bool(schedule_locked))
        notes = cur["schedule_notes"] if schedule_notes is None else (schedule_notes or "").strip()
        self.conn.execute(
            "INSERT INTO pl_week_meta(week_start, food_cost_override, schedule_locked, schedule_notes) "
            "VALUES(?, ?, ?, ?) "
            "ON CONFLICT(week_start) DO UPDATE SET food_cost_override=excluded.food_cost_override, "
            "schedule_locked=excluded.schedule_locked, schedule_notes=excluded.schedule_notes",
            (str(week_start), fco, locked, notes),
        )
        self.conn.commit()

    # -- Inventory Valuation Snapshots --
    def save_pl_inventory_snapshot(self, month_key, food_value, bev_value):
        import datetime
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            "INSERT INTO pl_inventory_snapshots(month_key, food_value, bev_value, captured_at) "
            "VALUES(?, ?, ?, ?) "
            "ON CONFLICT(month_key) DO UPDATE SET food_value=excluded.food_value, "
            "bev_value=excluded.bev_value, captured_at=excluded.captured_at",
            (str(month_key), round(float(food_value or 0.0), 2),
             round(float(bev_value or 0.0), 2), now),
        )
        self.conn.commit()

    def get_pl_inventory_snapshot(self, month_key):
        row = self.conn.execute(
            "SELECT * FROM pl_inventory_snapshots WHERE month_key=?", (str(month_key),)
        ).fetchone()
        return dict(row) if row else None

    # -- Employees & Schedule --
    def list_pl_employees(self, active_only=False):
        sql = "SELECT * FROM pl_employees"
        if active_only:
            sql += " WHERE active = 1"
        sql += " ORDER BY CASE role_group WHEN 'Management' THEN 0 ELSE 1 END, sort_order, id"
        return [dict(r) for r in self.conn.execute(sql).fetchall()]

    def get_pl_employee(self, emp_id):
        row = self.conn.execute("SELECT * FROM pl_employees WHERE id=?", (int(emp_id),)).fetchone()
        return dict(row) if row else None

    def save_pl_employee(self, data, emp_id=None):
        name = " ".join((data.get("name") or "").split())
        if not name:
            raise ValueError("Please type the employee's name.")
        position = " ".join((data.get("position") or "").split())
        role_group = data.get("role_group") or "Staff"
        if role_group not in ("Management", "Staff"):
            raise ValueError("Role group must be Management or Staff.")
        pay_type = data.get("pay_type") or "Hourly"
        if pay_type not in ("Hourly", "Salaried"):
            raise ValueError("Pay type must be Hourly or Salaried.")
        pay_rate = float(data.get("pay_rate") or 0.0)
        if pay_rate < 0:
            raise ValueError("Pay rate cannot be negative.")
        salary_period = (data.get("salary_period") or "month").lower()
        if salary_period not in ("month", "year"):
            salary_period = "month"
        active = int(bool(data.get("active", 1)))
        if emp_id is None:
            cur = self.conn.execute(
                "INSERT INTO pl_employees(name, position, role_group, pay_type, pay_rate, "
                "salary_period, active) VALUES(?, ?, ?, ?, ?, ?, ?)",
                (name, position, role_group, pay_type, pay_rate, salary_period, active),
            )
            self.conn.commit()
            return cur.lastrowid
        self.conn.execute(
            "UPDATE pl_employees SET name=?, position=?, role_group=?, pay_type=?, "
            "pay_rate=?, salary_period=?, active=? WHERE id=?",
            (name, position, role_group, pay_type, pay_rate, salary_period, active, int(emp_id)),
        )
        self.conn.commit()
        return int(emp_id)

    def set_pl_employee_pay(self, emp_id, pay_rate, salary_period="month"):
        rate = float(pay_rate or 0.0)
        if rate < 0:
            raise ValueError("Pay rate cannot be negative.")
        period = "year" if str(salary_period).lower() == "year" else "month"
        self.conn.execute(
            "UPDATE pl_employees SET pay_rate=?, salary_period=? WHERE id=?",
            (rate, period, int(emp_id)),
        )
        self.conn.commit()

    def delete_pl_employee(self, emp_id):
        self.conn.execute("DELETE FROM pl_employees WHERE id=?", (int(emp_id),))
        self.conn.commit()

    def save_pl_shift(self, employee_id, day, shift_text, hours):
        self.conn.execute(
            "INSERT INTO pl_schedule_shifts(employee_id, day, shift_text, hours) "
            "VALUES(?, ?, ?, ?) "
            "ON CONFLICT(employee_id, day) DO UPDATE SET shift_text=excluded.shift_text, "
            "hours=excluded.hours",
            (int(employee_id), str(day), (shift_text or "").strip(), float(hours or 0.0)),
        )
        self.conn.commit()

    def list_pl_shifts_range(self, start_day, end_day):
        rows = self.conn.execute(
            "SELECT * FROM pl_schedule_shifts WHERE day >= ? AND day <= ? ORDER BY day, employee_id",
            (str(start_day), str(end_day)),
        ).fetchall()
        return [dict(r) for r in rows]

    # -- Targets, Fiscal Year & Benefits % --
    def get_pl_targets(self):
        import json
        from . import pl
        out = dict(pl.DEFAULT_TARGETS)
        raw = self.get_setting("pl_targets")
        if raw:
            try:
                saved = json.loads(raw)
                for k in out:
                    if k in saved and saved[k] is not None:
                        out[k] = float(saved[k])
            except (ValueError, TypeError):
                pass
        return out

    def set_pl_targets(self, targets):
        import json
        from . import pl
        clean = {}
        for k, default in pl.DEFAULT_TARGETS.items():
            v = float(targets.get(k, default))
            if v < 0 or v > 100:
                raise ValueError("Target percentages must be between 0 and 100.")
            clean[k] = round(v, 2)
        for prefix, label in (("food", "Food cost"), ("bev", "Beverage cost"),
                              ("labor", "Labor"), ("prime", "Prime cost")):
            if clean[f"{prefix}_red"] < clean[f"{prefix}_warn"]:
                raise ValueError(f"{label}: 'Red above' must be at least 'OK up to'.")
        self.set_setting("pl_targets", json.dumps(clean))

    def get_pl_fy_start_month(self):
        from . import pl
        raw = self.get_setting("pl_fy_start_month")
        try:
            m = int(raw)
            if 1 <= m <= 12:
                return m
        except (TypeError, ValueError):
            pass
        return pl.DEFAULT_FY_START_MONTH

    def set_pl_fy_start_month(self, month_num):
        m = int(month_num)
        if not (1 <= m <= 12):
            raise ValueError("Fiscal year start month must be 1 to 12.")
        self.set_setting("pl_fy_start_month", str(m))

    def get_pl_benefits_pct(self):
        from . import pl
        raw = self.get_setting("pl_benefits_pct")
        try:
            return float(raw)
        except (TypeError, ValueError):
            return pl.DEFAULT_BENEFITS_PCT

    def set_pl_benefits_pct(self, pct):
        v = float(pct)
        if v < 0 or v > 100:
            raise ValueError("Benefits % must be between 0 and 100.")
        self.set_setting("pl_benefits_pct", str(round(v, 2)))

    # -- Expenses (current/future delete preserves historical saved months) --
    def list_pl_expense_groups(self, section, month_key):
        mk = str(month_key)
        g_rows = self.conn.execute(
            "SELECT * FROM pl_expense_groups WHERE section=? ORDER BY sort_order, id",
            (section,),
        ).fetchall()
        vals = {
            r["line_id"]: float(r["amount"])
            for r in self.conn.execute(
                "SELECT line_id, amount FROM pl_expense_values WHERE month_key=?", (mk,)
            ).fetchall()
        }
        out = []
        for g in g_rows:
            g_active = (g["active_from"] <= mk) and (
                g["deleted_from"] is None or mk < g["deleted_from"]
            )
            l_rows = self.conn.execute(
                "SELECT * FROM pl_expense_lines WHERE group_id=? ORDER BY sort_order, id",
                (g["id"],),
            ).fetchall()
            lines = []
            for ln in l_rows:
                l_active = g_active and (ln["active_from"] <= mk) and (
                    ln["deleted_from"] is None or mk < ln["deleted_from"]
                )
                amt = vals.get(ln["id"], 0.0)
                if l_active or abs(amt) > 1e-9:
                    lines.append({
                        "id": ln["id"],
                        "group_id": g["id"],
                        "name": ln["name"],
                        "amount": round(amt, 2),
                    })
            if g_active or lines:
                out.append({
                    "id": g["id"],
                    "section": g["section"],
                    "name": g["name"],
                    "lines": lines,
                })
        return out

    def add_pl_expense_group(self, section, name, active_from="1900-01"):
        clean = " ".join((name or "").split())
        if not clean:
            raise ValueError("Please type a group name.")
        if section not in ("other_controllable", "non_controllable"):
            raise ValueError("Invalid expense section.")
        mx = self.conn.execute(
            "SELECT COALESCE(MAX(sort_order), -1) FROM pl_expense_groups WHERE section=?",
            (section,),
        ).fetchone()[0]
        cur = self.conn.execute(
            "INSERT INTO pl_expense_groups(section, name, sort_order, active_from) "
            "VALUES(?, ?, ?, ?)",
            (section, clean, mx + 1, str(active_from)),
        )
        self.conn.commit()
        return cur.lastrowid

    def add_pl_expense_line(self, group_id, name, active_from="1900-01"):
        clean = " ".join((name or "").split())
        if not clean:
            raise ValueError("Please type an expense line name.")
        mx = self.conn.execute(
            "SELECT COALESCE(MAX(sort_order), -1) FROM pl_expense_lines WHERE group_id=?",
            (int(group_id),),
        ).fetchone()[0]
        cur = self.conn.execute(
            "INSERT INTO pl_expense_lines(group_id, name, sort_order, active_from) "
            "VALUES(?, ?, ?, ?)",
            (int(group_id), clean, mx + 1, str(active_from)),
        )
        self.conn.commit()
        return cur.lastrowid

    def remove_pl_expense_line(self, line_id, from_month_key):
        """Remove an expense line for current & future months only.
        Historical saved months (< from_month_key) stay untouched."""
        mk = str(from_month_key)
        self.conn.execute(
            "UPDATE pl_expense_lines SET deleted_from=? WHERE id=?", (mk, int(line_id))
        )
        self.conn.execute(
            "DELETE FROM pl_expense_values WHERE line_id=? AND month_key >= ?",
            (int(line_id), mk),
        )
        self.conn.commit()

    def remove_pl_expense_group(self, group_id, from_month_key):
        """Remove an expense group for current & future months only.
        Historical saved months (< from_month_key) stay untouched."""
        mk = str(from_month_key)
        self.conn.execute(
            "UPDATE pl_expense_groups SET deleted_from=? WHERE id=?", (mk, int(group_id))
        )
        line_ids = [
            r["id"] for r in self.conn.execute(
                "SELECT id FROM pl_expense_lines WHERE group_id=?", (int(group_id),)
            ).fetchall()
        ]
        for lid in line_ids:
            self.conn.execute(
                "UPDATE pl_expense_lines SET deleted_from=? WHERE id=?", (mk, lid)
            )
            self.conn.execute(
                "DELETE FROM pl_expense_values WHERE line_id=? AND month_key >= ?",
                (lid, mk),
            )
        self.conn.commit()

    def set_pl_expense_value(self, line_id, month_key, amount):
        amt = round(float(amount or 0.0), 2)
        self.conn.execute(
            "INSERT INTO pl_expense_values(line_id, month_key, amount) VALUES(?, ?, ?) "
            "ON CONFLICT(line_id, month_key) DO UPDATE SET amount=excluded.amount",
            (int(line_id), str(month_key), amt),
        )
        self.conn.commit()

    # -- 0.3.24: Purchase Log (Invoices & Purchases) --
    def migrate_pl_daily_invoices_once(self):
        """Move 0.3.23 daily invoice totals into the Purchase Log, one row per day and kind,
        vendor 'Imported daily total', then zero the old columns so nothing is counted twice.
        Safe to run again: after the move the old columns are 0, so nothing is left to move."""
        rows = self.conn.execute(
            "SELECT day, direct_food_invoices, bev_invoices FROM pl_daily_sales "
            "WHERE direct_food_invoices != 0 OR bev_invoices != 0 ORDER BY day").fetchall()
        if not rows:
            return 0
        import datetime
        now = datetime.datetime.now().isoformat(timespec="seconds")
        moved = 0
        for r in rows:
            for col, cat in (("direct_food_invoices", "food_direct"), ("bev_invoices", "beverage")):
                amt = float(r[col] or 0.0)
                if abs(amt) > 1e-9:
                    self.conn.execute(
                        "INSERT INTO pl_purchases(purchase_date, vendor, category, amount, note, "
                        "created_at) VALUES(?, ?, ?, ?, ?, ?)",
                        (r["day"], PL_IMPORTED_VENDOR, cat, round(amt, 2),
                         "From 0.3.23 daily invoices", now))
                    moved += 1
            self.conn.execute(
                "UPDATE pl_daily_sales SET direct_food_invoices=0, bev_invoices=0 WHERE day=?",
                (r["day"],))
        self.conn.commit()
        return moved

    @staticmethod
    def _check_pl_purchase(purchase_date, category, amount):
        import datetime
        d = str(purchase_date or "").strip()
        try:
            d = datetime.date.fromisoformat(d).isoformat()
        except ValueError:
            raise ValueError("Please type the date as YYYY-MM-DD, like 2026-12-22.")
        if category not in PL_PURCHASE_CATEGORIES:
            raise ValueError("Type must be Food - Direct, Food - Storeroom, or Beverage.")
        amt = float(amount or 0.0)
        if amt < 0:
            raise ValueError("Amount cannot be negative.")
        return d, amt

    def add_pl_purchase(self, purchase_date, vendor, category, amount, note=""):
        d, amt = self._check_pl_purchase(purchase_date, category, amount)
        import datetime
        cur = self.conn.execute(
            "INSERT INTO pl_purchases(purchase_date, vendor, category, amount, note, created_at) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            (d, " ".join((vendor or "").split()), category, round(amt, 2), (note or "").strip(),
             datetime.datetime.now().isoformat(timespec="seconds")))
        self.conn.commit()
        return cur.lastrowid

    def update_pl_purchase(self, purchase_id, purchase_date, vendor, category, amount, note=""):
        d, amt = self._check_pl_purchase(purchase_date, category, amount)
        self.conn.execute(
            "UPDATE pl_purchases SET purchase_date=?, vendor=?, category=?, amount=?, note=? "
            "WHERE id=?",
            (d, " ".join((vendor or "").split()), category, round(amt, 2), (note or "").strip(),
             int(purchase_id)))
        self.conn.commit()

    def delete_pl_purchase(self, purchase_id):
        self.conn.execute("DELETE FROM pl_purchases WHERE id=?", (int(purchase_id),))
        self.conn.commit()

    def get_pl_purchase(self, purchase_id):
        r = self.conn.execute("SELECT * FROM pl_purchases WHERE id=?", (int(purchase_id),)).fetchone()
        return dict(r) if r else None

    def list_pl_purchases(self, start_day, end_day):
        rows = self.conn.execute(
            "SELECT * FROM pl_purchases WHERE purchase_date >= ? AND purchase_date <= ? "
            "ORDER BY purchase_date, id", (str(start_day), str(end_day))).fetchall()
        return [dict(r) for r in rows]

    def sum_pl_purchases(self, start_day, end_day):
        """Totals by category for [start_day, end_day]."""
        out = {c: 0.0 for c in PL_PURCHASE_CATEGORIES}
        for r in self.conn.execute(
                "SELECT category, COALESCE(SUM(amount), 0) AS total FROM pl_purchases "
                "WHERE purchase_date >= ? AND purchase_date <= ? GROUP BY category",
                (str(start_day), str(end_day))):
            if r["category"] in out:
                out[r["category"]] = float(r["total"])
        return {k: round(v, 2) for k, v in out.items()}

    # -- 0.3.31: Contacts ---------------------------------------------------------------
    CONTACT_FIELDS = ["name", "type", "company", "job_title", "phone", "email", "notes", "pinned",
                      "account_number", "order_days", "delivery_days", "order_cutoff",
                      "minimum_order"]

    def split_contact_company_role(self):
        # 0.3.31: split the first Contacts table's Company / role into Company and Job
        # title. Adds each new column only if it is missing and copies the old text into
        # Company, all in one step. The old company_role column is kept as it was, so
        # nothing is lost, but nothing reads it after this.
        cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(contacts)")]
        missing = [c for c in ("company", "job_title") if c not in cols]
        if not missing:
            return
        self.conn.commit()
        try:
            self.conn.execute("BEGIN")
            for c in missing:
                self.conn.execute(f"ALTER TABLE contacts ADD COLUMN {c} TEXT NOT NULL DEFAULT ''")
            if "company" in missing and "company_role" in cols:
                self.conn.execute("UPDATE contacts SET company = COALESCE(company_role, '')")
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def list_contacts(self):
        """Every contact, by name (the screen groups and sorts them)."""
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM contacts ORDER BY name COLLATE NOCASE, id")]

    def get_contact(self, contact_id):
        r = self.conn.execute("SELECT * FROM contacts WHERE id=?", (int(contact_id),)).fetchone()
        return dict(r) if r else None

    def save_contact(self, data, contact_id=None):
        """Add a contact (contact_id None) or save changes to one. Returns its id."""
        import datetime
        from . import contacts
        row = contacts.clean_contact(data)
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        vals = [row[k] for k in self.CONTACT_FIELDS]
        if contact_id is None:
            cols = ", ".join(self.CONTACT_FIELDS)
            marks = ", ".join("?" * len(self.CONTACT_FIELDS))
            cur = self.conn.execute(
                f"INSERT INTO contacts({cols}, created_at, updated_at) VALUES({marks}, ?, ?)",
                vals + [now, now])
            contact_id = cur.lastrowid
        else:
            sets = ", ".join(f"{k}=?" for k in self.CONTACT_FIELDS)
            self.conn.execute(f"UPDATE contacts SET {sets}, updated_at=? WHERE id=?",
                              vals + [now, int(contact_id)])
        self.conn.commit()
        return contact_id

    def set_contact_pinned(self, contact_id, pinned):
        self.conn.execute("UPDATE contacts SET pinned=? WHERE id=?",
                          (1 if pinned else 0, int(contact_id)))
        self.conn.commit()

    def delete_contact(self, contact_id):
        """Delete one contact only. Item and Purchase Log vendor names are never touched."""
        self.conn.execute("DELETE FROM contacts WHERE id=?", (int(contact_id),))
        self.conn.commit()

    def contacts_named_like(self, name, skip_id=None):
        """Other contacts with the same name (spaces and capitals ignored)."""
        from . import contacts
        return [c for c in self.list_contacts()
                if contacts.same_text(contacts.display_name(c), name)
                and (skip_id is None or c["id"] != int(skip_id))]

    def vendor_use_counts(self, contact):
        """How many inventory items and Purchase Log entries carry this vendor's name
        (its company, or its own name). Used only for the delete question."""
        from . import contacts
        names = contacts.vendor_names(contact)
        items = sum(1 for r in self.conn.execute("SELECT vendor FROM items")
                    if any(contacts.same_text(r["vendor"], n) for n in names))
        buys = sum(1 for r in self.conn.execute("SELECT vendor FROM pl_purchases")
                   if any(contacts.same_text(r["vendor"], n) for n in names))
        others = [c for c in self.list_contacts()
                  if c["id"] != contact["id"] and c["type"] == "Vendor"
                  and any(contacts.same_text(a, b) for a in contacts.vendor_names(c)
                          for b in names)]
        return items, buys, len(others)
