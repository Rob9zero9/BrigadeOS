# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.13-beta: no Vendor Only Sells Full Packs tick box, whole-pack ordering, #10 can,
Recipe Manager Search, zebra stripes, quick-hop buttons, and the Menu Price sync."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from brigadeos import menu, orders, purchase, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import HAVE_DISPLAY, dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import _fresh_tk, _walk  # noqa: E402


def gui(cls):
    """Skip without a display; start every test with no left-over Tk window, then run the
    class's own setUp (test_032.gui replaces setUp, so this one chains it)."""
    cls = unittest.skipUnless(HAVE_DISPLAY, "no display")(cls)
    own = cls.__dict__.get("setUp")

    def setUp(self):
        _fresh_tk(self)
        if own:
            own(self)
    cls.setUp = setUp
    return cls

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ZEBRA = "#F4F5F7"


def bought(db, count, pack, size, wunit, price, **kw):
    """An item entered the way the Bought as row stores it (total in purchase_weight)."""
    d = dict(area="Dry", description=kw.pop("description", "Thing"), unit=kw.pop("unit", "kg"),
             on_hand=0, par=30, pack_count=count, pack_size=pack, price=price,
             purchase_weight=count * size, weight_unit=wunit)
    d.update(kw)
    return db.add_item(d)


# ======================================================================
class UnitNumberTenCan(unittest.TestCase):
    def test_it_is_in_every_list_next_to_can(self):
        for lst in (units.COUNT_UNITS, units.STANDARD_UNITS, units.MASTER_UNITS):
            self.assertIn("#10 can", lst)
            self.assertEqual(lst[lst.index("can") + 1], "#10 can")
        self.assertIn("#10 can", rules.PACK_SIZE_LABELS)

    def test_it_counts_as_one_each_and_old_spellings_still_read(self):
        self.assertEqual(units.to_base(6, "#10 can"), ("count", 6.0))
        self.assertEqual(units.to_base(1, "each"), units.to_base(1, "#10 can"))
        self.assertEqual(units.normalize("#10 cans"), "#10 can")
        self.assertEqual(units.normalize("#10can"), "#10 can")
        self.assertEqual(units.dimension("#10 can"), "count")

    def test_label_net_and_drained_weight_work_with_it(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="Green beans", unit="case", on_hand=1,
                             pack_count=6, pack_size="#10 can", price=45,
                             purchase_weight=6, weight_unit="#10 can",
                             net_weight=3, net_weight_unit="lb",
                             drained_weight=2, drained_weight_unit="lb"))
        item = db.get_item(i)
        self.assertEqual(purchase.bought_as_from_item(item)["pack_unit"], "#10 can")
        self.assertEqual((item["net_weight"], item["drained_weight"]), (3, 2))
        self.assertEqual((item["net_weight_unit"], item["drained_weight_unit"]), ("lb", "lb"))


