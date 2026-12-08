"""0.3.15-beta: Baker's Percentage redesign (collapsed math, 12 rows, searchable Inventory,
Loaf/Rolls divider, preview, Export to Recipes), Set Main Item toggle and hint, Total line in
one unit system (Settings), blank On Hand on a new item, scaled PDF Portions, stale vendor
case, Purchased Pack type-to-jump, and keeping the selected row after Edit."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import __version__, bakers, costing, pdf, purchase, rules, units  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import fully_visible, make_app, texts  # noqa: E402
from test_0314 import add, mem_db  # noqa: E402
from test_032 import gui  # noqa: E402


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True,
                          text=True).stdout


def dish_with_lines(db, n=2):
    ids = [db.add_item(dict(area="Dry", description=f"Thing {i}", unit="kg", on_hand=1))
           for i in range(n)]
    rid = db.add_recipe("Soup")
    lines = [db.add_costed_line(rid, i, 1, "kg") for i in ids]
    return rid, lines


# ======================================================================
class UnitSystemTotalLine(unittest.TestCase):
    def tomatoes(self):
        db = mem_db()
        i = add(db, desc="Tomatoes", unit="cn", count=1, pack="cs", cc="6", cu="cn",
                size="2,890", su="g", price=29.5, drained_weight=1750, drained_weight_unit="g")
        return db.get_item(i)

    def test_metric_shows_only_kg_and_g(self):
        txt = purchase.live_cost_text(self.tomatoes(), "$")        # Metric is the default
        self.assertIn("$1.70/kg ($0.0017/g)", txt)
        self.assertNotIn("/lb", txt)
        self.assertNotIn("/oz", txt)
        self.assertIn("EP (drained 1,750 g per cn): $2.81/kg ($0.0028/g)", txt)

    def test_us_shows_only_lb_and_oz_including_the_ep_line(self):
        txt = purchase.live_cost_text(self.tomatoes(), "$", "U.S.")
        self.assertIn("$0.77/lb ($0.0482/oz)", txt)
        self.assertIn("EP (drained 1,750 g per cn): $1.27/lb", txt)
        self.assertNotIn("/kg", txt)
        self.assertNotIn("($0.0017/g)", txt)

    def test_volume_follows_the_same_rule(self):
        db = mem_db()
        i = add(db, area="Bar", desc="Lager", unit="btl", count=1, pack="cs", cc="24", cu="btl",
                size="355", su="mL", price=35)
        it = db.get_item(i)
        metric = purchase.live_cost_text(it, "$")
        self.assertIn("/L", metric)
        self.assertIn("/mL", metric)
        self.assertNotIn("/gal", metric)
        self.assertNotIn("/fl oz", metric)
        us = purchase.live_cost_text(it, "$", "U.S.")
        self.assertIn("/gal", us)
        self.assertIn("/fl oz", us)
        self.assertNotIn("/mL", us)

    def test_setting_defaults_to_metric_and_is_saved(self):
        db = mem_db()
        self.assertEqual(db.display_system(), "Metric")
        db.set_display_system("U.S.")
        self.assertEqual(db.display_system(), "U.S.")
        with self.assertRaises(ValueError):
            db.set_display_system("Imperial")

    @gui
    def test_edit_item_follows_settings_and_dish_starts_there(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_recipes import DishScreen
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        i = add(db, desc="Sugar", unit="bg", count=1, pack="cs", cc="12", cu="bg", size="2",
                su="lb", price=36)
        dlg = ItemDialog(app, "Dry", db.get_item(i), lambda: None)
        app.update()
        self.assertNotIn("/lb", dlg.preview.cget("text"))
        dlg.destroy()
        app.show(SettingsScreen); app.update()
        scr = app.current
        scr.system_var.set("U.S."); scr.save_system(); app.update()
        self.assertEqual(db.display_system(), "U.S.")
        dlg = ItemDialog(app, "Dry", db.get_item(i), lambda: None)
        app.update()
        self.assertIn("/lb", dlg.preview.cget("text"))
        self.assertNotIn("/kg", dlg.preview.cget("text"))
        dlg.destroy()
        r = db.add_recipe("D")
        app.show(DishScreen, r, "cost"); app.update()
        self.assertEqual(app.current.system.get(), "U.S.")
        app.destroy()


# ======================================================================
@gui
class OnHandBlank(unittest.TestCase):
    def test_new_item_starts_blank_and_saves_zero(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        dlg = ItemDialog(app, "Dry", None, lambda: None)
        app.update()
        self.assertEqual(dlg.v["on_hand"].get(), "")
        self.assertEqual(dlg.v["par"].get(), "")
        dlg.v["description"].set("Salt")
        dlg.save(); app.update()
        (it,) = db.list_items()
        self.assertEqual(it["on_hand"], 0)
        app.destroy()

    def test_edit_item_still_shows_the_stored_value(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        i = db.add_item(dict(area="Dry", description="Rice", unit="kg", on_hand=7))
        dlg = ItemDialog(app, "Dry", db.get_item(i), lambda: None)
        app.update()
        self.assertEqual(dlg.v["on_hand"].get(), "7")
        i0 = db.add_item(dict(area="Dry", description="Zero", unit="kg", on_hand=0))
        dlg2 = ItemDialog(app, "Dry", db.get_item(i0), lambda: None)
        app.update()
        self.assertEqual(dlg2.v["on_hand"].get(), "0")
        app.destroy()


# ======================================================================
class ScaledPdfPortions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def card(self, db, rid, fn, factor):
        path = os.path.join(self.dir, f"{fn.__name__}{factor}.pdf")
        fn(db, rid, path, factor=factor)
        return pdf_text(path)

    def test_typed_portions_times_factor(self):
        db = mem_db()
        rid, _ = dish_with_lines(db)
        db.update_recipe(rid, portions=50)
        for fn in (pdf.recipe_pdf, pdf.cost_card_pdf):
            self.assertIn("Portions: 100", self.card(db, rid, fn, 2))
            self.assertIn("Portions: 50", self.card(db, rid, fn, 1))

    def test_automatic_portions_are_base_times_factor_not_the_factor(self):
        db = mem_db()
        item = db.add_item(dict(area="Dry", description="Rice", unit="kg", on_hand=1))
        rid = db.add_recipe("Rice")
        db.add_costed_line(rid, item, 10, "kg")
        db.update_recipe(rid, serving_size=200, serving_unit="g", portions_is_manual=0)
        self.assertEqual(db.get_recipe(rid)["portions"], 1)          # not yet worked out
        for fn in (pdf.recipe_pdf, pdf.cost_card_pdf):
            txt = self.card(db, rid, fn, 2)
            self.assertIn("Portions: 100", txt)
            self.assertNotIn("Portions: 2 ", txt)
        self.assertEqual(db.get_recipe(rid)["portions"], 50)         # the saved dish is unchanged
        self.assertAlmostEqual(costing.cost_card(db, rid, 2)["portions"], 100)


# ======================================================================
class MainItemToggle(unittest.TestCase):
    def test_set_main_line_none_clears(self):
        db = mem_db()
        rid, lines = dish_with_lines(db)
        db.set_main_line(rid, lines[0])
        self.assertEqual(db.get_recipe(rid)["main_line_id"], lines[0])
        db.set_main_line(rid, None)
        self.assertIsNone(db.get_recipe(rid)["main_line_id"])

    def test_deleting_the_main_line_clears_it(self):
        db = mem_db()
        rid, lines = dish_with_lines(db)
        db.set_main_line(rid, lines[1])
        db.delete_line(lines[1])
        self.assertIsNone(db.get_recipe(rid)["main_line_id"])

    @gui
    def test_same_button_stars_then_clears_and_the_hint_is_gray(self):
        from brigadeos.ui_recipes import DishScreen, MAIN_HINT
        app, db = make_app()
        rid, lines = dish_with_lines(db)
        app.show(DishScreen, rid, "cost"); app.update()
        scr = app.current
        buttons = [w for w in _all(scr) if w.winfo_class() == "TButton"
                   and str(w.cget("text")) == "Set Main Item"]
        self.assertEqual(len(buttons), 1)                     # same single button
        scr.lines.selection_set(str(lines[0])); app.update()
        buttons[0].invoke(); app.update()
        self.assertEqual(db.get_recipe(rid)["main_line_id"], lines[0])
        self.assertEqual(scr.lines.set(str(lines[0]), "main"), "★")
        scr.lines.selection_set(str(lines[1])); app.update()
        buttons[0].invoke(); app.update()                     # another line: the star moves
        self.assertEqual(db.get_recipe(rid)["main_line_id"], lines[1])
        buttons[0].invoke(); app.update()                     # same line again: clears
        self.assertIsNone(db.get_recipe(rid)["main_line_id"])
        self.assertEqual(scr.lines.set(str(lines[1]), "main"), "")
        self.assertEqual(str(buttons[0].cget("text")), "Set Main Item")   # label never swaps
        self.assertEqual(scr.main_hint.cget("text"), "Selects the ingredient you scale by")
        self.assertEqual(MAIN_HINT, "Selects the ingredient you scale by")
        self.assertEqual(str(scr.main_hint.cget("fg")).lower(), "#7a8794")
        self.assertGreater(scr.main_hint.winfo_rootx(), buttons[0].winfo_rootx())   # right of it
        app.destroy()

    @gui
    def test_hint_and_buttons_fit_at_1024(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app("1024x768+0+0")
        rid, _ = dish_with_lines(db)
        app.show(DishScreen, rid, "cost"); app.update()
        h = app.current.main_hint
        self.assertGreaterEqual(h.winfo_width(), h.winfo_reqwidth())      # the whole sentence
        self.assertTrue(fully_visible(app, h))
        app.destroy()

    def test_scale_help_names_the_button_and_the_clear(self):
        from brigadeos import ui_help
        t = ui_help.SCALE_INTRO
        self.assertIn("Set Main Item", t)
        self.assertIn("stars", t)
        self.assertIn("click it again", t)


def _all(w):
    out = [w]
    for c in w.winfo_children():
        out += _all(c)
    return out


# ======================================================================
class StaleVendorCase(unittest.TestCase):
    def test_sea_salt_counted_in_the_outer_pack_saves_and_clears_the_stale_case(self):
        db = mem_db()
        i = db.add_item(dict(area="Dry", description="Sea Salt", unit="kg", on_hand=1, price=5,
                             pack_count=1, pack_size="bg", purchase_weight=20, weight_unit="kg",
                             vendor_case_amount=1, vendor_case_unit="kg"))
        it = db.get_item(i)
        d = dict(it, unit="bg")
        d.update(purchase.store_bought_as("1", "bg", "20", "kg", 5, original=it,
                                          case_count="1", case_unit=""))
        db.update_item(i, d)            # used to raise "The vendor case size (kg) has to convert"
        after = db.get_item(i)
        self.assertEqual(after["unit"], "bg")
        self.assertIsNone(after["vendor_case_amount"])
        self.assertIsNone(after["vendor_case_unit"])

    def test_a_vendor_case_with_nothing_to_cover_it_is_still_refused(self):
        db = mem_db()
        with self.assertRaises(ValueError):
            db.add_item(dict(area="Dry", description="X", unit="bg", on_hand=1,
                             vendor_case_amount=1, vendor_case_unit="kg"))

    @gui
    def test_edit_item_dialog_saves_sea_salt(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        i = db.add_item(dict(area="Dry", description="Sea Salt", unit="kg", on_hand=1, price=5,
                             pack_count=1, pack_size="bg", purchase_weight=20, weight_unit="kg",
                             vendor_case_amount=1, vendor_case_unit="kg"))
        dlg = ItemDialog(app, "Dry", db.get_item(i), lambda: None)
        app.update()
        dlg.v["unit"].set("bg")
        with mock.patch("tkinter.messagebox.showerror") as err:
            dlg.save(); app.update()
        err.assert_not_called()
        self.assertEqual(db.get_item(i)["unit"], "bg")
        app.destroy()


# ======================================================================
@gui
class PurchasedPackJump(unittest.TestCase):
    def test_open_list_jumps_closed_box_still_takes_typing(self):
        from brigadeos import ui_common
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        dlg = ItemDialog(app, "Dry", None, lambda: None)
        app.update()
        cb = dlg.pack_cb
        self.assertTrue(cb._jump_when_open)
        self.assertEqual(str(cb.cget("state")), "normal")          # still pick-or-type
        # closed: a typed pack size is untouched
        cb.set("750 mL bottle")
        self.assertFalse(ui_common._jump_allowed(cb))
        # open: letters jump like the other unit lists
        cb.set("")
        ui_common._post_combo(cb); app.update()
        self.assertTrue(ui_common._jump_allowed(cb))
        self.assertEqual(ui_common.jump_to_match(cb, "k"), "keg")
        cb._jump_at = 0
        self.assertEqual(ui_common.jump_to_match(cb, "#"), "#10 cn")
        cb.tk.call("ttk::combobox::Unpost", str(cb))
        app.destroy()


# ======================================================================
@gui
class KeepSelectedRow(unittest.TestCase):
    def test_inventory_keeps_and_shows_the_edited_row(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        ids = [db.add_item(dict(area="Dry", description=f"Item {n:02d}", unit="kg", on_hand=1))
               for n in range(40)]
        app.show(InventoryScreen); app.update()
        scr = app.current
        tree = scr.trees["Dry"]
        tree.selection_set(str(ids[30])); app.update()
        scr.edit(); app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]
        dlg.v["description"].set("Item 30 edited")
        dlg.save(); app.update()
        self.assertEqual(tree.selection(), (str(ids[30]),))         # not back at the top
        self.assertTrue(tree.bbox(str(ids[30])))                    # scrolled into view
        app.destroy()

    def test_inventory_follows_a_changed_storage_area(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        i = db.add_item(dict(area="Dry", description="Milk", unit="gal", on_hand=1))
        app.show(InventoryScreen); app.update()
        scr = app.current
        scr.trees["Dry"].selection_set(str(i)); scr.edit(); app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]
        dlg.v["area"].set("Cold"); dlg.save(); app.update()
        self.assertEqual(scr.current_area(), "Cold")
        self.assertEqual(scr.trees["Cold"].selection(), (str(i),))
        app.destroy()

    def test_new_item_is_selected_after_add(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        for n in range(5):
            db.add_item(dict(area="Dry", description=f"A{n}", unit="kg", on_hand=1))
        app.show(InventoryScreen); app.update()
        scr = app.current
        scr.add(); app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]
        dlg.v["description"].set("Zucchini"); dlg.save(); app.update()
        new = [i for i in db.list_items() if i["description"] == "Zucchini"][0]["id"]
        self.assertEqual(scr.trees["Dry"].selection(), (str(new),))
        app.destroy()

    def test_menu_keeps_the_edited_row(self):
        from brigadeos.ui_menu import MenuScreen
        app, db = make_app()
        mids = [db.add_menu_item(f"Menu {n:02d}", section="Mains") for n in range(30)]
        app.show(MenuScreen); app.update()
        scr = app.current
        scr.trees["Mains"].selection_set(str(mids[20])); app.update()
        scr.refresh(); app.update()                                 # what Save does
        self.assertEqual(scr.trees["Mains"].selection(), (str(mids[20]),))
        app.destroy()

    def test_recipe_list_reselects_the_dish_you_came_back_from(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        rids = [db.add_recipe(f"Dish {n:02d}") for n in range(40)]
        app.show(RecipeListScreen, "cost"); app.update()
        app.current.tree.selection_set(str(rids[25])); app.current.open(); app.update()
        app.current.back_btn.invoke(); app.update()
        self.assertEqual(app.current.tree.selection(), (str(rids[25]),))
        app.show(RecipeListScreen, "cost"); app.update()            # a fresh visit: top row
        self.assertEqual(app.current.tree.selection(), (str(rids[0]),))
        app.destroy()


# ======================================================================
def bread_inventory(db, names=("Bread flour", "Water", "Salt", "Yeast")):
    return {n: db.add_item(dict(area="Dry", description=n, unit="kg", on_hand=1, price=2,
                                pack_count=1, pack_size="bg", purchase_weight=1,
                                weight_unit="kg")) for n in names}


class BakersMath(unittest.TestCase):
    def test_weight_each_is_dough_divided_by_count(self):
        self.assertAlmostEqual(bakers.weight_each(695, 12), 57.9166, places=3)
        self.assertEqual(bakers.weight_each(695, 0), None)
        self.assertEqual(bakers.weight_each(None, 12), None)
        self.assertEqual(bakers.weight_each(695, None), None)

    def test_how_to_no_longer_mentions_dough_weight_wanted(self):
        self.assertNotIn("dough weight you want", bakers.HOW_TO)
        self.assertIn("Flour Weight (Scale)", bakers.HOW_TO)
        self.assertIn("Flour is always 100%", bakers.HOW_TO)

    def test_export_blocks_on_missing_items_and_lists_them(self):
        db = mem_db()
        bread_inventory(db, ("Bread flour", "Water"))
        rows = [dict(name="Bread flour", weight=1000.0), dict(name="Water", weight=650.0),
                dict(name="Malt syrup", weight=20.0), dict(name="Yeast", weight=10.0)]
        with self.assertRaises(bakers.BakersError) as e:
            bakers.export_recipe(db, "Bread", rows, "g")
        msg = str(e.exception)
        self.assertIn("Malt syrup", msg)
        self.assertIn("Yeast", msg)
        self.assertNotIn("Water", msg.split("Add them")[0])
        self.assertEqual(db.list_recipes(), [])                    # nothing saved
        self.assertEqual(len(db.list_items()), 2)

    def test_export_saves_a_house_made_prep_recipe_costed_from_inventory(self):
        db = mem_db()
        bread_inventory(db)
        rows = [dict(name=n, weight=w) for n, w in (("bread flour", 1000.0), ("Water", 650.0),
                                                   ("Salt", 20.0), ("Yeast", 10.0))]
        rid = bakers.export_recipe(db, "Pizza Dough", rows, "g", 12)
        r = db.get_recipe(rid)
        self.assertEqual((r["name"], r["is_prep"], r["portions"]), ("Pizza Dough", 1, 12))
        self.assertEqual(len(db.list_lines(rid)), 4)
        house = db.house_item_for_recipe(rid)
        self.assertEqual((house["area"], house["description"]), (rules.HOUSE_MADE, "Pizza Dough"))
        card = costing.cost_card(db, rid)
        self.assertEqual(card["errors"], [])
        self.assertAlmostEqual(card["food_total"], 2 * 1.68, places=2)    # 1,680 g at $2/kg
        self.assertAlmostEqual(card["yield_amount"], 1680, places=3)

    def test_export_needs_a_new_name_and_weights(self):
        db = mem_db()
        bread_inventory(db)
        rows = [dict(name="Bread flour", weight=1000.0)]
        with self.assertRaises(bakers.BakersError):
            bakers.export_recipe(db, "", rows, "g")
        bakers.export_recipe(db, "Loaf", rows, "g")
        with self.assertRaises(bakers.BakersError):
            bakers.export_recipe(db, "loaf", rows, "g")           # same name again
        with self.assertRaises(bakers.BakersError):
            bakers.export_recipe(db, "Other", [dict(name="Water", weight=None)], "g")
        self.assertEqual(len(db.list_recipes()), 1)


@gui
class BakersScreenRedesign(unittest.TestCase):
    def open(self, size="1024x768+0+0"):
        from brigadeos.ui_bakers import BakersScreen
        app, db = make_app(size)
        bread_inventory(db)
        app.show(BakersScreen); app.update()
        return app, db, app.current

    def fill(self, scr, rows):
        for ln, (n, w) in zip(scr.lines, rows):
            ln["name"].set(n)
            ln["weight"].set(str(w))
        scr.update()

    def test_removed_and_renamed_controls(self):
        app, db, scr = self.open()
        t = texts(scr)
        self.assertFalse(hasattr(scr, "dough_w"))
        self.assertFalse(hasattr(scr, "load_example"))
        self.assertFalse(any("Dough Weight Wanted" in x or "Load Example" in x for x in t))
        self.assertTrue(any(x == "Flour Weight (Scale)" for x in t), t)
        self.assertEqual(len(scr.lines), 12)
        app.destroy()

    def test_math_and_help_are_hidden_but_the_total_stays(self):
        app, db, scr = self.open()
        self.fill(scr, [("Flour", 375), ("Water", 260), ("Sugar", 11), ("Yeast", 5),
                        ("Oil", 37), ("Salt", 7)])
        self.assertIn("Total 185.33%  ·  dough 695 g", scr.total.cget("text"))
        self.assertTrue(scr.total.winfo_ismapped())
        self.assertFalse(scr.steps.winfo_ismapped())              # math collapsed
        self.assertFalse(any("How baker's percentage works" in x for x in texts(scr)))
        scr.math_btn.invoke(); app.update()
        self.assertTrue(scr.steps.winfo_ismapped())
        self.assertIn("260 ÷ 375", scr.steps.cget("text"))
        scr.math_btn.invoke(); app.update()
        self.assertFalse(scr.steps.winfo_ismapped())
        scr.help_btn.invoke(); app.update()
        self.assertTrue(any("How baker's percentage works" in x for x in texts(scr.help_win)))
        scr.help_win.destroy()
        app.destroy()

    def test_ingredient_boxes_search_inventory_and_take_free_text(self):
        app, db, scr = self.open()
        box = scr.cells[0][0]
        self.assertEqual(sorted(box._all_labels), ["Bread flour", "Salt", "Water", "Yeast"])
        self.assertEqual(str(box.cget("state")), "normal")        # free text allowed
        scr.lines[0]["name"].set("My secret starter")
        scr.lines[0]["weight"].set("100"); app.update()
        self.assertEqual(scr.lines[0]["pct"].get(), "100")
        app.destroy()

    def test_portion_divider_is_straight_and_never_auto_changes(self):
        app, db, scr = self.open()
        self.fill(scr, [("Flour", 375), ("Water", 260), ("Sugar", 11), ("Yeast", 5),
                        ("Oil", 37), ("Salt", 7)])
        scr.count.set("12"); app.update()
        self.assertEqual(scr.each.cget("text"), "57.9 g")           # 695 / 12
        # scale the flour: the count is NOT touched; the baker retypes it
        scr.flour_w.set("750"); scr.work_weights(); app.update()
        self.assertEqual(scr.count.get(), "12")
        self.assertEqual(scr.each.cget("text"), "115.8 g")          # 1,390 / 12
        scr.count.set("24"); app.update()
        self.assertEqual(scr.each.cget("text"), "57.9 g")
        scr.count.set(""); app.update()
        self.assertEqual(scr.each.cget("text"), "")
        app.destroy()

    def test_preview_shows_formula_total_and_the_divider(self):
        app, db, scr = self.open()
        self.fill(scr, [("Flour", 375), ("Water", 260)])
        scr.recipe_name.set("Roll Dough")
        scr.count.set("10"); app.update()
        time.sleep(0.15); app.update()
        rows = [scr.prev.item(i, "values") for i in scr.prev.get_children()]
        self.assertEqual(rows[0][0], "Flour")
        self.assertEqual(rows[1][2], "69.33%")
        self.assertIn("dough 635 g", scr.prev_total.cget("text"))
        self.assertIn("10 × 63.5 g each", scr.prev_each.cget("text"))
        app.destroy()

    def test_export_button_is_top_right_and_blocks_with_a_box(self):
        app, db, scr = self.open()
        self.assertGreater(scr.export_btn.winfo_rootx(), 700)
        self.assertLess(scr.export_btn.winfo_rooty(), 80)
        self.fill(scr, [("Bread flour", 1000), ("Water", 650), ("Malt syrup", 20)])
        scr.recipe_name.set("Bread")
        with mock.patch("tkinter.messagebox.showerror") as err, \
                mock.patch("tkinter.messagebox.showinfo") as info:
            self.assertIsNone(scr.export())
        err.assert_called_once()
        self.assertIn("Malt syrup", err.call_args[0][1])
        info.assert_not_called()
        self.assertEqual(db.list_recipes(), [])
        app.destroy()

    def test_export_saves_into_house_made(self):
        app, db, scr = self.open()
        self.fill(scr, [("Bread flour", 1000), ("Water", 650), ("Salt", 20), ("Yeast", 10)])
        scr.recipe_name.set("Bread"); scr.count.set("2")
        with mock.patch("tkinter.messagebox.showerror") as err, \
                mock.patch("tkinter.messagebox.showinfo") as info:
            rid = scr.export()
        err.assert_not_called()
        info.assert_called_once()
        self.assertEqual(db.house_item_for_recipe(rid)["area"], rules.HOUSE_MADE)
        self.assertEqual(db.get_recipe(rid)["portions"], 2)
        app.destroy()

    def test_layout_fits_1024x768(self):
        app, db, scr = self.open("1024x768+0+0")
        # the preview pane is whole: at least as wide as it asked for, inside the window
        pf = scr.preview_frame
        self.assertGreaterEqual(pf.winfo_width(), pf.winfo_reqwidth())
        self.assertLessEqual(pf.winfo_rootx() + pf.winfo_width(), app.winfo_rootx() + app.winfo_width())
        self.assertGreaterEqual(scr.recipe_entry.winfo_width(), scr.recipe_entry.winfo_reqwidth())
        for w in (scr.export_btn, scr.help_btn, scr.flour_entry, scr.count_entry, scr.each,
                  scr.total, scr.math_btn, scr.prev, scr.cells[-1][1], scr.cells[-1][0]):
            self.assertTrue(fully_visible(app, w), w)
        app.destroy()


class Version(unittest.TestCase):
    def test_0_3_15(self):
        self.assertEqual(__version__, "0.3.15-beta")
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertLess(log.index("## 0.3.15-beta"), log.index("## 0.3.14-beta"))
        for name in ("README.md", "INSTALL.md"):
            text = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn("0.3.15-beta", text, name)
            self.assertNotIn("0.3.14-beta", text, name)

    @gui
    def test_window_title(self):
        app, db = make_app()
        try:
            self.assertIn("0.3.15-beta", app.title())
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
