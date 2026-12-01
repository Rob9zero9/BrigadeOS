# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.8-beta: right-click menus on every list (that close on click-off, focus loss or Esc),
no duplicate Add Step, buttons never cut short, ONE standard unit list, pack sizes that only
suggest, label net weight for any item (g or mL both cost), and the 0.3.7 carryovers."""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import costing, pdf, rules, ui_common, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import dialogs, make_app, texts  # noqa: E402
from test_032 import gui  # noqa: E402

STANDARD = ["g", "kg", "oz", "lb", "mL", "L", "fl oz", "qt", "gal", "each", "dozen", "can",
            "bottle", "case", "half case", "keg", "half keg", "bag", "box", "pack"]


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def combos(w):
    return [c for c in walk(w) if c.winfo_class() == "TCombobox"]


def item_dialog(app, area="Dry", item=None):
    from brigadeos.ui import ItemDialog
    ItemDialog(app, area, item, lambda: None)
    app.update()
    return dialogs(app)[-1]


def beer(db, **kw):
    d = dict(area="Bar", description="Lager", unit="bottle", price=5.0, purchase_weight=1,
             weight_unit="L", net_weight=1150, net_weight_unit="g")
    d.update(kw)
    return db.add_item(d)


def cost(db, item_id, amount, unit):
    return costing.line_cost(db, dict(item_id=item_id, amount=amount, unit=unit))


# ======================================================================
class StandardUnitList(unittest.TestCase):
    def test_the_one_list_in_the_order_asked_for(self):
        self.assertEqual(units.STANDARD_UNITS, STANDARD)
        self.assertEqual(units.PURCHASE_UNITS, STANDARD)
        self.assertEqual(units.ITEM_UNITS, STANDARD)
        for u in ("tsp", "tbsp", "cup", "pt"):              # recipe lines keep these
            self.assertIn(u, units.MASTER_UNITS)
            self.assertNotIn(u, STANDARD)
        for u in STANDARD:
            units.to_base(1, u, 12)

    def test_case_is_the_pack_count_and_half_case_is_half(self):
        self.assertEqual(units.convert(1, "case", "each", 24), 24)
        self.assertEqual(units.convert(1, "case", "each", 12), 12)     # never a fixed 24
        self.assertEqual(units.convert(1, "half case", "each", 24), 12)
        self.assertEqual(units.convert(2, "half case", "case"), 1)
        for u in ("bottle", "can", "bag", "box", "pack", "keg", "half keg"):
            self.assertEqual(units.convert(1, u, "each"), 1)
        self.assertEqual(units.convert(1, "dozen", "each"), 12)

    def test_old_names_read_as_the_new_ones(self):
        self.assertEqual(units.normalize("btl"), "bottle")
        self.assertEqual(units.normalize("ml"), "mL")
        db = Database(":memory:")
        i = db.add_item(dict(area="Bar", description="Wine", unit="btl", price=9,
                             vendor_case_amount=1, vendor_case_unit="cs", pack_count=12))
        it = db.get_item(i)
        self.assertEqual((it["unit"], it["vendor_case_unit"]), ("bottle", "case"))

    def test_buy_by_the_case(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Bar", description="Cola", unit="can", pack_count=24,
                             price=12, purchase_weight=1, weight_unit="case"))
        self.assertAlmostEqual(cost(db, i, 3, "can")["total"], 1.5)
        j = db.add_item(dict(area="Dry", description="Tomatoes", unit="can", pack_count=6,
                             price=30, purchase_weight=1, weight_unit="half case"))
        self.assertAlmostEqual(cost(db, j, 1, "can")["total"], 10.0)    # 30 / 3 cans


@gui
class StandardUnitBoxes(unittest.TestCase):
    def test_same_list_in_every_storage_area(self):
        app, db = make_app()
        try:
            for area in ("Dry", "Cold", "Freezer", "Bar", "Chemical"):
                dlg = item_dialog(app, area)
                std = [c for c in combos(dlg) if list(c.cget("values")) == STANDARD]
                # On Hand, Pack Size (0.3.9), Purchase, Vendor Sells By
                self.assertEqual(len(std), 4, area)
                dlg.v["unit"].set("lb")
                app.update()
                self.assertEqual(list(dlg.case_cb.cget("values")), STANDARD, area)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_label_net_weight_row_is_for_any_item(self):
        app, db = make_app()
        try:
            dlg = item_dialog(app, "Bar")
            t = " ".join(texts(dlg))
            self.assertIn("Label Net Weight", t)
            self.assertNotIn("Can Net Weight", t)
            self.assertIn("what the label says one weighs", t)
        finally:
            app.destroy()


# ======================================================================
class PackSizePresets(unittest.TestCase):
    def test_case_and_can_presets(self):
        # 0.3.9: the 0.3.8 sized presets became the plain standard list (case and can in it)
        labels = rules.PACK_SIZE_LABELS
        self.assertIn("case", labels)
        self.assertIn("can", labels)
        self.assertFalse(any(any(ch.isdigit() for ch in l) for l in labels))

    def test_case_size_comes_from_the_pack_count(self):
        f = rules.pack_size_amount
        self.assertEqual(f("Case of 750 mL bottles", "case", 12), (9000.0, "mL"))
        self.assertEqual(f("Case of 750 mL bottles", "case", 6), (4500.0, "mL"))
        self.assertEqual(f("Case of 12 fl oz cans", "case", 24), (288.0, "fl oz"))
        self.assertIsNone(f("Case of 12 fl oz cans", "case", None))   # no guessed 24
        self.assertEqual(f("750 mL bottle", "half case", 12), (4500.0, "mL"))
        self.assertEqual(f("1 L bottle", "bottle", None), (1.0, "L"))
        # 0.3.9: a typed size is read (for the math); the screen never fills from typing
        self.assertEqual(f("My own 3 L tub"), (3.0, "L"))


@gui
class PackSizeOnlySuggests(unittest.TestCase):
    def test_picking_suggests_and_nothing_is_locked(self):
        app, db = make_app()
        try:
            dlg = item_dialog(app, "Bar")
            purchase = [c for c in combos(dlg) if c.cget("textvariable") ==
                        str(dlg.v["weight_unit"])][0]
            dlg.v["pack_size"].set("1 L bottle")
            dlg.fill_from_pack_size()
            self.assertEqual((dlg.v["purchase_weight"].get(), dlg.v["weight_unit"].get()),
                             ("1", "L"))
            # the unit box is still the whole list, still open to any pick
            self.assertEqual(list(purchase.cget("values")), STANDARD)
            self.assertEqual(str(purchase.cget("state")), "readonly")
            for u in ("lb", "kg", "case", "mL", "gal", "bottle"):
                purchase.set(u)
                purchase.event_generate("<<ComboboxSelected>>")
                app.update()
                self.assertEqual(dlg.v["weight_unit"].get(), u)
            dlg.v["purchase_weight"].set("2")
            app.update()
            self.assertEqual(dlg.v["purchase_weight"].get(), "2")      # nothing snaps back
        finally:
            app.destroy()

    def test_case_preset_follows_the_pack_count_until_you_type_your_own(self):
        app, db = make_app()
        try:
            dlg = item_dialog(app, "Bar")
            dlg.v["pack_size"].set("Case of 750 mL bottles")
            dlg.fill_from_pack_size()
            self.assertEqual(dlg.v["unit"].get(), "case")
            self.assertIn("Pack Count", dlg.pack_hint.cget("text"))     # says to type it
            self.assertEqual(dlg.v["purchase_weight"].get(), "")
            dlg.v["pack_count"].set("12")
            app.update()
            self.assertEqual((dlg.v["purchase_weight"].get(), dlg.v["weight_unit"].get()),
                             ("9000", "mL"))
            dlg.v["pack_count"].set("6")
            app.update()
            self.assertEqual(dlg.v["purchase_weight"].get(), "4500")
            dlg.v["purchase_weight"].set("4.5")                          # your own number
            dlg.v["weight_unit"].set("L")
            dlg.v["pack_count"].set("8")
            app.update()
            self.assertEqual((dlg.v["purchase_weight"].get(), dlg.v["weight_unit"].get()),
                             ("4.5", "L"))
        finally:
            app.destroy()


# ======================================================================
class LabelNetWeight(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def test_beer_stocked_in_L_used_as_462_g(self):
        b = beer(self.db)
        c = cost(self.db, b, 462, "g")
        self.assertAlmostEqual(c["total"], 5.0 / 1150 * 462)            # $2.01
        self.assertAlmostEqual(cost(self.db, b, 1000, "mL")["total"], 5.0)
        self.assertAlmostEqual(cost(self.db, b, 1150, "g")["total"], 5.0)
        self.assertAlmostEqual(costing.grams_per_ml(self.db.get_item(b)), 1.15)

    def test_no_label_weight_means_no_guess_and_a_plain_message(self):
        b = beer(self.db, description="Stout", net_weight=None, net_weight_unit=None)
        self.assertIsNone(costing.grams_per_ml(self.db.get_item(b)))
        with self.assertRaises(costing.CostError) as e:
            cost(self.db, b, 462, "g")
        msg = str(e.exception)
        self.assertIn("Label Net Weight", msg)
        self.assertIn("Stout", msg)
        self.assertNotIn("Traceback", msg)
        self.assertAlmostEqual(cost(self.db, b, 500, "mL")["total"], 2.5)   # volume still ok

    def test_sauce_bought_by_weight_with_a_volume_pack_size(self):
        k = self.db.add_item(dict(area="Dry", description="Ketchup", unit="bottle", price=8,
                                  purchase_weight=1.13, weight_unit="kg",
                                  pack_size="1 L bottle"))
        self.assertAlmostEqual(cost(self.db, k, 100, "mL")["total"], 0.8)
        self.assertAlmostEqual(cost(self.db, k, 113, "g")["total"], 0.8)
        o = self.db.add_item(dict(area="Dry", description="Oyster sauce", unit="bottle",
                                  price=6, purchase_weight=0.51, weight_unit="kg"))
        with self.assertRaises(costing.CostError) as e:                # no volume typed
            cost(self.db, o, 15, "mL")
        self.assertIn("Pack Size", str(e.exception))
        self.db.update_item(o, dict(self.db.get_item(o), pack_size="400 mL bottle"))
        self.assertAlmostEqual(cost(self.db, o, 40, "mL")["total"], 0.6)  # 510 g in 400 mL

    def test_bbq_sauce_case_of_bottles(self):
        i = self.db.add_item(dict(area="Dry", description="BBQ sauce", unit="case",
                                  pack_count=6, price=36, pack_size="Case of 1 L bottles",
                                  purchase_weight=6, weight_unit="L",
                                  net_weight=1.25, net_weight_unit="kg"))
        # one bottle: $6, 1 L, 1,250 g
        self.assertAlmostEqual(cost(self.db, i, 1250, "g")["total"], 6.0)
        self.assertAlmostEqual(cost(self.db, i, 500, "mL")["total"], 3.0)

    def test_canned_drink_by_the_case_used_in_mL(self):
        i = self.db.add_item(dict(area="Bar", description="Tonic", unit="case",
                                  pack_count=24, price=12, pack_size="12 fl oz can"))
        self.assertAlmostEqual(cost(self.db, i, units.convert(12, "fl oz", "mL"), "mL")["total"],
                               0.5)

    def test_cans_still_cost_by_drained_weight(self):
        i = self.db.add_item(dict(area="Dry", description="Beans", unit="case", pack_count=6,
                                  price=45, net_weight=3, net_weight_unit="lb",
                                  drained_weight=2, drained_weight_unit="lb"))
        self.assertAlmostEqual(cost(self.db, i, 1, "lb")["total"], 3.75)

    def test_choices_scaling_and_yield_use_the_label(self):
        b = beer(self.db)
        item = self.db.get_item(b)
        ch = costing.line_unit_choices(self.db, item)
        for u in ("mL", "L", "g", "kg"):
            self.assertIn(u, ch)
        self.assertAlmostEqual(costing.convert_for_scale(462, "g", "mL", item), 462 / 1.15)
        r = self.db.add_recipe("Beer bread", portions=1)
        self.db.add_costed_line(r, b, 462, "g")
        self.db.add_costed_line(r, beer(self.db, description="Lager 2"), 100, "mL")
        amt, unit = costing.auto_yield(self.db, r, "g")
        self.assertAlmostEqual(amt, 462 + 115)
        self.assertIn("1.15 g per mL", costing.label_note(item))

    def test_label_weight_must_be_a_weight(self):
        with self.assertRaises(ValueError) as e:
            beer(self.db, net_weight=1, net_weight_unit="L")
        self.assertIn("Label net weight needs a weight", str(e.exception))


@gui
class LabelWeightOnScreen(unittest.TestCase):
    def test_recipe_line_in_g_costs_and_the_error_is_friendly(self):
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app()
        try:
            b = beer(db)
            s = beer(db, description="Stout", net_weight=None, net_weight_unit=None)
            r = db.add_recipe("Beer bread", portions=1)
            app.show(DishScreen, r, "cost")
            app.update()
            IngredientDialog(app.current, None)
            app.update()
            dlg = dialogs(app)[-1]
            dlg.item_var.set([l for l in dlg.labels if l.startswith("Lager")][0])
            dlg.on_item()
            dlg.amount.set("462")
            dlg.unit.set("g")
            dlg.update_preview()
            self.assertIn("$2.01", dlg.preview.cget("text"))
            self.assertIn("1.15 g per mL", dlg.weight_note.cget("text"))
            dlg.item_var.set([l for l in dlg.labels if l.startswith("Stout")][0])
            dlg.on_item()
            dlg.amount.set("462")
            dlg.unit.set("g")
            dlg.update_preview()
            self.assertIn("Label Net Weight", dlg.preview.cget("text"))
        finally:
            app.destroy()


# ======================================================================
class UnitNameUpgrade(unittest.TestCase):
    def test_btl_becomes_bottle_after_a_safety_copy(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "brigadeos.db")
        db = Database(path)
        i = db.add_item(dict(area="Bar", description="Wine", unit="bottle", price=9))
        r = db.add_recipe("Sangria", portions=4)
        db.add_costed_line(r, i, 1, "bottle")
        db.conn.close()
        con = sqlite3.connect(path)                      # make it look like a 0.3.7 file
        con.execute("UPDATE items SET unit='btl', vendor_case_unit='btl'")
        con.execute("UPDATE recipe_lines SET unit='btl'")
        con.execute("PRAGMA user_version = 9")
        con.commit()
        con.close()
        db = Database(path)
        self.assertEqual(db.get_item(i)["unit"], "bottle")
        self.assertEqual(db.list_lines(r)[0]["unit"], "bottle")
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                         SCHEMA_VERSION)
        snaps = os.listdir(os.path.join(d, "snapshots"))
        self.assertTrue(any(s.startswith("before-upgrade-") for s in snaps), snaps)
        old = sqlite3.connect(os.path.join(d, "snapshots", snaps[0]))
        self.assertEqual(old.execute("SELECT unit FROM items").fetchone()[0], "btl")
        old.close()

    def test_a_file_with_nothing_old_is_left_alone(self):
        d = tempfile.mkdtemp()
        db = Database(os.path.join(d, "brigadeos.db"))
        db.add_item(dict(area="Bar", description="Wine", unit="bottle", price=9))
        db.conn.close()
        Database(os.path.join(d, "brigadeos.db"))
        self.assertFalse(os.path.isdir(os.path.join(d, "snapshots")) and
                         any(s.startswith("before-upgrade-")
                             for s in os.listdir(os.path.join(d, "snapshots"))))


# ======================================================================
def _seed(db):
    i = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=1.5, par=5,
                         on_hand=1, vendor="Mill Co"))
    j = db.add_item(dict(area="Dry", description="Salt", unit="kg", price=1))
    r = db.add_recipe("Bread", portions=2)
    a = db.add_costed_line(r, i, 1, "kg")
    b = db.add_costed_line(r, j, 20, "g")
    for t in ("Mix", "Knead", "Bake"):
        db.add_step(r, t)
    return i, j, r, a, b


@gui
class RightClickEverywhere(unittest.TestCase):
    def test_every_list_has_a_right_click_menu(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        from brigadeos.ui_yields import YieldsScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            screens = [(InventoryScreen, ()), (RecipeListScreen, ("cost",)),
                       (RecipeListScreen, ("recipe",)), (DishScreen, (r, "cost")),
                       (DishScreen, (r, "recipe")), (CountScreen, ()), (OrderScreen, ()),
                       (YieldsScreen, ())]
            for cls, args in screens:
                app.show(cls, *args)
                app.update()
                trees = [t for t in walk(app.current) if t.winfo_class() == "Treeview"]
                self.assertTrue(trees, cls.__name__)
                for t in trees:
                    self.assertTrue(hasattr(t, "_menu_entries"), (cls.__name__, str(t)))
                    self.assertTrue(t.bind("<Button-3>"), cls.__name__)
        finally:
            app.destroy()

    def labels(self, entries):
        return [e[0] for e in entries if e]

    def test_ingredient_and_method_menus_have_order_choices(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            for view in ("recipe", "cost"):
                app.show(DishScreen, r, view)
                app.update()
                scr = app.current
                got = self.labels(scr.line_menu_entries(str(a)))
                for want in ("Edit", "Delete", "Insert Above", "Insert Below", "Move Up",
                             "Move Down"):
                    self.assertIn(want, got, view)
                first = scr.line_menu_entries(str(a))
                self.assertFalse([e for e in first if e and e[0] == "Move Up"][0][2])
            app.show(DishScreen, r, "recipe")
            app.update()
            got = self.labels(app.current.step_menu_entries(app.current.steps.get_children()[1]))
            for want in ("Edit", "Delete", "Insert Step Above", "Insert Step Below", "Move Up",
                         "Move Down"):
                self.assertIn(want, got)
        finally:
            app.destroy()

    def test_inventory_menu_edit_and_delete_with_confirm(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            j = db.add_item(dict(area="Dry", description="Sugar", unit="kg"))   # not used
            app.show(InventoryScreen)
            app.update()
            scr = app.current
            tree = scr.trees["Dry"]
            tree.selection_set(str(j))
            entries = dict((e[0], e[1]) for e in tree._menu_entries(str(j)) if e)
            self.assertEqual(list(entries)[:2], ["Edit", "Delete"])
            ui_common.CONFIRM_ANSWER = False
            entries["Delete"]()
            self.assertIsNotNone(db.get_item(j))                      # said No: kept
            ui_common.CONFIRM_ANSWER = True
            ui_common.CONFIRM_LOG.clear()
            entries["Delete"]()
            self.assertEqual(ui_common.CONFIRM_LOG[0][0], "Delete item")
            self.assertIsNone(db.get_item(j))
            tree.selection_set(str(i))
            entries = dict((e[0], e[1]) for e in tree._menu_entries(str(i)) if e)
            entries["Edit"]()
            app.update()
            self.assertEqual(dialogs(app)[-1].title(), "Edit Item")
        finally:
            ui_common.CONFIRM_ANSWER = True
            app.destroy()

    def test_insert_above_puts_the_new_line_there(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            app.show(DishScreen, r, "recipe")
            app.update()
            scr = app.current
            scr.lines.selection_set(str(b))
            dlg = scr.insert_line("above")
            app.update()
            dlg.item_var.set([l for l in dlg.labels if l.startswith("Flour")][0])
            dlg.on_item()
            dlg.amount.set("250")
            dlg.unit.set("g")
            dlg.save()
            app.update()
            ids = [ln["id"] for ln in db.list_lines(r)]
            self.assertEqual(len(ids), 3)
            self.assertEqual(ids[0], a)
            self.assertEqual(ids[2], b)                       # new line sits above Salt
        finally:
            app.destroy()

    def test_menu_closes_on_esc_and_on_focus_loss(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            app.show(DishScreen, r, "recipe")
            app.update()
            scr = app.current
            closed = []
            menu = ui_common.build_menu(scr, [("Edit", lambda: None)])
            orig = ui_common.close_menu
            try:
                ui_common.close_menu = lambda m: closed.append(m)
                from unittest import mock
                with mock.patch.object(type(menu), "tk_popup"):
                    ui_common.popup_menu(menu, 10, 10)
                    self.assertTrue(menu.bind("<Escape>"))       # Esc closes it
                    self.assertTrue(menu.bind("<FocusOut>"))     # so does losing focus
                    menu.event_generate("<FocusOut>")
                    for _ in range(20):
                        app.update()
                        time.sleep(0.01)
                    self.assertEqual(closed, [menu])
            finally:
                ui_common.close_menu = orig
        finally:
            app.destroy()


@gui
@unittest.skipUnless(shutil.which("xdotool"), "needs xdotool")
class RealRightClick(unittest.TestCase):
    """With the real mouse: the menu opens, a click elsewhere or Esc closes it, nothing is
    left holding the mouse (0.3.7: the Method menu stayed open until a choice was made)."""
    def pump(self, app, n=25):
        for _ in range(n):
            app.update()
            time.sleep(0.02)

    def xdo(self, *a):
        subprocess.run(["xdotool", *map(str, a)], check=True)

    def check_closes(self, app, tree, iid):
        app.lift()
        app.focus_force()
        self.pump(app)
        x0, y0, w, h = tree.bbox(iid)
        x, y = tree.winfo_rootx() + x0 + 30, tree.winfo_rooty() + y0 + h // 2
        for how in ("click-off", "esc"):
            self.xdo("mousemove", x, y)
            self.pump(app, 5)
            self.xdo("click", 3)
            self.pump(app)
            menu = tree._popup
            self.assertTrue(menu.winfo_ismapped(), how)
            if how == "click-off":
                self.xdo("mousemove", x + 250, y - 60 if y > 200 else y + 250)
                self.pump(app, 5)
                self.xdo("click", 1)
            else:
                self.xdo("key", "Escape")
            self.pump(app)
            self.assertFalse(menu.winfo_ismapped(), how)
            self.assertIsNone(app.grab_current(), how)

    def test_method_and_inventory_menus_close(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            app.show(DishScreen, r, "recipe")
            app.update()
            self.check_closes(app, app.current.steps, app.current.steps.get_children()[1])
            self.check_closes(app, app.current.lines, str(a))
            app.show(InventoryScreen)
            app.update()
            self.check_closes(app, app.current.trees["Dry"], str(i))
        finally:
            app.destroy()


# ======================================================================
@gui
class RecipePageButtons(unittest.TestCase):
    def test_only_the_bottom_add_step(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            app.show(DishScreen, r, "recipe")
            app.update()
            btns = [w.cget("text") for w in walk(app.current) if w.winfo_class() == "TButton"]
            self.assertNotIn("+ Add Step", btns)
            self.assertEqual(btns.count("Add Step"), 1)
            self.assertFalse(hasattr(app.current, "add_step_top"))
        finally:
            app.destroy()

    def test_no_button_is_cut_short_even_in_a_wide_font(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos import ui
        from brigadeos.ui_recipes import DishScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_settings import SettingsScreen
        from brigadeos.ui_bakers import BakersScreen
        fonts = [None]
        old_pick = ui.pick_font
        try:
            import tkinter
            root = tkinter.Tk()
            if "DejaVu Sans" in tkfont.families(root):
                fonts.append("DejaVu Sans")          # what a Linux Mint desktop has
            root.destroy()
        except Exception:
            pass
        for font in fonts:
            if font:
                ui.pick_font = lambda root, f=font: f
            app, db = make_app()
            try:
                i, j, r, a, b = _seed(db)
                st = ttk.Style()
                for cls, args in ((DishScreen, (r, "recipe")), (DishScreen, (r, "cost")),
                                  (ui.InventoryScreen, ()), (CountScreen, ()),
                                  (OrderScreen, ()), (SettingsScreen, ()), (BakersScreen, ())):
                    app.show(cls, *args)
                    app.update()
                    for w in walk(app.current):
                        if w.winfo_class() != "TButton" or not w.winfo_ismapped():
                            continue
                        spec = st.lookup(w.cget("style") or "TButton", "font") or "TkDefaultFont"
                        try:
                            f = tkfont.nametofont(spec)
                        except Exception:
                            f = tkfont.Font(font=spec)
                        width = int(str(w.cget("width") or 0) or 0)
                        need = f.measure(w.cget("text"))
                        if width > 0:
                            self.assertGreaterEqual(width * f.measure("0"), need,
                                                    (font, w.cget("text")))
                        # never squeezed below what it asked for (the 0.3.8 "Scale.." cut)
                        self.assertGreaterEqual(w.winfo_width(), w.winfo_reqwidth(),
                                                (font, w.cget("text")))
            finally:
                app.destroy()
                ui.pick_font = old_pick


    def test_menus_and_messages_are_easy_to_read(self):
        from brigadeos import ui_common
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app()
        try:
            i, j, r, a, b = _seed(db)
            m = ui_common.build_menu(app, [("Edit", lambda: None)])
            self.assertIn(app.family, str(m.cget("font")))      # the app font, not tiny
            m.destroy()
            d = ItemDialog(app, "Bar", None, lambda *x: None)
            app.update()
            box = d.pack_cb                    # 0.3.9: the 20-unit standard list
            self.assertEqual(int(box.cget("height")), len(box.cget("values")))
            self.assertLessEqual(len(box.cget("values")), 20)   # never runs off the screen
            d.destroy()
            app.show(DishScreen, r, "recipe")
            app.update()
            g = IngredientDialog(app.current, None)
            self.assertGreater(int(g.preview.cget("wraplength")), 0)   # long message wraps
            g.destroy()
        finally:
            app.destroy()


# ======================================================================
@gui
class Carryovers(unittest.TestCase):
    def test_bakers_typo_clears_the_old_percent(self):
        from brigadeos.ui_bakers import BakersScreen
        app, db = make_app()
        try:
            app.show(BakersScreen)
            app.update()
            scr = app.current
            for ln, (n, w) in zip(scr.lines, (("Flour", 600), ("Beer", 462), ("Salt", 12),
                                              ("Yeast", 4))):
                ln["name"].set(n)
                ln["weight"].set(str(w))
            app.update()
            self.assertEqual(scr.lines[1]["pct"].get(), "77")
            scr.lines[2]["weight"].set("1o")
            app.update()
            self.assertIn("must be a number", scr.error.cget("text"))
            self.assertEqual([ln["pct"].get() for ln in scr.lines[:4]], ["", "", "", ""])
            scr.lines[2]["weight"].set("12")                     # fixed: back again
            app.update()
            self.assertEqual([ln["pct"].get() for ln in scr.lines[:4]],
                             ["100", "77", "2", "0.67"])
        finally:
            app.destroy()

    def test_inventory_sds_column_is_link_or_blank(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            a = db.add_item(dict(area="Chemical", description="Bleach", unit="bottle",
                                 sds="https://example.com/bleach.pdf"))
            b = db.add_item(dict(area="Chemical", description="Quat", unit="each",
                                 sds="sds/quat.pdf"))
            c = db.add_item(dict(area="Chemical", description="Degreaser", unit="each"))
            app.show(InventoryScreen)
            app.update()
            t = app.current.trees["Chemical"]
            col = list(t["columns"]).index("sds")
            got = {iid: t.item(iid, "values")[col] for iid in t.get_children()}
            self.assertEqual(got[str(a)], "Link")
            self.assertEqual(got[str(b)], "")
            self.assertEqual(got[str(c)], "")
        finally:
            app.destroy()


class ClickableSDSLinks(unittest.TestCase):
    def test_pdf_link_is_clickable(self):
        db = Database(":memory:")
        db.add_item(dict(area="Chemical", description="Bleach", unit="bottle",
                         sds="https://example.com/bleach.pdf"))
        db.add_item(dict(area="Chemical", description="Quat", unit="each",
                         sds="www.example.com/quat.pdf"))
        db.add_item(dict(area="Chemical", description="Oven cleaner", unit="each"))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.pdf")
            pdf.sds_list_pdf(db, path)
            data = open(path, "rb").read()
        self.assertIn(b"/Subtype /Link", data)
        self.assertIn(b"/URI (https://example.com/bleach.pdf)", data)
        self.assertIn(b"/URI (https://www.example.com/quat.pdf)", data)
        self.assertEqual(data.count(b"/Subtype /Link"), 2)        # none for a missing link
        self.assertIn(b"/Annots", data)


class Version(unittest.TestCase):
    def test_version_schema_changelog_and_credit(self):
        from pathlib import Path
        from brigadeos import __version__
        from brigadeos.db import SCHEMA_VERSION
        root = Path(__file__).resolve().parents[1]
        self.assertTrue(__version__.startswith("0.3."))       # 0.3.9 has its own check
        self.assertGreaterEqual(SCHEMA_VERSION, 10)
        self.assertIn("0.3.8-beta", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
        src = (root / "brigadeos" / "ui_settings.py").read_text(encoding="utf-8")
        self.assertIn("Cooked up by Robert & Grok Bot", src)


if __name__ == "__main__":
    unittest.main()
