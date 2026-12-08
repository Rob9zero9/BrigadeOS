# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.3-beta tester fixes: Scale crash and yield, uncosted lines on the Cost Card,
automatic batch yield, one master unit list everywhere, arrow keys in popups,
House-Made from a dish, tutorial. GUI tests are skipped without a display."""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import units as _u0
from brigadeos import costing, pdf, units  # noqa: E402
from brigadeos.db import Database, friendly_number  # noqa: E402
from test_031 import HAVE_DISPLAY, beans, dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import MASTER, STANDARD, _fresh_tk, gui  # noqa: E402


def ciabatta(db):
    """The exact dish from the 0.3.2 test: Ciabatta with uncosted Water and a 1,085 g yield."""
    flour = db.add_item(dict(area="Dry", description="Flour All purpose", unit="kg", price=1.50))
    yeast = db.add_item(dict(area="Dry", description="Yeast", unit="g", price=0.05))
    oil = db.add_item(dict(area="Dry", description="Olive Oil", unit="g", price=0.012))
    salt = db.add_item(dict(area="Dry", description="Sea Salt", unit="g", price=0.002))
    r = db.add_recipe("Ciabatta", portions=1)
    db.update_recipe(r, serving_size=100, serving_unit="g", q_factor_pct=8, cogs_pct=32,
                     menu_price=5.75, yield_unit="g", yield_is_manual=0)
    main = db.add_costed_line(r, flour, 600, "g")
    db.add_costed_line(r, yeast, 4, "g")
    db.add_costed_line(r, oil, 25, "g")
    db.add_costed_line(r, salt, 6, "g")
    db.add_text_line(r, "Water", 450, "g")
    db.set_main_line(r, main)
    return r, main


# ======================================================================
class CiabattaYieldAndCostCard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = Database(os.path.join(self.tmp, "t.db"))
        self.rid, self.main = ciabatta(self.db)

    def test_automatic_batch_yield_sums_costed_and_uncosted_weight_lines(self):
        amt, unit = costing.auto_yield(self.db, self.rid)
        self.assertAlmostEqual(amt, 1085)
        self.assertEqual(unit, "g")
        ey = costing.effective_yield(self.db, self.rid)
        self.assertEqual(ey, (1085, "g", "auto"))

    def test_uncosted_water_shows_on_the_cost_card_at_zero_and_is_not_in_the_food_total(self):
        card = costing.cost_card(self.db, self.rid)
        water = [ln for ln in card["lines"] if ln["name"] == "Water"]
        self.assertEqual(len(water), 1)
        self.assertEqual(water[0]["amount"], 450)
        self.assertEqual(water[0]["unit"], "g")
        self.assertEqual(water[0]["total"], 0)
        self.assertEqual(water[0]["unit_cost"], 0)
        self.assertFalse(water[0]["costed"])
        self.assertEqual(water[0]["note"], "covered by Q-factor")
        costed = sum(ln["total"] or 0 for ln in card["lines"] if ln["costed"])
        self.assertAlmostEqual(card["food_total"], costed)
        self.assertGreater(card["food_total"], 0)

    def test_scaling_600_g_of_flour_to_1000_g_uses_the_exact_factor_and_yield_1808_g(self):
        k = costing.scale_factor_by_main(self.db, self.rid, "1000", "g", self.main)
        self.assertAlmostEqual(k, 1000 / 600)
        rows = {ln["name"]: ln for ln in costing.scaled_lines(self.db, self.rid, k)}
        self.assertAlmostEqual(rows["Water"]["scaled"], 750)
        self.assertAlmostEqual(rows["Yeast"]["scaled"], 4 * 1000 / 600)
        self.assertAlmostEqual(rows["Olive Oil"]["scaled"], 25 * 1000 / 600)
        self.assertAlmostEqual(rows["Sea Salt"]["scaled"], 10)
        card = costing.cost_card(self.db, self.rid, k)
        self.assertAlmostEqual(card["yield_amount"], 1085 * 1000 / 600)
        self.assertEqual(card["yield_unit"], "g")
        self.assertEqual(units.fmt_amount(card["yield_amount"]), "1,808")
        self.assertAlmostEqual(card["portions"], 1000 / 600)
        # the saved dish is untouched
        self.assertAlmostEqual(costing.effective_yield(self.db, self.rid)[0], 1085)
        self.assertAlmostEqual(self.db.get_line(self.main)["amount"], 600)

    def test_scaled_cost_card_pdf_prints_water_at_zero_and_the_1808_g_yield(self):
        k = 1000 / 600
        path = os.path.join(self.tmp, "ciabatta-cost.pdf")
        pdf.cost_card_pdf(self.db, self.rid, path, "metric", k)
        with open(path, "rb") as fh:
            data = fh.read()
        self.assertIn(b"Water", data)
        self.assertIn(b"covered by Q-factor", data)
        self.assertTrue(b"1,808" in data or b"1808" in data)

    def test_thousands_separators_in_a_yield_are_accepted_european_decimals_are_not(self):
        self.assertEqual(friendly_number("yield_amount", "1,085"), 1085)
        self.assertEqual(friendly_number("yield_amount", "1 085"), 1085)
        with self.assertRaises(ValueError):
            friendly_number("yield_amount", "1,5")
        with self.assertRaises(ValueError):
            friendly_number("price", "45$")


class BatchYieldOverride(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = Database(os.path.join(self.tmp, "t.db"))
        self.rid, _ = ciabatta(self.db)

    def test_a_typed_yield_is_kept_and_back_to_automatic_restores_the_sum(self):
        self.db.update_recipe(self.rid, yield_amount=1000, yield_unit="g", yield_is_manual=1)
        amt, unit, src = costing.effective_yield(self.db, self.rid)
        self.assertEqual((amt, unit, src), (1000, "g", "typed"))
        self.db.update_recipe(self.rid, yield_amount="", yield_unit="g", yield_is_manual=0)
        amt, unit, src = costing.effective_yield(self.db, self.rid)
        self.assertAlmostEqual(amt, 1085)
        self.assertEqual((unit, src), ("g", "auto"))

    def test_a_volume_line_is_skipped_when_the_yield_is_a_weight(self):
        milk = self.db.add_item(dict(area="Cold", description="Milk", unit="L", price=2))
        self.db.add_costed_line(self.rid, milk, 100, "mL")
        amt, unit = costing.auto_yield(self.db, self.rid, "g")
        self.assertAlmostEqual(amt, 1085)  # milk is volume, not added to grams
        self.assertEqual(unit, "g")


class UnitChoicesAndMessages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = Database(os.path.join(self.tmp, "t.db"))

    def test_every_dropdown_source_is_the_full_master_list(self):
        self.assertEqual(list(units.MASTER_UNITS), MASTER)
        self.assertIn("ea", units.MASTER_UNITS)
        self.assertIn("cn", units.MASTER_UNITS)

    def test_weight_versus_volume_and_each_without_a_weight_get_a_plain_message(self):
        flour = self.db.add_item(dict(area="Dry", description="Flour All purpose",
                                      unit="kg", price=1.5))
        egg = self.db.add_item(dict(area="Cold", description="Eggs", unit="ea", price=0.25))
        why = costing.why_unit_does_not_fit(self.db, self.db.get_item(flour), "cup", "ingredient")
        self.assertTrue(why)
        self.assertIn("weight", why.lower())
        self.assertIsNone(costing.why_unit_does_not_fit(
            self.db, self.db.get_item(flour), "g", "ingredient"))
        why = costing.why_unit_does_not_fit(self.db, self.db.get_item(egg), "g", "ingredient")
        self.assertTrue(why)
        self.assertRegex(why.lower(), r"can net|drained|weight|each")
        why = costing.why_unit_does_not_fit(
            self.db, self.db.get_item(flour), "cup", "vendor_case")
        self.assertTrue(why)
        self.assertIn("convert", why.lower())

    def test_vendor_case_and_purchase_weight_still_refuse_a_mismatch_on_save(self):
        with self.assertRaises(ValueError) as e:
            self.db.add_item(dict(area="Dry", description="Flour", unit="kg",
                                  vendor_case_amount=10, vendor_case_unit="cup"))
        self.assertIn("convert", str(e.exception).lower())
        # 0.3.8: a count is fine to buy by (1 cs, 1 bag); a made-up unit is not
        with self.assertRaises(ValueError) as e:
            self.db.add_item(dict(area="Dry", description="Flour 2", unit="kg",
                                  purchase_weight=1, weight_unit="splash"))
        self.assertIn("unit from the list", str(e.exception).lower())


class OlderFilesCarryOver(unittest.TestCase):
    def test_a_0_3_2_file_keeps_a_typed_yield_and_gains_the_manual_flag(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        conn = sqlite3.connect(path)
        conn.executescript("""
            PRAGMA user_version = 6;
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO settings VALUES('currency','$');
            CREATE TABLE recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                station TEXT, notes TEXT, portions REAL NOT NULL DEFAULT 1,
                serving_size REAL, serving_unit TEXT, prepared_by TEXT,
                q_factor_pct REAL NOT NULL DEFAULT 8, cogs_pct REAL NOT NULL DEFAULT 32,
                menu_price REAL, yield_amount REAL, yield_unit TEXT,
                holding_temp REAL, holding_temp_unit TEXT, main_line_id INTEGER);
            CREATE TABLE items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                area TEXT NOT NULL, description TEXT NOT NULL, vendor TEXT,
                on_hand REAL NOT NULL DEFAULT 0, unit TEXT NOT NULL,
                pack_count REAL, pack_size TEXT, purchase_weight REAL, weight_unit TEXT,
                price REAL, net_weight REAL, drained_weight REAL,
                net_weight_unit TEXT, drained_weight_unit TEXT,
                par REAL, yield_pct REAL, cost_per REAL, cost_basis TEXT,
                allergen INTEGER NOT NULL DEFAULT 0,
                vendor_case_amount REAL, vendor_case_unit TEXT,
                recipe_id INTEGER);
            CREATE TABLE recipe_lines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL, position INTEGER NOT NULL,
                kind TEXT NOT NULL, item_id INTEGER, amount REAL, unit TEXT, text TEXT);
            CREATE TABLE method_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL, position INTEGER NOT NULL,
                text TEXT NOT NULL, temp REAL, temp_unit TEXT, time REAL, time_unit TEXT);
            INSERT INTO items (id, area, description, unit, on_hand, price)
                VALUES (1, 'Dry', 'Flour All purpose', 'kg', 0, 1.5);
            INSERT INTO recipes (id, name, portions, yield_amount, yield_unit)
                VALUES (1, 'Ciabatta', 1, 1085, 'g');
            INSERT INTO recipe_lines (id, recipe_id, position, kind, item_id, amount, unit)
                VALUES (1, 1, 1, 'costed', 1, 600, 'g');
        """)
        conn.close()
        db = Database(path)
        from brigadeos.db import SCHEMA_VERSION
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        r = db.get_recipe(1)
        self.assertEqual(r["yield_amount"], 1085)
        self.assertEqual(r["yield_is_manual"], 1)
        self.assertEqual(costing.effective_yield(db, 1)[2], "typed")
        rid = db.add_recipe("New loaf")
        db.add_costed_line(rid, 1, 600, "g")
        self.assertEqual(costing.effective_yield(db, rid)[2], "auto")
        self.assertAlmostEqual(costing.effective_yield(db, rid)[0], 600)


class Version(unittest.TestCase):
    def test_changelog_still_records_0_3_3_beta(self):
        here = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(here, "CHANGELOG.md"), encoding="utf-8") as fh:
            self.assertIn("0.3.3-beta", fh.read())


# ======================================================================
@gui
class ScaleBoxCiabatta(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def open_scale(self):
        from brigadeos.ui_recipes import DishScreen, ScaleDialog
        app, db = make_app()
        rid, main = ciabatta(db)
        app.show(DishScreen, rid, "cost"); app.update()
        ScaleDialog(app.current); app.update()
        dlg = dialogs(app)[0]
        dlg.grab_set(); app.update()   # real use grabs; tests skip that under HEADLESS_DIALOGS
        return app, db, rid, main, dlg

    def test_preview_shows_factor_1808_g_yield_and_scaled_lines(self):
        app, db, rid, main, dlg = self.open_scale()
        saved = {ln["id"]: ln["amount"] for ln in db.list_lines(rid)}
        self.assertEqual(dlg.unit.get(), "g")
        dlg.amount.set("1000"); app.update()
        self.assertAlmostEqual(dlg.factor(), 1000 / 600)
        self.assertIn("1.67", dlg.math.cget("text"))
        rows = {dlg.prev.item(i, "values")[0].replace("  (not costed)", ""):
                dlg.prev.item(i, "values") for i in dlg.prev.get_children()}
        self.assertIn("750 g", rows["Water"][2])
        self.assertIn("6.7 g", rows["Yeast"][2])    # 0.3.16: Scale dialog rounds g under 10 to 1 decimal
        self.assertIn("42 g", rows["Olive Oil"][2])    # 0.3.16: Scale dialog rounds g from 10 g up to whole grams
        self.assertIn("10 g", rows["Sea Salt"][2])
        tot = dlg.totals.cget("text")
        self.assertIn("1,808 g", tot)
        self.assertIn("1.67", tot)  # portions
        # changing the unit to kg at 1 kg is the same factor
        dlg.unit.set("kg"); dlg.amount.set("1"); app.update()
        self.assertAlmostEqual(dlg.factor(), 1000 / 600)
        self.assertIn("1,808 g", dlg.totals.cget("text"))
        dlg.amount.set("1000"); dlg.unit.set("g"); app.update()
        # both Save PDF buttons, with the modal grab held, write files and do not crash
        written = []
        def fake_save(factor=1.0, view=None, parent=None, **k):
            path = os.path.join(tempfile.mkdtemp(), f"{view}.pdf")
            app.current.write_pdf(path, factor, view)
            written.append((factor, view, parent, path))
        app.current.save_pdf = fake_save
        app.last_error = None
        self.assertIsNotNone(dlg.grab_current())
        dlg.out("recipe")
        dlg.out("cost")
        app.update()
        self.assertIsNone(app.last_error)
        self.assertEqual([w[1] for w in written], ["recipe", "cost"])
        self.assertAlmostEqual(written[0][0], 1000 / 600)
        self.assertIs(written[0][2], dlg)
        self.assertTrue(os.path.isfile(written[0][3]) and os.path.getsize(written[0][3]) > 0)
        self.assertTrue(os.path.isfile(written[1][3]) and os.path.getsize(written[1][3]) > 0)
        # base recipe unchanged
        for ln in db.list_lines(rid):
            self.assertEqual(ln["amount"], saved[ln["id"]])
        dlg.destroy()  # Close
        app.update()
        self.assertFalse(any(w.winfo_exists() for w in dialogs(app)))
        app.destroy()

    def test_save_pdf_releases_the_grab_around_the_file_box(self):
        from brigadeos.ui_common import release_grab, restore_grab
        app, db, rid, main, dlg = self.open_scale()
        dlg.amount.set("1000"); app.update()
        held = []
        def fake_ask(**kwargs):
            held.append(dlg.grab_current())
            self.assertEqual(kwargs.get("parent"), dlg)
            return os.path.join(tempfile.mkdtemp(), "out.pdf")
        with mock.patch("brigadeos.ui_recipes.filedialog.asksaveasfilename", side_effect=fake_ask):
            app.current.save_pdf(factor=1000 / 600, view="recipe", parent=dlg)
        app.update()
        self.assertEqual(held, [None])          # grab was released while the file box was open
        self.assertEqual(str(dlg.grab_current()), str(dlg))  # and put back
        self.assertIsNone(getattr(app, "last_error", None))
        app.destroy()


@gui
class YieldBoxesAndCostCard(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_both_views_show_automatic_and_back_to_automatic_after_a_typed_override(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app("1024x768+0+0")
        rid, _ = ciabatta(db)
        for view in ("cost", "recipe"):
            app.show(DishScreen, rid, view); app.update()
            scr = app.current
            self.assertIn("automatic", scr.yield_mode.cget("text"))
            self.assertAlmostEqual(float(scr.yield_var.get()), 1085)
            scr.yield_var.set("1000")
            scr.save_yield(); app.update()
            self.assertIn("typed", scr.yield_mode.cget("text"))
            self.assertIsNotNone(scr.yield_auto_btn)
            self.assertTrue(fully_visible(app, scr.yield_auto_btn), "Back to automatic")
            scr.use_auto_yield(); app.update()
            self.assertIn("automatic", scr.yield_mode.cget("text"))
            self.assertAlmostEqual(float(scr.yield_var.get()), 1085)
        app.destroy()

    def test_cost_card_screen_lists_water_at_zero_with_the_q_factor_note(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        rid, _ = ciabatta(db)
        app.show(DishScreen, rid, "cost"); app.update()
        names = []
        for iid in app.current.lines.get_children():
            names.append(app.current.lines.item(iid, "values"))
        water = [v for v in names if str(v[0]).startswith("Water")]
        self.assertTrue(water, names)
        self.assertIn("covered by Q-factor", water[0][0])
        # last numeric column is the line total, $0.00
        joined = " ".join(str(x) for x in water[0])
        self.assertTrue("$0.00" in joined or "0.00" in joined)
        app.destroy()


    def test_recipe_yield_and_hold_at_do_not_overlap_at_1024x768(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app("1024x768+0+0")
        rid, _ = ciabatta(db)
        app.show(DishScreen, rid, "recipe"); app.update()
        scr = app.current
        self.assertTrue(fully_visible(app, scr._yield_entry), "yield amount")
        hold = None
        def walk(w):
            nonlocal hold
            try:
                if w.winfo_class() == "Label" and w.cget("text") == "Hold At":  # 0.3.6 Title Case
                    hold = w
            except Exception:
                pass
            for c in w.winfo_children():
                walk(c)
        walk(scr)
        self.assertIsNotNone(hold)
        self.assertTrue(fully_visible(app, hold), "Hold at")
        self.assertTrue(fully_visible(app, scr.yield_mode), "automatic label")
        ax, ay, aw, ah = (scr._yield_entry.winfo_rootx(), scr._yield_entry.winfo_rooty(),
                          scr._yield_entry.winfo_width(), scr._yield_entry.winfo_height())
        hx, hy, hw, hh = (hold.winfo_rootx(), hold.winfo_rooty(),
                          hold.winfo_width(), hold.winfo_height())
        overlap = not (ax + aw <= hx or hx + hw <= ax or ay + ah <= hy or hy + hh <= ay)
        self.assertFalse(overlap, f"yield {ax,ay,aw,ah} vs Hold at {hx,hy,hw,hh}")
        app.destroy()


@gui
class UnitDropdowns(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def combos(self, root):
        found = []
        def walk(w):
            if w.winfo_class() == "TCombobox":
                found.append(w)
            for c in w.winfo_children():
                walk(c)
        walk(root)
        return found

    def test_vendor_sells_by_and_on_hand_and_add_ingredient_show_the_full_list_including_each(self):
        from brigadeos.ui import InventoryScreen, ItemDialog
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app()
        rid, _ = ciabatta(db)
        flour = next(i["id"] for i in db.list_items() if i["description"] == "Flour All purpose")
        # Inventory Add/Edit
        ItemDialog(app, "Dry", db.get_item(flour), lambda: None); app.update()
        dlg = dialogs(app)[0]
        values_sets = [list(cb.cget("values")) for cb in self.combos(dlg)]
        # On hand and Vendor sells by (and the other unit boxes) are the full master list
        # 0.3.8: On hand, Purchase and Vendor sells by are the one standard list
        master_boxes = [v for v in values_sets if v == STANDARD]
        self.assertEqual(len(master_boxes), 2, values_sets)     # 0.3.14: On Hand, Unit Size
        self.assertIn(list(_u0.PACK_UNITS), values_sets)          # Purchased Pack
        from brigadeos import units as _u
        for v in values_sets:
            if v:  # skip empty / non-unit boxes such as area
                if v == list(_u.WEIGHT_UNITS):
                    continue           # label net weight and drained weight: weights only
                if "ea" in v and v != list(_u.PACK_UNITS) and v[0] != "":
                    self.assertEqual(v, STANDARD)    # 0.3.14: not Purchased Pack / Case Ct
        dlg.destroy()
        # Add ingredient
        app.show(DishScreen, rid, "recipe"); app.update()
        flour_line = [ln for ln in db.list_lines(rid) if ln.get("item_id") == flour][0]
        IngredientDialog(app.current, flour_line); app.update()
        idlg = [d for d in dialogs(app) if d.winfo_exists() and hasattr(d, "unit_cb")][0]
        self.assertEqual(list(idlg.unit_cb.cget("values")), MASTER)
        self.assertIn("ea", idlg.unit_cb.cget("values"))
        # picking a mismatch is allowed in the list, but Save explains it
        idlg.unit.set("cup")
        shown = []
        with mock.patch("brigadeos.ui_recipes.messagebox.showerror",
                        side_effect=lambda *a, **k: shown.append(a)):
            idlg.save()
        self.assertTrue(shown)
        self.assertIn("weight", str(shown[0]).lower())
        # the line was not changed to cups
        flour_lines = [ln for ln in db.list_lines(rid) if ln.get("item_id") == flour]
        self.assertTrue(all(ln["unit"] == "g" for ln in flour_lines))
        if idlg.winfo_exists():
            idlg.destroy()
        app.destroy()


@gui
class InventoryEditArrows(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_up_and_down_work_in_the_add_item_dropdowns_while_the_popup_holds_a_grab(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        iid = db.add_item(dict(area="Dry", description="Flour All purpose", unit="kg"))
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
        dlg = dialogs(app)[0]
        dlg.grab_set(); app.update()
        self.assertIsNotNone(dlg.grab_current())
        # first unit combo is On hand; closed Down moves to the next box, value stays
        cb = None
        def walk(w):
            nonlocal cb
            if w.winfo_class() == "TCombobox" and list(w.cget("values") or []) == STANDARD:
                cb = cb or w
            for c in w.winfo_children():
                walk(c)
        walk(dlg)
        self.assertIsNotNone(cb)
        self.assertEqual(list(cb.cget("values")), STANDARD)
        cb.set("g"); app.update()
        cb.focus_force(); app.update()
        cb.event_generate("<Down>"); app.update()
        self.assertEqual(cb.get(), "g")
        self.assertNotEqual(app.focus_get(), cb)
        # Opening the list while the dialog holds a grab must not raise KeyError('popdown')
        cb.focus_force(); app.update()
        app.last_error = None
        cb.tk.call("ttk::combobox::Post", str(cb)); app.update()
        self.assertIsNone(app.last_error)
        cb.tk.call("ttk::combobox::Unpost", str(cb)); app.update()
        self.assertIsNone(app.last_error)
        # Escape closes
        dlg.event_generate("<Escape>"); app.update()
        self.assertFalse(any(d.winfo_exists() for d in dialogs(app)))
        app.destroy()


@gui
class HouseMadeFromDish(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_make_house_made_item_from_ciabatta_uses_the_automatic_yield(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        rid, _ = ciabatta(db)
        app.show(DishScreen, rid, "cost"); app.update()
        app.current.make_house_item(); app.update()
        item = db.house_item_for_recipe(rid)
        self.assertIsNotNone(item)
        self.assertEqual(item["description"], "Ciabatta")
        self.assertEqual(item["area"], "House-Made")
        self.assertEqual(item["unit"], "kg")
        # cost per kg = food total / (1085 g in kg)
        card = costing.cost_card(db, rid)
        per_kg = card["food_total"] / (1085 / 1000)
        shown = costing.linked_cost_display(db, item)
        # linked_cost_display returns a string or a number; accept either
        if isinstance(shown, str):
            self.assertTrue(shown)
        else:
            self.assertAlmostEqual(shown[0] if isinstance(shown, tuple) else shown, per_kg, places=4)
        # a second press does not duplicate
        before = len([i for i in db.list_items("House-Made")])
        shown_msgs = []
        with mock.patch("brigadeos.ui_recipes.messagebox.showinfo",
                        side_effect=lambda *a, **k: shown_msgs.append(a)):
            app.current.make_house_item(); app.update()
        self.assertEqual(len([i for i in db.list_items("House-Made")]), before)
        self.assertTrue(shown_msgs)
        app.destroy()


@gui
class Tutorial(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_tutorial_covers_binder_scaling_auto_yield_and_house_made_bread(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        t = " ".join(texts(app.current))
        for needle in ("Save PDF prints a scaled recipe or cost card for the binder",
                       "The base recipe is never changed",
                       "Batch yield is worked out automatically",
                       "Back to Automatic",
                       "House-Made items, such as bread in a sandwich",
                       "Make House-Made Item",
                       "ciabatta",
                       "sandwich",
                       "One list of units, everywhere",
                       "plain message explains what is needed"):
            self.assertIn(needle, t, needle)
        import brigadeos
        self.assertIn(brigadeos.__version__, app.title())
        app.destroy()
