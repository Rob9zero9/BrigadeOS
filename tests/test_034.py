# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.4-beta: type-to-search in item pickers, and arrow keys under a real window
manager with real keypresses (xdotool), including the Inventory Add/Edit item box."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import rules, units, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui_common import filter_labels  # noqa: E402
from test_031 import HAVE_DISPLAY, dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import _fresh_tk, gui  # noqa: E402

HAVE_XDOTOOL = bool(HAVE_DISPLAY and shutil.which("xdotool"))


def seed_items(db):
    ids = {}
    for name, area in (("Tomatoes, whole", "Cold"), ("Thyme", "Dry"),
                       ("Flour All purpose", "Dry"), ("Salt", "Dry"),
                       ("Apples", "Cold"), ("Diced tomatoes", "Cold"),
                       ("Bottled water", "Dry")):
        ids[name] = db.add_item(dict(area=area, description=name, unit="g", price=1))
    return ids


def real_keys(app, *keys, widget=None, pause=0.3):
    """Send real X keypresses (not Tk event_generate). Does not call windowactivate,
    which would steal focus from the widget we just focused."""
    if widget is not None:
        widget.focus_force()
        app.update()
        time.sleep(0.08)
    env = os.environ.copy()
    subprocess.run(["xdotool", "key", *keys], env=env, check=True)
    time.sleep(pause)
    app.update()


def make_real_app(size="1024x768+20+20"):
    """Like make_app, but dialogs use a real grab, like a chef's Ubuntu desktop."""
    from brigadeos.ui import App
    ui_common.HEADLESS_DIALOGS = False
    ui_common.CONFIRM_ANSWER = True
    ui_common.CONFIRM_LOG.clear()
    db = Database(":memory:")
    db.set_currency("$")
    app = App(db)
    for _ in range(400):
        app.update()
        if app.current is not None:
            break
        time.sleep(0.01)
    if size:
        app.geometry(size)
    app.update()
    time.sleep(0.2)
    app.update()
    return app, db


def wait_screen(app, name, rid=None):
    for _ in range(80):
        app.update()
        if type(app.current).__name__ == name and (rid is None or getattr(app.current, "rid", None) == rid):
            return
        time.sleep(0.02)
    raise AssertionError(f"screen {name} did not open (got {type(app.current).__name__})")


# ======================================================================
class FilterOrder(unittest.TestCase):
    LABELS = ["Tomatoes, whole  (Cold)", "Thyme  (Dry)", "Flour All purpose  (Dry)",
              "Salt  (Dry)", "Apples  (Cold)", "Diced tomatoes  (Cold)",
              "Bottled water  (Dry)"]

    def test_case_is_ignored_and_starts_with_comes_first(self):
        for q in ("t", "T"):
            got = filter_labels(self.LABELS, q)
            # names that start with T, then a word starting with T, then a T elsewhere
            self.assertEqual(got[0], "Tomatoes, whole  (Cold)")
            self.assertIn("Thyme  (Dry)", got[:2])
            self.assertIn("Diced tomatoes  (Cold)", got)          # word start
            self.assertGreater(got.index("Diced tomatoes  (Cold)"), got.index("Thyme  (Dry)"))
            self.assertEqual(got[-1], "Bottled water  (Dry)")     # contains only
            self.assertEqual(filter_labels(self.LABELS, "t"), filter_labels(self.LABELS, "T"))

    def test_more_letters_narrow_the_list(self):
        self.assertEqual(filter_labels(self.LABELS, "tom"),
                         ["Tomatoes, whole  (Cold)", "Diced tomatoes  (Cold)"])
        self.assertEqual(filter_labels(self.LABELS, "whole"),
                         ["Tomatoes, whole  (Cold)"])
        self.assertEqual(filter_labels(self.LABELS, "xyz"), [])
        self.assertEqual(filter_labels(self.LABELS, ""), list(self.LABELS))
        self.assertEqual(filter_labels(self.LABELS, "  "), list(self.LABELS))


