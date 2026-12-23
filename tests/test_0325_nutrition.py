# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.25-beta: Nutrition screen, optional USDA SR Legacy add-on, prep recipe calculator,
two-column Home screen, Recipe/Cost Card per-portion line, and Recipe PDF macros."""
import os
import sqlite3
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from brigadeos import __version__, costing, db, nutrition, pdf, rules, ui_common


def _has_display():
    return bool(os.environ.get("DISPLAY"))


def _make_app(database=None):
    from brigadeos.ui import App
    ui_common.HEADLESS_DIALOGS = True
    database = database or db.Database(":memory:")
    if database.currency() is None:
        database.set_currency("$")
    if not database.restaurant_name():
        database.set_restaurant_name("Sample Kitchen")
    import time
    app = App(database)
    app.geometry("1200x760+0+0")
    time.sleep(0.08)
    app.update()
    return app, database


class Test0325VersionAndHygiene(unittest.TestCase):
    def test_version_and_changelog_not_released(self):
        self.assertEqual(__version__, "0.3.25-beta")
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.25-beta (not released)", log)
        self.assertLess(log.index("## 0.3.25-beta"), log.index("## 0.3.24-beta"))

    def test_no_forbidden_name_in_nutrition_files(self):
        forbidden = ("Der" + "rek").lower()
        for rel in (
            "brigadeos/nutrition.py",
            "brigadeos/ui_nutrition.py",
            "tools/build_usda_addon.py",
            "tests/test_0325_nutrition.py",
        ):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                self.assertNotIn(forbidden, fh.read().lower(), rel)

    def test_home_menu_two_column_structure(self):
        self.assertEqual(
            rules.HOME_LEFT,
            ["Inventory", "Recipe Manager", "Cost Cards", "Menu", "Catering", "Prime Cost & P&L"],
        )
        self.assertEqual(
            rules.HOME_RIGHT,
            ["Inventory Count", "Order Sheet", "Nutrition", "Recipe Book",
             "Baker's Percentage", "Settings & Backup"],
        )
        self.assertEqual(rules.HOME_BOTTOM, "How to Use BrigadeOS")
        self.assertIn(("Nutrition", True), rules.MENU)


class Test0325NutritionMathAndDB(unittest.TestCase):
    def setUp(self):
        self.db = db.Database(":memory:")
        self.db.set_currency("$")
        self.db.set_restaurant_name("Sample Kitchen")

    def tearDown(self):
        self.db.conn.close()

    def test_alter_table_migration_on_older_db(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            # Create a minimal older items table without nutrition columns
            conn = sqlite3.connect(path)
            conn.execute("""
                CREATE TABLE items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    area TEXT NOT NULL,
                    description TEXT NOT NULL,
                    vendor TEXT,
                    on_hand REAL NOT NULL DEFAULT 0,
                    unit TEXT NOT NULL,
                    pack_count REAL, pack_size TEXT, case_count REAL, case_unit TEXT,
                    purchase_weight REAL, weight_unit TEXT, price REAL,
                    net_weight REAL, drained_weight REAL, net_weight_unit TEXT,
                    drained_weight_unit TEXT, par REAL, yield_pct REAL,
                    cost_per REAL, cost_basis TEXT, allergen INTEGER NOT NULL DEFAULT 0,
                    vendor_case_amount REAL, vendor_case_unit TEXT,
                    recipe_id INTEGER, pour_size REAL, pour_unit TEXT,
                    sds TEXT, allergens TEXT
                )
            """)
            conn.execute("INSERT INTO items(area, description, on_hand, unit) VALUES('Dry', 'Sample Flour', 2, 'kg')")
            conn.commit()
            conn.close()

            migrated = db.Database(path)
            try:
                cols = {r["name"] for r in migrated.conn.execute("PRAGMA table_info(items)")}
                for col, _ in db.Database.NUTRITION_COLUMNS:
                    self.assertIn(col, cols)
                item = migrated.list_items()[0]
                self.assertIsNone(item["usda_fdc_id"])
                self.assertIsNone(item["nutr_kcal"])
            finally:
                migrated.conn.close()
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_blank_is_not_zero(self):
        iid = self.db.add_item({"area": "Dry", "description": "Sample Spice Blend", "unit": "kg"})
        item = self.db.get_item(iid)
        info = nutrition.item_nutrition(self.db, item)
        self.assertEqual(info["status"], "unlinked")
        self.assertIsNone(info["per_100g"])
        self.assertIsNone(info["display_values"])

        rid = self.db.add_recipe("Sample Dish", portions=2)
        self.db.add_costed_line(rid, iid, 50, "g")
        rn = nutrition.recipe_nutrition(self.db, rid)
        self.assertFalse(rn["has_any"])
        self.assertTrue(rn["incomplete"])
        self.assertIsNone(rn["per_portion"])
        self.assertEqual(nutrition.format_per_portion_line(rn), "Per portion: —")

    def test_usda_search_match_preserve_and_clear(self):
        self.assertTrue(nutrition.usda_available(self.db))
        hits = nutrition.search_usda("bacon, unprepared", self.db)
        self.assertTrue(len(hits) > 0)
        bacon = next(h for h in hits if "Pork, cured, bacon, unprepared" in h["description"])
        iid = self.db.add_item({"area": "Cold", "description": "Sample Bacon", "unit": "lb",
                                "price": 20.0, "purchase_weight": 5, "weight_unit": "lb",
                                "yield_pct": 60})
        self.db.set_item_nutrition(
            iid, bacon["fdc_id"], bacon["description"],
            bacon["kcal"], bacon["protein"], bacon["fat"], bacon["carbs"], bacon["sodium"],
        )
        # Updating inventory fields must NOT erase USDA link
        self.db.update_item(iid, {"area": "Cold", "description": "Sample Bacon", "unit": "lb",
                                  "on_hand": 3, "price": 22.0, "purchase_weight": 5,
                                  "weight_unit": "lb", "yield_pct": 60})
        item = self.db.get_item(iid)
        self.assertEqual(item["usda_fdc_id"], bacon["fdc_id"])
        info = nutrition.item_nutrition(self.db, item)
        self.assertEqual(info["status"], "linked")
        self.assertAlmostEqual(info["per_100g"]["kcal"], 393.0, places=1)

        # Costing yield_pct (60%) must NOT affect nutrition (raw ingredient entry!)
        rid = self.db.add_recipe("Sample Bacon Plate", portions=1)
        self.db.add_costed_line(rid, iid, 100, "g")
        rn = nutrition.recipe_nutrition(self.db, rid)
        self.assertTrue(rn["complete"])
        self.assertAlmostEqual(rn["per_portion"]["kcal"], 393.0, places=1)

        # Clear link resets back to blank (None), not zero
        self.db.clear_item_nutrition(iid)
        cleared = nutrition.item_nutrition(self.db, self.db.get_item(iid))
        self.assertEqual(cleared["status"], "unlinked")
        self.assertIsNone(cleared["per_100g"])

    def test_house_made_from_prep_recipe_auto_and_typed_yield(self):
        mayo = self.db.add_item({"area": "Cold", "description": "Sample Mayo", "unit": "kg"})
        ketchup = self.db.add_item({"area": "Dry", "description": "Sample Ketchup", "unit": "kg"})
        # Mayo: 680 kcal/100g; Ketchup: 100 kcal/100g
        self.db.set_item_nutrition(mayo, 1, "Mayonnaise", 680.0, 1.0, 75.0, 0.6, 635.0)
        self.db.set_item_nutrition(ketchup, 2, "Ketchup", 100.0, 1.0, 0.1, 27.4, 907.0)

        prep_rid = self.db.add_recipe("Sample House Sauce", portions=1, is_prep=1)
        self.db.add_costed_line(prep_rid, mayo, 100, "g")
        self.db.add_costed_line(prep_rid, ketchup, 100, "g")
        hm = self.db.add_item({"area": "House-Made", "description": "Sample House Sauce",
                               "unit": "kg", "recipe_id": prep_rid})

        # Automatic yield = 200 g -> (680 + 100) / 200 * 100 = 390 kcal per 100 g
        info = nutrition.item_nutrition(self.db, self.db.get_item(hm))
        self.assertEqual(info["status"], "prep")
        self.assertEqual(info["source_text"], "From prep recipe")
        self.assertAlmostEqual(info["per_100g"]["kcal"], 390.0, places=2)

        # Typed yield overrides automatic yield: e.g. reduced to 100 g finished weight -> 780 kcal/100 g
        self.db.update_recipe(prep_rid, yield_amount=100, yield_unit="g", yield_is_manual=1)
        info_typed = nutrition.item_nutrition(self.db, self.db.get_item(hm))
        self.assertEqual(info_typed["status"], "prep")
        self.assertAlmostEqual(info_typed["per_100g"]["kcal"], 780.0, places=2)

    def test_house_made_unconvertible_line_stays_incomplete(self):
        egg = self.db.add_item({"area": "Cold", "description": "Sample Egg", "unit": "ea"})
        # Linked to USDA per 100 g, but NO grams_per_each saved
        self.db.set_item_nutrition(egg, 99, "Egg, raw", 143.0, 12.6, 9.5, 0.7, 142.0,
                                   basis="100g", grams_per_each=None)
        prep_rid = self.db.add_recipe("Sample Egg Wash", portions=1, is_prep=1)
        self.db.add_costed_line(prep_rid, egg, 2, "ea")
        hm = self.db.add_item({"area": "House-Made", "description": "Sample Egg Wash",
                               "unit": "kg", "recipe_id": prep_rid})
        info = nutrition.item_nutrition(self.db, self.db.get_item(hm))
        self.assertEqual(info["status"], "prep_incomplete")
        self.assertEqual(info["source_text"], "From prep recipe")
        self.assertIsNone(info["per_100g"])

    def test_house_made_without_prep_recipe_allows_usda_standin(self):
        hm = self.db.add_item({"area": "House-Made", "description": "Sample Stock", "unit": "L"})
        self.db.set_item_nutrition(hm, 50, "Soup, stock, chicken", 36.0, 2.5, 1.2, 3.5, 143.0)
        info = nutrition.item_nutrition(self.db, self.db.get_item(hm))
        self.assertEqual(info["status"], "linked")
        self.assertFalse(info["is_prep_linked"])
        self.assertAlmostEqual(info["per_100g"]["kcal"], 36.0, places=1)

    def test_incomplete_recipe_gets_asterisk_and_pdf_note(self):
        beef = self.db.add_item({"area": "Freezer", "description": "Sample Beef", "unit": "lb"})
        sauce = self.db.add_item({"area": "House-Made", "description": "Sample House Sauce", "unit": "kg"})
        self.db.set_item_nutrition(beef, 10, "Beef, ground, 80/20, raw", 254.0, 17.2, 20.0, 0.0, 66.0)
        # sauce intentionally unlinked

        rid = self.db.add_recipe("Sample Burger", portions=2)
        self.db.add_costed_line(rid, beef, 400, "g")
        self.db.add_costed_line(rid, sauce, 50, "g")

        rn = nutrition.recipe_nutrition(self.db, rid)
        self.assertTrue(rn["has_any"])
        self.assertTrue(rn["incomplete"])
        self.assertEqual(rn["unlinked_items"], ["Sample House Sauce"])
        line = nutrition.format_per_portion_line(rn)
        self.assertIn("508* kcal", line)
        self.assertIn("Protein 34.4* g", line)

        # Render Recipe PDF and check contents (and no credit line on kitchen form)
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            pdf.recipe_pdf(self.db, rid, pdf_path)
            raw = open(pdf_path, "rb").read().decode("latin-1", errors="ignore")
            self.assertIn("NUTRITION PER PORTION", raw)
            self.assertIn("508* kcal", raw)
            self.assertIn("Sample House Sauce *", raw)
            self.assertIn("* Incomplete:", raw)
            self.assertNotIn("Cooked up by", raw)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    def test_recipe_book_unchanged_and_no_macros_in_pdf(self):
        rid = self.db.add_recipe("Sample Mom Pie", portions=8, is_uncosted=1)
        self.db.add_text_line(rid, "Apples", amount=4, unit="ea")
        self.assertIsNone(nutrition.recipe_nutrition(self.db, rid))
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            pdf.recipe_pdf(self.db, rid, pdf_path)
            raw = open(pdf_path, "rb").read().decode("latin-1", errors="ignore")
            self.assertNotIn("NUTRITION PER PORTION", raw)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    def test_catering_quote_pdf_has_no_macros(self):
        beef = self.db.add_item({"area": "Freezer", "description": "Sample Beef", "unit": "lb",
                                 "price": 10.0, "purchase_weight": 2, "weight_unit": "lb"})
        self.db.set_item_nutrition(beef, 10, "Beef, ground", 254.0, 17.2, 20.0, 0.0, 66.0)
        rid = self.db.add_recipe("Sample Tray Beef", portions=10, is_batch=1, menu_price=12.0)
        self.db.add_costed_line(rid, beef, 1000, "g")
        # Batch recipe DOES have nutrition
        rn = nutrition.recipe_nutrition(self.db, rid)
        self.assertTrue(rn["complete"])
        self.assertAlmostEqual(rn["per_portion"]["kcal"], 254.0, places=1)

        # Quote PDF stays a price document with NO macros
        from brigadeos import catering
        ev = catering.new_event()
        ev["name"] = "Sample Banquet"
        ev["guests"] = 50
        ev["lines"] = [{"kind": "recipe", "recipe_id": rid, "name": "Sample Tray Beef",
                        "portions": 50, "unit_price": 12.0}]
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            pdf.quote_pdf(self.db, ev, pdf_path)
            raw = open(pdf_path, "rb").read().decode("latin-1", errors="ignore")
            self.assertNotIn("NUTRITION", raw)
            self.assertNotIn("Calories", raw)
            self.assertNotIn("Protein", raw)
            self.assertNotIn("Cooked up by", raw)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)


    def test_shorten_usda_display_keeps_stored_description_intact(self):
        full = "Wheat flour, white, all-purpose, enriched, bleached"
        short = nutrition.shorten_usda_display(full, max_len=40)
        self.assertLessEqual(len(short), 40)
        self.assertNotIn("…", short)
        self.assertIn("AP", short)
        self.assertIn("flr", short)
        # Word-shortening rules when a name does not fit
        self.assertIn("Prk", nutrition.shorten_usda_display("Pork, fresh, loin, tenderloin, separable lean, raw", max_len=40))
        self.assertIn("grd", nutrition.shorten_usda_display("Beef, ground, 85% lean meat / 15% fat, loaf, baked", max_len=36))
        self.assertIn("chdr", nutrition.shorten_usda_display("Cheese, cheddar, sharp, shredded, reduced fat", max_len=36))
        self.assertIn("Olv", nutrition.shorten_usda_display("Olive oil, extra virgin, cold pressed, imported", max_len=36))
        self.assertIn("mayo", nutrition.shorten_usda_display("Salad dressing, mayonnaise, regular, commercial, jar", max_len=36))
        # Short names stay completely unchanged
        self.assertEqual(nutrition.shorten_usda_display("Catsup", max_len=40), "Catsup")
        # Stored usda_description in DB stays full official USDA text
        iid = self.db.add_item({"area": "Dry", "description": "Sample Flour", "unit": "lb"})
        self.db.set_item_nutrition(iid, 169761, full, 364.0, 10.3, 1.0, 76.3, 2.0)
        self.assertEqual(self.db.get_item(iid)["usda_description"], full)

    def test_missing_usda_addon_does_not_break_anything(self):
        old = os.environ.get("BRIGADEOS_USDA_DB")
        os.environ["BRIGADEOS_USDA_DB"] = "/nonexistent/usda_sr_legacy.db"
        try:
            self.assertFalse(nutrition.usda_available(self.db))
            self.assertEqual(nutrition.search_usda("bacon", self.db), [])
            self.assertIsNone(nutrition.get_usda_food(168277, self.db))
            # Existing saved nutrition on an item still works offline without the add-on
            iid = self.db.add_item({"area": "Cold", "description": "Sample Bacon", "unit": "lb"})
            self.db.set_item_nutrition(iid, 168277, "Pork, cured, bacon, unprepared",
                                       393.0, 13.7, 37.1, 0.0, 751.0)
            info = nutrition.item_nutrition(self.db, self.db.get_item(iid))
            self.assertEqual(info["status"], "linked")
            self.assertAlmostEqual(info["per_100g"]["kcal"], 393.0, places=1)
        finally:
            if old is None:
                os.environ.pop("BRIGADEOS_USDA_DB", None)
            else:
                os.environ["BRIGADEOS_USDA_DB"] = old


@unittest.skipUnless(_has_display(), "GUI tests need a DISPLAY")
class Test0325NutritionGUI(unittest.TestCase):
    def test_home_two_columns_and_open_nutrition(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_nutrition import NutritionScreen
        app, database = _make_app()
        try:
            app.show(HomeScreen)
            app.update()
            labels = [b.cget("text") for b in app.current.menu_buttons]
            self.assertEqual(len(labels), 13)
            self.assertIn("Nutrition", labels)
            # Left column buttons are to the left of right column buttons
            inv_btn = app.current.menu_buttons[0]
            cnt_btn = app.current.menu_buttons[6]
            self.assertLess(inv_btn.winfo_rootx(), cnt_btn.winfo_rootx())
            # Click Nutrition
            nutr_btn = next(b for b in app.current.menu_buttons if b.cget("text") == "Nutrition")
            nutr_btn.invoke()
            app.update()
            self.assertIsInstance(app.current, NutritionScreen)
            self.assertEqual(app.current.tree.heading("source", "text"), "Nutrition source")
        finally:
            app.destroy()
            database.conn.close()

    def test_nutrition_screen_filters_and_prep_recipe_navigation(self):
        from brigadeos.ui_nutrition import NutritionScreen
        from brigadeos.ui_recipes import DishScreen
        app, database = _make_app()
        try:
            bacon = database.add_item({"area": "Cold", "description": "Sample Bacon", "unit": "lb"})
            spice = database.add_item({"area": "Dry", "description": "Sample Spice Blend", "unit": "kg"})
            database.set_item_nutrition(bacon, 168277, "Pork, cured, bacon, unprepared",
                                        393.0, 13.7, 37.1, 0.0, 751.0)
            prep_rid = database.add_recipe("Sample House Sauce", portions=1, is_prep=1)
            database.add_costed_line(prep_rid, bacon, 100, "g")
            hm = database.add_item({"area": "House-Made", "description": "Sample House Sauce",
                                    "unit": "kg", "recipe_id": prep_rid})

            app.show(NutritionScreen)
            app.update()
            scr = app.current
            self.assertEqual(len(scr.tree.get_children()), 3)

            # Filter to Not linked yet -> only Sample Spice Blend
            scr.set_filter("unlinked")
            app.update()
            self.assertEqual(len(scr.tree.get_children()), 1)
            self.assertEqual(int(scr.tree.get_children()[0]), spice)

            # Back to All items, select House-Made item -> Open Prep Recipe › and Clear Link disabled
            scr.set_filter("all")
            app.update()
            scr.tree.selection_set(str(hm))
            scr._sync_buttons()
            app.update()
            self.assertEqual(scr.primary_btn.cget("text"), "Open Prep Recipe ›")
            self.assertEqual(str(scr.clear_btn.cget("state")), "disabled")

            # Clicking Open Prep Recipe › navigates directly to DishScreen (not a popup)
            scr.primary_btn.invoke()
            app.update()
            self.assertIsInstance(app.current, DishScreen)
            self.assertEqual(app.current.rid, prep_rid)
        finally:
            app.destroy()
            database.conn.close()

    def test_recipe_cost_card_and_book_screens(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, database = _make_app()
        try:
            mac = database.add_item({"area": "Dry", "description": "Macaroni", "unit": "lb"})
            database.set_item_nutrition(mac, 1, "Pasta, dry", 371.0, 13.0, 1.5, 75.0, 6.0)
            rid = database.add_recipe("Macaroni", portions=1)
            database.add_costed_line(rid, mac, 100, "g")

            # Recipe view
            app.show(DishScreen, rid, "recipe")
            app.update()
            self.assertIsNotNone(app.current.nutr_bar)
            self.assertIn("Calories 371 kcal", app.current.nutr_text)
            self.assertIn("Protein 13.0 g", app.current.nutr_text)

            # Cost Card view (own row, does not collide with Show units)
            app.show(DishScreen, rid, "cost")
            app.update()
            self.assertIsNotNone(app.current.nutr_bar)
            self.assertIn("Calories 371 kcal", app.current.nutr_text)
            # nutr_bar sits strictly above tools (Show units row)
            self.assertLess(
                app.current.nutr_bar.winfo_rooty() + app.current.nutr_bar.winfo_height(),
                app.current.tools.winfo_rooty() + 2,
            )

            # Recipe Book has NO nutrition bar
            book_rid = database.add_recipe("Mom Cake", portions=8, is_uncosted=1)
            app.show(BookScreen, book_rid)
            app.update()
            self.assertIsNone(app.current.nutr_bar)
        finally:
            app.destroy()
            database.conn.close()

    def test_menu_and_catering_screens_have_no_nutrition(self):
        from brigadeos.ui_catering import CateringScreen
        from brigadeos.ui_menu import MenuScreen
        app, database = _make_app()
        try:
            app.show(MenuScreen)
            app.update()
            # MenuScreen tree columns have no Calories/Protein/Nutrition
            for tr in app.current.trees.values():
                for col in tr["columns"]:
                    self.assertNotIn("kcal", col.lower())
                    self.assertNotIn("nutr", col.lower())

            app.show(CateringScreen)
            app.update()
            def walk_texts(w):
                out = []
                try:
                    t = w.cget("text")
                    if t:
                        out.append(str(t))
                except Exception:
                    pass
                for c in w.winfo_children():
                    out.extend(walk_texts(c))
                return out
            cat_texts = " ".join(walk_texts(app.current)).lower()
            self.assertNotIn("nutrition", cat_texts)
            self.assertNotIn("calories", cat_texts)
        finally:
            app.destroy()
            database.conn.close()

    def test_app_opens_cleanly_when_usda_addon_missing(self):
        from brigadeos.ui_nutrition import NutritionScreen, USDAMatchDialog
        old = os.environ.get("BRIGADEOS_USDA_DB")
        os.environ["BRIGADEOS_USDA_DB"] = ""
        app, database = _make_app()
        try:
            iid = database.add_item({"area": "Dry", "description": "Sample Flour", "unit": "kg"})
            app.show(NutritionScreen)
            app.update()
            self.assertIn("not installed", app.current.source_lbl.cget("text").lower())
            dlg = USDAMatchDialog(app.current, database.get_item(iid))
            app.update()
            dlg.destroy()
        finally:
            app.destroy()
            database.conn.close()
            if old is None:
                os.environ.pop("BRIGADEOS_USDA_DB", None)
            else:
                os.environ["BRIGADEOS_USDA_DB"] = old


if __name__ == "__main__":
    unittest.main()