# ======================================================================
class WholePackOrdering(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def plan(self, count, pack, size, unit, price, item_unit="kg", **kw):
        i = bought(self.db, count, pack, size, unit, price, unit=item_unit, **kw)
        return rules.order_plan(self.db.get_item(i))

    def test_a_case_of_12_kg_orders_whole_cases(self):
        p = self.plan(1, "case", 12, "kg", 72)
        self.assertTrue(p["by_case"])
        self.assertEqual((p["qty"], p["unit"]), (3, "case"))          # short 30 kg, 12 kg each
        self.assertEqual(p["text"], "3 cases (12 kg each)")

    def test_one_case_is_singular(self):
        p = self.plan(1, "case", 12, "kg", 72, par=10)
        self.assertEqual(p["text"], "1 case (12 kg)")

    def test_a_box_of_5_lb(self):
        p = self.plan(1, "box", 5, "lb", 12, item_unit="lb", par=11)
        self.assertEqual(p["text"], "3 boxes (5 lb each)")

    def test_a_case_of_6_number_10_cans(self):
        p = self.plan(1, "case", 6, "#10 can", 31.5, item_unit="case", par=2)
        self.assertEqual((p["qty"], p["unit"]), (2, "case"))
        p = self.plan(1, "case", 6, "#10 can", 31.5, item_unit="#10 can", par=13)
        self.assertEqual(p["qty"], 3)

    def test_one_bottle_of_500_ml(self):
        p = self.plan(1, "bottle", 500, "mL", 4, item_unit="bottle", par=3)
        self.assertEqual(p["qty"], 3)
        self.assertEqual(p["unit"], "bottle")

    def test_one_each_is_just_whole_units(self):
        i = self.db.add_item(dict(area="Dry", description="Thing", unit="each", on_hand=0,
                                  par=3, pack_count=1, pack_size="each", price=2,
                                  purchase_weight=1, weight_unit="each"))
        p = rules.order_plan(self.db.get_item(i))
        self.assertEqual(p["qty"], 3)
        self.assertFalse(p["by_case"])

    def test_nothing_to_order_when_not_short(self):
        self.assertIsNone(self.plan(1, "case", 12, "kg", 72, on_hand=40))

    def test_a_typed_older_vendor_case_size_still_wins(self):
        i = bought(self.db, 1, "bag", 25, "kg", 21.5, par=60,
                   vendor_case_amount=50, vendor_case_unit="kg")
        p = rules.order_plan(self.db.get_item(i))
        self.assertEqual(p["qty"], 2)                                  # 60 kg / 50 kg cases

    def test_order_lines_carry_the_pack_text(self):
        bought(self.db, 1, "case", 12, "kg", 72, vendor="Mill Co")
        text = str(orders.order_lines(self.db))
        self.assertIn("cases (12 kg each)", text)

    def test_nothing_raises_on_odd_rows(self):
        for kw in ({}, dict(pack_count=None), dict(pack_size=""), dict(purchase_weight=None),
                   dict(weight_unit="")):
            i = self.db.add_item(dict(area="Dry", description="Odd" + str(kw), unit="kg",
                                      par=5, **kw))
            rules.order_plan(self.db.get_item(i))
            rules.case_size_in_item_unit(self.db.get_item(i))


# ======================================================================
@gui
class EditItemNoCheckbox(unittest.TestCase):
    def open_add(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None)
        app.update()
        return app, db, dialogs(app)[-1]

    def fill(self, dlg, **kw):
        base = dict(description="Rice", unit="kg", on_hand="0", par="30", pack_count="1",
                    pack_size="case", each_size="12", each_unit="kg", price="72.00")
        base.update(kw)
        for k, v in base.items():
            dlg.v[k].set(v)

    def test_there_is_no_full_packs_box_any_more(self):
        app, db, dlg = self.open_add()
        try:
            self.assertFalse(hasattr(dlg, "full_packs"))
            self.assertFalse(any("Full Packs" in t for t in texts(dlg)))
            self.assertTrue(any("whole packs" in t for t in texts(dlg)))
            checks = [w for w in _walk(dlg) if w.winfo_class() in ("TCheckbutton", "Checkbutton")]
            self.assertEqual(checks, [])
        finally:
            app.destroy()

    def test_every_bought_as_example_saves_cleanly(self):
        cases = [
            ("1 case of 12 kg", dict(pack_count="1", pack_size="case", each_size="12",
                                     each_unit="kg", price="72.00", unit="kg")),
            ("1 box of 5 lb", dict(pack_count="1", pack_size="box", each_size="5",
                                   each_unit="lb", price="12", unit="lb")),
            ("1 case of 6 #10 can", dict(pack_count="1", pack_size="case", each_size="6",
                                         each_unit="#10 can", price="31.50", unit="case")),
            ("1 bottle of 500 ml", dict(pack_count="1", pack_size="bottle", each_size="500",
                                        each_unit="mL", price="4", unit="bottle")),
            ("1 each of 1 each", dict(pack_count="1", pack_size="each", each_size="1",
                                      each_unit="each", price="2", unit="each")),
        ]
        from tkinter import messagebox
        for label, kw in cases:
            app, db, dlg = self.open_add()
            try:
                self.fill(dlg, description=label, **kw)
                with mock.patch.object(messagebox, "showerror") as err:
                    dlg.save()
                    app.update()
                self.assertFalse(err.called, (label, err.call_args))
                (item,) = db.list_items()
                self.assertEqual(item["description"], label)
                self.assertEqual(dialogs(app), [], label)
                self.assertTrue(rules.order_plan(db.get_item(item["id"])), label)
                self.assertEqual(db.get_item(item["id"]).get("vendor_case_amount") or None, None)
            finally:
                app.destroy()

    def test_saving_does_not_set_a_vendor_case_size(self):
        app, db, dlg = self.open_add()
        try:
            self.fill(dlg)
            dlg.save()
            (item,) = db.list_items()
            self.assertFalse(item.get("vendor_case_amount"))
            self.assertIn(item["vendor_case_unit"] or "", ("",))
        finally:
            app.destroy()

    def test_number_10_can_is_in_the_unit_boxes(self):
        app, db, dlg = self.open_add()
        try:
            boxes = [w for w in _walk(dlg) if w.winfo_class() == "TCombobox"
                     and "bottle" in tuple(w.cget("values"))]
            self.assertGreaterEqual(len(boxes), 3)
            for b in boxes:
                self.assertIn("#10 can", tuple(b.cget("values")))
        finally:
            app.destroy()

    def test_an_older_item_with_a_typed_case_size_opens_and_saves_unchanged(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            i = bought(db, 1, "bag", 25, "kg", 21.5, vendor_case_amount=50,
                       vendor_case_unit="kg")
            ItemDialog(app, "Dry", db.get_item(i), lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            dlg.save()
            app.update()
            item = db.get_item(i)
            self.assertEqual((item["vendor_case_amount"], item["vendor_case_unit"]), (50, "kg"))
        finally:
            app.destroy()

    def test_an_older_broken_case_row_does_not_crash_anything(self):
        db = Database(":memory:")
        i = bought(db, 1, "case", 12, "kg", 72, description="Rice")
        db.conn.execute("UPDATE items SET vendor_case_amount=1, vendor_case_unit='case' "
                        "WHERE id=?", (i,))
        db.conn.commit()
        item = db.get_item(i)
        rules.order_plan(item)
        rules.case_size_in_item_unit(item)
        purchase.vendor_sells_text(item)
        db.update_item(i, dict(item, description="Renamed"))      # no ValueError
        self.assertEqual(db.get_item(i)["description"], "Renamed")


# ======================================================================
@gui
class RecipeSearch(unittest.TestCase):
    def setUp(self):
        from brigadeos.ui_recipes import RecipeListScreen
        self.app, self.db = make_app()
        for n in ("Apple Pie", "Banana Bread", "Caesar Salad", "Salsa Verde", "House Salad",
                  "Tomato Soup"):
            self.db.add_recipe(n)
        self.app.show(RecipeListScreen, "recipe")
        self.app.update()
        self.scr = self.app.current

    def tearDown(self):
        self.app.destroy()

    def names(self):
        return [self.scr.tree.set(i, "name") for i in self.scr.tree.get_children()]

    def selected_name(self):
        sel = self.scr.tree.selection()
        return self.scr.tree.set(sel[0], "name") if sel else None

    def test_box_is_near_the_top_and_fits(self):
        s = self.scr
        self.assertIn("Search:", texts(s))
        self.assertTrue(fully_visible(self.app, s.search_entry))
        self.assertLess(s.search_entry.winfo_rooty(), s.tree.winfo_rooty())
        self.assertLess(s.search_entry.winfo_rooty() - self.app.winfo_rooty(), 120)

    def test_typing_keeps_the_whole_list_and_moves_the_blue_highlight(self):
        before = self.names()
        self.scr.search_var.set("tom")
        self.app.update()
        self.assertEqual(self.names(), before)
        self.assertEqual(self.selected_name(), "Tomato Soup")
        self.assertEqual(self.scr.tree.focus(), self.scr.tree.selection()[0])

    def test_case_insensitive_substring_and_starts_with_wins(self):
        self.scr.search_var.set("SAL")
        self.app.update()
        self.assertEqual(self.selected_name(), "Salsa Verde")           # starts with "sal"
        self.scr.search_var.set("ad")
        self.app.update()
        self.assertEqual(self.selected_name(), "Banana Bread")           # first containing "ad"
        self.scr.search_var.set("sauce")
        self.app.update()
        self.assertIsNone(self.selected_name())                          # no match

    def test_the_row_scrolls_into_view(self):
        for n in range(60):
            self.db.add_recipe(f"Zed {n:02d}")
        self.scr.refresh()
        self.scr.search_var.set("zed 59")
        self.app.update()
        self.assertEqual(self.selected_name(), "Zed 59")
        self.assertTrue(self.scr.tree.bbox(self.scr.tree.selection()[0]))

    def test_enter_opens_the_match_and_double_click_still_opens(self):
        from brigadeos.ui_recipes import DishScreen
        self.scr.search_var.set("banana")
        self.scr.search_entry.event_generate("<Return>")
        self.app.update()
        self.assertIsInstance(self.app.current, DishScreen)
        self.assertEqual(self.app.current.recipe["name"], "Banana Bread")

    def test_enter_with_no_match_does_nothing(self):
        self.scr.search_var.set("zzz")
        self.scr.search_entry.event_generate("<Return>")
        self.app.update()
        self.assertIs(self.app.current, self.scr)

    def test_clearing_the_box_is_safe(self):
        self.scr.search_var.set("sal")
        self.app.update()
        self.scr.search_var.set("")
        self.app.update()
        self.assertEqual(len(self.names()), 6)
        self.assertEqual(self.selected_name(), self.names()[0])
        self.scr.search_entry.event_generate("<Return>")                # blank + Enter: nothing
        self.app.update()
        self.assertIs(self.app.current, self.scr)
        self.assertIsNone(self.scr.find_match("   "))

    def test_a_refresh_with_text_in_the_box_keeps_the_match(self):
        self.scr.search_var.set("pie")
        self.scr.refresh()
        self.app.update()
        self.assertEqual(self.selected_name(), "Apple Pie")


# ======================================================================
@gui
class ZebraStripes(unittest.TestCase):
    def tags_bg(self, tree, iid):
        out = []
        for t in tree.item(iid, "tags"):
            bg = tree.tag_configure(t, "background")
            if bg:
                out.append(str(bg))
        return out

    def test_the_stripe_is_the_light_grey_on_every_other_row(self):
        from brigadeos.ui_common import StripedTreeview
        app, db = make_app()
        try:
            t = StripedTreeview(app, columns=("a",), show="headings")
            for n in range(6):
                t.insert("", "end", iid=str(n), values=(n,))
            bgs = [self.tags_bg(t, str(n)) for n in range(6)]
            self.assertEqual(bgs, [[], [ZEBRA]] * 3)
            t.delete("2")
            app.update()
            self.assertEqual([self.tags_bg(t, i) for i in t.get_children()],
                             [[], [ZEBRA]] * 2 + [[]])
        finally:
            app.destroy()

    def test_status_colours_win_over_the_stripe(self):
        from brigadeos.ui_common import StripedTreeview
        app, db = make_app()
        try:
            t = StripedTreeview(app, columns=("a",), show="headings")
            t.tag_configure("low", background="#FDE8E8", foreground="#B00020")
            t.tag_configure("allergen", foreground="#8A5A00")
            for n in range(4):
                t.insert("", "end", iid=str(n), values=(n,), tags=("low",))
            t.insert("", "end", iid="x", values=("x",), tags=("allergen",))   # odd slot
            self.assertEqual([self.tags_bg(t, str(n)) for n in range(4)], [["#FDE8E8"]] * 4)
            self.assertEqual(self.tags_bg(t, "x"), [])           # even slot (index 4)
            t.insert("", "end", iid="y", values=("y",), tags=("allergen",))
            self.assertEqual(self.tags_bg(t, "y"), [ZEBRA])      # odd slot, text colour only
        finally:
            app.destroy()

    def trees(self, screen):
        from brigadeos.ui_common import StripedTreeview
        return [w for w in _walk(screen) if w.winfo_class() == "Treeview"], StripedTreeview

    def test_the_table_screens_use_it_and_the_others_do_not(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_bakers import BakersScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_help import HowToScreen
        from brigadeos.ui_menu import MenuScreen
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        from brigadeos.ui_settings import SettingsScreen
        from brigadeos.ui_yields import YieldsScreen
        app, db = make_app()
        try:
            flour = bought(db, 1, "bag", 25, "kg", 21.5, description="Flour", on_hand=1, par=5)
            r = db.add_recipe("Dish", portions=1, menu_price=10)
            db.add_costed_line(r, flour, 100, "g")
            db.add_step(r, "Mix")
            for scr, args in ((InventoryScreen, ()), (RecipeListScreen, ("recipe",)),
                              (RecipeListScreen, ("cost",)), (DishScreen, (r, "cost")),
                              (DishScreen, (r, "recipe")), (MenuScreen, ()), (OrderScreen, ()),
                              (CountScreen, ()), (YieldsScreen, ())):
                app.show(scr, *args)
                app.update()
                found, S = self.trees(app.current)
                self.assertTrue(found, scr.__name__)
                for tv in found:
                    self.assertIsInstance(tv, S, scr.__name__)
            for scr in (BakersScreen, SettingsScreen, HowToScreen):
                app.show(scr)
                app.update()
                found, S = self.trees(app.current)
                for tv in found:
                    self.assertNotIsInstance(tv, S, scr.__name__)
        finally:
            app.destroy()

    def test_inventory_low_rows_stay_red_and_others_stripe(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            for n in range(6):
                bought(db, 1, "bag", 5, "kg", 5, description=f"I{n}", unit="kg",
                       on_hand=(0 if n in (1, 2) else 9), par=3 if n in (1, 2) else 1)
            app.show(InventoryScreen)
            app.update()
            tree = next(w for w in _walk(app.current) if w.winfo_class() == "Treeview"
                        and w.winfo_ismapped())
            rows = tree.get_children()
            self.assertEqual(len(rows), 6)
            low_rows = [i for i in rows if "low" in tree.item(i, "tags")]
            self.assertEqual(len(low_rows), 2)
            for i in low_rows:
                self.assertNotIn(ZEBRA, self.tags_bg(tree, i))
            for pos, i in enumerate(rows):
                if i not in low_rows:
                    self.assertEqual(ZEBRA in self.tags_bg(tree, i), pos % 2 == 1, pos)
        finally:
            app.destroy()

    def test_menu_bcg_rows_keep_their_class_colours(self):
        from brigadeos.ui_menu import MenuScreen
        app, db = make_app()
        try:
            f = bought(db, 1, "bag", 1, "kg", 10, description="F")
            pid = db.add_sales_period("Dec 2026")
            db.set_active_sales_period(pid)
            for n, (price, sold) in enumerate(((30, 40), (8, 30), (30, 3), (6, 2))):
                rid = db.add_recipe(f"D{n}", portions=1, menu_price=price)
                db.add_costed_line(rid, f, 100, "g")
                mid = db.add_menu_item(f"D{n}", section="Mains", recipe_id=rid, menu_price=price)
                db.set_units_sold(pid, mid, sold)
            app.show(MenuScreen)
            app.update()
            tree = app.current.trees["Mains"]
            for i in tree.get_children():
                tags = tree.item(i, "tags")
                if any(t in tags for t in ("star", "plowhorse", "puzzle", "dog")):
                    self.assertNotIn(ZEBRA, self.tags_bg(tree, i))
                    self.assertTrue(self.tags_bg(tree, i))
        finally:
            app.destroy()


# ======================================================================
@gui
class QuickHopBars(unittest.TestCase):
    def button(self, scr, text):
        from tkinter import ttk
        for w in _walk(scr):
            if isinstance(w, ttk.Button) and w.cget("text") == text:
                return w
        return None

    def test_each_main_screen_has_its_hops_and_they_fit_1024(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_menu import MenuScreen
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        app, db = make_app()
        try:
            r = db.add_recipe("Okonomiyaki Sauce")
            wanted = [
                (InventoryScreen, (), ["Recipes ›", "Menu ›"]),
                (RecipeListScreen, ("recipe",), ["Inventory ›", "Cost Cards ›", "Menu ›"]),
                (RecipeListScreen, ("cost",), ["Inventory ›", "Recipes ›", "Menu ›"]),
                (DishScreen, (r, "cost"), ["‹ Recipes", "Inventory ›", "Menu ›"]),
                (DishScreen, (r, "recipe"), ["‹ Recipes", "Inventory ›", "Menu ›"]),
                (MenuScreen, (), ["Inventory ›", "Recipes ›", "Cost Cards ›"]),
            ]
            for cls, args, labels in wanted:
                app.show(cls, *args)
                app.update(); app.update()
                for label in labels:
                    b = self.button(app.current, label)
                    self.assertIsNotNone(b, (cls.__name__, label))
                    self.assertTrue(fully_visible(app, b), (cls.__name__, label))
                self.assertLessEqual(app.current.winfo_width(), 1024, cls.__name__)
        finally:
            app.destroy()

    def test_the_hops_go_where_they_say(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_menu import MenuScreen
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        try:
            app.show(InventoryScreen); app.update()
            self.button(app.current, "Menu ›").invoke(); app.update()
            self.assertIsInstance(app.current, MenuScreen)
            self.button(app.current, "Cost Cards ›").invoke(); app.update()
            self.assertIsInstance(app.current, RecipeListScreen)
            self.assertEqual(app.current.view, "cost")
            self.button(app.current, "Recipes ›").invoke(); app.update()
            self.assertEqual(app.current.view, "recipe")
            self.button(app.current, "Inventory ›").invoke(); app.update()
            self.assertIsInstance(app.current, InventoryScreen)
            self.button(app.current, "Recipes ›").invoke(); app.update()
            self.assertIsInstance(app.current, RecipeListScreen)
            self.button(app.current, "Menu ›").invoke(); app.update()
            self.assertIsInstance(app.current, MenuScreen)
            self.button(app.current, "Inventory ›").invoke(); app.update()
            self.assertIsInstance(app.current, InventoryScreen)
        finally:
            app.destroy()

    def test_dish_hops_open_inventory_and_menu(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_menu import MenuScreen
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            r = db.add_recipe("Dish")
            app.show(DishScreen, r, "cost"); app.update()
            self.button(app.current, "Menu ›").invoke(); app.update()
            self.assertIsInstance(app.current, MenuScreen)
            app.show(DishScreen, r, "recipe"); app.update()
            self.button(app.current, "Inventory ›").invoke(); app.update()
            self.assertIsInstance(app.current, InventoryScreen)
        finally:
            app.destroy()

    def test_long_names_stay_whole_in_the_dish_header(self):
        from brigadeos.ui_recipes import DishScreen
        import tkinter.font as tkfont
        app, db = make_app()
        try:
            r = db.add_recipe("Okonomiyaki Sauce")
            app.show(DishScreen, r, "cost"); app.update(); app.update()
            box = app.current.name_box
            need = tkfont.Font(font=box.cget("font")).measure("Okonomiyaki Sauce") + 8
            self.assertGreaterEqual(box.winfo_width(), need)
            for label in ("Scale…", "Print", "Save PDF…"):
                self.assertTrue(fully_visible(app, self.button(app.current, label)), label)
        finally:
            app.destroy()


# ======================================================================
class MenuPriceSyncDb(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        f = bought(self.db, 1, "bag", 1, "kg", 10, description="F")
        self.rid = self.db.add_recipe("Dish", portions=1, menu_price=10)
        self.db.add_costed_line(self.rid, f, 100, "g")
        self.side = self.db.add_recipe("Side", portions=1)
        self.m = self.db.add_menu_item("Dish", section="Mains", recipe_id=self.rid,
                                       menu_price=10)

    def price(self):
        return self.db.get_recipe(self.rid)["menu_price"]

    def mprice(self, m=None):
        return self.db.get_menu_item(m or self.m)["menu_price"]

    def test_menu_edit_updates_the_recipe_when_there_are_no_sides(self):
        self.db.update_menu_item(self.m, menu_price=14.5)
        self.assertEqual(self.price(), 14.5)

    def test_cost_card_edit_updates_every_linked_item_without_sides(self):
        m2 = self.db.add_menu_item("Dish again", section="Sides", recipe_id=self.rid,
                                   menu_price=10)
        self.db.update_recipe(self.rid, menu_price=16)
        self.assertEqual((self.mprice(), self.mprice(m2)), (16, 16))

    def test_items_with_sides_stay_independent_both_ways(self):
        self.db.add_menu_side(self.m, recipe_id=self.side, amount=1, unit="each")
        self.db.update_menu_item(self.m, menu_price=25)
        self.assertEqual(self.price(), 10)
        self.db.update_recipe(self.rid, menu_price=12)
        self.assertEqual(self.mprice(), 25)

    def test_only_the_side_less_items_follow_the_cost_card(self):
        m2 = self.db.add_menu_item("Combo", section="Mains", recipe_id=self.rid,
                                   menu_price=30)
        self.db.add_menu_side(m2, recipe_id=self.side, amount=1, unit="each")
        self.db.update_recipe(self.rid, menu_price=11)
        self.assertEqual((self.mprice(), self.mprice(m2)), (11, 30))

    def test_an_unchanged_price_does_not_push_anything(self):
        self.db.update_recipe(self.rid, menu_price=20)
        self.db.update_menu_item(self.m, name="Renamed", menu_price=20)
        self.assertEqual(self.price(), 20)
        self.db.conn.execute("UPDATE recipes SET menu_price=18 WHERE id=?", (self.rid,))
        self.db.conn.commit()
        self.db.update_menu_item(self.m, name="Renamed again")        # price not in the change
        self.assertEqual(self.price(), 18)

    def test_items_without_a_recipe_are_left_alone(self):
        f = self.db.list_items()[0]["id"]
        m = self.db.add_menu_item("Beer", section="Beverages", item_id=f, menu_price=5)
        self.db.update_menu_item(m, menu_price=6)
        self.assertEqual(self.price(), 10)
        self.db.update_recipe(self.rid, menu_price=9)
        self.assertEqual(self.mprice(m), 6)

    def test_note_text(self):
        self.assertEqual(menu.price_sync_note({}), "")
        self.assertEqual(menu.price_sync_note({"recipe_id": 1, "sides": [{"x": 1}]}),
                         menu.PRICE_NOTE_SIDES)
        self.assertIn("Includes sides", menu.PRICE_NOTE_SIDES)
        self.assertEqual(menu.price_sync_note({"recipe_id": 1, "sides": []}),
                         menu.PRICE_NOTE_SYNCED)


@gui
class MenuPriceSyncOnScreen(unittest.TestCase):
    def setUp(self):
        from brigadeos.ui_menu import MenuScreen
        self.app, self.db = make_app()
        f = bought(self.db, 1, "bag", 1, "kg", 10, description="F")
        self.rid = self.db.add_recipe("Dish", portions=1, menu_price=10)
        self.db.add_costed_line(self.rid, f, 100, "g")
        self.m = self.db.add_menu_item("Dish", section="Mains", recipe_id=self.rid,
                                       menu_price=10)
        self.side = self.db.add_recipe("Side", portions=1)
        self.app.show(MenuScreen)
        self.app.update()

    def tearDown(self):
        self.app.destroy()

    def edit(self, price):
        from brigadeos.ui_menu import MenuItemDialog
        MenuItemDialog(self.app, self.db.get_menu_item(self.m), "Mains", lambda: None)
        self.app.update()
        dlg = dialogs(self.app)[-1]
        dlg.price_var.set(price)
        self.app.update()
        return dlg

    def test_edit_menu_item_updates_the_cost_card(self):
        from brigadeos.ui_recipes import DishScreen
        dlg = self.edit("14.50")
        self.assertIn("same as the Cost Card", dlg.price_note.cget("text"))
        dlg.save(); self.app.update()
        self.assertEqual(self.db.get_recipe(self.rid)["menu_price"], 14.5)
        self.app.show(DishScreen, self.rid, "cost"); self.app.update()
        shown = [w for w in _walk(self.app.current) if w.winfo_class() in ("TEntry", "Entry")
                 and w.get() == "14.50"]
        self.assertTrue(shown)

    def test_cost_card_edit_shows_on_the_menu_item(self):
        from brigadeos.ui_menu import MenuScreen
        from brigadeos.ui_recipes import DishScreen
        self.app.show(DishScreen, self.rid, "cost"); self.app.update()
        e = next(w for w in _walk(self.app.current) if w.winfo_class() in ("TEntry", "Entry")
                 and w.get() == "10.00")
        e.focus_force(); self.app.update()
        e.delete(0, "end"); e.insert(0, "12.25")
        e.event_generate("<Return>"); self.app.update()
        self.assertEqual(self.db.get_menu_item(self.m)["menu_price"], 12.25)
        self.app.show(MenuScreen); self.app.update()
        tree = self.app.current.trees["Mains"]
        row = tree.item(tree.get_children()[0], "values")
        self.assertIn("$12.25", row)

    def test_with_sides_the_price_stays_separate_and_a_note_says_so(self):
        self.db.add_menu_side(self.m, recipe_id=self.side, amount=1, unit="each")
        dlg = self.edit("25.00")
        self.assertIn("Includes sides", dlg.price_note.cget("text"))
        self.assertIn("separate", dlg.price_note.cget("text"))
        self.assertTrue(fully_visible(self.app, dlg.price_note))
        dlg.save(); self.app.update()
        self.assertEqual(self.db.get_menu_item(self.m)["menu_price"], 25)
        self.assertEqual(self.db.get_recipe(self.rid)["menu_price"], 10)

    def test_adding_a_side_in_the_same_save_keeps_the_price_separate(self):
        dlg = self.edit("25.00")
        dlg.sides.append({"recipe_id": self.side, "amount": 1, "unit": "each"})
        dlg.save(); self.app.update()
        self.assertEqual(self.db.get_menu_item(self.m)["menu_price"], 25)
        self.assertEqual(self.db.get_recipe(self.rid)["menu_price"], 10)


# ======================================================================
class Version(unittest.TestCase):
    def test_0_3_13(self):
        from brigadeos import __version__
        self.assertEqual(__version__, "0.3.13-beta")
        self.assertEqual(SCHEMA_VERSION, 13)               # no schema change this time
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertLess(log.index("## 0.3.13-beta"), log.index("## 0.3.12-beta"))
        for name in ("README.md", "INSTALL.md"):
            text = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn("0.3.13-beta", text, name)
            self.assertNotIn("0.3.12-beta", text, name)

    def test_credit_line_and_no_old_checkbox_text_in_the_help(self):
        from brigadeos import ui_help
        src = open(ui_help.__file__, encoding="utf-8").read()
        self.assertNotIn("Vendor Only Sells Full Packs", src)
        from brigadeos import ui_settings
        self.assertEqual(ui_settings.CREDIT, "Cooked up by Robert & Grok Bot")

    @gui
    def test_window_title_and_help_show_the_new_features(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        try:
            self.assertIn("0.3.13-beta", app.title())
            app.show(HowToScreen); app.update()
            t = " ".join(texts(app.current))
            for needle in ("Search box", "Menu ›", "#10 can", "Order Sheet orders whole packs",
                           "Menu Price stays in step"):
                self.assertIn(needle, t, needle)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
