"""0.3.19: Conversion Quick Reference additions.

1. The row line under each table (the whole picked row) is bold; the gray hint is not.
2. Meat Cuts tab after Pans & Scoops: IMPS item numbers for Beef, Pork and Lamb (lamb
   weight ranges A to E in lb, em dash where the chart is empty), in the global search.
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def pump(app, n=10):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def open_reference(size="1024x768+0+0"):
    from brigadeos.ui import InventoryScreen
    app, db = make_app(size)
    app.show(InventoryScreen)
    pump(app)
    app.current.open_conversions()
    pump(app, 20)
    return app, db, app.current


def is_bold(widget):
    return "bold" in widget.tk.splitlist(widget.cget("font"))


@gui
class BoldRowLine(unittest.TestCase):
    def test_picked_row_line_is_bold_and_hint_is_not(self):
        app, db, cs = open_reference()
        try:
            tree = cs.trees["Basics"]
            detail = cs.tables[str(tree)]["detail"]
            self.assertFalse(is_bold(detail))
            iid = tree.get_children()[0]
            tree.selection_set(iid)
            pump(app, 4)
            self.assertTrue(is_bold(detail))
            self.assertIn("Item:", detail.cget("text"))
            tree.selection_set(())
            pump(app, 4)
            self.assertEqual(detail.cget("text"), cs.DETAIL_HINT)
            self.assertFalse(is_bold(detail))
        finally:
            app.destroy()

    def test_pans_tab_row_line_is_bold_too(self):
        app, db, cs = open_reference()
        try:
            tree = cs.pan_trees["Hotel Pans"]
            detail = cs.tables[str(tree)]["detail"]
            tree.selection_set(tree.get_children()[0])
            pump(app, 4)
            self.assertTrue(is_bold(detail))
        finally:
            app.destroy()


# ======================================================================
# 2. Meat Cuts tab (IMPS item numbers): Beef, Pork, Lamb
class MeatCutsData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from brigadeos import conversions
        cls.c = conversions
        cls.rows = conversions.load_meat()

    def test_row_counts_match_the_chart(self):
        from collections import Counter
        self.assertEqual(len(self.rows), 262)
        self.assertEqual(Counter(r["species"] for r in self.rows),
                         {"Beef": 128, "Pork": 72, "Lamb": 62})

    def test_every_row_has_species_section_item_name(self):
        import csv
        with open(self.c.MEAT_FILE, newline="", encoding="utf-8") as f:
            raw = list(csv.reader(f))
        width = len(raw[0])
        for i, r in enumerate(raw[1:], 2):
            self.assertEqual(len(r), width, f"line {i}")
        for r in self.rows:
            self.assertIn(r["species"], self.c.MEAT_SPECIES)
            self.assertTrue(r["section"] and r["item"] and r["name"], r)

    def test_item_numbers_stay_text(self):
        items = [r["item"] for r in self.rows]
        for want in ("100", "109A", "112C", "1724", "400A", "4700", "200", "232E", "2772"):
            self.assertIn(want, items)
        first = self.rows[0]
        self.assertEqual((first["species"], first["item"], first["name"]),
                         ("Beef", "100", "Carcass"))

    def test_beef_and_pork_have_no_weight_ranges(self):
        for r in self.rows:
            if r["species"] != "Lamb":
                self.assertEqual([r[k] for k in self.c.MEAT_WEIGHT_KEYS], [""] * 5, r["item"])

    def test_lamb_weight_ranges_and_em_dashes_as_printed(self):
        lamb = {r["item"]: r for r in self.rows if r["species"] == "Lamb"}
        self.assertEqual([lamb["200"][k] for k in self.c.MEAT_WEIGHT_KEYS],
                         ["55\u201365", "65\u201375", "75\u201385", "85\u201395", "95-up"])
        self.assertEqual([lamb["208D"][k] for k in self.c.MEAT_WEIGHT_KEYS],
                         ["1-down", "1-up", "\u2014", "\u2014", "\u2014"])
        self.assertEqual(lamb["238"]["wt_a"], "Amount as Specified")
        self.assertEqual(lamb["2703"]["wt_a"], "Random")
        self.assertEqual(lamb["2710"]["wt_a"], "2\u20133 oz.")
        self.assertEqual(lamb["2772"]["wt_a"], "Not Applicable")
        for r in lamb.values():
            for k in self.c.MEAT_WEIGHT_KEYS:
                self.assertTrue(r[k], (r["item"], k))           # never blank on lamb
                self.assertNotIn(r[k].upper(), ("N/A", "NA"))   # empty is an em dash

    def test_search_finds_item_numbers_and_names(self):
        s = self.c.search_meat
        self.assertEqual([r["name"] for r in s(self.rows, "109a")], ["Rib, Roast-Ready, Special"])
        self.assertTrue(all(r["species"] == "Lamb" for r in s(self.rows, "lamb rack")))
        self.assertTrue(s(self.rows, "lamb rack"))
        self.assertEqual(len(s(self.rows, "beef liver")), 4)
        self.assertEqual(s(self.rows, "scoop"), [])
        self.assertEqual(s(self.rows, ""), [])

    def test_weights_line(self):
        lamb = {r["item"]: r for r in self.rows if r["species"] == "Lamb"}
        self.assertEqual(self.c.meat_weights(lamb["208D"]), "A 1-down, B 1-up")
        beef = self.rows[0]
        self.assertEqual(self.c.meat_weights(beef), "")


@gui
class MeatCutsScreen(unittest.TestCase):
    def test_tab_comes_right_after_pans_and_scoops(self):
        from brigadeos import conversions
        app, db, cs = open_reference()
        try:
            names = [cs.nb.tab(i, "text") for i in range(cs.nb.index("end"))]
            self.assertEqual(names[-2:], ["Pans & Scoops", "Meat Cuts"])
            self.assertEqual(names[:-2], conversions.SECTIONS)
        finally:
            app.destroy()

    def test_species_tables_fit_and_hide_empty_weight_columns(self):
        for size in ("1024x768+0+0", "1366x768+0+0"):
            app, db, cs = open_reference(size)
            try:
                cs.nb.select(len(cs.trees) + 1)
                pump(app, 8)
                for sp, n in (("Beef", 128), ("Pork", 72), ("Lamb", 62)):
                    cs.show_meat_species(sp)
                    pump(app, 8)
                    tree = cs.meat_trees[sp]
                    self.assertEqual(len(tree.get_children()), n)
                    shown = list(tree["displaycolumns"])
                    if sp == "Lamb":
                        self.assertEqual(shown[-5:], ["wt_a", "wt_b", "wt_c", "wt_d", "wt_e"])
                    else:
                        self.assertNotIn("wt_a", shown)
                    self.assertEqual([round(x, 3) for x in tree.xview()], [0.0, 1.0], (sp, size))
            finally:
                app.destroy()

    def test_lamb_row_line_shows_ranges_in_bold(self):
        app, db, cs = open_reference()
        try:
            cs.nb.select(len(cs.trees) + 1)
            cs.show_meat_species("Lamb")
            pump(app, 8)
            tree = cs.meat_trees["Lamb"]
            iid = next(i for i in tree.get_children() if tree.set(i, "item") == "208D")
            tree.selection_set(iid)
            pump(app, 4)
            detail = cs.tables[str(tree)]["detail"]
            text = detail.cget("text")
            self.assertIn("Item #: 208D", text)
            self.assertIn("A (lb): 1-down", text)
            self.assertIn("C (lb): \u2014", text)
            self.assertTrue(is_bold(detail))
        finally:
            app.destroy()

    def test_global_search_lists_meat_and_opens_its_tab(self):
        app, db, cs = open_reference()
        try:
            cs.search_var.set("109A")
            pump(app, 8)
            vals = [cs.results.item(i, "values") for i in cs.results.get_children()]
            self.assertEqual(len(vals), 1)
            self.assertEqual(vals[0][0], "Meat Cuts: Beef")
            self.assertEqual(vals[0][1], "109A Rib, Roast-Ready, Special")
            cs.results.selection_set(cs.results.get_children()[0])
            cs.show_in_tab()
            pump(app, 8)
            self.assertEqual(cs.nb.tab(cs.nb.select(), "text"), "Meat Cuts")
            self.assertEqual(cs.meat_choice.get(), "Beef")
            tree = cs.meat_trees["Beef"]
            self.assertEqual(tree.set(tree.selection()[0], "item"), "109A")
            # a lamb hit opens the Lamb table
            cs.search_var.set("lamb caul")
            pump(app, 8)
            cs.results.selection_set(cs.results.get_children()[0])
            cs.show_in_tab()
            pump(app, 8)
            self.assertEqual(cs.meat_choice.get(), "Lamb")
        finally:
            app.destroy()

    def test_older_tabs_search_unchanged(self):
        app, db, cs = open_reference()
        try:
            cs.search_var.set("scoop")
            pump(app, 8)
            self.assertEqual(len(cs.hits), 12)
            cs.search_var.set("butter")
            pump(app, 8)
            self.assertTrue(all(not str(cs.results.item(i, "values")[0]).startswith("Meat")
                                for i in cs.results.get_children()))
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
