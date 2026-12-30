# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.11-beta: Bought-as Edit Item row, live cost preview, inventory dollar totals,
clean Vendor Sells By and Price per Unit, auto portions, prep / sub-recipe, Amount
column, Inventory and Recipe Manager buttons, and a lossless open of a 0.3.10 data file."""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from brigadeos import costing, pdf, purchase, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import gui  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def oyster(db, **extra):
    data = dict(area="Dry", description="Oyster Sauce", unit="btl", on_hand=4,
                pack_count=12, pack_size="btl", purchase_weight=3000, weight_unit="mL",
                price=36, par=6, vendor="Lee Kum Kee", allergens="Wheat, Soy")
    data.update(extra)
    return db.add_item(data)


class BoughtAsMapping(unittest.TestCase):
    def test_size_of_each_is_total_divided_by_count_never_multiplied_again(self):
        db = Database(":memory:"); db.set_currency("$")
        item = db.get_item(oyster(db))
        b = purchase.bought_as_from_item(item)
        self.assertEqual((b["count"], b["pack_unit"], b["each_unit"]), (12, "btl", "mL"))
        self.assertAlmostEqual(b["each_size"], 250)
        before = costing.item_cost_per_base(db, item)
        stored = purchase.store_bought_as(12, "btl", 250, "mL", 36, original=item)
        self.assertEqual(stored["purchase_weight"], 3000)
        self.assertEqual(stored["weight_unit"], "mL")
        item.update(stored)
        db.update_item(item["id"], item)
        self.assertEqual(costing.item_cost_per_base(db, db.get_item(item["id"])), before)

    def test_single_bag_defaults_count_to_one(self):
        b = purchase.bought_as_from_item(dict(
            pack_count=None, pack_size="bg", purchase_weight=25, weight_unit="kg", price=21.5,
            unit="kg"))
        self.assertEqual((b["count"], b["pack_unit"], b["each_size"], b["each_unit"]),
                         (1, "bg", 25, "kg"))

    def test_case_priced_item_keeps_one_case_on_an_unchanged_save(self):
        db = Database(":memory:"); db.set_currency("$")
        i = db.add_item(dict(area="Dry", description="Beans", unit="cs", pack_count=6,
                             pack_size="cn", purchase_weight=1, weight_unit="cs",
                             price=45, net_weight=3, net_weight_unit="lb",
                             drained_weight=2, drained_weight_unit="lb"))
        item = db.get_item(i)
        before = costing.item_cost_per_base(db, item)
        b = purchase.bought_as_from_item(item)
        self.assertIsNone(b["each_size"])  # must not invent a weight from the can
        stored = purchase.store_bought_as(b["count"], b["pack_unit"], b["each_size"],
                                          b["each_unit"], 45, original=item)
        self.assertEqual((stored["purchase_weight"], stored["weight_unit"]), (1, "cs"))
        item.update(stored)
        db.update_item(i, item)
        self.assertEqual(costing.item_cost_per_base(db, db.get_item(i)), before)
        self.assertEqual(before, ("count", 7.5))

    def test_editing_the_size_rewrites_the_total_only(self):
        stored = purchase.store_bought_as(12, "btl", 200, "mL", 36, original=dict(
            pack_count=12, pack_size="btl", purchase_weight=3000, weight_unit="mL", price=36))
        self.assertEqual((stored["purchase_weight"], stored["weight_unit"]), (2400, "mL"))

    def test_live_preview_names_litre_and_four_decimal_ml(self):
        text = purchase.live_cost_text(dict(
            pack_count=12, pack_size="btl", purchase_weight=3000, weight_unit="mL",
            price=36, unit="btl"), "$")
        self.assertIn("Total: 3,000 mL", text)
        self.assertIn("$3.00/btl", text)
        self.assertIn("$12.00/L", text)
        self.assertIn("$0.0120/mL", text)
        self.assertNotIn("$0.00/g", text)
        self.assertNotIn("$0.00/mL", text)


class InventoryDisplay(unittest.TestCase):
    def test_vendor_sells_by_never_says_case_case(self):
        self.assertEqual(purchase.vendor_sells_text(
            {"vendor_case_amount": 1, "vendor_case_unit": "cs"}), "1 cs")
        self.assertEqual(purchase.vendor_sells_text(
            {"vendor_case_amount": 2, "vendor_case_unit": "cs"}), "2 cs")
        self.assertEqual(purchase.vendor_sells_text(
            {"vendor_case_amount": 12, "vendor_case_unit": "btl"}), "12 btl")
        self.assertEqual(purchase.vendor_sells_text({}), "")

    def test_price_per_unit_uses_kg_when_two_decimals_would_be_zero(self):
        text = purchase.price_per_unit_text(dict(purchase_weight=18000, weight_unit="g",
                                                 price=4.50), "$")
        self.assertEqual(text, "$0.25/kg")
        self.assertNotIn("$0.00", text)
        text = purchase.price_per_unit_text(dict(purchase_weight=3000, weight_unit="mL",
                                                 price=36), "$")
        self.assertNotIn("$0.00", text)
        text = purchase.price_per_unit_text(dict(purchase_weight=10000, weight_unit="mL",
                                                 price=4), "$")
        self.assertIn("/L", text)
        self.assertNotIn("$0.00/mL", text)

    def test_inventory_totals_skip_unvalued_items_and_never_raise(self):
        db = Database(":memory:"); db.set_currency("$")
        oyster(db, on_hand=4)          # 4 bottles: 4/12 of $36 = $12
        db.add_item(dict(area="Dry", description="Mystery", unit="kg", on_hand=5))  # no price
        tot = purchase.inventory_totals(db)
        self.assertAlmostEqual(tot["Dry"], 12)
        self.assertAlmostEqual(tot["all"], 12)
        self.assertEqual(tot["Cold"], 0)


class AutoPortionsAndPrep(unittest.TestCase):
    def test_auto_portions_when_units_match(self):
        self.assertEqual(purchase.auto_portions(440, "g", 10, "g"), 44)
        self.assertEqual(purchase.auto_portions(1, "kg", 10, "g"), 100)
        self.assertIsNone(purchase.auto_portions(440, "g", 10, "mL"))
        self.assertIsNone(purchase.auto_portions(440, "g", None, "g"))

    def test_existing_portions_stay_manual_after_upgrade_and_new_dishes_can_be_automatic(self):
        db = Database(":memory:"); db.set_currency("$")
        r = db.add_recipe("Sauce", portions=8, serving_size=10, serving_unit="g",
                          yield_amount=440, yield_unit="g")
        rec = db.get_recipe(r)
        self.assertEqual(rec["portions"], 8)
        self.assertTrue(rec["portions_is_manual"])
        self.assertFalse(purchase.sync_auto_portions(db, r))
        self.assertEqual(db.get_recipe(r)["portions"], 8)
        n = db.add_recipe("New sauce")
        self.assertFalse(db.get_recipe(n)["portions_is_manual"])
        db.update_recipe(n, serving_size=10, serving_unit="g", yield_amount=440,
                         yield_unit="g", yield_is_manual=1)
        self.assertTrue(purchase.sync_auto_portions(db, n))
        self.assertEqual(db.get_recipe(n)["portions"], 44)

    def test_cost_per_yield_text(self):
        text = purchase.cost_per_yield_text(
            {"yield_amount": 1000, "yield_unit": "g", "total_after_q": 6.80}, "$")
        self.assertIn("$6.80/kg", text)
        self.assertIn("$0.0068/g", text)


class SchemaUpgrade(unittest.TestCase):
    def test_0_3_10_file_keeps_costs_and_portions_and_makes_a_safety_copy(self):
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
                cross_contact TEXT);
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
        c.execute("INSERT INTO items(area,description,on_hand,unit,pack_count,pack_size,"
                  "purchase_weight,weight_unit,price,allergens) "
                  "VALUES('Dry','Oyster Sauce',4,'btl',12,'btl',3000,'mL',36,'Wheat, Soy')")
        c.execute("INSERT INTO recipes(name,portions,serving_size,serving_unit,"
                  "yield_amount,yield_unit,yield_is_manual) "
                  "VALUES('Okonomiyaki Sauce',8,10,'g',440,'g',1)")
        c.execute("INSERT INTO recipe_lines(recipe_id,position,kind,item_id,amount,unit) "
                  "VALUES(1,1,'costed',1,70,'g')")
        c.execute("PRAGMA user_version=11")
        c.commit(); c.close()
        db = Database(path)
        item = db.list_items()[0]
        rec = db.get_recipe(1)
        self.assertGreaterEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], 12)
        self.assertEqual((item["purchase_weight"], item["pack_count"]), (3000, 12))
        self.assertAlmostEqual(costing.item_cost_per_base(db, item)[1], 0.012)
        self.assertEqual(rec["portions"], 8)
        self.assertEqual(rec["portions_is_manual"], 1)
        self.assertEqual(rec["is_prep"], 0)
        snaps = [n for n in os.listdir(os.path.join(folder, "snapshots")) if n.endswith(".db")]
        self.assertTrue(snaps)
        # opening the Bought-as row does not change the stored total
        b = purchase.bought_as_from_item(item)
        stored = purchase.store_bought_as(b["count"], b["pack_unit"], b["each_size"],
                                          b["each_unit"], item["price"], original=item)
        self.assertEqual(stored["purchase_weight"], 3000)


class Version(unittest.TestCase):
    def test_0_3_11(self):
        from brigadeos import __version__
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertLess(log.index("## 0.3.11-beta"), log.index("## 0.3.10-beta"))
        self.assertGreaterEqual(SCHEMA_VERSION, 12)
        # 0.3.12 and later keep 0.3.11 in the changelog; the current version is tested in 0312.
        self.assertIn("## 0.3.11-beta", log)


@gui
class BoughtAsOnScreen(unittest.TestCase):
    def test_edit_item_bought_as_preview_allergens_and_collapsed_drawer(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            item = db.get_item(oyster(db))
            ItemDialog(app, "Dry", item, lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            self.assertEqual(dlg.v["pack_count"].get(), "12")
            self.assertEqual(dlg.v["pack_size"].get(), "btl")
            self.assertEqual(dlg.v["each_size"].get(), "250")
            self.assertEqual(dlg.v["each_unit"].get(), "mL")
            self.assertIn("Allergens", texts(dlg))
            self.assertIn("Wheat, Soy", texts(dlg) + [dlg.v["allergens"].get()])
            self.assertFalse(dlg.drawer_open.get())
            self.assertFalse(dlg.drawer.winfo_ismapped())
            preview = dlg.preview.cget("text")
            self.assertIn("3,000 mL", preview)
            self.assertIn("$3.00/btl", preview)
            self.assertIn("$12.00/L", preview)
            self.assertLessEqual(dlg.winfo_width(), 1024)
            self.assertLessEqual(dlg.winfo_height(), 700)
        finally:
            app.destroy()

    def test_drawer_opens_when_yield_or_label_weight_is_already_set(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            item = db.get_item(oyster(db, yield_pct=80, net_weight=1000, net_weight_unit="g"))
            ItemDialog(app, "Dry", item, lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            self.assertTrue(dlg.drawer_open.get())
            self.assertTrue(dlg.drawer.winfo_ismapped())
            self.assertEqual(dlg.v["yield_pct"].get(), "80")
            self.assertEqual(dlg.v["net_weight"].get().replace(",", ""), "1000")
            self.assertLessEqual(dlg.winfo_height(), 720)
        finally:
            app.destroy()

    def test_linked_house_made_shows_live_cost_in_locked_box(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            flour = db.add_item(dict(area="Dry", description="Flour", unit="kg",
                                     purchase_weight=10, weight_unit="kg", price=8))
            r = db.add_recipe("Dijon aioli", portions=10, yield_amount=1, yield_unit="kg",
                              yield_is_manual=1)
            db.add_costed_line(r, flour, 1, "kg")
            hid = db.add_item(dict(area="House-Made", description="Dijon aioli", unit="kg",
                                   recipe_id=r, on_hand=0))
            ItemDialog(app, "House-Made", db.get_item(hid), lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            self.assertIn("from recipe", dlg.cost_live.cget("text"))
            self.assertIn("/ kg", dlg.cost_live.cget("text").replace("/kg", "/ kg"))
            self.assertFalse(dlg.cost_entry_row.winfo_ismapped())
        finally:
            app.destroy()

    def test_save_does_not_change_unit_cost_of_an_old_item(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            iid = oyster(db)
            before = costing.item_cost_per_base(db, db.get_item(iid))
            ItemDialog(app, "Dry", db.get_item(iid), lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            dlg.save()
            app.update()
            self.assertEqual(costing.item_cost_per_base(db, db.get_item(iid)), before)
            item = db.get_item(iid)
            self.assertEqual((item["purchase_weight"], item["weight_unit"], item["pack_count"]),
                             (3000, "mL", 12))
        finally:
            app.destroy()


@gui
class InventoryAndCostCardOnScreen(unittest.TestCase):
    def test_inventory_totals_clean_columns(self):
        from brigadeos.ui import InventoryScreen, HomeScreen
        app, db = make_app()
        try:
            oyster(db, on_hand=4, vendor_case_amount=1, vendor_case_unit="cs")
            db.add_item(dict(area="Dry", description="Salt", unit="g", on_hand=1000,
                             purchase_weight=18000, weight_unit="g", price=4.50))
            app.show(InventoryScreen)
            app.update()
            scr = app.current
            bar = scr.totals_lab.cget("text")
            self.assertIn("Dry:", bar)
            self.assertIn("All Inventory:", bar)
            self.assertIn("$", bar)
            tree = scr.trees["Dry"]
            rows = {tree.set(i, "description"): i for i in tree.get_children()}
            self.assertEqual(tree.set(rows["Oyster Sauce"], "case"), "1 cs")
            self.assertNotIn("case case", tree.set(rows["Oyster Sauce"], "case"))
            self.assertIn("/kg", tree.set(rows["Salt"], "per_unit"))
            self.assertNotIn("$0.00/g", tree.set(rows["Salt"], "per_unit"))
        finally:
            app.destroy()

    def test_cost_card_wider_title_recipes_back_amount_auto_portions_prep(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            iid = oyster(db)
            r = db.add_recipe("Okonomiyaki Sauce")  # automatic portions
            db.update_recipe(r, serving_size=10, serving_unit="g",
                             yield_amount=440, yield_unit="g", yield_is_manual=1)
            db.add_costed_line(r, iid, 70, "g")
            db.add_costed_line(r, iid, 115, "mL")
            purchase.sync_auto_portions(db, r)
            self.assertEqual(db.get_recipe(r)["portions"], 44)
            app.show(DishScreen, r, "cost")
            app.update()
            scr = app.current
            self.assertEqual(scr.back_btn.cget("text"), "‹ Recipes")
            name_box = next(w for w in scr.winfo_children()[0].winfo_children()
                            if w.winfo_class() == "Entry")
            self.assertGreaterEqual(int(name_box.cget("width") or 0), 24)
            self.assertIn("Okonomiyaki Sauce", name_box.get())
            import tkinter.font as tkfont
            need = tkfont.Font(font=name_box.cget("font")).measure("Okonomiyaki Sauce") + 8
            self.assertGreaterEqual(name_box.winfo_width(), need)
            self.assertTrue(fully_visible(app, scr.inv_btn))
            # Inventory › sits immediately to the right of Recipe
            recipe_btn = scr.view_btns["recipe"]
            self.assertGreaterEqual(scr.inv_btn.winfo_rootx(),
                                    recipe_btn.winfo_rootx() + recipe_btn.winfo_width() - 2)
            cols = list(scr.lines.cget("columns") or scr.lines["columns"])
            # Treeview columns may be a string
            cols = list(scr.lines.cget("displaycolumns") or scr.lines["columns"])
            heads = [scr.lines.heading(c)["text"] for c in scr.lines.cget("columns")]
            self.assertIn("Amount", heads)
            self.assertNotIn("Unit Qty", heads)
            self.assertNotIn("Unit Size", heads)
            amounts = [scr.lines.set(i, "amount") for i in scr.lines.get_children()]
            self.assertTrue(any("70" in a and "g" in a for a in amounts))
            self.assertEqual(scr.portions_var.get(), "44")
            self.assertFalse(scr.prep_box.winfo_ismapped())
            scr.prep_var.set(True)
            scr.toggle_prep()
            app.update()
            self.assertTrue(db.get_recipe(r)["is_prep"])
            self.assertTrue(scr.prep_box.winfo_ismapped())
            self.assertIn("Batch Cost", " ".join(texts(scr.prep_box)))
            # selling-price rows are hidden
            self.assertFalse(scr.totals["sell"][0].master.winfo_ismapped())
            # recipe view: same back button, cross-contact and bottom buttons stay
            app.show(DishScreen, r, "recipe")
            app.update()
            scr = app.current
            self.assertEqual(scr.back_btn.cget("text"), "‹ Recipes")
            self.assertEqual(scr.cross_entry.winfo_class(), "Text")
            bar_txt = " ".join(texts(scr.step_bar) + texts(scr))
            self.assertIn("Add Step", bar_txt)
            self.assertIn("Add Ingredient", bar_txt)
        finally:
            app.destroy()

    def test_inventory_and_recipe_manager_navigation_buttons(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_recipes import RecipeListScreen
        from test_032 import _walk
        app, db = make_app()
        try:
            db.add_recipe("Okonomiyaki Sauce")
            app.show(InventoryScreen)
            app.update(); app.update()
            scr = app.current
            self.assertIsInstance(scr, InventoryScreen)

            def button(root, text):
                for w in _walk(root):
                    if w.winfo_class() == "TButton" and w.cget("text") == text:
                        return w
                self.fail("missing button %r" % text)

            recipes = button(scr, "Recipes ›")
            cost = button(scr, "Cost Cards ›")
            menu_b = button(scr, "Menu ›")
            # 0.3.14: Yields and Export SDS List sit in Tools ▾, after Menu ›
            sds = scr.tools_btn
            self.assertEqual(sds.cget("text"), "Tools ▾")
            labels = [scr.tools_menu.entrycget(i, "label")
                      for i in range(scr.tools_menu.index("end") + 1)]
            self.assertEqual(labels, ["Yields", "Export SDS List",
                                                "Conversion Quick Reference...",
                          "Daily Pull Sheet...",
                          "Contacts..."])  # 0.3.21, 0.3.31
            for w in (recipes, cost, menu_b, sds):
                self.assertTrue(fully_visible(app, w), w.cget("text"))
            xs = [w.winfo_rootx() for w in (recipes, cost, menu_b, sds)]
            self.assertEqual(xs, sorted(xs))

            note = scr.allergen_note
            self.assertEqual(note.cget("text"), "Check the vendor label for allergens.")
            self.assertTrue(note.winfo_ismapped())
            self.assertTrue(fully_visible(app, note))
            # moved off the top bar: below those buttons, above the table, on the right
            tree = scr.trees["Dry"]
            self.assertGreaterEqual(note.winfo_rooty(),
                                    sds.winfo_rooty() + sds.winfo_height() - 4)
            self.assertLessEqual(note.winfo_rooty() + note.winfo_height(),
                                 tree.winfo_rooty() + 4)
            # right side, roughly above Price / Cost and Price per Unit
            self.assertGreater(note.winfo_rootx(),
                               tree.winfo_rootx() + tree.winfo_width() * 0.45)

            recipes.invoke()
            app.update(); app.update()
            scr = app.current
            self.assertIsInstance(scr, RecipeListScreen)
            self.assertEqual(scr.view, "recipe")
            self.assertIn("Each dish is one record: a Cost Card and a Recipe.",
                          texts(scr))
            inv = button(scr, "Inventory ›")
            self.assertTrue(fully_visible(app, inv))
            title = next(w for w in _walk(scr)
                         if w.winfo_class() == "Label"
                         and w.cget("text") == "Recipe Manager")
            self.assertGreaterEqual(inv.winfo_rootx(), title.winfo_rootx())
            helper = next(w for w in _walk(scr)
                          if w.winfo_class() == "Label"
                          and "Each dish is one record" in (w.cget("text") or ""))
            self.assertGreater(helper.winfo_rootx(),
                               inv.winfo_rootx() + inv.winfo_width() - 2)
            self.assertTrue(fully_visible(app, helper))

            inv.invoke()
            app.update(); app.update()
            self.assertIsInstance(app.current, InventoryScreen)

            # Cost Card / Recipe header: Inventory › next to Recipe, both views
            from brigadeos.ui_recipes import DishScreen
            rid = db.list_recipes()[0]["id"]
            for view in ("cost", "recipe"):
                app.show(DishScreen, rid, view)
                app.update(); app.update()
                scr = app.current
                self.assertIsInstance(scr, DishScreen)
                inv = button(scr, "Inventory ›")
                recipe_btn = scr.view_btns["recipe"]
                self.assertTrue(fully_visible(app, inv), view)
                self.assertTrue(fully_visible(app, recipe_btn), view)
                self.assertTrue(fully_visible(app, scr.view_btns["cost"]), view)
                self.assertTrue(fully_visible(app, scr.back_btn), view)
                self.assertGreaterEqual(inv.winfo_rootx(),
                                        recipe_btn.winfo_rootx() + recipe_btn.winfo_width() - 2)
                inv.invoke()
                app.update(); app.update()
                self.assertIsInstance(app.current, InventoryScreen, view)
        finally:
            app.destroy()

    def test_how_to_page_shows_edit_item_picture(self):
        from brigadeos import ui_help
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        try:
            self.assertTrue(os.path.isfile(ui_help.EDIT_ITEM_IMAGE))
            app.show(HowToScreen)
            app.update(); app.update()
            scr = app.current
            self.assertIsInstance(scr, HowToScreen)
            self.assertIsNotNone(scr.edit_item_image)
            self.assertGreaterEqual(scr.edit_item_image.width(), 560)
            self.assertLessEqual(scr.edit_item_image.width(), 620)
            self.assertIs(scr.edit_item_text.image, scr.edit_item_image)
            dumped = scr.edit_item_text.dump("1.0", "end", image=True)
            self.assertTrue(dumped)
            t = " ".join(texts(scr))
            self.assertIn("Inventory and the Edit Item box", t)
            self.assertIn("12 btl", t)
            self.assertIn("Order Sheet orders whole packs", t)
            self.assertIn("Recipes ›", t)
            self.assertIn("Inventory ›", t)
            self.assertIn("Prep / Sub-Recipe (Not Sold Directly)", t)
            self.assertIn("Deleting items does not delete your recipes", t)
            self.assertNotIn("(Edit Item picture missing)", t)
            # picture is not wider than the help pane
            self.assertLessEqual(scr.edit_item_image.width() + 40, max(scr.canvas.winfo_width(), 600))
        finally:
            app.destroy()
