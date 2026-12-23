# BrigadeOS - GPL-3.0-or-later. See LICENSE.
# Starts the real screens against a throwaway DB. Skipped when there is no display.
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:
    HAVE_DISPLAY = False


def _walk_text(widget):
    texts = []
    def walk(w):
        try:
            t = w.cget("text")
        except Exception:
            t = None
        if t:
            texts.append(str(t))
        for c in w.winfo_children():
            walk(c)
    walk(widget)
    return texts


def _page_size_comboboxes(widget):
    found = []
    def walk(w):
        cls = w.winfo_class()
        if cls == "TCombobox":
            try:
                values = tuple(w.cget("values"))
            except Exception:
                values = ()
            if values == ("A4", "Letter"):
                found.append(w)
        for c in w.winfo_children():
            walk(c)
    walk(widget)
    return found


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class GuiSmoke(unittest.TestCase):
    def test_add_edit_delete_and_low_highlight(self):
        from brigadeos.db import Database
        from brigadeos.ui import App, InventoryScreen, ItemDialog
        from tkinter import messagebox
        db = Database(":memory:")
        db.set_currency("$")
        app = App(db)
        app.after(200, app.quit); app.mainloop()  # let start-up finish (home screen)
        app.show(InventoryScreen)
        inv = app.current
        from brigadeos import ui_common
        ui_common.HEADLESS_DIALOGS = True
        inv.nb.select(1)  # Cold
        inv.add(); app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
        dlg.v["description"].set("Butter"); dlg.v["on_hand"].set("1")
        dlg.v["unit"].set("cs"); dlg.v["par"].set("3")
        dlg.save(); app.update()
        tree = inv.trees["Cold"]
        (iid,) = tree.get_children()
        self.assertIn("low", tree.item(iid, "tags"))
        # 0.3.14: no Status column; a low row is red (the "low" tag) and Yield % is last
        self.assertNotIn("LOW", tree.item(iid, "values"))
        # raise on hand to par: no longer low
        tree.selection_set(iid); inv.edit(); app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
        dlg.v["on_hand"].set("3"); dlg.save(); app.update()
        self.assertNotIn("low", tree.item(iid, "tags"))
        # delete
        messagebox.askyesno = lambda *a, **k: True
        tree.selection_set(iid); inv.delete(); app.update()
        self.assertEqual(tree.get_children(), ())
        app.destroy()


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class DishScreenSmoke(unittest.TestCase):
    def test_amount_changed_in_recipe_view_shows_on_cost_card(self):
        from brigadeos import ui_common
        from brigadeos.db import Database
        from brigadeos.ui import App
        from brigadeos.ui_recipes import DishScreen
        ui_common.HEADLESS_DIALOGS = True
        db = Database(":memory:")
        db.set_currency("$")
        i = db.add_item(dict(area="Cold", description="Onion", unit="kg", price=3,
                             purchase_weight=1, weight_unit="kg", yield_pct=80))
        r = db.add_recipe("Soup")
        lid = db.add_costed_line(r, i, 400, "g")
        db.add_text_line(r, "salt and pepper to taste")
        app = App(db)
        app.after(200, app.quit); app.mainloop()
        app.show(DishScreen, r, "recipe")
        scr = app.current
        self.assertEqual(len(scr.lines.get_children()), 2)        # costed + uncosted
        db.update_line(lid, amount=800)                            # as the Edit dialog does
        scr.switch("cost")
        self.assertEqual(len(scr.lines.get_children()), 2)        # uncosted line also shows ($0)
        vals = scr.lines.item(str(lid), "values")
        self.assertEqual((vals[1], vals[2], vals[4]), ("800 g", "80", "$3.00"))
        self.assertEqual(scr.totals["food"][1].cget("text"), "$3.00")
        scr.system.set("U.S."); scr.refresh()
        amt = scr.lines.item(str(lid), "values")[1]
        self.assertTrue("lb" in amt, amt)
        self.assertEqual(db.get_line(lid)["amount"], 800.0)       # display only
        self.assertFalse(_page_size_comboboxes(scr))
        self.assertFalse(any("Page size" in t for t in _walk_text(scr)))
        self.assertFalse(hasattr(scr, "page_var"))
        scr.switch("recipe")
        self.assertFalse(_page_size_comboboxes(scr))
        app.destroy()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class CountAndOrderScreens(unittest.TestCase):
    def test_home_menu_has_every_section_on(self):
        from brigadeos import rules
        built = {l: b for l, b in rules.MENU}
        self.assertEqual(len(built), 13)  # 0.3.12: Menu; 0.3.16: Recipe Book; 0.3.17: Catering; 0.3.23: Prime Cost & P&L; 0.3.25: Nutrition
        self.assertTrue(all(built.values()))

    def test_typing_a_count_updates_item_and_order_sheet(self):
        from brigadeos import ui_common
        from brigadeos.db import Database
        from brigadeos.ui import App
        from brigadeos.ui_count import CountScreen, OrderScreen
        ui_common.HEADLESS_DIALOGS = True
        db = Database(":memory:")
        db.set_currency("$")
        a = db.add_item(dict(area="Dry", description="Flour", unit="cs", on_hand=1, par=4,
                             vendor="Sysco"))
        b = db.add_item(dict(area="Dry", description="Salt", unit="cs", on_hand=0, par=2))
        app = App(db)
        app.after(200, app.quit); app.mainloop()
        app.show(CountScreen)
        scr = app.current
        tree = scr.trees["Dry"]
        self.assertIn("low", tree.item(str(a), "tags"))
        tree.selection_set(str(a)); app.update()
        scr.count_var.set("4"); scr.save_next(); app.update()
        self.assertEqual(db.get_item(a)["on_hand"], 4.0)
        self.assertNotIn("low", tree.item(str(a), "tags"))
        self.assertEqual(tree.selection(), (str(b),))        # moved to the next item
        scr.count_var.set("abc"); scr.save_next()
        self.assertIn("number", scr.status.cget("text"))
        self.assertEqual(db.get_item(b)["on_hand"], 0.0)
        app.show(OrderScreen)
        rows = [app.current.tree.item(i, "values") for i in app.current.tree.get_children()]
        self.assertEqual([r[0].strip() for r in rows], ["No vendor entered", "Salt"])
        self.assertEqual(rows[1][2], "2 cs")
        self.assertFalse(_page_size_comboboxes(app.current))
        self.assertFalse(any("Page size" in t for t in _walk_text(app.current)))
        self.assertFalse(hasattr(app.current, "page_var"))
        from brigadeos.ui_count import CountScreen
        app.show(CountScreen)
        self.assertFalse(_page_size_comboboxes(app.current))
        self.assertFalse(any("Page size" in t for t in _walk_text(app.current)))
        app.destroy()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class SettingsScreenSmoke(unittest.TestCase):
    def test_settings_screen_saves_name_and_page_size_and_currency_box(self):
        import os, tempfile
        from brigadeos import ui_common
        from brigadeos.db import Database
        from brigadeos.ui import App
        from brigadeos.ui_settings import SettingsScreen
        ui_common.HEADLESS_DIALOGS = True
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        db = Database(path)
        db.set_currency("£")
        app = App(db)
        app.after(200, app.quit); app.mainloop()
        app.show(SettingsScreen)
        scr = app.current
        texts = _walk_text(scr)
        self.assertTrue(any("Page Size for Printing and PDFs" in t for t in texts))
        self.assertTrue(_page_size_comboboxes(scr))
        self.assertFalse(any("printing screen" in t.lower() for t in texts))
        scr.name_var.set("  The Pass  "); scr.save_name()
        scr.page_var.set("Letter"); scr.save_page()
        db.close()
        again = Database(path)
        self.assertEqual(again.restaurant_name(), "The Pass")
        self.assertEqual(again.page_size(), "Letter")
        self.assertEqual(again.currency(), "£")
        self.assertFalse(any("locked" in t.lower() for t in _walk_text(scr)))
        app.destroy()

    def test_home_shows_reminder_only_when_backup_is_due(self):
        import os, tempfile
        from brigadeos import ui_common
        from brigadeos.db import Database
        from brigadeos.ui import App, HomeScreen
        ui_common.HEADLESS_DIALOGS = True
        db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
        db.set_currency("$")
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        app = App(db)
        app.after(200, app.quit); app.mainloop()
        texts = lambda: [w.cget("text") for w in app.current.winfo_children()[0].winfo_children()
                         if w.winfo_class() == "Label"]
        self.assertTrue(any("not made a backup" in t for t in texts()))
        from brigadeos import backup
        backup.back_up_now(db, os.path.join(tempfile.mkdtemp(), "b"))
        app.show(HomeScreen)
        self.assertFalse(any("backup" in t.lower() and "days" in t or "not made" in t
                             for t in texts()))
        app.destroy()
