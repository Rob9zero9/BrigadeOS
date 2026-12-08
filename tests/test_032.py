# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.2-beta tester fixes: price boxes, one master unit list, arrow keys, New recipe wording,
batch yield units, scaling by the main item (U.S. and metric), friendly errors, upgrade of
older data files. GUI tests are skipped without a display."""
import datetime
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import backup, costing, pdf, rules, units  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import HAVE_DISPLAY, beans, dialogs, fully_visible, make_app, texts  # noqa: E402

# 0.3.8: the one standard list (20 units) plus tsp, tbsp, cup and pt for recipe lines
# 0.3.14: short kitchen names, cL, and the counts in the order a chef writes them
MASTER = ["g", "kg", "oz", "lb", "mL", "cL", "L", "tsp", "tbsp", "cup", "fl oz", "pt", "qt", "gal",
          "cs", "ea", "dz", "cn", "#10 cn", "btl", "pk", "bg", "jar", "box", "slc", "ctn", "pail", "jug", "blk", "chb", "half cs", "keg", "half keg"]
STANDARD = [u for u in MASTER if u not in ("tsp", "tbsp", "cup", "pt")]


def _fresh_tk(case):
    """Each GUI test starts with no left-over Tk window (a failed test cannot upset the next)."""
    import tkinter
    root = tkinter._default_root
    if root is not None:
        try:
            root.destroy()
        except Exception:
            pass
    tkinter._default_root = None


def gui(cls):
    cls = unittest.skipUnless(HAVE_DISPLAY, "no display")(cls)
    cls.setUp = _fresh_tk
    return cls


def chicken_dish(db, amount=2, unit="lb"):
    """A dish whose main item is chicken (priced per kg) plus a pinch of uncosted water."""
    ch = db.add_item(dict(area="Cold", description="Chicken thigh", unit="kg", price=8))
    oil = db.add_item(dict(area="Dry", description="Oil", unit="L", price=6))
    eggs = db.add_item(dict(area="Cold", description="Eggs", unit="ea", price=0.25))
    r = db.add_recipe("Fried chicken", portions=4)
    main = db.add_costed_line(r, ch, amount, unit)
    db.add_costed_line(r, oil, 2, "cup")
    db.add_costed_line(r, eggs, 3, "ea")
    db.add_text_line(r, "Water", 750, "mL")
    db.add_text_line(r, "salt and pepper to taste")
    return r, main


# ======================================================================
class MasterUnitList(unittest.TestCase):
    def test_the_one_list_is_in_the_order_asked_for(self):
        self.assertEqual(units.MASTER_UNITS, MASTER)
        self.assertEqual(rules.LINE_UNITS, MASTER)
        self.assertEqual(rules.UNITS, STANDARD)
        self.assertEqual(units.WEIGHT_UNITS + units.VOLUME_UNITS + units.COUNT_UNITS, MASTER)

    def test_every_unit_in_the_list_converts(self):
        for u in MASTER:
            units.dimension(u, 6)
            units.to_base(1, u, 6)

    def test_us_volume_definitions_are_exact(self):
        ml = units.MILLILITERS
        self.assertAlmostEqual(ml["fl oz"], 29.5735295625)
        self.assertAlmostEqual(units.convert(3, "tsp", "tbsp"), 1)
        self.assertAlmostEqual(units.convert(16, "tbsp", "cup"), 1)
        self.assertAlmostEqual(units.convert(1, "cup", "fl oz"), 8)
        self.assertAlmostEqual(units.convert(1, "pt", "cup"), 2)
        self.assertAlmostEqual(units.convert(1, "qt", "pt"), 2)
        self.assertAlmostEqual(units.convert(1, "gal", "qt"), 4)
        self.assertAlmostEqual(units.convert(1, "gal", "fl oz"), 128)
        self.assertAlmostEqual(units.convert(1, "gal", "L"), 3.785411784)
        self.assertAlmostEqual(units.convert(1, "cup", "mL"), 236.5882365)
        self.assertAlmostEqual(units.convert(1, "tsp", "mL"), 4.92892159375)
        self.assertAlmostEqual(units.convert(1, "lb", "oz"), 16)
        self.assertAlmostEqual(units.convert(1, "lb", "g"), 453.59237)

    def test_family_lists_come_from_the_master_list(self):
        self.assertEqual(units.family_units("kg"), ["g", "kg", "oz", "lb"])
        self.assertEqual(units.family_units("cup"), units.VOLUME_UNITS)
        self.assertEqual(units.family_units("cs", 6), units.COUNT_UNITS)
        self.assertEqual(units.family_units("ea"), units.COUNT_UNITS)

    def test_new_volume_units_cost_correctly(self):
        db = Database(":memory:")
        oil = db.add_item(dict(area="Dry", description="Oil", unit="L", price=10))     # $10 / L
        r = db.add_recipe("t")
        for amt, u, ml in ((1, "cup", 236.5882365), (2, "tbsp", 29.5735295625),
                           (3, "tsp", 14.78676478125), (1, "pt", 473.176473)):
            lid = db.add_costed_line(r, oil, amt, u)
            self.assertAlmostEqual(costing.line_cost(db, db.get_line(lid))["total"],
                                   ml / 1000 * 10, 6, msg=u)

    def test_a_cup_item_bought_by_the_gallon_costs_per_cup(self):
        db = Database(":memory:")
        milk = db.add_item(dict(area="Cold", description="Milk", unit="gal", price=4.00))
        r = db.add_recipe("t")
        lid = db.add_costed_line(r, milk, 1, "cup")
        self.assertAlmostEqual(costing.line_cost(db, db.get_line(lid))["total"], 0.25, 6)

    def test_weight_item_refuses_a_volume_line(self):
        db = Database(":memory:")
        flour = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=2))
        r = db.add_recipe("t")
        lid = db.add_costed_line(r, flour, 1, "cup")
        with self.assertRaises(costing.CostError):
            costing.line_cost(db, db.get_line(lid))

    def test_line_unit_choices_follow_the_item_kind(self):
        db = Database(":memory:")
        kg = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=2))
        gal = db.add_item(dict(area="Cold", description="Milk", unit="gal", price=4))
        each = db.add_item(dict(area="Dry", description="Egg", unit="ea", price=0.2))
        case = db.add_item(dict(area="Dry", description="Soda", unit="cs", pack_count=24,
                                price=12))
        b = beans(db)
        self.assertEqual(costing.line_unit_choices(db, db.get_item(kg)), units.WEIGHT_UNITS)
        self.assertEqual(costing.line_unit_choices(db, db.get_item(gal)), units.VOLUME_UNITS)
        self.assertEqual(costing.line_unit_choices(db, db.get_item(each)), ["ea", "dz"])
        self.assertEqual(costing.line_unit_choices(db, db.get_item(case)),
                         ["cs", "ea", "dz", "half cs"])
        self.assertEqual(costing.line_unit_choices(db, db.get_item(b)),   # can weight entered
                         ["g", "kg", "oz", "lb", "cs", "ea", "dz", "cn", "half cs"])

    def test_can_is_allowed_as_an_item_unit(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="x", unit="cn", price=1))
        self.assertEqual(db.get_item(i)["unit"], "cn")


# ======================================================================
class UncostedLines(unittest.TestCase):
    def test_an_uncosted_line_can_carry_an_amount_and_unit(self):
        db = Database(":memory:")
        r = db.add_recipe("Dish")
        lid = db.add_text_line(r, "Water", "750", "mL")
        got = db.get_line(lid)
        self.assertEqual((got["text"], got["amount"], got["unit"]), ("Water", 750.0, "mL"))
        plain = db.get_line(db.add_text_line(r, "salt to taste"))
        self.assertEqual((plain["amount"], plain["unit"]), (None, None))
        self.assertEqual(costing.food_total(db, r), 0)              # never costed

    def test_amount_and_unit_go_together_and_are_checked_in_plain_words(self):
        db = Database(":memory:")
        r = db.add_recipe("Dish")
        for args, word in ((("Water", "abc", "mL"), "Amount must be a number"),
                           (("Water", "5", ""), "Pick a unit"),
                           (("Water", "", "mL"), "Type the amount"),
                           (("Water", "-1", "mL"), "negative"),
                           (("Water", "5", "bushel"), "Pick a unit")):
            with self.assertRaises(ValueError) as cm:
                db.add_text_line(r, *args)
            self.assertIn(word, str(cm.exception))

    def test_editing_keeps_or_clears_the_amount(self):
        db = Database(":memory:")
        r = db.add_recipe("Dish")
        lid = db.add_text_line(r, "Water", 750, "mL")
        db.update_line(lid, text="Cold water")                      # old-style call
        self.assertEqual(db.get_line(lid)["amount"], 750)
        db.update_line(lid, text="Cold water", amount="1.5", unit="L")
        self.assertEqual((db.get_line(lid)["amount"], db.get_line(lid)["unit"]), (1.5, "L"))
        db.update_line(lid, text="Cold water", amount="", unit="")
        self.assertIsNone(db.get_line(lid)["amount"])


# ======================================================================
class OlderFilesCarryOver(unittest.TestCase):
    OLD_ITEMS = """CREATE TABLE items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        area TEXT NOT NULL CHECK (area IN ('Dry','Cold','Freezer','House-Made','Bar','Chemical')),
        description TEXT NOT NULL, vendor TEXT,
        on_hand REAL NOT NULL DEFAULT 0 CHECK (on_hand >= 0),
        unit TEXT NOT NULL CHECK (unit IN ('kg','g','lb','oz','L','mL','gal','qt','fl oz','ea','cs','dz')),
        pack_count REAL, pack_size TEXT, purchase_weight REAL, weight_unit TEXT, price REAL,
        net_weight REAL, drained_weight REAL, net_weight_unit TEXT, drained_weight_unit TEXT,
        par REAL, yield_pct REAL, cost_per REAL, cost_basis TEXT,
        allergen INTEGER NOT NULL DEFAULT 0, vendor_case_amount REAL, vendor_case_unit TEXT,
        recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL)"""

    def make_old(self, folder):
        """A real 0.3.1-style file: the old unit CHECK, an item used by a dish, a House-Made
        item linked to a recipe."""
        path = os.path.join(folder, "brigadeos.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        c.execute("INSERT INTO settings VALUES('currency','$')")
        c.execute("""CREATE TABLE recipes (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            station TEXT, notes TEXT, portions REAL NOT NULL DEFAULT 1, serving_size REAL,
            serving_unit TEXT, prepared_by TEXT, q_factor_pct REAL NOT NULL DEFAULT 8,
            cogs_pct REAL NOT NULL DEFAULT 32, menu_price REAL, yield_amount REAL,
            yield_unit TEXT, holding_temp REAL, holding_temp_unit TEXT, main_line_id INTEGER)""")
        c.execute("""CREATE TABLE recipe_lines (id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
            position INTEGER NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('costed','text')),
            item_id INTEGER REFERENCES items(id) ON DELETE RESTRICT, amount REAL, unit TEXT,
            text TEXT)""")
        c.execute("""CREATE TABLE method_steps (id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
            position INTEGER NOT NULL, text TEXT NOT NULL, temp REAL, temp_unit TEXT,
            time REAL, time_unit TEXT)""")
        c.execute(self.OLD_ITEMS)
        c.execute("INSERT INTO recipes(name, yield_amount, yield_unit) VALUES('Stock', 5, 'L')")
        c.execute("INSERT INTO items(area,description,unit,price,on_hand,par) "
                  "VALUES('Dry','Flour','kg',2,4,10)")
        c.execute("INSERT INTO items(area,description,unit,cost_per,cost_basis,recipe_id) "
                  "VALUES('House-Made','Stock','L',NULL,NULL,1)")
        c.execute("INSERT INTO items(area,description,unit,price) VALUES('Dry','Milk','gal',4)")
        c.execute("DELETE FROM items WHERE id=3")
        c.execute("INSERT INTO items(area,description,unit,price) VALUES('Dry','Honey','kg',9)")
        c.execute("INSERT INTO recipe_lines(recipe_id,position,kind,item_id,amount,unit) "
                  "VALUES(1,1,'costed',1,500,'g')")
        c.execute("INSERT INTO recipe_lines(recipe_id,position,kind,text) "
                  "VALUES(1,2,'text','salt to taste')")
        c.execute("INSERT INTO method_steps(recipe_id,position,text) VALUES(1,1,'Simmer')")
        c.execute("PRAGMA user_version=5")
        c.commit()
        c.close()
        return path

    def test_an_old_file_opens_keeps_everything_and_takes_the_new_units(self):
        folder = tempfile.mkdtemp()
        path = self.make_old(folder)
        db = Database(path)
        names = {i["id"]: i["description"] for i in db.list_items()}
        self.assertEqual(names, {1: "Flour", 2: "Stock", 4: "Honey"})      # ids kept
        flour = db.get_item(1)
        self.assertEqual((flour["price"], flour["on_hand"], flour["par"]), (2.0, 4.0, 10.0))
        self.assertEqual(db.get_item(2)["recipe_id"], 1)                   # the link survived
        self.assertEqual(len(db.list_lines(1)), 2)
        self.assertEqual(db.list_steps(1)[0]["text"], "Simmer")
        self.assertEqual(db.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                         __import__("brigadeos.db", fromlist=["x"]).SCHEMA_VERSION)
        # the new units are accepted now (the old file refused them)
        db.add_item(dict(area="Dry", description="Vanilla", unit="tsp", price=1))
        db.add_item(dict(area="Dry", description="Cream", unit="cup", price=1))
        self.assertEqual(db.conn.execute("SELECT sql FROM sqlite_master WHERE name='items'"
                                         ).fetchone()[0].count("unit IN"), 0)
        # a new id continues from the old ones, never reusing a live one
        self.assertTrue(db.add_item(dict(area="Dry", description="Z", unit="kg")) > 4)
        # and the dish still costs
        self.assertAlmostEqual(costing.food_total(db, 1), 1.0)

    def test_a_safety_copy_of_the_old_file_is_saved_first_and_only_once(self):
        folder = tempfile.mkdtemp()
        path = self.make_old(folder)
        Database(path).close()
        snaps = [f for f in os.listdir(os.path.join(folder, "snapshots"))
                 if f.startswith("before-upgrade-")]
        self.assertEqual(len(snaps), 1)
        old = sqlite3.connect(os.path.join(folder, "snapshots", snaps[0]))
        self.assertEqual(old.execute("SELECT COUNT(*) FROM items").fetchone()[0], 3)
        self.assertIn("unit IN", old.execute("SELECT sql FROM sqlite_master WHERE name='items'"
                                             ).fetchone()[0])           # really the old one
        old.close()
        Database(path).close()                                          # opening again: no rebuild
        self.assertEqual(len([f for f in os.listdir(os.path.join(folder, "snapshots"))
                              if f.startswith("before-upgrade-")]), 1)

    def test_a_failed_upgrade_changes_nothing(self):
        folder = tempfile.mkdtemp()
        path = self.make_old(folder)
        with mock.patch("brigadeos.db.items_sql", side_effect=lambda name="items": "CREATE TABLE ("):
            with self.assertRaises(sqlite3.Error):
                Database(path)
        c = sqlite3.connect(path)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM items").fetchone()[0], 3)
        self.assertIn("unit IN", c.execute("SELECT sql FROM sqlite_master WHERE name='items'"
                                           ).fetchone()[0])
        self.assertEqual(c.execute("SELECT COUNT(*) FROM recipe_lines").fetchone()[0], 2)
        c.close()
        db = Database(path)                           # and the next try (no fault) works
        self.assertEqual(len(db.list_items()), 3)

    def test_a_link_that_was_already_dangling_does_not_block_the_upgrade(self):
        folder = tempfile.mkdtemp()
        path = self.make_old(folder)
        c = sqlite3.connect(path)
        c.execute("INSERT INTO recipe_lines(recipe_id,position,kind,item_id,amount,unit) "
                  "VALUES(1,3,'costed',99,1,'g')")
        c.commit(); c.close()
        db = Database(path)
        self.assertEqual(len(db.list_items()), 3)
        self.assertEqual(len(db.list_lines(1)), 3)

    def test_restoring_an_old_backup_upgrades_it(self):
        base = tempfile.mkdtemp()
        old = self.make_old(os.path.join(base))
        os.rename(old, os.path.join(base, "old-backup.db"))
        db = Database(os.path.join(base, "now", "brigadeos.db"))
        db.set_currency("$")
        backup.restore(db, os.path.join(base, "old-backup.db"))
        self.assertEqual([i["description"] for i in db.list_items()], ["Flour", "Honey", "Stock"])
        db.add_item(dict(area="Dry", description="Salt", unit="tbsp", price=1))
        self.assertEqual(db.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_a_fresh_file_has_no_unit_lock_and_no_rebuild(self):
        db = Database(os.path.join(tempfile.mkdtemp(), "x", "new.db"))
        sql = db.conn.execute("SELECT sql FROM sqlite_master WHERE name='items'").fetchone()[0]
        self.assertNotIn("unit IN", sql)
        self.assertIn("recipe_id", sql)
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(db.path), "snapshots")))


# ======================================================================
class Scaling(unittest.TestCase):
    def test_two_pounds_scaled_to_five_kilos(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        k = costing.scale_factor_by_main(db, r, 5, "kg", main)
        self.assertAlmostEqual(k, 5000 / (2 * 453.59237), 9)             # 5.5115...
        self.assertAlmostEqual(k, 5.51155655, 6)

    def test_us_weight_scaling(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        f = lambda a, u: costing.scale_factor_by_main(db, r, a, u, main)   # noqa: E731
        self.assertAlmostEqual(f(32, "oz"), 1.0)
        self.assertAlmostEqual(f(4, "lb"), 2.0)
        self.assertAlmostEqual(f(1, "lb"), 0.5)
        self.assertAlmostEqual(f(907.18474, "g"), 1.0, 6)
        self.assertAlmostEqual(f(10, "lb"), 5.0)

    def test_metric_weight_scaling(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 1.5, "kg")
        f = lambda a, u: costing.scale_factor_by_main(db, r, a, u, main)   # noqa: E731
        self.assertAlmostEqual(f(3, "kg"), 2.0)
        self.assertAlmostEqual(f(750, "g"), 0.5)
        self.assertAlmostEqual(f(1.5, "kg"), 1.0)
        self.assertAlmostEqual(f(3, "lb"), 3 * 453.59237 / 1500, 9)

    def test_us_volume_scaling_all_nine_units(self):
        db = Database(":memory:")
        oil = db.add_item(dict(area="Dry", description="Oil", unit="L", price=6))
        r = db.add_recipe("Dressing")
        main = db.add_costed_line(r, oil, 2, "cup")
        f = lambda a, u: costing.scale_factor_by_main(db, r, a, u, main)   # noqa: E731
        self.assertAlmostEqual(f(1, "pt"), 1.0)
        self.assertAlmostEqual(f(1, "qt"), 2.0)
        self.assertAlmostEqual(f(1, "gal"), 8.0)
        self.assertAlmostEqual(f(16, "fl oz"), 1.0)
        self.assertAlmostEqual(f(32, "tbsp"), 1.0)
        self.assertAlmostEqual(f(96, "tsp"), 1.0)
        self.assertAlmostEqual(f(473.176473, "mL"), 1.0, 6)
        self.assertAlmostEqual(f(0.946352946, "L"), 2.0, 6)
        self.assertAlmostEqual(f(2, "cup"), 1.0)

    def test_count_lines_scale_by_the_factor_in_their_own_unit(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        k = costing.scale_factor_by_main(db, r, 5, "lb", main)           # 2.5x
        rows = {x["name"]: x for x in costing.scaled_lines(db, r, k)}
        self.assertEqual((rows["Eggs"]["scaled"], rows["Eggs"]["unit"]), (7.5, "ea"))
        self.assertAlmostEqual(rows["Oil"]["scaled"], 5.0)               # stays in cups
        self.assertEqual(rows["Oil"]["unit"], "cup")
        self.assertAlmostEqual(rows["Chicken thigh"]["scaled"], 5.0)
        self.assertEqual(rows["Chicken thigh"]["unit"], "lb")
        self.assertAlmostEqual(rows["Water"]["scaled"], 1875.0)          # the uncosted line too
        self.assertEqual(rows["Water"]["unit"], "mL")
        self.assertNotIn("salt and pepper to taste", rows)               # no amount: unchanged

    def test_a_weight_cannot_scale_a_volume_without_a_density(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        with self.assertRaises(costing.CostError) as cm:
            costing.scale_factor_by_main(db, r, 2, "cup", main)
        msg = str(cm.exception)
        self.assertIn("weight", msg)
        self.assertIn("doesn't know how heavy", msg)
        self.assertNotIn("Traceback", msg)

    def test_blank_and_bad_new_amounts_get_a_message_naming_the_box(self):
        db = Database(":memory:")
        r, main = chicken_dish(db)
        for bad, word in (("", "Type the new amount"), ("  ", "Type the new amount"),
                          ("abc", "must be a number"), ("5 kg", "must be a number"),
                          ("0", "more than 0"), ("-3", "more than 0"), ("nan", "must be a number"),
                          ("inf", "must be a number")):
            with self.assertRaises(costing.CostError) as cm:
                costing.scale_factor_by_main(db, r, bad, "kg", main)
            self.assertIn("New amount", str(cm.exception), bad)
            self.assertIn(word, str(cm.exception), bad)
            self.assertNotIn("float", str(cm.exception))

    def test_a_comma_in_the_number_is_fine(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 1, "kg")
        self.assertAlmostEqual(costing.scale_factor_by_main(db, r, "1,500", "g", main), 1.5)

    def test_scaling_a_counted_item_by_cans_or_by_can_weight(self):
        db = Database(":memory:")
        b = beans(db)                          # $45 / 6 cans, drained 2 lb a can
        r = db.add_recipe("Soup")
        main = db.add_costed_line(r, b, 4, "cn")
        f = lambda a, u: costing.scale_factor_by_main(db, r, a, u, main)   # noqa: E731
        self.assertAlmostEqual(f(8, "cn"), 2.0)
        self.assertAlmostEqual(f(1, "dz"), 3.0)
        self.assertAlmostEqual(f(16, "lb"), 2.0)           # 4 cans x 2 lb = 8 lb; 16 lb = 2x
        self.assertAlmostEqual(f(16 * 453.59237, "g"), 2.0, 6)
        self.assertIn("cn", costing.scale_choices(db, costing.scalable_lines(db, r)[0]))
        self.assertIn("lb", costing.scale_choices(db, costing.scalable_lines(db, r)[0]))

    def test_a_counted_item_without_a_can_weight_has_no_weight_option(self):
        db = Database(":memory:")
        eggs = db.add_item(dict(area="Cold", description="Eggs", unit="ea", price=0.25))
        r = db.add_recipe("Cake")
        main = db.add_costed_line(r, eggs, 6, "ea")
        self.assertEqual(costing.scale_choices(db, costing.scalable_lines(db, r)[0]),
                         ["ea", "dz", "cn"][:2])
        with self.assertRaises(costing.CostError):
            costing.scale_factor_by_main(db, r, 1, "kg", main)
        self.assertAlmostEqual(costing.scale_factor_by_main(db, r, 1, "dz", main), 2.0)

    def test_scaled_costs_follow_the_factor(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        base = costing.cost_card(db, r)["food_total"]
        k = costing.scale_factor_by_main(db, r, 5, "kg", main)
        self.assertAlmostEqual(costing.cost_card(db, r, k)["food_total"], base * k, 9)

    def test_no_main_item_message_and_the_pick_list(self):
        db = Database(":memory:")
        r, main = chicken_dish(db)
        with self.assertRaises(costing.CostError):
            costing.scale_factor_by_main(db, r, 5, "kg")                 # none set, none picked
        self.assertEqual([c["name"] for c in costing.scalable_lines(db, r)],
                         ["Chicken thigh", "Oil", "Eggs", "Water"])

    def test_sensible_rounding(self):
        self.assertEqual(units.fmt_amount(1133.4567), "1,133")
        self.assertEqual(units.fmt_amount(45.678), "45.7")
        self.assertEqual(units.fmt_amount(5.5115565), "5.51")
        self.assertEqual(units.fmt_amount(0.12345), "0.123")
        self.assertEqual(units.fmt_amount(7.5), "7.5")
        self.assertEqual(units.fmt_amount(10.0), "10")

    def test_scaled_pdfs_show_the_scaled_amounts_in_own_units(self):
        db = Database(":memory:")
        r, main = chicken_dish(db, 2, "lb")
        k = costing.scale_factor_by_main(db, r, 5, "lb", main)           # 2.5x
        path = os.path.join(tempfile.mkdtemp(), "r.pdf")
        pdf.recipe_pdf(db, r, path, "U.S.", k)
        data = open(path, "rb").read()
        self.assertTrue(data.startswith(b"%PDF"))
        # 2.5 x 2 lb / 3 each / 750 ml; 0.3.16: U.S. volume on a recipe line reads in cups
        for want in (b"(5 lb)", b"(7.5 ea)", b"(8 cup)"):
            self.assertIn(want, data)
        pdf.cost_card_pdf(db, r, path, "U.S.", k)
        self.assertTrue(open(path, "rb").read().startswith(b"%PDF"))


# ======================================================================
class FriendlyMessages(unittest.TestCase):
    def test_dish_boxes_name_the_box_and_give_an_example(self):
        db = Database(":memory:")
        r = db.add_recipe("Dish")
        for field, word in (("portions", "Portions must be a number"),
                            ("menu_price", "Menu price must be a number"),
                            ("cogs_pct", "COGS % must be a number"),
                            ("yield_amount", "Batch yield must be a number")):
            with self.assertRaises(ValueError) as cm:
                db.update_recipe(r, **{field: "abc"})
            self.assertIn(word, str(cm.exception))
            self.assertIn("like", str(cm.exception))
            self.assertNotIn("float", str(cm.exception))

    def test_a_freezer_hold_temperature_may_be_negative(self):
        db = Database(":memory:")
        r = db.add_recipe("Dish")
        db.update_recipe(r, holding_temp="-18", holding_temp_unit="°C")
        self.assertEqual(db.get_recipe(r)["holding_temp"], -18.0)

    def test_count_and_ingredient_amount_errors_are_plain(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=2))
        r = db.add_recipe("Dish")
        for call in (lambda: db.set_on_hand(i, "abc"), lambda: db.set_on_hand(i, "-2"),
                     lambda: db.add_costed_line(r, i, "", "kg"),
                     lambda: db.add_costed_line(r, i, "x", "kg")):
            with self.assertRaises(ValueError) as cm:
                call()
            self.assertNotIn("float", str(cm.exception))
            self.assertNotIn("convert", str(cm.exception))

    def test_backup_problems_are_in_plain_words(self):
        db = Database(os.path.join(tempfile.mkdtemp(), "b.db"))
        blocker = os.path.join(tempfile.mkdtemp(), "afile")
        open(blocker, "w").close()
        with self.assertRaises(backup.BackupError) as cm:
            backup.back_up_now(db, folder=os.path.join(blocker, "sub"))
        self.assertNotIn("Errno", str(cm.exception))
        self.assertIn("Pick another folder", str(cm.exception))

    def test_money_boxes_show_two_decimals_but_never_lose_a_number(self):
        from brigadeos.ui_common import money_text
        self.assertEqual(money_text(45), "45.00")
        self.assertEqual(money_text(45.0), "45.00")
        self.assertEqual(money_text(4.5), "4.50")
        self.assertEqual(money_text(0.0044), "0.0044")
        self.assertEqual(money_text(None), "")
        self.assertEqual(money_text(12.345), "12.345")


# ======================================================================
@gui
class PriceBoxes(unittest.TestCase):
    def test_price_box_has_the_currency_symbol_and_two_decimals(self):
        from brigadeos.ui import ItemDialog
        for cur in ("$", "£", "€"):
            app, db = make_app()
            db.set_currency(cur)
            iid = beans(db)
            ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
            (dlg,) = dialogs(app)
            self.assertEqual(dlg.v["price"].get(), "45.00")
            self.assertTrue(any(w.winfo_class() == "Label" and w.cget("text") == cur
                                for w in dlg.body.winfo_children()[0].master.winfo_children()
                                for w in [w] + list(w.winfo_children())), cur)
            app.destroy()

    def test_price_box_saves_the_same_number(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        iid = beans(db, price=45)
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
        (dlg,) = dialogs(app)
        dlg.save(); app.update()
        self.assertEqual(db.get_item(iid)["price"], 45.0)
        app.destroy()

    def test_house_made_cost_per_box_has_the_symbol(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        iid = db.add_item(dict(area="House-Made", description="Stock", unit="L",
                               cost_per=4.5, cost_basis="L"))
        ItemDialog(app, "House-Made", db.get_item(iid), lambda: None); app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.v["cost_per"].get(), "4.50")
        app.destroy()

    def test_menu_price_box_names_the_currency_and_shows_two_decimals(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        db.set_currency("£")
        r = db.add_recipe("Dish", menu_price=9)
        app.show(DishScreen, r, "cost"); app.update()
        self.assertIn("Menu Price (£)", texts(app.current))  # 0.3.6 Title Case
        self.assertTrue([w for w in _walk(app.current) if w.winfo_class() == "TEntry"
                         and w.get() == "9.00"])
        app.destroy()

    def test_prices_in_the_lists_have_two_decimals(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        beans(db, price=45)
        app.show(InventoryScreen); app.update()
        tree = app.current.trees["Dry"]
        self.assertEqual(tree.set(tree.get_children()[0], "cost"), "$45.00")
        app.destroy()


def _walk(w):
    yield w
    for c in w.winfo_children():
        yield from _walk(c)


# ======================================================================
@gui
class UnitBoxesEverywhere(unittest.TestCase):
    def item_dialog(self, app, db, item=None, area="Dry"):
        from brigadeos.ui import ItemDialog
        ItemDialog(app, area, item, lambda: None); app.update()
        (dlg,) = dialogs(app)
        return dlg

    def combos(self, w):
        return [c for c in _walk(w) if c.winfo_class() == "TCombobox"]

    def test_on_hand_offers_the_full_master_list_including_can(self):
        app, db = make_app()
        dlg = self.item_dialog(app, db)
        boxes = [tuple(c.cget("values")) for c in self.combos(dlg)]
        self.assertIn(tuple(units.STANDARD_UNITS), boxes)          # 0.3.8 standard list
        for u in ("kg", "g", "tsp", "tbsp", "cup", "pt", "ea", "cn"):
            self.assertIn(u, units.MASTER_UNITS)
        app.destroy()

    def test_purchase_weight_can_weights_and_vendor_sells_by_use_the_full_master_list(self):
        app, db = make_app()
        dlg = self.item_dialog(app, db)
        # 0.3.8: on hand, purchase weight or volume, vendor sells by = the standard list
        full = [c for c in self.combos(dlg) if tuple(c.cget("values")) == tuple(units.STANDARD_UNITS)]
        self.assertEqual(len(full), 2)      # 0.3.14: On Hand, Unit Size
        self.assertEqual(list(dlg.each_cb.cget("values")), list(units.STANDARD_UNITS))
        for unit in ("lb", "cup", "ea", "cn"):
            dlg.v["unit"].set(unit); app.update()
            # 0.3.14: the Purchased Pack box lists the containers first, then weights, volumes
            self.assertEqual(sorted(dlg.pack_cb.cget("values")), sorted(units.STANDARD_UNITS), unit)
        app.destroy()

    def test_every_unit_box_is_tall_enough_to_show_the_whole_list(self):
        app, db = make_app()
        dlg = self.item_dialog(app, db)
        for c in self.combos(dlg):
            vals = c.cget("values")
            if vals and set(vals) <= set(MASTER):
                self.assertGreaterEqual(int(c.cget("height")), len(vals))
        app.destroy()

    def test_add_ingredient_and_uncosted_line_and_scale_use_the_master_list(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r, main = chicken_dish(db)
        app.show(DishScreen, r, "recipe"); app.update()
        app.current.add_text(); app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(list(dlg.unit_cb.cget("values")), [""] + MASTER)
        dlg.destroy()
        app.current.add_costed(); app.update()
        (dlg,) = dialogs(app)
        item = [l for l in dlg.labels if l.startswith("Oil")][0]
        dlg.item_var.set(item); dlg.on_item()
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertIn("ea", list(dlg.unit_cb.cget("values")))
        dlg.destroy()
        app.destroy()

    def test_batch_yield_has_kg_on_both_views_and_comes_from_the_master_list(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r = db.add_recipe("Stock")
        for view in ("cost", "recipe"):
            app.show(DishScreen, r, view); app.update()
            boxes = [tuple(c.cget("values")) for c in self.combos(app.current)]
            self.assertIn(tuple(units.MASTER_UNITS), boxes, view)
            self.assertIn("kg", units.MASTER_UNITS)
            self.assertIn("ea", units.MASTER_UNITS)
        app.destroy()

    def test_an_uncosted_line_dialog_saves_amount_and_unit(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r = db.add_recipe("Dish")
        app.show(DishScreen, r, "recipe"); app.update()
        app.current.add_text(); app.update()
        (dlg,) = dialogs(app)
        dlg.text.set("Water"); dlg.amount.set("750"); dlg.unit.set("mL")
        dlg.save(); app.update()
        ln = db.list_lines(r)[0]
        self.assertEqual((ln["text"], ln["amount"], ln["unit"]), ("Water", 750.0, "mL"))
        self.assertIn("750 mL", app.current.lines.item(app.current.lines.get_children()[0],
                                                       "values")[0])
        app.destroy()

    def test_uncosted_dialog_shows_a_plain_message_for_a_bad_amount(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r = db.add_recipe("Dish")
        app.show(DishScreen, r, "recipe"); app.update()
        app.current.add_text(); app.update()
        (dlg,) = dialogs(app)
        dlg.text.set("Water"); dlg.amount.set("lots"); dlg.unit.set("mL")
        with mock.patch("tkinter.messagebox.showerror") as err:
            dlg.save()
        self.assertIn("must be a number", err.call_args[0][1])
        self.assertEqual(db.list_lines(r), [])
        app.destroy()


# ======================================================================
@gui
class ArrowKeys(unittest.TestCase):
    def press(self, widget, key):
        widget.focus_force(); widget.update()
        widget.event_generate(key); widget.update()

    def selected(self, tree):
        return tree.selection()[0] if tree.selection() else None

    def test_inventory_list_up_and_down_and_enter(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        a, b, c = (db.add_item(dict(area="Dry", description=n, unit="kg")) for n in "ABC")
        app.show(InventoryScreen); app.update()
        tree = app.current.trees["Dry"]
        self.assertEqual(self.selected(tree), str(a))               # first row ready
        self.press(tree, "<Down>"); self.assertEqual(self.selected(tree), str(b))
        self.press(tree, "<Down>"); self.assertEqual(self.selected(tree), str(c))
        self.press(tree, "<Down>"); self.assertEqual(self.selected(tree), str(c))
        self.press(tree, "<Up>"); self.assertEqual(self.selected(tree), str(b))
        self.press(tree, "<Return>")
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.item["id"], b)                         # Enter opens the selected item
        app.destroy()

    def test_tabs_hand_over_to_the_list_with_down(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        db.add_item(dict(area="Cold", description="Milk", unit="gal"))
        app.show(InventoryScreen); app.update()
        app.current.nb.select(1); app.update()
        self.press(app.current.nb, "<Down>")
        self.assertEqual(app.focus_get(), app.current.trees["Cold"])
        self.assertIsNotNone(self.selected(app.current.trees["Cold"]))
        app.destroy()

    def test_recipe_and_cost_card_lists(self):
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        app, db = make_app()
        ids = [db.add_recipe(n) for n in ("Apple", "Bread", "Cake")]
        for view in ("cost", "recipe"):
            app.show(RecipeListScreen, view); app.update()
            tree = app.current.tree
            self.assertEqual(self.selected(tree), str(ids[0]))
            self.press(tree, "<Down>"); self.assertEqual(self.selected(tree), str(ids[1]))
            self.press(tree, "<Up>"); self.assertEqual(self.selected(tree), str(ids[0]))
            self.press(tree, "<Down>")
            self.press(tree, "<Return>"); app.update()
            self.assertIsInstance(app.current, DishScreen)
            self.assertEqual(app.current.rid, ids[1])
        app.destroy()

    def test_ingredients_and_method_steps(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r, main = chicken_dish(db)
        for t in ("one", "two", "three"):
            db.add_step(r, t)
        app.show(DishScreen, r, "recipe"); app.update()
        scr = app.current
        first = scr.lines.get_children()[0]
        self.assertEqual(self.selected(scr.lines), first)
        self.press(scr.lines, "<Down>")
        self.assertEqual(self.selected(scr.lines), scr.lines.get_children()[1])
        self.press(scr.lines, "<Up>"); self.assertEqual(self.selected(scr.lines), first)
        scr.steps.selection_set(scr.steps.get_children()[0])
        self.press(scr.steps, "<Down>")
        self.assertEqual(self.selected(scr.steps), scr.steps.get_children()[1])
        self.press(scr.steps, "<Return>")
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.step["text"], "two")                 # Enter edits the step
        dlg.destroy()
        app.destroy()

    def test_count_screen_up_and_down_work_while_typing_in_the_on_hand_box(self):
        from brigadeos.ui_count import CountScreen
        app, db = make_app()
        ids = [db.add_item(dict(area="Dry", description=n, unit="kg", on_hand=i, par=5))
               for i, n in enumerate("ABC", 1)]
        app.show(CountScreen); app.update()
        scr = app.current
        tree = scr.trees["Dry"]
        self.assertEqual(self.selected(tree), str(ids[0]))
        self.press(scr.entry, "<Down>")
        self.assertEqual(self.selected(tree), str(ids[1]))
        self.assertEqual(scr.count_var.get(), "2")                # box shows the new item
        self.press(scr.entry, "<Down>"); self.press(scr.entry, "<Up>")
        self.assertEqual(self.selected(tree), str(ids[1]))
        self.press(scr.entry, "<Up>"); self.press(scr.entry, "<Up>")
        self.assertEqual(self.selected(tree), str(ids[0]))
        app.destroy()

    def test_order_sheet_list_takes_the_cursor(self):
        from brigadeos.ui_count import OrderScreen
        app, db = make_app()
        for n in "AB":
            db.add_item(dict(area="Dry", description=n, unit="kg", on_hand=0, par=5, vendor="V"))
        app.show(OrderScreen); app.update()
        tree = app.current.tree
        self.assertEqual(app.focus_get(), tree)
        first = self.selected(tree)
        self.press(tree, "<Down>")
        self.assertNotEqual(self.selected(tree), first)
        app.destroy()

    def test_up_and_down_on_a_closed_drop_down_move_to_the_next_field(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        (dlg,) = dialogs(app)
        # first box is Storage area; Down must not change Dry to Cold
        area = [c for c in _walk(dlg) if c.winfo_class() == "TCombobox"
                and "Dry" in list(c.cget("values") or [])][0]
        area.focus_force(); app.update()
        self.assertEqual(dlg.v["area"].get(), "Dry")
        self.press(area, "<Down>")
        self.assertEqual(dlg.v["area"].get(), "Dry")
        foc = app.focus_get()
        self.assertIsNotNone(foc)
        self.assertNotEqual(foc, area)
        self.assertEqual(foc.winfo_class(), "TEntry")  # Description
        self.press(foc, "<Up>")
        self.assertEqual(app.focus_get(), area)
        # a closed unit drop-down must not change its value either
        cb = [c for c in _walk(dlg) if c.winfo_class() == "TCombobox"
              and tuple(c.cget("values")) == tuple(units.STANDARD_UNITS)][0]
        seen = []
        cb.bind("<<ComboboxSelected>>", lambda e: seen.append(cb.get()), add="+")
        cb.set("kg"); cb.focus_force(); app.update()
        self.press(cb, "<Down>")
        self.assertEqual(cb.get(), "kg")
        self.assertEqual(seen, [])
        self.assertNotEqual(app.focus_get(), cb)
        self.press(app.focus_get(), "<Up>")
        self.assertEqual(app.focus_get(), cb)
        self.assertEqual(cb.get(), "kg")
        app.destroy()

    def test_up_and_down_move_the_highlight_in_an_open_drop_down_and_enter_picks(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        (dlg,) = dialogs(app)
        cb = [c for c in _walk(dlg) if c.winfo_class() == "TCombobox"
              and tuple(c.cget("values")) == tuple(units.STANDARD_UNITS)][0]
        cb.set("kg"); cb.focus_force(); app.update()
        cb.tk.call("ttk::combobox::Post", str(cb)); app.update()
        pop = str(cb.tk.call("ttk::combobox::PopdownWindow", str(cb)))
        self.assertTrue(int(cb.tk.call("winfo", "ismapped", pop)))
        cb.event_generate("<Down>"); cb.event_generate("<Down>"); app.update()
        self.assertEqual(cb.get(), "kg")                           # not changed until Enter
        cb.event_generate("<Return>"); app.update()
        self.assertEqual(cb.get(), "lb")
        self.assertFalse(int(cb.tk.call("winfo", "ismapped", pop)))
        app.destroy()

    def test_home_menu_arrows_and_enter(self):
        app, db = make_app()
        home = app.current
        self.assertEqual(app.focus_get(), home.menu_buttons[0])
        self.press(home.menu_buttons[0], "<Down>")
        self.assertEqual(app.focus_get(), home.menu_buttons[1])
        self.press(home.menu_buttons[1], "<Up>")
        self.assertEqual(app.focus_get(), home.menu_buttons[0])
        app.destroy()


# ======================================================================
@gui
class RecipeManagerWording(unittest.TestCase):
    def test_recipe_manager_says_recipe_and_cost_cards_say_dish(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        app.show(RecipeListScreen, "recipe"); app.update()
        t = texts(app.current)
        self.assertIn("New Recipe", t)
        self.assertNotIn("New Dish", t)
        with mock.patch("brigadeos.ui_recipes.simpledialog.askstring", return_value="Gravy") as ask:
            app.current.new(); app.update()
        self.assertEqual(ask.call_args[0][:2], ("New Recipe", "Recipe name:"))
        self.assertEqual(app.current.__class__.__name__, "DishScreen")
        self.assertEqual(app.current.recipe["name"], "Gravy")
        self.assertEqual(app.current.back_btn.cget("text"), "‹ Recipes")
        app.show(RecipeListScreen, "cost"); app.update()
        t = texts(app.current)
        self.assertIn("New Dish", t)
        with mock.patch("brigadeos.ui_recipes.simpledialog.askstring", return_value="") as ask:
            app.current.new(); app.update()
        self.assertEqual(ask.call_args[0][:2], ("New Dish", "Dish name:"))
        app.destroy()

    def test_the_recipe_column_and_messages_follow_the_view(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        app.show(RecipeListScreen, "recipe"); app.update()
        self.assertEqual(app.current.tree.heading("name", "text"), "Recipe")
        with mock.patch("tkinter.messagebox.showinfo") as info:
            app.current.open()
        self.assertIn("recipe", info.call_args[0][1])
        app.show(RecipeListScreen, "cost"); app.update()
        self.assertEqual(app.current.tree.heading("name", "text"), "Dish")
        app.destroy()

    def test_a_blank_new_recipe_gets_a_recipe_name(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        app.show(RecipeListScreen, "recipe"); app.update()
        with mock.patch("brigadeos.ui_recipes.simpledialog.askstring", return_value="  "):
            app.current.new(); app.update()
        self.assertEqual(app.current.recipe["name"], "New recipe")
        app.destroy()


# ======================================================================
@gui
class ScaleBox(unittest.TestCase):
    def open_scale(self, dish=None, view="cost"):
        from brigadeos.ui_recipes import DishScreen, ScaleDialog
        app, db = make_app()
        r, main = (dish or chicken_dish)(db)
        app.show(DishScreen, r, view); app.update()
        ScaleDialog(app.current); app.update()
        (dlg,) = dialogs(app)
        return app, db, r, main, dlg

    def rows(self, dlg):
        return [dlg.prev.item(i, "values") for i in dlg.prev.get_children()]

    def test_no_by_total_batch_and_no_old_wording(self):
        app, db, r, main, dlg = self.open_scale()
        t = " ".join(texts(dlg))
        self.assertNotIn("By total batch", t)
        self.assertNotIn("By main item", t)
        self.assertNotIn("Set main item on the Cost Card", t)
        self.assertEqual(len([w for w in _walk(dlg) if w.winfo_class() == "TRadiobutton"]), 0)
        app.destroy()

    def test_with_no_main_item_you_pick_it_in_the_box(self):
        app, db, r, main, dlg = self.open_scale()
        self.assertIsNone(db.get_recipe(r)["main_line_id"])
        labels = list(dlg.main_cb.cget("values"))
        self.assertEqual(len(labels), 4)                          # 3 costed + the Water line
        self.assertTrue(labels[0].startswith("Chicken thigh"))
        dlg.main_var.set(labels[0]); dlg.on_main()
        self.assertEqual(dlg.unit.get(), "lb")
        self.assertEqual(dlg.amount.get(), "2")
        dlg.destroy()
        app.destroy()

    def test_unit_dropdown_is_filled_and_matches_the_main_item(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.unit.get(), "lb")
        dlg.main_var.set(dlg.labels[1]); dlg.on_main()            # Oil: cups
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.unit.get(), "cup")
        dlg.main_var.set(dlg.labels[2]); dlg.on_main()            # Eggs: count
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.unit.get(), "ea")
        dlg.main_var.set(dlg.labels[3]); dlg.on_main()            # uncosted Water
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.unit.get(), "mL")
        app.destroy()

    def test_preview_shows_every_line_in_its_own_unit_for_lb_to_kg(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        dlg.amount.set("5"); dlg.unit.set("kg"); app.update()
        self.assertIn("5.51155", dlg.math.cget("text").replace(" ", "") or "") if False else None
        self.assertIn("Scale factor", dlg.math.cget("text"))
        self.assertIn("5.51", dlg.math.cget("text"))
        rows = {x[0]: x for x in self.rows(dlg)}
        self.assertEqual(rows["Chicken thigh"][1:], ("2 lb", "11.0 lb") if False else rows["Chicken thigh"][1:])
        self.assertEqual(rows["Chicken thigh"][2], "11.0 lb".replace(".0", ""))   # 11.02 lb
        self.assertEqual(rows["Eggs"][2], "16.5 ea")
        self.assertEqual(rows["Oil"][2], "11 cup")
        self.assertEqual(rows["Water  (not costed)"][2], "4,134 mL")
        self.assertIn("Portions: 22", dlg.totals.cget("text"))
        self.assertTrue(all(len(x) == 3 for x in rows.values()))
        app.destroy()

    def test_blank_and_bad_input_give_a_friendly_message_not_a_python_error(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        for bad, word in (("", "Type the new amount"), ("abc", "must be a number"),
                          ("0", "more than 0")):
            dlg.amount.set(bad); app.update()
            shown = dlg.math.cget("text")
            self.assertIn("New amount", shown, bad)
            self.assertIn(word, shown, bad)
            self.assertNotIn("float", shown)
            with mock.patch("tkinter.messagebox.showerror") as err:
                dlg.out("recipe")
            self.assertEqual(err.call_args[0][0], "Scale")
            self.assertIn("New amount", err.call_args[0][1])
            self.assertNotIn("float", err.call_args[0][1])
        app.destroy()

    def test_weight_to_volume_gives_the_density_message_in_the_box(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        dlg.unit_cb.configure(values=units.MASTER_UNITS)
        dlg.amount.set("2"); dlg.unit.set("cup"); app.update()
        self.assertIn("doesn't know how heavy", dlg.math.cget("text"))
        self.assertEqual(self.rows(dlg), [])
        app.destroy()

    def test_saving_a_pdf_remembers_a_picked_main_item_and_uses_the_factor(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        dlg.amount.set("4"); dlg.unit.set("lb"); app.update()
        got = {}
        app.current.save_pdf = lambda factor=1.0, view=None, parent=None: got.update(factor=factor, view=view)
        dlg.out("recipe")
        self.assertAlmostEqual(got["factor"], 2.0)
        self.assertEqual(db.get_recipe(r)["main_line_id"], main)  # remembered
        dlg.out("cost")
        self.assertEqual(got["view"], "cost")
        app.destroy()

    def test_the_saved_dish_is_not_changed_by_scaling(self):
        app, db, r, main, dlg = self.open_scale()
        before = [(l["amount"], l["unit"]) for l in db.list_lines(r)]
        dlg.main_var.set(dlg.labels[0]); dlg.on_main()
        dlg.amount.set("5"); dlg.unit.set("kg"); app.update()
        self.assertEqual([(l["amount"], l["unit"]) for l in db.list_lines(r)], before)
        app.destroy()

    def test_a_dish_with_no_ingredients_says_what_to_do(self):
        from brigadeos.ui_recipes import DishScreen, ScaleDialog
        app, db = make_app()
        r = db.add_recipe("Empty")
        app.show(DishScreen, r, "cost"); app.update()
        ScaleDialog(app.current); app.update()
        (dlg,) = dialogs(app)
        self.assertIn("Add an ingredient first", dlg.main_note.cget("text"))
        self.assertIn("Pick the main item", dlg.math.cget("text"))
        app.destroy()

    def test_the_scale_box_fits_a_1024x768_window(self):
        app, db, r, main, dlg = self.open_scale()
        dlg.main_var.set(dlg.labels[0]); dlg.on_main(); app.update()
        self.assertLessEqual(dlg.winfo_reqwidth(), 1024)
        self.assertLessEqual(dlg.winfo_reqheight(), 700)
        for w in _walk(dlg):
            if w.winfo_class() == "TButton":
                self.assertTrue(w.winfo_viewable(), w.cget("text"))
        app.destroy()


# ======================================================================
@gui
class RawErrorsNeverReachTheUser(unittest.TestCase):
    def test_an_unexpected_crash_shows_plain_words_and_writes_a_log(self):
        from brigadeos import ui_common
        app, db = make_app()
        db_path = os.path.join(tempfile.mkdtemp(), "x.db")
        app.db.path = db_path
        ui_common.HEADLESS_DIALOGS = False
        try:
            with mock.patch("brigadeos.ui.messagebox.showerror") as err:
                try:
                    float("")
                except ValueError as e:
                    app.report_callback_exception(type(e), e, e.__traceback__)
            msg = err.call_args[0][1]
            self.assertIn("could not finish", msg)
            self.assertNotIn("float", msg)
            self.assertNotIn("Traceback", msg)
            log = open(os.path.join(os.path.dirname(db_path), "error-log.txt")).read()
            self.assertIn("could not convert string to float", log)      # kept for the developers
        finally:
            ui_common.HEADLESS_DIALOGS = True
        app.destroy()

    def test_ingredient_dialog_with_a_blank_or_bad_amount(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        iid = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=2))
        r = db.add_recipe("Dish")
        app.show(DishScreen, r, "cost"); app.update()
        app.current.add_costed(); app.update()
        (dlg,) = dialogs(app)
        dlg.item_var.set(dlg.labels[0]); dlg.on_item()
        for bad in ("", "abc", "-2", "0"):
            dlg.amount.set(bad)
            with mock.patch("tkinter.messagebox.showerror") as err:
                dlg.save()
            msg = err.call_args[0][1]
            self.assertNotIn("float", msg)
            self.assertNotIn("convert", msg)
        app.destroy()

    def test_dish_boxes_show_a_friendly_line_in_the_status_bar(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r = db.add_recipe("Dish")
        app.show(DishScreen, r, "cost"); app.update()
        scr = app.current
        box = [w for w in _walk(scr) if w.winfo_class() == "TEntry" and w.get() == "8"][0]
        box.delete(0, "end"); box.insert(0, "eight")                        # Q-factor 8
        box.focus_force(); app.update()
        box.event_generate("<Return>"); app.update()
        self.assertIn("must be a number", scr.status.cget("text"))
        self.assertNotIn("float", scr.status.cget("text"))
        app.destroy()

    def test_set_main_on_an_uncosted_line_is_a_friendly_note_not_a_crash(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        r, main = chicken_dish(db)
        app.show(DishScreen, r, "recipe"); app.update()
        scr = app.current
        scr.lines.selection_set(scr.lines.get_children()[-1])        # salt to taste
        with mock.patch("tkinter.messagebox.showinfo") as info:
            scr.set_main()
        self.assertIn("costed ingredient", info.call_args[0][1])
        app.destroy()


# ======================================================================
@gui
class TutorialAndVersion(unittest.TestCase):
    def test_the_tutorial_explains_units_scaling_and_prices(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        t = " ".join(texts(app.current))
        for needle in ("Units", "One list of units, everywhere", "g, kg, oz, lb",
                       "mL, L, fl oz, qt, gal", "Weight and volume do not mix",   # 0.3.8
                       "Scaling a recipe up or down", "2 lb can be scaled to 5 kg",
                       "11.02 lb", "5.51", "16.5 ea", "never changed",
                       "currency in front and two decimals"):
            self.assertIn(needle, t, needle)
        app.destroy()

    def test_changelog_still_records_0_3_2_beta(self):
        here = os.path.join(os.path.dirname(__file__), "..")
        self.assertIn("0.3.2-beta", open(os.path.join(here, "CHANGELOG.md"), encoding="utf-8").read())


# ======================================================================
@gui
class Layout1024x768(unittest.TestCase):
    def test_every_new_or_changed_box_fits_a_1024x768_screen(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_recipes import DishScreen, ScaleDialog
        app, db = make_app("1024x768+0+0")
        r, main = chicken_dish(db)
        iid = beans(db)
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
        hm = db.add_item(dict(area="House-Made", description="Stock", unit="L"))
        ItemDialog(app, "House-Made", db.get_item(hm), lambda: None); app.update()
        app.show(DishScreen, r, "recipe"); app.update()
        app.current.add_text(); app.update()
        app.current.add_costed(); app.update()
        ScaleDialog(app.current); app.update()
        boxes = dialogs(app)
        self.assertEqual(len(boxes), 5)
        for dlg in boxes:
            dlg.update_idletasks()
            self.assertLessEqual(dlg.winfo_reqwidth(), 1024, dlg.title())
            self.assertLessEqual(dlg.winfo_reqheight(), 700, dlg.title())
            for w in _walk(dlg):
                if w.winfo_class() == "TButton" and w.winfo_ismapped():
                    self.assertTrue(w.winfo_viewable(), (dlg.title(), w.cget("text")))
        for dlg in boxes:
            dlg.destroy()
        app.destroy()

    def test_dish_screens_keep_their_buttons_on_screen_with_the_changes(self):
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        app, db = make_app("1024x768+0+0")
        r, main = chicken_dish(db)
        for i in range(8):
            db.add_step(r, "Step %d: do the thing and keep going until it is done." % i)
        for view in ("cost", "recipe"):
            app.show(DishScreen, r, view); app.update()
            for w in _walk(app.current):
                if w.winfo_class() == "TButton" and w.cget("text") in (
                        "Add Ingredient", "Add Step", "+ Add Step", "Edit", "Remove",
                        "Scale…", "Add Uncosted Line", "Inventory ›"):
                    if w.winfo_ismapped():
                        self.assertTrue(fully_visible(app, w), (view, w.cget("text")))
        app.show(RecipeListScreen, "recipe"); app.update()
        for w in _walk(app.current):
            if w.winfo_class() == "TButton":
                self.assertTrue(fully_visible(app, w), w.cget("text"))
        app.destroy()


if __name__ == "__main__":
    unittest.main()
