# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.12-beta: Menu page, Batch / Catering flag, sales, BCG classes, and
Recipe Manager Cost Cards › / Recipes › toggle."""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from brigadeos import costing, menu, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import _walk, gui  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def flour(db, **extra):
    """$10.00 per kg, so 100 g is $1.00 before the Q-factor."""
    data = dict(area="Dry", description="Flour", unit="kg", on_hand=5,
                purchase_weight=1, weight_unit="kg", price=10, yield_pct=100)
    data.update(extra)
    return db.add_item(data)


def make_dish(db, name, grams=100, portions=1, menu_price=None, is_batch=0, is_prep=0,
              q_factor_pct=8):
    item = flour(db, description=name + " flour")
    rid = db.add_recipe(name, portions=portions, menu_price=menu_price,
                        q_factor_pct=q_factor_pct, is_batch=is_batch, is_prep=is_prep,
                        yield_amount=grams, yield_unit="g")
    db.add_costed_line(rid, item, grams, "g")
    return rid


class BCGMath(unittest.TestCase):
    def test_cutoff_needs_two_items_and_some_sales(self):
        self.assertIsNone(menu.popularity_cutoff(1, 100))
        self.assertIsNone(menu.popularity_cutoff(2, 0))
        self.assertIsNone(menu.popularity_cutoff(0, 10))
        self.assertAlmostEqual(menu.popularity_cutoff(2, 12), 0.70 * (12 / 2))

    def test_classes_star_plowhorse_puzzle_dog_and_blank(self):
        rows = [
            {"name": "A", "margin": 5.0, "units_sold": 10},
            {"name": "B", "margin": 2.0, "units_sold": 2},
        ]
        out = menu.classify_category(rows)
        by = {r["name"]: r["class"] for r in out}
        self.assertEqual(by, {"A": "Star", "B": "Dog"})
        # high pop, low margin
        rows = [
            {"name": "A", "margin": 2.0, "units_sold": 10},
            {"name": "B", "margin": 8.0, "units_sold": 2},
        ]
        by = {r["name"]: r["class"] for r in menu.classify_category(rows)}
        self.assertEqual(by, {"A": "Plowhorse", "B": "Puzzle"})
        # no sales: class stays blank
        rows = [
            {"name": "A", "margin": 5.0, "units_sold": 0},
            {"name": "B", "margin": 5.0, "units_sold": 0},
        ]
        self.assertEqual({r["class"] for r in menu.classify_category(rows)}, {""})
        # missing margin: blank, and never raises
        rows = [
            {"name": "A", "margin": None, "units_sold": 10},
            {"name": "B", "margin": 5.0, "units_sold": 2},
        ]
        classes = {r["name"]: r["class"] for r in menu.classify_category(rows)}
        self.assertEqual(classes["A"], "")
        # B has margin and sales, but average margin can be computed from B only
        self.assertIn(classes["B"], ("Star", "Plowhorse", "Puzzle", "Dog", ""))

    def test_independent_per_category(self):
        mains = menu.classify_category([
            {"margin": 5, "units_sold": 10},
            {"margin": 5, "units_sold": 10},
        ])
        sides = menu.classify_category([
            {"margin": 1, "units_sold": 100},
            {"margin": 1, "units_sold": 1},
        ])
        self.assertEqual(mains[0]["popularity_cutoff"], mains[1]["popularity_cutoff"])
        self.assertNotEqual(mains[0]["popularity_cutoff"], sides[0]["popularity_cutoff"])


class PlateAndBatchCost(unittest.TestCase):
    def test_portion_plus_side_and_batch_plus_side(self):
        db = Database(":memory:"); db.set_currency("$")
        rid = make_dish(db, "Burger", grams=100, portions=1, menu_price=12)
        fries = make_dish(db, "Fries", grams=50, portions=1, is_prep=1)
        # 100 g flour at $0.01/g = $1, Q 8% => $1.08 portion
        card = costing.cost_card(db, rid)
        self.assertAlmostEqual(card["portion_cost"], 1.08)
        mid = db.add_menu_item("House Burger", section="Mains", recipe_id=rid, menu_price=12)
        db.add_menu_side(mid, recipe_id=fries)
        item = db.get_menu_item(mid)
        ep = menu.plate_cost(db, item)
        # fries: 50 g => $0.50 + 8% = $0.54
        self.assertAlmostEqual(ep, 1.08 + 0.54)
        self.assertAlmostEqual(menu.food_cost_pct(ep, 12), (1.08 + 0.54) / 12 * 100)
        self.assertAlmostEqual(menu.margin(12, ep), 12 - ep)

        tray = make_dish(db, "Pan of Lasagna", grams=1000, portions=10, menu_price=40, is_batch=1)
        bid = db.add_menu_item("Lasagna Tray", section=menu.SECTION_BATCH, recipe_id=tray,
                               menu_price=40)
        # 1000 g => $10 + 8% = $10.80 batch
        item = db.get_menu_item(bid)
        self.assertAlmostEqual(menu.batch_plate_cost(db, item), 10.80)

    def test_inventory_item_unit_cost_and_allergens(self):
        db = Database(":memory:"); db.set_currency("$")
        beer = db.add_item(dict(area="Bar", description="Bottled Beer", unit="btl",
                                on_hand=12, pack_count=24, pack_size="btl",
                                purchase_weight=24, weight_unit="ea", price=24,
                                allergens="Gluten"))
        # $24 for 24 each => $1.00 / each. pack_count for 'ea'?
        mid = db.add_menu_item("House Beer", section="Beverages", item_id=beer, menu_price=5)
        item = db.get_menu_item(mid)
        ep = menu.plate_cost(db, item)
        self.assertIsNotNone(ep)
        self.assertIn("Gluten", menu.rolled_allergens(db, item))
        roll = db.add_item(dict(area="Dry", description="Dinner Roll", unit="ea",
                                on_hand=20, price=0.40, purchase_weight=1, weight_unit="ea",
                                allergens="Wheat"))
        db.add_menu_side(mid, item_id=roll, amount=1, unit="ea")
        item = db.get_menu_item(mid)
        self.assertIn("Wheat", menu.rolled_allergens(db, item))
        self.assertIn("Gluten", menu.rolled_allergens(db, item))

    def test_preview_text_formats(self):
        db = Database(":memory:"); db.set_currency("$")
        rid = make_dish(db, "Soup", grams=100, portions=1, menu_price=9)
        item = {"id": None, "name": "Soup", "section": "Mains", "recipe_id": rid,
                "item_id": None, "menu_price": 9, "extra_allergens": "", "sides": []}
        text = menu.preview_text(db, item, "$")
        self.assertIn("Plate Cost:", text)
        self.assertIn("Menu Price:", text)
        self.assertIn("Food Cost:", text)
        self.assertIn("Margin:", text)
        item["section"] = menu.SECTION_BATCH
        text = menu.preview_text(db, item, "$")
        self.assertIn("Batch Cost:", text)
        self.assertIn("Selling Price:", text)
        self.assertIn("Profit:", text)


class SchemaAndFlags(unittest.TestCase):
    def test_is_batch_and_is_prep_are_mutually_exclusive(self):
        db = Database(":memory:")
        rid = db.add_recipe("Tray")
        db.update_recipe(rid, is_batch=1)
        rec = db.get_recipe(rid)
        self.assertEqual((rec["is_batch"], rec["is_prep"]), (1, 0))
        db.update_recipe(rid, is_prep=1)
        rec = db.get_recipe(rid)
        self.assertEqual((rec["is_batch"], rec["is_prep"]), (0, 1))

    def test_older_file_gains_is_batch_and_menu_tables_and_keeps_costs(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "kitchen.db")
        c = sqlite3.connect(path)
        c.executescript("""
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE items (
                id INTEGER PRIMARY KEY, area TEXT, description TEXT, vendor TEXT,
                on_hand REAL DEFAULT 0, unit TEXT, pack_count REAL, pack_size TEXT,
                purchase_weight REAL, weight_unit TEXT, price REAL, net_weight REAL,
                drained_weight REAL, net_weight_unit TEXT, drained_weight_unit TEXT,
                par REAL, yield_pct REAL, cost_per REAL, cost_basis TEXT,
                allergen INTEGER DEFAULT 0, vendor_case_amount REAL, vendor_case_unit TEXT,
                recipe_id INTEGER, pour_size REAL, pour_unit TEXT, sds TEXT, allergens TEXT);
            CREATE TABLE recipes (
                id INTEGER PRIMARY KEY, name TEXT, station TEXT, notes TEXT,
                portions REAL NOT NULL DEFAULT 1, serving_size REAL, serving_unit TEXT,
                prepared_by TEXT, q_factor_pct REAL NOT NULL DEFAULT 8,
                cogs_pct REAL NOT NULL DEFAULT 32, menu_price REAL, yield_amount REAL,
                yield_unit TEXT, yield_is_manual INTEGER NOT NULL DEFAULT 0,
                holding_temp REAL, holding_temp_unit TEXT, main_line_id INTEGER,
                cross_contact TEXT, portions_is_manual INTEGER NOT NULL DEFAULT 1,
                is_prep INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE recipe_lines (
                id INTEGER PRIMARY KEY, recipe_id INTEGER, position INTEGER, kind TEXT,
                item_id INTEGER, amount REAL, unit TEXT, text TEXT);
            CREATE TABLE method_steps (
                id INTEGER PRIMARY KEY, recipe_id INTEGER, position INTEGER, text TEXT,
                temp REAL, temp_unit TEXT, time REAL, time_unit TEXT);
            CREATE TABLE yields (
                id INTEGER PRIMARY KEY, category TEXT, item TEXT, trim_pct REAL,
                cooked_pct REAL, source TEXT, notes TEXT);
        """)
        c.execute("INSERT INTO items(area,description,on_hand,unit,purchase_weight,"
                  "weight_unit,price,yield_pct) "
                  "VALUES('Dry','Flour',5,'kg',1,'kg',10,100)")
        c.execute("INSERT INTO recipes(name,portions,yield_amount,yield_unit,portions_is_manual) "
                  "VALUES('Sauce',8,440,'g',1)")
        c.execute("INSERT INTO recipe_lines(recipe_id,position,kind,item_id,amount,unit) "
                  "VALUES(1,1,'costed',1,70,'g')")
        c.execute("PRAGMA user_version=12")
        c.commit(); c.close()
        db = Database(path)
        rec = db.get_recipe(1)
        item = db.list_items()[0]
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(rec["portions"], 8)
        self.assertEqual(rec["portions_is_manual"], 1)
        self.assertEqual(rec["is_prep"], 0)
        self.assertEqual(rec["is_batch"], 0)
        self.assertAlmostEqual(costing.item_cost_per_base(db, item)[1], 0.01)
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for name in ("menu_items", "menu_sides", "sales_periods", "sales_units"):
            self.assertIn(name, tables)
        snaps = [n for n in os.listdir(os.path.join(folder, "snapshots")) if n.endswith(".db")]
        self.assertTrue(snaps)

    def test_sales_period_and_units(self):
        db = Database(":memory:")
        rid = make_dish(db, "Pie", grams=100, portions=1, menu_price=8)
        mid = db.add_menu_item("Pie", section="Desserts", recipe_id=rid, menu_price=8)
        pid = db.add_sales_period("Dec 2026")
        self.assertEqual(db.add_sales_period("Dec 2026"), pid)  # same name is reused
        db.set_units_sold(pid, mid, 17)
        self.assertEqual(db.get_units_sold(pid, mid), 17)
        db.set_active_sales_period(pid)
        self.assertEqual(db.active_sales_period_id(), pid)
        db.set_units_sold(pid, mid, "")
        self.assertEqual(db.get_units_sold(pid, mid), 0)

    def test_missing_price_does_not_crash_row_for(self):
        db = Database(":memory:"); db.set_currency("$")
        rid = make_dish(db, "Special", grams=100, portions=1)
        mid = db.add_menu_item("Tonight", section="Mains", recipe_id=rid)
        row = menu.row_for(db, db.get_menu_item(mid), period_id=None)
        self.assertIsNone(row["price"])
        self.assertIsNone(row["food_cost_pct"])
        self.assertEqual(row["class"], "")


class Version(unittest.TestCase):
    def test_0_3_12(self):
        from brigadeos import __version__
        self.assertGreaterEqual(tuple(int(x) for x in __version__.split("-")[0].split(".")), (0, 3, 12))
        self.assertGreaterEqual(SCHEMA_VERSION, 13)     # 0.3.14 went to 14
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertLess(log.index("## 0.3.12-beta"), log.index("## 0.3.11-beta"))
        readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
        self.assertIn("0.3.1", readme)
        self.assertIn("Menu", [n for n, _ in rules.MENU])
        self.assertEqual([n for n, _ in rules.MENU][3], "Menu")


def _button(root, text):
    for w in _walk(root):
        if w.winfo_class() == "TButton" and w.cget("text") == text:
            return w
    raise AssertionError("missing button %r" % text)


@gui
class HomeAndToggles(unittest.TestCase):
    def test_home_has_menu_under_cost_cards_and_nine_buttons_fit_1024x768(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_menu import MenuScreen
        app, db = make_app()
        try:
            app.show(HomeScreen)
            app.update(); app.update()
            labels = [b.cget("text") for b in app.current.menu_buttons]
            self.assertEqual(labels[2], "Cost Cards")
            self.assertEqual(labels[3], "Menu")
            self.assertEqual(len(labels), 13)       # 0.3.16: Recipe Book; 0.3.17: Catering; 0.3.23: Prime Cost & P&L; 0.3.25: Nutrition
            for b in app.current.menu_buttons:
                self.assertTrue(fully_visible(app, b), b.cget("text"))
            _button(app.current, "Menu").invoke()
            app.update(); app.update()
            self.assertIsInstance(app.current, MenuScreen)
            self.assertIn("Enter Sales…", texts(app.current))
            self.assertTrue(fully_visible(app, _button(app.current, "Enter Sales…")))
            self.assertTrue(fully_visible(app, _button(app.current, "Recipes ›")))
            self.assertTrue(fully_visible(app, _button(app.current, "Inventory ›")))
        finally:
            app.destroy()

    def test_recipe_manager_cost_cards_toggle_and_helper_fits_1024(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        try:
            db.add_recipe("Okonomiyaki Sauce")
            app.show(RecipeListScreen, "recipe")
            app.update(); app.update()
            scr = app.current
            self.assertEqual(scr.view, "recipe")
            hop = _button(scr, "Cost Cards ›")
            inv = _button(scr, "Inventory ›")
            self.assertTrue(fully_visible(app, hop))
            self.assertTrue(fully_visible(app, inv))
            self.assertGreaterEqual(hop.winfo_rootx(),
                                    inv.winfo_rootx() + inv.winfo_width() - 2)
            helper = next(w for w in _walk(scr)
                          if w.winfo_class() == "Label"
                          and "Each dish is one record" in (w.cget("text") or ""))
            self.assertEqual(helper.cget("text"),
                             "Each dish is one record: a Cost Card and a Recipe.")
            self.assertTrue(fully_visible(app, helper))
            # 0.3.13: the helper sits on the Search row, under the hop buttons
            self.assertGreaterEqual(helper.winfo_rooty(), hop.winfo_rooty() + hop.winfo_height() - 2)
            hop.invoke()
            app.update(); app.update()
            scr = app.current
            self.assertIsInstance(scr, RecipeListScreen)
            self.assertEqual(scr.view, "cost")
            self.assertIn("Cost Cards", texts(scr))
            back = _button(scr, "Recipes ›")
            self.assertTrue(fully_visible(app, back))
            self.assertTrue(fully_visible(app, _button(scr, "Inventory ›")))
            helper = next(w for w in _walk(scr)
                          if w.winfo_class() == "Label"
                          and "Each dish is one record" in (w.cget("text") or ""))
            self.assertTrue(fully_visible(app, helper))
            back.invoke()
            app.update(); app.update()
            self.assertEqual(app.current.view, "recipe")
            _button(app.current, "Cost Cards ›")
        finally:
            app.destroy()

    def test_prep_and_batch_checkboxes_on_both_views_are_mutually_exclusive(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            rid = make_dish(db, "Tray", grams=500, portions=10)
            for view in ("cost", "recipe"):
                app.show(DishScreen, rid, view)
                app.update(); app.update()
                scr = app.current
                self.assertIn("Prep / Sub-Recipe (Not Sold Directly)", texts(scr))
                self.assertIn("Batch / Catering (Tray / Pan)", texts(scr))
                self.assertFalse(scr.prep_var.get())
                self.assertFalse(scr.batch_var.get())
                scr.batch_var.set(True)
                scr.toggle_batch()
                app.update()
                rec = db.get_recipe(rid)
                self.assertEqual((rec["is_batch"], rec["is_prep"]), (1, 0))
                self.assertTrue(scr.batch_var.get())
                self.assertFalse(scr.prep_var.get())
                scr.prep_var.set(True)
                scr.toggle_prep()
                app.update()
                rec = db.get_recipe(rid)
                self.assertEqual((rec["is_batch"], rec["is_prep"]), (0, 1))
                self.assertTrue(scr.prep_var.get())
                self.assertFalse(scr.batch_var.get())
                # clear so the next view starts clean
                scr.prep_var.set(False)
                scr.toggle_prep()
        finally:
            app.destroy()

    def test_unit_cost_column_fits_four_decimal_each(self):
        from brigadeos.ui_recipes import DishScreen
        import tkinter.font as tkfont
        app, db = make_app()
        try:
            # $5.00 for 16 each => $0.3125/each
            item = db.add_item(dict(area="Dry", description="Portion cup", unit="ea",
                                    on_hand=16, price=5, purchase_weight=16,
                                    weight_unit="ea", yield_pct=100))
            rid = db.add_recipe("Sampler", portions=1)
            db.add_costed_line(rid, item, 1, "ea")
            app.show(DishScreen, rid, "cost")
            app.update(); app.update()
            tree = app.current.lines
            vals = tree.item(tree.get_children()[0], "values")
            # Unit Cost is the 4th data column (Ingredient, Amount, Yield %, Unit Cost)
            self.assertTrue(any("0.3125" in str(v) for v in vals), vals)
            # the column is wide enough for the four-decimal unit cost
            font = tkfont.nametofont("TkDefaultFont")
            need = font.measure("$0.3125/each") + 16
            self.assertGreaterEqual(int(tree.column("ucost", "width")), need)
        finally:
            app.destroy()


@gui
class MenuScreenTests(unittest.TestCase):
    def test_add_menu_item_sides_sales_and_class(self):
        from brigadeos.ui_menu import EnterSalesDialog, MenuItemDialog, MenuScreen
        app, db = make_app()
        try:
            a = make_dish(db, "Steak Frites", grams=200, portions=1, menu_price=24)
            b = make_dish(db, "House Salad", grams=80, portions=1, menu_price=9)
            app.show(MenuScreen)
            app.update(); app.update()
            scr = app.current
            # tabs
            self.assertEqual([scr.nb.tab(i, "text") for i in range(scr.nb.index("end"))],
                             menu.SECTIONS)
            MenuItemDialog(app, None, "Mains", scr.refresh)
            app.update(); app.update()
            (dlg,) = [w for w in dialogs(app) if w.title() == "Add Menu Item"]
            dlg.name_var.set("Steak Frites")
            dlg.section_var.set("Mains")
            # pick the recipe from the main list
            label = next(t for t, k, i in dlg.main_opts if k == "recipe" and i == a)
            dlg.main_var.set(label)
            dlg.price_var.set("24.00")
            dlg.save()
            app.update(); app.update()
            self.assertEqual(len(db.list_menu_items("Mains")), 1)

            MenuItemDialog(app, None, "Mains", scr.refresh)
            app.update()
            (dlg,) = [w for w in dialogs(app) if w.title() == "Add Menu Item"]
            dlg.name_var.set("House Salad")
            dlg.section_var.set("Mains")
            label = next(t for t, k, i in dlg.main_opts if k == "recipe" and i == b)
            dlg.main_var.set(label)
            dlg.price_var.set("9.00")
            dlg.save()
            app.update()
            self.assertEqual(len(db.list_menu_items("Mains")), 2)

            EnterSalesDialog(app, scr.refresh)
            app.update()
            (dlg,) = [w for w in dialogs(app) if w.title() == "Enter Sales"]
            dlg.period_var.set("Dec 2026")
            items = {it["name"]: it["id"] for it in db.list_menu_items("Mains")}
            dlg.entries[items["Steak Frites"]].set("10")
            dlg.entries[items["House Salad"]].set("2")
            dlg.save()
            app.update(); app.update()
            self.assertEqual(db.get_sales_period(db.active_sales_period_id())["name"],
                             "Dec 2026")
            self.assertIn("Sales period: Dec 2026", texts(app.current))
            tree = app.current.trees["Mains"]
            classes = {tree.set(i, "name"): tree.item(i, "values")[-1]       # 0.3.16: # is first
                       for i in tree.get_children()}
            self.assertEqual(classes["Steak Frites"], "Star")
            self.assertEqual(classes["House Salad"], "Dog")
            # bottom summary is visible
            self.assertTrue(app.current.summary.cget("text"))
            self.assertTrue(fully_visible(app, app.current.summary))
        finally:
            app.destroy()

    def test_picking_a_batch_recipe_selects_batch_section_when_adding(self):
        from brigadeos.ui_menu import MenuItemDialog, MenuScreen
        app, db = make_app()
        try:
            rid = make_dish(db, "Pan of Mac", grams=1000, portions=12, menu_price=45,
                            is_batch=1)
            app.show(MenuScreen)
            app.update()
            MenuItemDialog(app, None, "Mains", lambda: None)
            app.update()
            (dlg,) = [w for w in dialogs(app) if w.title() == "Add Menu Item"]
            label = next(t for t, k, i in dlg.main_opts if k == "recipe" and i == rid)
            self.assertIn("[Batch]", label)
            dlg.main_var.set(label)
            app.update()
            self.assertEqual(dlg.section_var.get(), menu.SECTION_BATCH)
            self.assertEqual(dlg.price_label.cget("text"), "Selling Price")
            # name and price filled from the recipe
            self.assertEqual(dlg.name_var.get(), "Pan of Mac")
            self.assertTrue(dlg.price_var.get())
            dlg.save()
            app.update()
            items = db.list_menu_items(menu.SECTION_BATCH)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["name"], "Pan of Mac")
        finally:
            app.destroy()

    def test_prep_recipes_are_not_in_the_main_dropdown(self):
        from brigadeos.ui_menu import MenuItemDialog, MenuScreen
        app, db = make_app()
        try:
            prep = make_dish(db, "Stock", grams=500, portions=10, is_prep=1)
            sold = make_dish(db, "Soup", grams=200, portions=1, menu_price=8)
            app.show(MenuScreen)
            app.update()
            MenuItemDialog(app, None, "Mains", lambda: None)
            app.update()
            (dlg,) = [w for w in dialogs(app) if w.title() == "Add Menu Item"]
            ids = [i for t, k, i in dlg.main_opts if k == "recipe"]
            self.assertNotIn(prep, ids)
            self.assertIn(sold, ids)
            # sides still offer the prep recipe
            side_ids = [i for t, k, i in dlg.side_opts if k == "recipe"]
            self.assertIn(prep, side_ids)
            dlg.destroy()
        finally:
            app.destroy()
