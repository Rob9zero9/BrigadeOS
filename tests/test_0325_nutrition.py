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
        self.assertEqual(__version__, "0.3.27-beta")
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.26-beta (2026-12-23)", log)
        self.assertLess(log.index("## 0.3.26-beta"), log.index("## 0.3.24-beta"))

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



    def test_label_conversion_pretzels_crisps_oz_ml_and_missing(self):
        # 14.1 g pretzel pack ("1 package")
        p = nutrition.convert_label_to_per_100(14.1, "g", 60, 1, 0.5, 11, 180)
        self.assertIsNotNone(p)
        self.assertEqual(p["basis"], "100g")
        self.assertEqual(p["basis_label"], "per 100 g")
        self.assertAlmostEqual(p["per_100"]["kcal"], 60 * 100 / 14.1, places=3)
        self.assertAlmostEqual(p["per_100"]["protein"], 1 * 100 / 14.1, places=3)
        self.assertAlmostEqual(p["per_100"]["fat"], 0.5 * 100 / 14.1, places=3)
        self.assertAlmostEqual(p["per_100"]["carbs"], 11 * 100 / 14.1, places=3)
        self.assertAlmostEqual(p["per_100"]["sodium"], 180 * 100 / 14.1, places=3)
        self.assertEqual(len(p["math_lines"]), 5)
        self.assertIn("14.1", p["math_lines"][0])

        # 28 g crisps
        c = nutrition.convert_label_to_per_100(28, "g", 140, 2, 9, 15, 180)
        self.assertIsNotNone(c)
        self.assertAlmostEqual(c["per_100"]["kcal"], 500.0, places=3)
        self.assertAlmostEqual(c["per_100"]["fat"], 900.0 / 28.0, places=3)

        # oz conversion (1 oz = 28.3495 g)
        o = nutrition.convert_label_to_per_100(1, "oz", 100, 5, 2, 15, 200)
        self.assertIsNotNone(o)
        self.assertEqual(o["basis"], "100g")
        self.assertAlmostEqual(o["base_amount"], 28.3495, places=4)
        self.assertAlmostEqual(o["per_100"]["kcal"], 100 * 100 / 28.3495, places=3)

        # mL conversion (per 100 mL)
        m = nutrition.convert_label_to_per_100(240, "mL", 120, 0, 0, 30, 48)
        self.assertIsNotNone(m)
        self.assertEqual(m["basis"], "100mL")
        self.assertEqual(m["basis_label"], "per 100 mL")
        self.assertAlmostEqual(m["per_100"]["kcal"], 50.0, places=3)
        self.assertAlmostEqual(m["per_100"]["sodium"], 20.0, places=3)

        # Missing / invalid serving weight or negative nutrients -> None (never guessed)
        self.assertIsNone(nutrition.convert_label_to_per_100(None, "g", 60, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100("", "g", 60, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100(0, "g", 60, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100(-10, "g", 60, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100("abc", "g", 60, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100(28, "g", -1, 1, 0.5, 11, 180))
        self.assertIsNone(nutrition.convert_label_to_per_100(28, "g", None, 1, 0.5, 11, 180))

    def test_label_db_save_reopen_clear_and_ml_recipe(self):
        pretzels = self.db.add_item({"area": "Dry", "description": "Sample Pretzels", "unit": "ea"})
        calc = nutrition.convert_label_to_per_100(14.1, "g", 60, 1, 0.5, 11, 180)
        p100 = calc["per_100"]
        self.db.set_item_label_nutrition(
            pretzels, "pkg", "1 package", 14.1, "g",
            60, 1, 0.5, 11, 180,
            p100["kcal"], p100["protein"], p100["fat"], p100["carbs"], p100["sodium"],
            basis="100g", grams_per_each=14.1,
        )
        row = self.db.get_item(pretzels)
        self.assertEqual(row["nutr_source"], "label")
        self.assertEqual(row["label_serving_mode"], "pkg")
        self.assertEqual(row["label_serving_text"], "1 package")
        self.assertAlmostEqual(row["label_serving_weight"], 14.1, places=3)
        self.assertEqual(row["label_serving_unit"], "g")
        self.assertAlmostEqual(row["label_kcal"], 60.0, places=3)
        self.assertIsNone(row["usda_fdc_id"])

        info = nutrition.item_nutrition(self.db, row)
        self.assertEqual(info["status"], "label")
        self.assertEqual(info["source_text"], "From label")
        self.assertEqual(info["display_basis"], "per 100 g")
        self.assertAlmostEqual(info["display_values"]["kcal"], 60 * 100 / 14.1, places=2)

        # Clear link resets label fields back to None / unlinked
        self.db.clear_item_nutrition(pretzels)
        cleared = self.db.get_item(pretzels)
        self.assertIsNone(cleared["nutr_source"])
        self.assertIsNone(cleared["label_serving_weight"])
        self.assertIsNone(cleared["nutr_kcal"])
        self.assertEqual(nutrition.item_nutrition(self.db, cleared)["status"], "unlinked")

        # mL label item used in a recipe by volume
        syrup = self.db.add_item({"area": "Dry", "description": "Sample Simple Syrup", "unit": "L"})
        mcalc = nutrition.convert_label_to_per_100(30, "mL", 60, 0, 0, 15, 0)
        mp = mcalc["per_100"]
        self.db.set_item_label_nutrition(
            syrup, "wt", "30 mL", 30, "mL",
            60, 0, 0, 15, 0,
            mp["kcal"], mp["protein"], mp["fat"], mp["carbs"], mp["sodium"],
            basis="100mL",
        )
        sinfo = nutrition.item_nutrition(self.db, self.db.get_item(syrup))
        self.assertEqual(sinfo["display_basis"], "per 100 mL")
        self.assertAlmostEqual(sinfo["display_values"]["kcal"], 200.0, places=2)
        rid = self.db.add_recipe("Sample Drink", portions=1)
        self.db.add_costed_line(rid, syrup, 50, "mL")
        rn = nutrition.recipe_nutrition(self.db, rid)
        self.assertTrue(rn["complete"])
        self.assertAlmostEqual(rn["per_portion"]["kcal"], 100.0, places=2)
        self.assertAlmostEqual(rn["per_portion"]["carbs"], 25.0, places=2)

    def test_label_item_inside_prep_recipe_flows_to_dish(self):
        # Spice blend prep recipe using a USDA salt + a "From label" spice
        salt = self.db.add_item({"area": "Dry", "description": "Sample Salt", "unit": "kg"})
        self.db.set_item_nutrition(salt, 200, "Salt, table", 0.0, 0.0, 0.0, 0.0, 38758.0)

        spice = self.db.add_item({"area": "Dry", "description": "Sample House Chili Mix", "unit": "kg"})
        sc = nutrition.convert_label_to_per_100(10, "g", 30, 1.5, 1.0, 5.0, 100)
        sp = sc["per_100"]  # 300 kcal, 15 pro, 10 fat, 50 carb, 1000 sod per 100 g
        self.db.set_item_label_nutrition(
            spice, "wt", "10 g", 10, "g",
            30, 1.5, 1.0, 5.0, 100,
            sp["kcal"], sp["protein"], sp["fat"], sp["carbs"], sp["sodium"],
            basis="100g",
        )

        blend_rid = self.db.add_recipe("Sample Taco Seasoning", portions=1, is_prep=1)
        self.db.add_costed_line(blend_rid, salt, 50, "g")
        self.db.add_costed_line(blend_rid, spice, 150, "g")
        blend_hm = self.db.add_item({
            "area": "House-Made", "description": "Sample Taco Seasoning",
            "unit": "kg", "recipe_id": blend_rid,
        })

        # Batch = 200 g: kcal = 1.5 * 300 = 450 -> per 100 g = 225 kcal
        binfo = nutrition.item_nutrition(self.db, self.db.get_item(blend_hm))
        self.assertEqual(binfo["status"], "prep")
        self.assertAlmostEqual(binfo["per_100g"]["kcal"], 225.0, places=2)

        # Dish uses 25 g of the blend (1 portion) -> 225 * 0.25 = 56.25 kcal
        dish_rid = self.db.add_recipe("Sample Seasoned Skillet", portions=1)
        self.db.add_costed_line(dish_rid, blend_hm, 25, "g")
        rn = nutrition.recipe_nutrition(self.db, dish_rid)
        self.assertTrue(rn["complete"])
        self.assertAlmostEqual(rn["per_portion"]["kcal"], 56.25, places=2)

    def test_partial_prep_recipe_and_accurate_pdf_note(self):
        tomato = self.db.add_item({"area": "Dry", "description": "Sample Tomato Paste", "unit": "kg"})
        self.db.set_item_nutrition(tomato, 300, "Tomato products, canned, paste", 82.0, 4.3, 0.5, 18.9, 59.0)
        spice = self.db.add_item({"area": "Dry", "description": "Sample Spice Blend", "unit": "kg"})
        # spice intentionally unlinked

        prep_rid = self.db.add_recipe("Sample House Sauce", portions=1, is_prep=1)
        self.db.add_costed_line(prep_rid, tomato, 500, "g")
        self.db.add_costed_line(prep_rid, spice, 10, "g")
        sauce = self.db.add_item({
            "area": "House-Made", "description": "Sample House Sauce",
            "unit": "kg", "recipe_id": prep_rid,
        })

        # Partial per-100 g uses full known batch weight 510 g (500 g tomato + 10 g unlinked spice)
        sinfo = nutrition.item_nutrition(self.db, self.db.get_item(sauce))
        self.assertEqual(sinfo["status"], "prep_incomplete")
        self.assertIsNotNone(sinfo["per_100g"])
        self.assertAlmostEqual(sinfo["per_100g"]["kcal"], (5.0 * 82.0) / 510.0 * 100.0, places=2)
        self.assertEqual(sinfo["missing_items"], ["Sample Spice Blend"])

        # Dish uses beef (400 g) + Sample House Sauce (51 g), 1 portion
        beef = self.db.add_item({"area": "Freezer", "description": "Sample Beef", "unit": "lb"})
        self.db.set_item_nutrition(beef, 10, "Beef, ground, 80/20, raw", 254.0, 17.2, 20.0, 0.0, 66.0)
        dish_rid = self.db.add_recipe("Sample Saucy Burger", portions=1)
        self.db.add_costed_line(dish_rid, beef, 400, "g")
        self.db.add_costed_line(dish_rid, sauce, 51, "g")

        rn = nutrition.recipe_nutrition(self.db, dish_rid)
        self.assertTrue(rn["has_any"])
        self.assertTrue(rn["incomplete"])
        # Beef (4 * 254 = 1016) + partial sauce (0.51 * (410/5.1) = 41) = 1057 kcal
        self.assertAlmostEqual(rn["per_portion"]["kcal"], 1057.0, places=1)
        self.assertEqual(rn["unlinked_items"], [])
        self.assertEqual(rn["prep_missing"], [("Sample House Sauce", ["Sample Spice Blend"])])

        note = nutrition.incomplete_note_text(rn)
        self.assertIn("Sample House Sauce's prep recipe is missing Sample Spice Blend", note)
        self.assertNotIn("not linked to a USDA food yet", note)

        # Render PDF and verify accurate footnote text
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            pdf.recipe_pdf(self.db, dish_rid, pdf_path)
            raw = open(pdf_path, "rb").read().decode("latin-1", errors="ignore")
            self.assertIn("Sample House Sauce's prep recipe is missing Sample Spice Blend", raw)
            self.assertNotIn("Sample House Sauce is not linked to a USDA food yet", raw)
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)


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
            # 0.3.27 added the Client Menu tab (read-only per-serving macros from recipes);
            # Event, Cost Card and Checklist stay free of nutrition.
            for tab in (app.current.event_tab, app.current.card_tab, app.current.check_tab):
                cat_texts = " ".join(walk_texts(tab)).lower()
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



    def test_label_popup_ui_button_states_tags_and_partial_prep_row(self):
        from unittest.mock import patch
        from brigadeos.ui_nutrition import NutritionScreen, LabelEntryDialog
        from brigadeos.ui_help import HowToScreen
        app, database = _make_app()
        try:
            tomato = database.add_item({"area": "Dry", "description": "Sample Tomato Paste", "unit": "kg"})
            database.set_item_nutrition(tomato, 300, "Tomato paste", 82.0, 4.3, 0.5, 18.9, 59.0)
            spice = database.add_item({"area": "Dry", "description": "Sample Spice Blend", "unit": "kg"})
            pretzels = database.add_item({"area": "Dry", "description": "Sample Pretzels", "unit": "ea"})

            prep_rid = database.add_recipe("Sample House Sauce", portions=1, is_prep=1)
            database.add_costed_line(prep_rid, tomato, 500, "g")
            database.add_costed_line(prep_rid, spice, 10, "g")
            sauce = database.add_item({
                "area": "House-Made", "description": "Sample House Sauce",
                "unit": "kg", "recipe_id": prep_rid,
            })

            app.show(NutritionScreen)
            app.update()
            scr = app.current

            # 1. Partial prep recipe row shows partial numbers with '*' (not blank)
            sauce_vals = scr.tree.item(str(sauce), "values")
            self.assertEqual(sauce_vals[3], "From prep recipe")
            self.assertTrue(str(sauce_vals[5]).endswith("*"))

            # 2. Label button disabled for House-Made item with prep recipe
            scr.tree.selection_set(str(sauce))
            scr._sync_buttons()
            self.assertEqual(str(scr.label_btn.cget("state")), "disabled")

            # 3. Label button enabled for unlinked item; open popup
            scr.tree.selection_set(str(pretzels))
            scr._sync_buttons()
            self.assertEqual(str(scr.label_btn.cget("state")), "normal")
            self.assertEqual(scr.label_btn.cget("text"), "Enter from Label…")

            dlg = LabelEntryDialog(scr, database.get_item(pretzels))
            app.update()
            # Missing weight -> dashes, "No serving weight yet.", Save Label disabled
            self.assertEqual(dlg.result_labels["kcal"].cget("text"), "—")
            self.assertIn("No serving weight yet", dlg.status_lbl.cget("text"))
            self.assertEqual(str(dlg.save_btn.cget("state")), "disabled")

            # Fill 1 package / 14.1 g pretzels
            dlg.mode_var.set("pkg")
            dlg._sync_mode()
            dlg.serving_text_var.set("1 package")
            dlg.pkg_val_var.set("14.1")
            dlg.pkg_unit_var.set("g")
            dlg.kcal_var.set("60")
            dlg.fat_var.set("0.5")
            dlg.carbs_var.set("11")
            dlg.protein_var.set("1")
            dlg.sodium_var.set("180")
            app.update()
            self.assertEqual(str(dlg.save_btn.cget("state")), "normal")
            self.assertEqual(dlg.result_labels["kcal"].cget("text"), "425.5")
            dlg.on_save()
            app.update()

            # 4. Row now says "From label", normal text (NOT red unlinked tag!), button says "Change Label…"
            p_vals = scr.tree.item(str(pretzels), "values")
            p_tags = scr.tree.item(str(pretzels), "tags")
            self.assertEqual(p_vals[3], "From label")
            self.assertNotIn("unlinked", p_tags)
            self.assertNotIn("unlinked_zebra", p_tags)
            self.assertIn("1 from label", scr.summary_lbl.cget("text"))
            scr.tree.selection_set(str(pretzels))
            scr._sync_buttons()
            self.assertEqual(scr.label_btn.cget("text"), "Change Label…")
            self.assertEqual(str(scr.clear_btn.cget("state")), "normal")

            # 5. Reopen label popup restores raw typed inputs
            dlg2 = LabelEntryDialog(scr, database.get_item(pretzels))
            app.update()
            self.assertEqual(dlg2.mode_var.get(), "pkg")
            self.assertEqual(dlg2.serving_text_var.get(), "1 package")
            self.assertEqual(dlg2.pkg_val_var.get(), "14.1")
            self.assertEqual(dlg2.kcal_var.get(), "60")
            dlg2.destroy()

            # 6. Replacing a USDA match with a label asks confirmation
            scr.tree.selection_set(str(tomato))
            scr._sync_buttons()
            dlg3 = LabelEntryDialog(scr, database.get_item(tomato))
            app.update()
            dlg3.wt_val_var.set("100")
            dlg3.kcal_var.set("90")
            dlg3.fat_var.set("0")
            dlg3.carbs_var.set("20")
            dlg3.protein_var.set("4")
            dlg3.sodium_var.set("50")
            app.update()
            with patch("brigadeos.ui_nutrition.confirm", return_value=False) as mock_c:
                dlg3.on_save()
                self.assertTrue(mock_c.called)
            # Declined -> still USDA
            self.assertEqual(database.get_item(tomato)["nutr_source"], "usda")
            dlg3.destroy()

            # 7. Clear Link clears a "From label" item back to unlinked
            scr.tree.selection_set(str(pretzels))
            scr._sync_buttons()
            with patch("brigadeos.ui_nutrition.confirm", return_value=True):
                scr.on_clear()
            app.update()
            self.assertEqual(nutrition.item_nutrition(database, database.get_item(pretzels))["status"], "unlinked")

            # 8. How to Use screen renders with Nutrition three-sources note
            app.show(HowToScreen)
            app.update()
            def walk_texts(w):
                out = []
                try:
                    t = str(w.cget("text"))
                    if t:
                        out.append(t)
                except Exception:
                    pass
                for c in w.winfo_children():
                    out.extend(walk_texts(c))
                return out
            help_text = " ".join(walk_texts(app.current))
            self.assertIn("Enter from Label", help_text)
            self.assertIn("1 package", help_text)
        finally:
            app.destroy()
            database.conn.close()


class Test0325InventoryNutritionSection(unittest.TestCase):
    """Inventory Add / Edit Item nutrition section, Nutrition right-click menu,
    and Match USDA Food search-as-you-type."""

    def _pick_first(self, dlg):
        kids = dlg.tree.get_children()
        self.assertTrue(kids)
        dlg.tree.selection_set(kids[0])
        dlg.use_selected()

    def test_add_item_saves_nutrition_together_with_item(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_nutrition import USDAMatchDialog
        app, database = _make_app()
        try:
            saved = []
            dlg = ItemDialog(app, "Cold", None, lambda: saved.append(True))
            app.update()
            self.assertEqual(dlg.nutr_btn.cget("text"), "+  Nutrition")
            self.assertFalse(dlg.nutr_panel.winfo_ismapped())
            dlg.v["description"].set("Sample Greek Yoghurt")
            dlg.toggle_nutrition()
            app.update()
            self.assertEqual(dlg.nutr_btn.cget("text"), "\u2212  Nutrition")
            self.assertEqual(dlg.nutr_source.cget("text"), "Not linked yet *")
            self.assertFalse(dlg.nutr_clear_btn.winfo_manager() == "pack")
            self.assertEqual(dlg.nutr_label_btn.cget("text"), "Enter from Label\u2026")
            self.assertIn("saved together", dlg.nutr_note.cget("text"))
            m = USDAMatchDialog(dlg, dlg._nutrition_item(), on_chosen=dlg._nutrition_dialog_done)
            app.update()
            m.q_var.set("yogurt greek plain")
            app.update()
            self._pick_first(m)
            app.update()
            self.assertTrue(dlg.nutr_source.cget("text").lower().startswith("yogurt, greek"))
            self.assertEqual(database.list_items(), [])   # nothing saved before Save
            dlg.save()
            app.update()
            self.assertEqual(saved, [True])
            items = database.list_items()
            self.assertEqual(len(items), 1)
            info = nutrition.item_nutrition(database, items[0])
            self.assertEqual(info["status"], "linked")
        finally:
            app.destroy()
            database.conn.close()

    def test_edit_item_holds_nutrition_until_save_and_cancel_discards(self):
        from unittest.mock import patch
        from brigadeos.ui import ItemDialog
        app, database = _make_app()
        try:
            iid = database.add_item({"area": "Dry", "description": "Sample Cheddar", "unit": "lb"})
            h = nutrition.search_usda("cheese cheddar sharp sliced", database, limit=1)[0]
            database.set_item_nutrition(iid, h["fdc_id"], h["description"], h["kcal"],
                                        h["protein"], h["fat"], h["carbs"], h["sodium"])
            dlg = ItemDialog(app, "Dry", database.get_item(iid), lambda: None)
            app.update()
            self.assertEqual(dlg.nutr_src_lbl.cget("text"), h["description"])
            dlg.toggle_nutrition()
            app.update()
            self.assertEqual(dlg.nutr_src_lbl.cget("text"), "")
            self.assertEqual(dlg.nutr_cells["kcal"].cget("text"), nutrition.fmt_kcal(h["kcal"]))
            self.assertEqual(dlg.nutr_clear_btn.winfo_manager(), "pack")
            with patch("brigadeos.ui.confirm", return_value=True):
                dlg.nutrition_clear()
            app.update()
            self.assertEqual(dlg.nutr_source.cget("text"), "Not linked yet *")
            self.assertEqual(nutrition.item_nutrition(database, database.get_item(iid))["status"],
                             "linked")
            dlg.destroy()   # Cancel: the clear is thrown away
            self.assertEqual(nutrition.item_nutrition(database, database.get_item(iid))["status"],
                             "linked")

            dlg = ItemDialog(app, "Dry", database.get_item(iid), lambda: None)
            with patch("brigadeos.ui.confirm", return_value=True):
                dlg.nutrition_clear()
            dlg.save()
            app.update()
            self.assertEqual(nutrition.item_nutrition(database, database.get_item(iid))["status"],
                             "unlinked")
        finally:
            app.destroy()
            database.conn.close()

    def test_house_made_prep_recipe_shows_from_prep_recipe_without_label_button(self):
        from brigadeos.ui import ItemDialog
        app, database = _make_app()
        try:
            t = database.add_item({"area": "Dry", "description": "Sample Tomato Paste", "unit": "kg"})
            database.set_item_nutrition(t, 300, "Tomato paste", 82.0, 4.3, 0.5, 18.9, 59.0)
            rid = database.add_recipe("Sample House Sauce", portions=1, is_prep=1)
            database.add_costed_line(rid, t, 500, "g")
            s = database.add_item({"area": "House-Made", "description": "Sample House Sauce",
                                   "unit": "kg", "recipe_id": rid})
            dlg = ItemDialog(app, "House-Made", database.get_item(s), lambda: None)
            dlg.toggle_nutrition()
            app.update()
            self.assertTrue(dlg.nutr_btn.winfo_ismapped())
            self.assertEqual(dlg.nutr_source.cget("text"), "From prep recipe")
            self.assertNotEqual(dlg.nutr_label_btn.winfo_manager(), "pack")
            self.assertNotEqual(dlg.nutr_match_btn.winfo_manager(), "pack")
            dlg.destroy()
        finally:
            app.destroy()
            database.conn.close()

    def test_nutrition_right_click_menu_and_usda_search_as_you_type(self):
        from brigadeos.ui_nutrition import NutritionScreen, USDAMatchDialog
        app, database = _make_app()
        try:
            a = database.add_item({"area": "Dry", "description": "Sample Macaroni", "unit": "kg"})
            b = database.add_item({"area": "Cold", "description": "Sample Greek Yoghurt", "unit": "ea"})
            h = nutrition.search_usda("cheese cheddar", database, limit=1)[0]
            database.set_item_nutrition(b, h["fdc_id"], h["description"], h["kcal"],
                                        h["protein"], h["fat"], h["carbs"], h["sodium"])
            app.show(NutritionScreen)
            app.update()
            scr = app.current
            labels_a = [e[0] for e in scr.tree._menu_entries(str(a))]
            self.assertEqual(labels_a, ["Match or Change USDA Food\u2026", "Enter from Label\u2026"])
            labels_b = [e[0] for e in scr.tree._menu_entries(str(b))]
            self.assertIn("Clear Link", labels_b)
            self.assertEqual(scr.tree._menu_entries(""), [])

            m = USDAMatchDialog(scr, database.get_item(a))
            app.update()
            m.q_var.set("yogu")
            app.update()
            self.assertGreater(len(m.tree.get_children()), 0)
            m.q_var.set("")
            app.update()
            self.assertEqual(len(m.tree.get_children()), 0)
            m.q_var.set("potato russet")
            m.do_search()
            app.update()
            self.assertGreater(len(m.tree.get_children()), 0)
            m.destroy()
        finally:
            app.destroy()
            database.conn.close()

    def test_match_dialog_opens_with_empty_search_box(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_nutrition import NutritionScreen, USDAMatchDialog
        hint = "Type a few letters to search USDA foods."

        def check_opens_empty(m, name):
            app = m.winfo_toplevel()
            app.update()
            self.assertEqual(m.q_var.get(), "")
            self.assertEqual(m.q_entry.get(), "")
            self.assertEqual(len(m.tree.get_children()), 0)
            self.assertEqual(m.portion_lbl.cget("text"), hint)
            self.assertIn(name, m.title())
            item_lines = [w.cget("text") for w in m.winfo_children()[0].winfo_children()
                          if w.winfo_class() == "Label"]
            self.assertTrue(any(str(t).startswith("Item: " + name) for t in item_lines),
                            item_lines)
            # Typing a few letters still lists foods right away
            m.q_var.set("yogu")
            app.update()
            self.assertGreater(len(m.tree.get_children()), 0)
            m.q_var.set("")
            app.update()
            self.assertEqual(len(m.tree.get_children()), 0)
            self.assertEqual(m.portion_lbl.cget("text"), hint)
            m.destroy()
            app.update()

        app, database = _make_app()
        try:
            name = "Sample Greek Yoghurt"
            iid = database.add_item({"area": "Cold", "description": name, "unit": "ea"})

            # From the Nutrition screen
            app.show(NutritionScreen)
            app.update()
            check_opens_empty(USDAMatchDialog(app.current, database.get_item(iid)), name)

            # From Inventory > Edit Item
            dlg = ItemDialog(app, "Cold", database.get_item(iid), lambda: None)
            app.update()
            check_opens_empty(
                USDAMatchDialog(dlg, dlg._nutrition_item(), on_chosen=dlg._nutrition_dialog_done),
                name)
            dlg.destroy()
            app.update()

            # From Inventory > Add Item (not saved yet)
            add = ItemDialog(app, "Cold", None, lambda: None)
            app.update()
            add.v["description"].set(name)
            check_opens_empty(
                USDAMatchDialog(add, add._nutrition_item(), on_chosen=add._nutrition_dialog_done),
                name)
            add.destroy()
            self.assertEqual(len(database.list_items()), 1)
        finally:
            app.destroy()
            database.conn.close()


if __name__ == "__main__":
    unittest.main()
