# Conversion Quick Reference: the data file and the read-only screen.
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import conversions  # noqa: E402


class ConversionData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = conversions.load_rows()

    def test_file_parses_every_row(self):
        with open(conversions.DATA_FILE, newline="", encoding="utf-8") as f:
            raw = list(csv.reader(f))
        width = len(raw[0])
        for i, r in enumerate(raw[1:], 2):
            self.assertEqual(len(r), width, f"line {i}: {r}")
        self.assertEqual(len(self.rows), len(raw) - 1)
        for r in self.rows:
            self.assertIn(r["section"], conversions.SECTIONS, r)
            self.assertTrue(r["item"], r)
            self.assertIn(r["source"], conversions.SOURCES, r)
            for k in conversions.NUMBER_FIELDS:
                if r[k] is not None:
                    self.assertGreater(r[k], 0, (r["item"], k))
            if r["section"] != "Basics":
                self.assertTrue(r["oz_cup"] or r["raw_oz_cup"] or r["each_oz"]
                                or r["equals"] or r["notes"], r)

    def test_every_tab_has_rows(self):
        for sec in conversions.SECTIONS:
            self.assertTrue(any(r["section"] == sec for r in self.rows), sec)

    def test_oz_per_cup_times_cups_per_lb_is_about_16(self):
        checked = 0
        for r in self.rows:
            if r["oz_cup"] and r["cups_lb"]:
                checked += 1
                # sources round cups per lb (1.5 instead of 1.45), so allow 0.6
                self.assertAlmostEqual(r["oz_cup"] * r["cups_lb"], 16, delta=0.6,
                                       msg=r["item"])
            if r["raw_oz_cup"] and r["raw_cups_lb"]:
                checked += 1
                self.assertAlmostEqual(r["raw_oz_cup"] * r["raw_cups_lb"], 16, delta=0.6,
                                       msg=r["item"])
        self.assertGreater(checked, 100)

    def test_spice_tbsp_and_oz_agree(self):
        for r in self.rows:
            if r["section"] == "Herbs & Spices" and r["oz_cup"] and r["tbsp_oz"]:
                self.assertAlmostEqual(r["oz_cup"] * r["tbsp_oz"], 16, delta=0.15,
                                       msg=r["item"])
            if r["oz_cup"] and r["oz_tbsp"]:
                self.assertAlmostEqual(r["oz_cup"], 16 * r["oz_tbsp"], delta=0.1,
                                       msg=r["item"])

    def find(self, item):
        hits = [r for r in self.rows if r["item"] == item]
        self.assertEqual(len(hits), 1, item)
        return hits[0]

    def test_averages(self):
        avg = "Average of Gisslen and Book of Yields"
        for item, g, b in (("Baking powder", 8.0, 6.90), ("Baking soda", 9.12, 8.40),
                           ("Salt table", 10.56, 10.32)):
            r = self.find(item)
            self.assertEqual(r["source"], avg, item)
            self.assertAlmostEqual(r["oz_cup"], round((g + b) / 2, 2), places=2, msg=item)
        self.assertEqual(self.find("Baking powder")["oz_cup"], 7.45)
        self.assertEqual(self.find("Baking soda")["oz_cup"], 8.76)
        tartar = self.find("Cream of tartar")
        self.assertEqual((tartar["oz_cup"], tartar["source"]), (6.50, "Book of Yields 8e"))
        self.assertIn("Gisslen", tartar["notes"])

    def test_garlic_and_book_preferred(self):
        self.assertEqual(self.find("Garlic powder")["oz_cup"], 3.70)
        self.assertEqual(self.find("Garlic granulated")["oz_cup"], 6.02)
        self.assertEqual(self.find("Ginger ground")["source"], "Book of Yields 8e")
        self.assertEqual(self.find("Chile flakes red")["oz_cup"], 2.71)

    def test_grams_per_cup(self):
        self.assertEqual(self.find("Butter")["g_cup"], round(8 * 28.35))
        self.assertEqual(self.find("Parmesan grated dry")["g_cup"], round(3.4 * 28.35))
        self.assertEqual(self.find("White rice long grain")["g_cup"], round(6.5 * 28.35))

    def test_search_across_tabs(self):
        hits = conversions.search(self.rows, "rice")
        self.assertGreater(len({h["section"] for h in hits}), 1)
        self.assertEqual(len(conversions.search(self.rows, "")), len(self.rows))
        self.assertEqual(conversions.search(self.rows, "zzzz"), [])


