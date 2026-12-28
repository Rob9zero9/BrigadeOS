"""Next update: a degree symbol (\u00b0) at the cursor.

A small \u00b0 button on the Add / Edit Step popup and on the recipe Notes header (Recipe
Manager and Recipe Book), and Insert \u00b0 on the right-click menu of every typing box.
GUI tests are skipped without a display."""
import os
import shutil
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from test_031 import HAVE_DISPLAY, make_app  # noqa: E402
from brigadeos import ui_common  # noqa: E402
from brigadeos.ui_common import DEGREE, insert_degree_symbol  # noqa: E402

HAVE_XDOTOOL = bool(HAVE_DISPLAY and shutil.which("xdotool"))


def settle(app, n=10):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def entries(w):
    return dict((x[0], x[1]) for x in ui_common.edit_menu_entries(w) if x)


def labels(w):
    return [x[0] for x in ui_common.edit_menu_entries(w) if x]


def click(widget):
    """A real mouse click in the middle of widget (needs xdotool)."""
    x = widget.winfo_rootx() + widget.winfo_width() // 2
    y = widget.winfo_rooty() + widget.winfo_height() // 2
    env = dict(os.environ)
    subprocess.run(["xdotool", "mousemove", str(x), str(y), "click", "1"], env=env, check=True)


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class DegreeHelper(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.app, self.db = make_app()
        settle(self.app)

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def text(self, content="180 C", undo=False):
        t = self.tk.Text(self.app, undo=undo)
        t.pack()
        t.insert("1.0", content)
        settle(self.app)
        return t

    def entry(self, content="180 C", cls=None, **kw):
        e = (cls or self.tk.Entry)(self.app, **kw)
        e.pack()
        e.insert(0, content)
        settle(self.app)
        return e

    def test_text_inserts_at_cursor_mid_string(self):
        t = self.text()
        t.mark_set("insert", "1.3")
        self.assertTrue(insert_degree_symbol(t))
        self.assertEqual(t.get("1.0", "end-1c"), "180\u00b0 C")
        self.assertEqual(t.index("insert"), "1.4")

    def test_text_replaces_selection(self):
        t = self.text("180 deg C")
        t.tag_add("sel", "1.4", "1.7")
        t.mark_set("insert", "1.7")
        insert_degree_symbol(t)
        self.assertEqual(t.get("1.0", "end-1c"), "180 \u00b0 C")
        self.assertEqual(t.index("insert"), "1.5")
        self.assertFalse(t.tag_ranges("sel"))

    def test_text_disabled_is_ignored(self):
        t = self.text()
        t.mark_set("insert", "1.3")
        t.configure(state="disabled")
        self.assertFalse(insert_degree_symbol(t))
        self.assertEqual(t.get("1.0", "end-1c"), "180 C")

    def test_text_undo_takes_back_only_the_degree(self):
        t = self.text(undo=True)
        t.edit_reset()
        t.mark_set("insert", "1.3")
        insert_degree_symbol(t)
        self.assertEqual(t.get("1.0", "end-1c"), "180\u00b0 C")
        t.edit_undo()
        self.assertEqual(t.get("1.0", "end-1c"), "180 C")

    def test_entry_inserts_at_cursor_mid_string(self):
        for cls in (self.tk.Entry, self.ttk.Entry):
            e = self.entry(cls=cls)
            e.icursor(3)
            self.assertTrue(insert_degree_symbol(e), cls)
            self.assertEqual(e.get(), "180\u00b0 C", cls)
            self.assertEqual(e.index("insert"), 4, cls)
            e.destroy()

    def test_entry_replaces_selection(self):
        e = self.entry("180 deg C")
        e.selection_range(4, 7)
        e.icursor(7)
        insert_degree_symbol(e)
        self.assertEqual(e.get(), "180 \u00b0 C")
        self.assertEqual(e.index("insert"), 5)

    def test_entry_disabled_and_readonly_ignored(self):
        for state in ("disabled", "readonly"):
            e = self.entry(cls=self.ttk.Entry)
            e.configure(state=state)
            e.icursor(3)
            self.assertFalse(insert_degree_symbol(e), state)
            self.assertEqual(e.get(), "180 C", state)
            e.destroy()

    def test_combobox_editable_and_readonly(self):
        cb = self.ttk.Combobox(self.app, values=("a",))
        cb.pack()
        cb.insert(0, "180 C")
        cb.icursor(3)
        settle(self.app)
        self.assertTrue(insert_degree_symbol(cb))
        self.assertEqual(cb.get(), "180\u00b0 C")
        cb.configure(state="readonly")
        self.assertFalse(insert_degree_symbol(cb))
        self.assertEqual(cb.get(), "180\u00b0 C")

    def test_focus_returns_to_the_box(self):
        t = self.text()
        other = self.ttk.Button(self.app, text="x")
        other.pack()
        settle(self.app)
        other.focus_force()
        settle(self.app)
        insert_degree_symbol(t)
        settle(self.app)
        self.assertIs(self.app.focus_get(), t)

    def test_key_release_handlers_run_so_notes_save(self):
        t = self.text()
        seen = []
        t.bind("<KeyRelease>", lambda e: seen.append(1))
        insert_degree_symbol(t)
        settle(self.app)
        self.assertTrue(seen)


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class DegreeButtons(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui_recipes
        self.ui_recipes = ui_recipes
        self.app, self.db = make_app("1280x800+0+0")
        self.db.set_restaurant_name("Sample Kitchen")
        self.rid = self.db.add_recipe("Sample Butter Cookies", portions=24)
        self.book_id = self.db.add_recipe("Sample Book Bread", portions=2)
        self.db.update_recipe(self.book_id, is_uncosted=1)
        settle(self.app, 20)

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def open(self, book=False):
        if book:
            self.app.show(self.ui_recipes.BookScreen, self.book_id)
        else:
            self.app.show(self.ui_recipes.DishScreen, self.rid, "recipe")
        settle(self.app, 20)
        return self.app.current

    def test_step_dialog_button_inserts_at_cursor(self):
        scr = self.open()
        for step in (None,):
            dlg = self.ui_recipes.StepDialog(scr, step)
            settle(self.app, 10)
            btn = dlg.degree_btn
            self.assertEqual(str(btn.cget("text")), DEGREE)
            self.assertFalse(int(str(btn.cget("takefocus"))))
            self.assertEqual(getattr(btn, "_tooltip_text", ""), "Insert degree symbol (\u00b0)")
            # button sits on the Step label line, above the step box, at the right
            self.assertLess(btn.winfo_rooty(), dlg.text.winfo_rooty())
            self.assertGreater(btn.winfo_rootx() + btn.winfo_width(),
                               dlg.text.winfo_rootx() + dlg.text.winfo_width() - 40)
            dlg.text.insert("1.0", "180 C")
            dlg.text.mark_set("insert", "1.3")
            dlg.text.focus_force()
            settle(self.app)
            btn.invoke()
            settle(self.app)
            self.assertEqual(dlg.text.get("1.0", "end-1c"), "180\u00b0 C")
            self.assertEqual(dlg.text.index("insert"), "1.4")
            self.assertIs(dlg.focus_get(), dlg.text)
            self.assertEqual(dlg.temp.get(), "")      # Temperature box untouched
            dlg.destroy()
        # Edit Step uses the same dialog
        sid = self.db.add_step(self.rid, "Bake at 180 C")
        dlg = self.ui_recipes.StepDialog(scr, scr.step_row(sid))
        settle(self.app)
        self.assertEqual(str(dlg.degree_btn.cget("text")), DEGREE)
        dlg.degree_btn.invoke()
        self.assertIn(DEGREE, dlg.text.get("1.0", "end-1c"))
        dlg.destroy()

    def _notes_check(self, book):
        scr = self.open(book)
        btn = scr.notes_degree_btn
        self.assertEqual(str(btn.cget("text")), DEGREE)
        self.assertFalse(int(str(btn.cget("takefocus"))))
        # right end of the Notes header, just above the Notes box
        self.assertLess(btn.winfo_rooty() + btn.winfo_height(), scr.notes.winfo_rooty() + 4)
        self.assertGreater(btn.winfo_rootx() + btn.winfo_width(),
                           scr.notes.winfo_rootx() + scr.notes.winfo_width() - 40)
        scr.notes.delete("1.0", "end")
        scr.notes.insert("1.0", "180 C")
        scr.notes.mark_set("insert", "1.3")
        scr.notes.focus_force()
        settle(self.app)
        btn.invoke()
        settle(self.app)
        self.assertEqual(scr.notes.get("1.0", "end-1c"), "180\u00b0 C")
        self.assertEqual(scr.notes.index("insert"), "1.4")
        self.assertIs(self.app.focus_get(), scr.notes)
        # saved like typed text
        rid = scr.rid
        self.assertEqual(self.db.get_recipe(rid)["notes"], "180\u00b0 C")

    def test_dish_screen_notes_button(self):
        self._notes_check(False)

    def test_book_screen_notes_button(self):
        scr = self.open(True)
        self.assertIsInstance(scr, self.ui_recipes.BookScreen)
        self._notes_check(True)

    def test_book_screen_step_dialog_button(self):
        scr = self.open(True)
        dlg = self.ui_recipes.StepDialog(scr, None)
        settle(self.app)
        dlg.text.insert("1.0", "375 F")
        dlg.text.mark_set("insert", "1.3")
        dlg.degree_btn.invoke()
        self.assertEqual(dlg.text.get("1.0", "end-1c"), "375\u00b0 F")
        dlg.destroy()

    @unittest.skipUnless(HAVE_XDOTOOL, "xdotool or display missing")
    def test_real_click_keeps_cursor_and_focus(self):
        scr = self.open()
        scr.notes.delete("1.0", "end")
        scr.notes.insert("1.0", "180 C")
        scr.notes.mark_set("insert", "1.3")
        scr.notes.focus_force()
        settle(self.app, 15)
        click(scr.notes_degree_btn)
        settle(self.app, 15)
        self.assertEqual(scr.notes.get("1.0", "end-1c"), "180\u00b0 C")
        self.assertEqual(scr.notes.index("insert"), "1.4")
        self.assertIs(self.app.focus_get(), scr.notes)

        dlg = self.ui_recipes.StepDialog(scr, None)
        settle(self.app, 10)
        dlg.text.insert("1.0", "180 C")
        dlg.text.mark_set("insert", "1.3")
        dlg.text.focus_force()
        settle(self.app, 15)
        click(dlg.degree_btn)
        settle(self.app, 15)
        self.assertEqual(dlg.text.get("1.0", "end-1c"), "180\u00b0 C")
        self.assertEqual(dlg.text.index("insert"), "1.4")
        self.assertIs(dlg.focus_get(), dlg.text)
        dlg.destroy()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class DegreeRightClickMenu(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui_recipes
        self.ui_recipes = ui_recipes
        self.app, self.db = make_app("1280x800+0+0")
        self.db.set_restaurant_name("Sample Kitchen")
        self.rid = self.db.add_recipe("Sample Butter Cookies", portions=24)
        settle(self.app, 20)
        self.app.show(ui_recipes.DishScreen, self.rid, "recipe")
        settle(self.app, 20)
        self.scr = self.app.current

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def test_menu_has_insert_degree_after_select_all(self):
        import tkinter as tk
        e = tk.Entry(self.app)
        self.assertEqual(labels(e), ["Cut", "Copy", "Paste", "Select All", "Insert \u00b0"])
        raw = ui_common.edit_menu_entries(e)
        self.assertIsNone(raw[-2])            # a line above Insert \u00b0

    def test_cross_contact_menu_inserts_at_cursor(self):
        cc = self.scr.cross_entry
        cc.delete("1.0", "end")
        cc.insert("1.0", "Hold at 140 F in the shared warmer")
        cc.mark_set("insert", "1.11")
        cmd = entries(cc)["Insert \u00b0"]
        self.assertIsNotNone(cmd)
        cmd()
        settle(self.app)
        self.assertEqual(cc.get("1.0", "end-1c"), "Hold at 140\u00b0 F in the shared warmer")
        self.assertEqual(cc.index("insert"), "1.12")
        self.assertEqual(self.db.get_recipe(self.rid).get("cross_contact"),
                         "Hold at 140\u00b0 F in the shared warmer")

    def test_notes_and_step_text_menu(self):
        n = self.scr.notes
        n.delete("1.0", "end")
        n.insert("1.0", "180 C")
        n.mark_set("insert", "1.3")
        entries(n)["Insert \u00b0"]()
        self.assertEqual(n.get("1.0", "end-1c"), "180\u00b0 C")
        dlg = self.ui_recipes.StepDialog(self.scr, None)
        settle(self.app)
        dlg.text.insert("1.0", "180 C")
        dlg.text.mark_set("insert", "1.3")
        entries(dlg.text)["Insert \u00b0"]()
        self.assertEqual(dlg.text.get("1.0", "end-1c"), "180\u00b0 C")
        dlg.destroy()

    def test_entry_menu_inserts_at_cursor(self):
        import tkinter as tk
        e = tk.Entry(self.app)
        e.pack()
        e.insert(0, "180 C")
        e.icursor(3)
        settle(self.app)
        entries(e)["Insert \u00b0"]()
        self.assertEqual(e.get(), "180\u00b0 C")

    def test_disabled_and_readonly_menu_item_is_greyed(self):
        import tkinter as tk
        from tkinter import ttk
        t = tk.Text(self.app)
        t.insert("1.0", "180 C")
        t.configure(state="disabled")
        self.assertIsNone(entries(t)["Insert \u00b0"])
        for state in ("disabled", "readonly"):
            e = ttk.Entry(self.app, state=state)
            self.assertIsNone(entries(e)["Insert \u00b0"], state)
        cb = ttk.Combobox(self.app, state="readonly", values=("\u00b0C",))
        self.assertIsNone(entries(cb)["Insert \u00b0"])

    def test_real_popup_menu_lists_insert_degree(self):
        class Ev:
            pass
        ev = Ev()
        ev.widget = self.scr.cross_entry
        ev.x_root = self.scr.cross_entry.winfo_rootx() + 10
        ev.y_root = self.scr.cross_entry.winfo_rooty() + 5
        self.assertEqual(ui_common.show_edit_menu(ev), "break")
        settle(self.app)
        menu = self.scr.cross_entry._edit_menu
        end = menu.index("end")
        items = [menu.entrycget(i, "label") for i in range(end + 1) if menu.type(i) == "command"]
        self.assertIn("Insert \u00b0", items)
        ui_common.close_menu(menu)


if __name__ == "__main__":
    unittest.main()