# ======================================================================
@gui
class TypeToSearch(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_typing_filters_and_enter_picks_and_esc_clears(self):
        if not HAVE_XDOTOOL:
            self.skipTest("xdotool or display missing")
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_real_app()
        seed_items(db)
        r = db.add_recipe("Salad")
        app.show(DishScreen, r, "recipe"); wait_screen(app, "DishScreen", r)
        IngredientDialog(app.current, None)
        app.update(); time.sleep(0.4); app.update()
        dlg = dialogs(app)[0]
        self.assertIs(app.focus_get(), dlg.item_cb)   # first field focused on open
        real_keys(app, "t", pause=0.35)
        self.assertEqual(dlg.item_cb.get(), "t")
        vals = list(dlg.item_cb.cget("values"))
        self.assertTrue(vals[0].lower().startswith("t"), vals)
        self.assertIn("Diced tomatoes  (Cold)", vals)
        self.assertTrue(any(v.startswith("Thyme") or v.startswith("Tomatoes") for v in vals))
        real_keys(app, "o", "m", pause=0.4)
        self.assertEqual(dlg.item_cb.get(), "tom")
        self.assertEqual(list(dlg.item_cb.cget("values")),
                         ["Tomatoes, whole  (Cold)", "Diced tomatoes  (Cold)"])
        real_keys(app, "Return", pause=0.3)
        self.assertEqual(dlg.item_cb.get(), "Tomatoes, whole  (Cold)")
        real_keys(app, "Escape", widget=dlg.item_cb, pause=0.25)
        self.assertEqual(dlg.item_cb.get(), "")
        self.assertEqual(len(dlg.item_cb.cget("values")), 7)
        app.destroy()

    def test_saving_a_name_that_is_not_an_item_is_refused(self):
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app()
        seed_items(db)
        r = db.add_recipe("Salad")
        app.show(DishScreen, r, "recipe"); app.update()
        IngredientDialog(app.current, None); app.update()
        dlg = dialogs(app)[0]
        dlg.item_var.set("xyzzy")
        shown = []
        with mock.patch("brigadeos.ui_recipes.messagebox.showerror",
                        side_effect=lambda *a, **k: shown.append((a, k))):
            dlg.save()
        self.assertTrue(shown)
        msg = " ".join(str(x) for x in shown[0][0])
        self.assertIn("xyzzy", msg)
        self.assertIn("no inventory item", msg.lower())
        self.assertEqual(db.list_lines(r), [])
        if dlg.winfo_exists():
            dlg.destroy()
        app.destroy()

    def test_house_made_linked_recipe_is_searchable_and_refuses_a_made_up_name(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        db.add_recipe("Ciabatta")
        db.add_recipe("Tomato sauce")
        ItemDialog(app, "House-Made", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        self.assertTrue(hasattr(dlg, "link_cb"))
        self.assertTrue(hasattr(dlg.link_cb, "_all_labels"))
        self.assertIn("Ciabatta", dlg.link_cb._all_labels)
        dlg.link_var.set("not a recipe")
        shown = []
        with mock.patch("brigadeos.ui.messagebox.showerror",
                        side_effect=lambda *a, **k: shown.append(a)):
            dlg.save()
        self.assertTrue(shown)
        self.assertIn("not a recipe", str(shown[0]))
        if dlg.winfo_exists():
            dlg.destroy()
        app.destroy()


# ======================================================================
@gui
class RealArrowKeys(unittest.TestCase):
    """These tests send real X keypresses under the window manager on this display.
    event_generate is not used for the arrows under test."""

    def setUp(self):
        _fresh_tk(self)
        if not HAVE_XDOTOOL:
            self.skipTest("xdotool or display missing")

    def test_add_ingredient_arrows_change_the_item_and_the_unit(self):
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_real_app()
        seed_items(db)
        r = db.add_recipe("Salad")
        app.show(DishScreen, r, "recipe"); wait_screen(app, "DishScreen", r)
        IngredientDialog(app.current, None)
        app.update(); time.sleep(0.4); app.update()
        dlg = dialogs(app)[0]
        self.assertIs(app.focus_get(), dlg.item_cb)
        # Down opens the list; Enter picks the highlighted row
        real_keys(app, "Down", pause=0.35)
        pop, lb = ui_common._combo_popdown(dlg.item_cb)
        self.assertTrue(pop and int(dlg.tk.call("winfo", "ismapped", pop)))
        real_keys(app, "Down", pause=0.3)
        real_keys(app, "Return", pause=0.3)
        picked = dlg.item_cb.get()
        self.assertIn(picked, dlg.item_cb._all_labels)
        self.assertTrue(picked)  # a real item, not leftover search text
        # Unit drop-down: first field is done; focus the unit box and step it
        dlg.unit_cb.focus_force(); app.update()
        # on_item has already filled a unit (g)
        before = dlg.unit_cb.get() or "g"
        if before != "g":
            dlg.unit.set("g"); app.update()
            before = "g"
        real_keys(app, "Down", widget=dlg.unit_cb, pause=0.3)
        self.assertEqual(dlg.unit_cb.get(), "kg")   # g -> kg on the master list
        real_keys(app, "Up", widget=dlg.unit_cb, pause=0.3)
        self.assertEqual(dlg.unit_cb.get(), "g")
        app.destroy()

    def test_inventory_edit_dropdowns_step_with_real_arrow_keys(self):
        from brigadeos.ui import ItemDialog
        app, db = make_real_app()
        iid = db.add_item(dict(area="Dry", description="Flour All purpose", unit="g",
                               price=1.5, purchase_weight=10, weight_unit="kg",
                               net_weight=3, net_weight_unit="lb",
                               drained_weight=2, drained_weight_unit="lb"))
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None)
        app.update(); time.sleep(0.45); app.update()
        dlg = dialogs(app)[0]
        # First field is Storage area; Down should move Dry -> Cold without extra focusing
        self.assertEqual(dlg.v["area"].get(), "Dry")
        foc = app.focus_get()
        self.assertIsNotNone(foc)
        self.assertEqual(foc.winfo_class(), "TCombobox")
        real_keys(app, "Down", pause=0.3)
        self.assertEqual(dlg.v["area"].get(), "Cold")
        real_keys(app, "Up", pause=0.3)
        self.assertEqual(dlg.v["area"].get(), "Dry")

        def combos():
            found = []
            def walk(w):
                if w.winfo_class() == "TCombobox":
                    found.append(w)
                for c in w.winfo_children():
                    walk(c)
            walk(dlg)
            return found

        cbs = combos()
        # 0 storage area, 1 on-hand unit, 2 purchase weight, 3 can net, 4 can drained,
        # then vendor sells by (full master list)
        on_hand = next(c for c in cbs if list(c.cget("values") or []) == list(units.MASTER_UNITS)
                       and c is not dlg.case_cb)
        # take them in tree order among MASTER lists
        master = [c for c in cbs if list(c.cget("values") or []) == list(units.MASTER_UNITS)]
        self.assertGreaterEqual(len(master), 4)
        on_hand, purchase, net, drained = master[:4]
        self.assertEqual(on_hand.get(), "g")
        real_keys(app, "Down", widget=on_hand, pause=0.3)
        self.assertEqual(on_hand.get(), "kg")
        real_keys(app, "Up", widget=on_hand, pause=0.3)
        self.assertEqual(on_hand.get(), "g")

        self.assertEqual(purchase.get(), "kg")
        real_keys(app, "Down", widget=purchase, pause=0.3)
        self.assertEqual(purchase.get(), "oz")
        real_keys(app, "Up", widget=purchase, pause=0.3)
        self.assertEqual(purchase.get(), "kg")

        self.assertEqual(net.get(), "lb")
        # lb is last of the four weights; Down goes to ml (full master list)
        real_keys(app, "Down", widget=net, pause=0.3)
        self.assertEqual(net.get(), "ml")
        real_keys(app, "Up", widget=net, pause=0.3)
        self.assertEqual(net.get(), "lb")

        self.assertEqual(drained.get(), "lb")
        real_keys(app, "Up", widget=drained, pause=0.3)
        self.assertEqual(drained.get(), "oz")

        # Vendor sells by: start empty, Down picks the first unit
        self.assertIn(dlg.case_cb.get(), ("", None))
        real_keys(app, "Down", widget=dlg.case_cb, pause=0.3)
        self.assertEqual(dlg.case_cb.get(), "g")
        real_keys(app, "Down", widget=dlg.case_cb, pause=0.3)
        self.assertEqual(dlg.case_cb.get(), "kg")
        app.destroy()

    def test_add_ingredient_and_edit_item_fit_1024x768(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app("1024x768+0+0")
        seed_items(db)
        r = db.add_recipe("Salad")
        iid = list(seed_items(db).values())[0] if False else db.list_items()[0]["id"]
        app.show(DishScreen, r, "recipe"); app.update()
        IngredientDialog(app.current, None); app.update()
        dlg = dialogs(app)[0]
        dlg.geometry("+40+80"); app.update()
        self.assertLessEqual(dlg.winfo_width(), 1024)
        self.assertLessEqual(dlg.winfo_height(), 700)
        self.assertTrue(fully_visible(app, dlg.item_cb), "item picker")
        for w in (dlg.item_cb, dlg.unit_cb):
            self.assertTrue(fully_visible(app, w), w)
        dlg.destroy()
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
        idlg = dialogs(app)[0]
        idlg.geometry("+20+10"); app.update()
        self.assertLessEqual(idlg.winfo_width(), 1024)
        self.assertLessEqual(idlg.winfo_height(), 768)
        self.assertTrue(fully_visible(app, idlg.case_cb), "vendor sells by")
        app.destroy()


class TutorialAndVersion(unittest.TestCase):
    def test_tutorial_explains_type_to_search(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        t = " ".join(texts(app.current))
        for needle in ("Type to find an item", "t or T", "tomato",
                       "not case-sensitive", "Esc clears", "Down and Enter"):
            self.assertIn(needle, t, needle)
        app.destroy()

    def test_version_is_0_3_4_beta(self):
        import brigadeos
        self.assertEqual(brigadeos.__version__, "0.3.4-beta")
        here = os.path.join(os.path.dirname(__file__), "..")
        for name in ("README.md", "CHANGELOG.md"):
            with open(os.path.join(here, name), encoding="utf-8") as fh:
                self.assertIn("0.3.4-beta", fh.read(), name)
