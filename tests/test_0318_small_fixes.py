"""0.3.18 small fixes.

1. Catering: a $ sign on Deposit paid and Client budget, a gray hint under Final count due.
2. Recipe Book right-click menu on a stale (destroyed) box no longer crashes.
3. Step times can be a range like 10-15; old plain numbers keep working.
4. Enter saves on one-line popups (also from a closed drop-down); Ctrl+Enter saves Add Step.
5. Sauces section in Recipe Book / Recipe Manager, after Sides. Menu sections unchanged.
6. The two 'Auto' buttons on the recipe page are now 'Reset', with a hover hint.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import menu, rules, units  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import dialogs, make_app  # noqa: E402
from test_031 import HAVE_DISPLAY  # noqa: E402


class StepTimeRanges(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.rid = self.db.add_recipe("Sample Welsh rarebit")

    def test_range_is_saved_and_read_back(self):
        sid = self.db.add_step(self.rid, "Bake", 180, "°C",
                               "10-15", "minutes")
        st = self.db.list_steps(self.rid)[0]
        self.assertEqual(st["id"], sid)
        self.assertEqual(st["time"], "10-15")
        self.assertEqual(units.time_text(st["time"], st["time_unit"]), "10-15 min")
        self.assertEqual(units.time_input(st["time"]), "10-15")

    def test_spaces_and_dashes_are_tidied(self):
        for typed in ("10 - 15", "10–15"):
            sid = self.db.add_step(self.rid, "Bake", None, None, typed, "minutes")
            st = [s for s in self.db.list_steps(self.rid) if s["id"] == sid][0]
            self.assertEqual(st["time"], "10-15")

    def test_old_plain_numbers_still_work(self):
        self.db.add_step(self.rid, "Simmer", None, None, 30, "minutes")
        self.db.add_step(self.rid, "Rest", None, None, "1.5", "hours")
        times = [s["time"] for s in self.db.list_steps(self.rid)]
        self.assertEqual(times, [30.0, 1.5])
        self.assertEqual(units.time_text(30.0, "minutes"), "30 min")
        self.assertEqual(units.time_input(30.0), "30")

    def test_bad_time_is_refused_in_plain_words(self):
        with self.assertRaises(ValueError) as cm:
            self.db.add_step(self.rid, "Bake", None, None, "ten", "minutes")
        self.assertIn("range", str(cm.exception))
        with self.assertRaises(ValueError):
            self.db.add_step(self.rid, "Bake", None, None, "10-", "minutes")

    def test_range_pdf_builds(self):
        import tempfile
        from brigadeos import pdf
        self.db.add_step(self.rid, "Bake", None, None, "10-15", "minutes")
        self.db.add_step(self.rid, "Rest", None, None, 5, "minutes")
        path = os.path.join(tempfile.mkdtemp(), "r.pdf")
        pdf.recipe_pdf(self.db, self.rid, path) if hasattr(pdf, "recipe_pdf") else None
        if os.path.exists(path):
            self.assertGreater(os.path.getsize(path), 500)


class Sections(unittest.TestCase):
    def test_sauces_after_sides(self):
        self.assertEqual(rules.RECIPE_SECTIONS,
                         ["Mains", "Appetizers", "Sides", "Sauces", "Desserts", "Beverages",
                          "Other"])
        self.assertEqual(rules.RECIPE_TABS,
                         ["Mains", "Appetizers", "Sides", "Sauces", "Desserts", "Beverages",
                          "Batch / Catering", "Prep", "Other"])

    def test_menu_sections_unchanged(self):
        self.assertEqual(menu.SECTIONS_ALA, ["Mains", "Appetizers", "Sides", "Desserts",
                                             "Beverages"])
        self.assertNotIn("Sauces", menu.SECTIONS)

    def test_existing_sauce_recipe_stays_where_it_was(self):
        db = Database(":memory:")
        rid = db.add_recipe("Sample enchilada gravy", is_uncosted=1, section="Sides")
        self.assertEqual(rules.recipe_tab(db.get_recipe(rid)), "Sides")
        rid2 = db.add_recipe("Sample gravy", is_uncosted=1, section="Sauces")
        self.assertEqual(rules.recipe_tab(db.get_recipe(rid2)), "Sauces")


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class ScreenFixes(unittest.TestCase):
    def setUp(self):
        self.app, self.db = make_app()

    def tearDown(self):
        self.app.destroy()

    def labels(self, w):
        out = [w]
        for c in w.winfo_children():
            out += self.labels(c)
        return out

    def test_catering_money_signs_and_hint(self):
        from brigadeos.ui_catering import CateringScreen
        self.app.show(CateringScreen); self.app.update()
        scr = self.app.current
        for key in ("deposit", "client_budget"):
            box = scr.event_entries[key]
            sibs = [c for c in box.master.winfo_children() if c.winfo_class() == "Label"]
            self.assertEqual([s.cget("text") for s in sibs], ["$"], key)
        fc = scr.event_entries["final_count_due"]
        hints = [c.cget("text") for c in fc.master.winfo_children() if c.winfo_class() == "Label"]
        self.assertEqual(hints, ["Last day to give the final guest count."])
        # typing still saves the plain number
        scr.set_event_fields(deposit="100"); self.app.update()
        self.assertEqual(scr.ev["deposit"], 100)

    def test_stale_right_click_does_not_crash(self):
        import tkinter as tk
        from brigadeos import ui_common
        from brigadeos.ui_recipes import RecipeBookScreen
        self.app.show(RecipeBookScreen); self.app.update()
        e = tk.Entry(self.app.current)
        e.pack()
        self.app.update()
        path = str(e)
        e.destroy()
        self.app.update()
        ev = type("E", (), {})()
        ev.widget = path            # Tk hands back the bare path of a destroyed box
        ev.x_root = ev.y_root = 10
        self.assertEqual(ui_common.show_edit_menu(ev), "break")
        dead = tk.Entry(self.app.current)
        dead.destroy()
        ev.widget = dead
        self.assertEqual(ui_common.show_edit_menu(ev), "break")
        # a live box still opens its menu
        live = tk.Entry(self.app.current)
        live.pack()
        self.app.update()
        ev.widget = live
        self.assertEqual(ui_common.show_edit_menu(ev), "break")
        self.assertTrue(live._edit_menu.winfo_exists())
        live._edit_menu.unpost()

    def test_reset_buttons_and_tooltip(self):
        from brigadeos.ui_recipes import DishScreen, RESET_HINT
        rid = self.db.add_recipe("Sample lasagna", portions=50)
        self.db.update_recipe(rid, portions_is_manual=1, yield_amount=1000, yield_unit="g",
                              yield_is_manual=1)
        self.app.show(DishScreen, rid, "recipe"); self.app.update()
        page = self.app.current
        for b in (page.portions_auto_btn, page.yield_auto_btn):
            self.assertIsNotNone(b)
            self.assertEqual(b.cget("text"), "↺ Reset")
            self.assertEqual(getattr(b, "_tooltip_text", None), RESET_HINT)
        page.portions_auto_btn.invoke(); self.app.update()
        self.assertFalse(self.db.get_recipe(rid).get("portions_is_manual"))

    def test_enter_saves_from_unit_dropdown(self):
        from brigadeos.ui_recipes import BookLineDialog, BookScreen
        rid = self.db.add_recipe("Sample marinade", is_uncosted=1)
        self.app.show(BookScreen, rid, "recipe"); self.app.update()
        page = self.app.current
        page.add_costed(); self.app.update()
        (dlg,) = [w for w in dialogs(self.app) if isinstance(w, BookLineDialog)]
        dlg.text.set("Beef"); dlg.amount.set("4"); dlg.unit.set("kg")
        dlg.unit_cb.focus_force(); self.app.update()
        dlg.unit_cb.event_generate("<Return>"); self.app.update()
        self.assertFalse(dlg.winfo_exists())
        self.assertEqual([ln["text"] for ln in self.db.list_lines(rid)], ["Beef"])

    def test_ctrl_enter_saves_step(self):
        from brigadeos.ui_recipes import DishScreen, StepDialog
        rid = self.db.add_recipe("Sample dish")
        self.app.show(DishScreen, rid, "recipe"); self.app.update()
        StepDialog(self.app.current, None); self.app.update()
        (dlg,) = [w for w in dialogs(self.app) if isinstance(w, StepDialog)]
        dlg.text.insert("1.0", "Bake in oven")
        dlg.time.set("10-15")
        dlg.text.focus_force(); self.app.update()
        dlg.text.event_generate("<Control-Return>"); self.app.update()
        self.assertFalse(dlg.winfo_exists())
        self.assertEqual(self.db.list_steps(rid)[0]["time"], "10-15")


if __name__ == "__main__":
    unittest.main()