# ---- the screen: columns fit the window, and the full row shows under the table ----------
import time  # noqa: E402

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY, "needs a display")
class ConversionScreenLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from brigadeos import ui_common
        ui_common.HEADLESS_DIALOGS = True
        cls.tmp = tempfile.mkdtemp()
        os.environ["BRIGADEOS_DB"] = os.path.join(cls.tmp, "conv.db")

    def open(self, size):
        from brigadeos.db import Database
        from brigadeos.ui import App, InventoryScreen
        db = Database()
        db.set_currency("$")
        app = App(db)
        app.geometry(size + "+0+0")
        self.pump(app, 30)
        app.show(InventoryScreen)
        self.pump(app)
        app.current.open_conversions()
        self.pump(app, 20)
        return app, app.current

    @staticmethod
    def pump(app, n=10):
        for _ in range(n):
            app.update()
            time.sleep(0.02)

    def assert_fits(self, tree, label):
        first, last = tree.xview()
        self.assertEqual((round(first, 3), round(last, 3)), (0.0, 1.0),
                         f"{label}: needs sideways scrolling")
        shown = tree["displaycolumns"]
        if shown == ("#all",) or shown == "#all":
            shown = tree["columns"]
        total = sum(int(tree.column(k, "width")) for k in shown)
        self.assertLessEqual(total, tree.winfo_width(), f"{label}: columns wider than table")

    def test_every_tab_fits_without_sideways_scrolling(self):
        for size in ("1024x768", "1366x768"):
            app, cs = self.open(size)
            try:
                for i, sec in enumerate(cs.trees):
                    cs.nb.select(i)
                    self.pump(app, 8)
                    self.assert_fits(cs.trees[sec], f"{sec} at {size}")
                cs.search_var.set("butter")
                self.pump(app, 8)
                self.assert_fits(cs.results, f"search at {size}")
            finally:
                app.destroy()

    def test_selected_row_shows_its_full_note_below(self):
        app, cs = self.open("1024x768")
        try:
            cs.nb.select(1)
            self.pump(app, 8)
            tree = cs.trees["Baking & Dry Goods"]
            iid = next(i for i in tree.get_children() if tree.set(i, "item") == "Salt table")
            tree.selection_set(iid)
            self.pump(app, 4)
            text = cs.tables[str(tree)]["detail"].cget("text")
            note = tree.set(iid, "notes")
            self.assertTrue(note)
            self.assertIn(note, text)
            self.assertIn("Salt table", text)
            # read-only: the table itself is not editable
            self.assertEqual(str(tree.cget("selectmode")), "browse")
        finally:
            app.destroy()

    def test_search_still_opens_the_tab_on_double_click(self):
        app, cs = self.open("1024x768")
        try:
            cs.search_var.set("paprika")
            self.pump(app, 8)
            self.assertTrue(cs.hits)
            cs.results.selection_set("0")
            cs.show_in_tab()
            self.pump(app, 8)
            self.assertEqual(cs.search_var.get(), "")
            sec = cs.nb.tab(cs.nb.select(), "text")
            self.assertEqual(sec, cs.hits[0]["section"])
            tree = cs.trees[sec]
            self.assertTrue(tree.selection())
            self.assertIn("Paprika", " ".join(str(v) for v in tree.item(
                tree.selection()[0], "values")))
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
