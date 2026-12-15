"""The developer's 0.3.16-beta stress-test fixes (Dec 8 2026):
- typing a Category and then opening its drop-down crashed (focus_get -> KeyError 'popdown');
- the Category / Section drop-down could not be closed without picking a value;
- Category gets a blank first choice (no category) and "Sauce" after "Soup";
- an Insert Above button next to Add Step on the Method list."""
import os
import shutil
import subprocess
import sys
import time
import traceback
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import pdf, rules  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui_common import safe_focus_get  # noqa: E402
from test_031 import dialogs, make_app  # noqa: E402

HAVE_XDOTOOL = shutil.which("xdotool") is not None


def pump(app, t=0.3):
    end = time.time() + t
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def xd(*args):
    subprocess.run(["xdotool", *args], capture_output=True, text=True)


def click(x, y):
    xd("mousemove", str(int(x)), str(int(y)), "click", "1")


def popdown(cb):
    pop = str(cb.tk.call("ttk::combobox::PopdownWindow", str(cb)))
    return pop, bool(int(cb.tk.call("winfo", "ismapped", pop)))


def click_arrow(app, cb):
    click(cb.winfo_rootx() + cb.winfo_width() - 8, cb.winfo_rooty() + cb.winfo_height() // 2)
    pump(app)


class Crash(unittest.TestCase):
    def test_typed_category_then_open_the_dropdown_does_not_crash(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        errs = []
        app.report_callback_exception = lambda *a: errs.append("".join(traceback.format_exception(*a)))
        try:
            for book in (True, False):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                scr = app.current
                cb = scr.category_cb
                cb.focus_force()
                cb.delete(0, "end")
                cb.insert(0, "Other")
                pump(app, 0.1)
                if HAVE_XDOTOOL:
                    click_arrow(app, cb)
                else:
                    cb.tk.call("ttk::combobox::Post", str(cb))
                    pump(app)
                self.assertTrue(popdown(cb)[1], book)
                with self.assertRaises(KeyError):
                    cb.focus_get()                       # the Tk bug is still there ...
                self.assertIsNone(safe_focus_get(cb))    # ... and the helper hides it
                scr.refresh()                            # used to raise KeyError: 'popdown'
                self.assertEqual(db.get_recipe(rid)["category"], "Other", book)
                cb.tk.call("ttk::combobox::Unpost", str(cb))
                pump(app, 0.1)
                cb.event_generate("<FocusOut>")
                pump(app, 0.1)
                # saved, and still there after leaving and reopening the recipe
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                self.assertEqual(app.current.category_var.get(), "Other", book)
                path = os.path.join(__import__("tempfile").mkdtemp(), "r.db")
            self.assertEqual(errs, [])
        finally:
            app.destroy()

    def test_custom_category_survives_closing_the_file(self):
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "r.db")
        db = Database(path)
        a = db.add_recipe("Lyoner", is_uncosted=1)
        b = db.add_recipe("Pork shoulder")
        db.update_recipe(a, category="Other")
        db.update_recipe(b, category="Charcuterie")
        db.close()
        db = Database(path)
        self.assertEqual(db.get_recipe(a)["category"], "Other")
        self.assertEqual(db.get_recipe(b)["category"], "Charcuterie")


class CategoryList(unittest.TestCase):
    def test_sauce_comes_right_after_soup_and_blank_is_first(self):
        cats = rules.RECIPE_CATEGORIES
        self.assertEqual(cats[cats.index("Soup") + 1], "Sauce")
        self.assertEqual(cats.count("Soup"), 1)
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        try:
            for book in (True, False):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                db.update_recipe(rid, category="Pork")
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                vals = list(app.current.category_cb.cget("values"))
                self.assertEqual(vals[0], "", book)
                self.assertEqual(vals[1:], cats, book)
        finally:
            app.destroy()

    def test_blank_choice_clears_the_category_on_both_pages(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        try:
            for book in (True, False):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                db.update_recipe(rid, category="Pork")
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                cb = app.current.category_cb
                cb.current(0)                              # pick the blank first choice
                cb.event_generate("<<ComboboxSelected>>")
                pump(app, 0.1)
                self.assertEqual(cb.get(), "", book)
                self.assertIsNone(db.get_recipe(rid)["category"], book)
        finally:
            app.destroy()


@unittest.skipUnless(HAVE_XDOTOOL, "needs xdotool")
class DismissDropdown(unittest.TestCase):
    def _open(self, book=True):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
        db.update_recipe(rid, category="Pork", section="Mains")
        app.show(BookScreen if book else DishScreen, rid, "recipe")
        pump(app)
        return app, db, rid, app.current

    def test_escape_and_click_outside_close_category_and_section_unchanged(self):
        for book in (True, False):
            app, db, rid, scr = self._open(book)
            try:
                for name in ("category_cb", "section_cb"):
                    cb = getattr(scr, name)
                    before = cb.get()
                    cb.focus_force()
                    pump(app, 0.1)
                    click_arrow(app, cb)
                    self.assertTrue(popdown(cb)[1], (book, name, "opens"))
                    xd("key", "Escape")
                    pump(app)
                    self.assertFalse(popdown(cb)[1], (book, name, "Esc closes"))
                    self.assertEqual(cb.get(), before, (book, name))

                    click_arrow(app, cb)
                    self.assertTrue(popdown(cb)[1], (book, name, "reopens"))
                    click(app.winfo_rootx() + 950, app.winfo_rooty() + 650)   # empty area
                    pump(app)
                    self.assertFalse(popdown(cb)[1], (book, name, "outside click closes"))
                    self.assertEqual(cb.get(), before, (book, name))
                r = db.get_recipe(rid)
                self.assertEqual((r["category"], r["section"]), ("Pork", "Mains"), book)
            finally:
                app.destroy()

    def test_picking_a_value_still_works(self):
        app, db, rid, scr = self._open(True)
        try:
            cb = scr.category_cb
            click_arrow(app, cb)
            pop, _ = popdown(cb)
            vals = list(cb.cget("values"))
            i = vals.index("Sauce")
            lb = pop + ".f.l"
            bbox = cb.tk.call(lb, "bbox", i)
            lx = int(cb.tk.call("winfo", "rootx", lb)) + int(bbox[0]) + 5
            ly = int(cb.tk.call("winfo", "rooty", lb)) + int(bbox[1]) + int(bbox[3]) // 2
            click(lx, ly)
            pump(app)
            self.assertFalse(popdown(cb)[1])
            self.assertEqual(cb.get(), "Sauce")
            self.assertEqual(db.get_recipe(rid)["category"], "Sauce")
        finally:
            app.destroy()


class InsertAboveButton(unittest.TestCase):
    def _steps(self, db, rid):
        return [(s["text"], s["temp"], s["time"]) for s in db.list_steps(rid)]

    def _fill(self, dlg, text):
        dlg.text.insert("1.0", text)
        dlg.save_btn.invoke()

    def test_button_sits_next_to_add_step_on_both_pages(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        try:
            for book in (True, False):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                bar = app.current.step_bar
                labels = [str(w.cget("text")) for w in bar.pack_slaves()]
                self.assertEqual(labels[:2], ["Add Step", "Insert Above"], book)
        finally:
            app.destroy()

    def test_insert_above_selected_or_top_and_add_step_appends(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        try:
            for book in (True, False):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                db.add_step(rid, "Sear", 200, "°C", 5, "minutes")
                db.add_step(rid, "Simmer", 90, "°C", 60, "minutes")
                db.add_step(rid, "Chill", 4, "°C", 12, "hours")
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                pump(app, 0.1)
                scr = app.current
                btn = scr.step_buttons["Insert Above"]

                # above the selected step (Simmer)
                ids = list(scr.steps.get_children())
                scr.steps.selection_set(ids[1])
                btn.invoke()
                pump(app, 0.1)
                (dlg,) = dialogs(app)
                self.assertEqual(dlg.title(), "Insert Step Above")
                self._fill(dlg, "Bloom spices")
                pump(app, 0.1)
                self.assertEqual([t for t, _, _ in self._steps(db, rid)],
                                 ["Sear", "Bloom spices", "Simmer", "Chill"], book)

                # nothing selected: at the top
                scr.steps.selection_remove(*scr.steps.selection())
                btn.invoke()
                pump(app, 0.1)
                (dlg,) = dialogs(app)
                self._fill(dlg, "Prep the pork")
                pump(app, 0.1)
                self.assertEqual([t for t, _, _ in self._steps(db, rid)],
                                 ["Prep the pork", "Sear", "Bloom spices", "Simmer", "Chill"],
                                 book)

                # Add Step still appends
                scr.step_buttons["Add Step"].invoke()
                pump(app, 0.1)
                (dlg,) = dialogs(app)
                self._fill(dlg, "Slice")
                pump(app, 0.1)
                got = self._steps(db, rid)
                self.assertEqual([t for t, _, _ in got],
                                 ["Prep the pork", "Sear", "Bloom spices", "Simmer", "Chill",
                                  "Slice"], book)
                # temps and times stayed with their steps
                self.assertEqual([(t, temp, tm) for t, temp, tm in got if t != "Prep the pork"
                                  and t not in ("Bloom spices", "Slice")],
                                 [("Sear", 200.0, 5.0), ("Simmer", 90.0, 60.0),
                                  ("Chill", 4.0, 12.0)], book)
                # the list shows the new order, numbered 1..n
                shown = [scr.steps.item(i, "values")[:2] for i in scr.steps.get_children()]
                self.assertEqual([str(v[0]) for v in shown], ["1", "2", "3", "4", "5", "6"])
                self.assertEqual([str(v[1]) for v in shown][:2], ["Prep the pork", "Sear"])

                # PDF order matches
                import tempfile
                p = os.path.join(tempfile.mkdtemp(), "m.pdf")
                pdf.recipe_pdf(db, rid, p)
                text = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True,
                                      text=True).stdout
                pos = [text.index(t) for t in ("Prep the pork", "Sear", "Bloom spices", "Simmer",
                                               "Chill", "Slice")]
                self.assertEqual(pos, sorted(pos), book)
        finally:
            app.destroy()

    def test_insert_above_with_no_steps_adds_the_first_step(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            rid = db.add_recipe("Empty")
            app.show(DishScreen, rid, "recipe")
            pump(app, 0.1)
            app.current.step_buttons["Insert Above"].invoke()
            pump(app, 0.1)
            (dlg,) = dialogs(app)
            self._fill(dlg, "Only step")
            pump(app, 0.1)
            self.assertEqual([s["text"] for s in db.list_steps(rid)], ["Only step"])
        finally:
            app.destroy()



class CategoryRename(unittest.TestCase):
    """Dec 8 2026: Chicken -> Poultry, Bread -> Bread/Pastry, once per file at DB open."""

    def _old_file(self):
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        db = Database(path)
        ids = {}
        for name, cat in (("Roast chicken", "Chicken"), ("Sourdough", "  bread "),
                          ("Upper", "CHICKEN"), ("Custom", "Chicken wings"),
                          ("Bread pudding", "Bread pudding"), ("Soup", "Soup"),
                          ("None", None)):
            rid = db.add_recipe(name)
            if cat is not None:
                db.conn.execute("UPDATE recipes SET category=? WHERE id=?", (cat, rid))
            ids[name] = rid
        # make it look like a file saved before the rename
        db.conn.execute("DELETE FROM settings WHERE key='recipe_categories_renamed'")
        db.conn.commit()
        db.close()
        return path, ids

    def _cats(self, db, ids):
        return {n: db.get_recipe(i)["category"] for n, i in ids.items()}

    def test_old_chicken_and_bread_are_renamed_once_and_nothing_else(self):
        path, ids = self._old_file()
        db = Database(path)
        self.assertEqual(self._cats(db, ids), {
            "Roast chicken": "Poultry", "Sourdough": "Bread/Pastry", "Upper": "Poultry",
            "Custom": "Chicken wings", "Bread pudding": "Bread pudding", "Soup": "Soup",
            "None": None})
        # typed again later: left alone on the next open
        db.update_recipe(ids["Custom"], category="Chicken")
        db.close()
        db = Database(path)
        self.assertEqual(db.get_recipe(ids["Custom"])["category"], "Chicken")
        self.assertEqual(db.get_recipe(ids["Roast chicken"])["category"], "Poultry")
        db.close()

    def test_new_file_is_marked_so_a_typed_chicken_is_kept(self):
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "new.db")
        db = Database(path)
        rid = db.add_recipe("Wings")
        db.update_recipe(rid, category="Chicken")
        db.close()
        db = Database(path)
        self.assertEqual(db.get_recipe(rid)["category"], "Chicken")
        db.close()


if __name__ == "__main__":
    unittest.main()
