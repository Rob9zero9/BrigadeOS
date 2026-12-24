"""0.3.26-beta: Poultry on the Meat Cuts tab.

The locked list is 33 rows. Poultry (33) sits after Lamb. Columns are
Section, Item #, USDA #, Product Name. Beef, Pork and Lamb keep NAMP #.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from test_0319_conversions import open_reference, pump  # noqa: E402
from test_032 import gui  # noqa: E402

# Locked poultry list approved for the Meat Cuts tab (section, Item #, USDA #, name, details).
LOCKED = [
    ("Chicken", "P1002", "70102", "Whole Chicken WOG", "Whole, no giblets"),
    ("Chicken", "P1005", "70204", "8-Piece Cut Chicken", "Bone-in skin-on"),
    ("Chicken", "P1015", "", "Breast Half without Ribs", "Bone-in skin-on. USDA cross-reference gives P1015 no USDA style number."),
    ("Chicken", "-", "70704", "Breast, Boneless/Skinless", "USDA 70704 is the boneless split breast without rib meat; 70704-22 is boneless and skinless. No NAMP P-code."),
    ("Chicken", "P1016", "70705", "Airline Breast", "Boneless, skin-on, first wing joint attached"),
    ("Chicken", "P1017", "70801", "Tenderloin, Whole", "Boneless skinless"),
    ("Chicken", "P1030", "70901", "Leg Quarter", "Bone-in skin-on"),
    ("Chicken", "P1033", "71101", "Thigh", "Bone-in skin-on or boneless skinless"),
    ("Chicken", "P1035", "71201", "Drumstick", "Bone-in skin-on"),
    ("Chicken", "P1036", "71301", "Wing, Whole", ""),
    ("Chicken", "P1037", "71304", "Wing Drummette", ""),
    ("Chicken", "P1038", "71305", "Wing Mid Joint (Flat)", ""),
    ("Chicken", "P1039", "71306", "Wingtip", ""),
    ("Chicken", "P1040", "71303", "V-Wing", ""),
    ("Chicken", "P1045", "72001", "Liver", ""),
    ("Chicken", "P1044", "71901", "Gizzard", ""),
    ("Chicken", "P1041", "71404", "Back", ""),
    ("Cornish Hen", "P1500", "", "Rock Cornish Game Hen", ""),
    ("Turkey", "P2000", "80101", "Young Turkey", ""),
    ("Turkey", "P2010", "80701", "Young Turkey Breast Quarter", ""),
    ("Turkey", "P2033", "81101", "Young Turkey Thigh", "Sometimes smoked turkey thighs replace ham hocks"),
    ("Turkey", "P2035", "81201", "Young Turkey Drumstick", "Sometimes smoked turkey legs replace ham hocks"),
    ("Duck", "P3100", "", "Roaster Duckling", ""),
    ("Duck", "P3001", "", "Whole Duckling with Giblets", ""),
    ("Duck", "P3002", "", "Whole Ducklings without Giblets, WOG", ""),
    ("Duck", "P3015", "", "Duck Breast, Boneless", "Guide name: Duckling Breast Half without Ribs. Boneless is the form kitchens buy."),
    ("Duck", "P3046", "", "Duck Foie Gras", ""),
    ("Goose", "P4001", "", "Whole Goose with Giblets", ""),
    ("Goose", "P4045", "", "Goose Liver", ""),
    ("Squab", "P6001", "", "Whole Squab (Young Pigeon) with Giblets", ""),
    ("Quail", "P7001", "", "Whole Quail", ""),
    ("Pheasant", "P7202", "", "Whole Pheasant", ""),
    ("Pheasant", "P7300", "", "Young Pheasant", ""),
]

class PoultryData(unittest.TestCase):
    def test_thirty_three_rows_match_the_locked_list(self):
        from brigadeos import conversions
        rows = conversions.load_poultry()
        self.assertEqual(len(rows), 33)
        self.assertEqual(len(LOCKED), 33)
        got = [(r["section"], r["item"], r["usda"], r["name"], r["details"]) for r in rows]
        self.assertEqual(got, LOCKED)
        names = [r["name"] for r in rows]
        for dropped in ("Boneless Turkey Roll", "Ground Turkey"):
            self.assertNotIn(dropped, names)
        # bird-type rows that repeated a whole bird are not on the list
        self.assertNotIn("P3000", [r["item"] for r in rows])
        self.assertNotIn("P4000", [r["item"] for r in rows])
        self.assertNotIn("P6000", [r["item"] for r in rows])
        self.assertNotIn("P7000", [r["item"] for r in rows])
        self.assertNotIn("P7200", [r["item"] for r in rows])
        beef = conversions.load_meat()
        self.assertEqual(len(beef), 262)

    def test_search_finds_poultry_by_bird_code_and_usda(self):
        from brigadeos import conversions
        rows = conversions.load_poultry()
        s = conversions.search_poultry
        chicken = s(rows, "chicken")
        self.assertEqual(len(chicken), 17)
        self.assertTrue(all(r["section"] == "Chicken" for r in chicken))
        self.assertEqual([r["name"] for r in s(rows, "P3015")], ["Duck Breast, Boneless"])
        self.assertEqual([r["name"] for r in s(rows, "70704")], ["Breast, Boneless/Skinless"])
        self.assertEqual([r["name"] for r in s(rows, "cornish")], ["Rock Cornish Game Hen"])
        self.assertEqual(s(rows, ""), [])

    def test_no_forbidden_name(self):
        forbidden = ("Der" + "rek").lower()
        for rel in (
            "brigadeos/data/poultry_cuts.csv",
            "brigadeos/conversions.py",
            "brigadeos/ui_conversions.py",
            "tests/test_0326_poultry.py",
            "CHANGELOG.md",
        ):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                self.assertNotIn(forbidden, fh.read().lower(), rel)


@gui
class PoultryScreen(unittest.TestCase):
    def test_poultry_button_after_lamb_and_rows_match(self):
        from brigadeos import conversions
        app, db, cs = open_reference()
        try:
            cs.nb.select(len(cs.trees) + 1)
            pump(app, 8)
            self.assertIn("Poultry", cs.meat_buttons)
            self.assertEqual(cs.meat_buttons["Poultry"].cget("text"), "Poultry (33)")
            # button order on the Show bar: Beef, Pork, Lamb, Poultry
            bar = cs.meat_buttons["Lamb"].master
            labels = [c.cget("text") for c in bar.winfo_children()
                      if c.winfo_class() == "Radiobutton"]
            self.assertEqual(labels, ["Beef (128)", "Pork (72)", "Lamb (62)", "Poultry (33)"])

            cs.show_meat_species("Poultry")
            pump(app, 8)
            tree = cs.meat_trees["Poultry"]
            self.assertEqual(len(tree.get_children()), 33)
            heads = [lab.cget("text").replace("\n", " ")
                     for lab in cs.tables[str(tree)]["labels"].values()]
            # labels follow column order
            cols = cs.tables[str(tree)]["cols"]
            self.assertEqual([c[1] for c in cols],
                             ["Section", "Item #", "USDA #", "Product Name"])
            shown = []
            for iid in tree.get_children():
                shown.append(tuple(str(v) for v in tree.item(iid, "values")))
            want = [(sec, item, usda, name) for sec, item, usda, name, _det in LOCKED]
            self.assertEqual(shown, want)
            self.assertEqual(cs.meat_note.cget("text"), conversions.POULTRY_NOTE)

            # details panel shows the detail text when the row has it
            tree.selection_set("Poultry|4")  # Airline Breast
            pump(app, 4)
            detail = cs.tables[str(tree)]["detail"].cget("text")
            self.assertIn("Item #: P1016", detail)
            self.assertIn("USDA #: 70705", detail)
            self.assertIn("Details: Boneless, skin-on, first wing joint attached", detail)

            # a row with no detail does not add a Details line
            tree.selection_set("Poultry|19")  # Young Turkey Breast Quarter
            pump(app, 4)
            detail = cs.tables[str(tree)]["detail"].cget("text")
            self.assertIn("Item #: P2010", detail)
            self.assertNotIn("Details:", detail)

            # blank USDA is left out of the detail line
            tree.selection_set("Poultry|25")  # Duck Breast, Boneless
            pump(app, 4)
            detail = cs.tables[str(tree)]["detail"].cget("text")
            self.assertIn("Item #: P3015", detail)
            self.assertNotIn("USDA #:", detail)
            self.assertIn("Details: Guide name: Duckling Breast Half without Ribs.", detail)

            # beef still uses NAMP #
            cs.show_meat_species("Beef")
            pump(app, 6)
            beef = cs.meat_trees["Beef"]
            beef_cols = [c[1] for c in cs.tables[str(beef)]["cols"]]
            self.assertIn("NAMP #", beef_cols)
            self.assertNotIn("USDA #", beef_cols)
            self.assertEqual(len(beef.get_children()), 128)
        finally:
            app.destroy()

    def test_search_opens_the_poultry_row(self):
        app, db, cs = open_reference()
        try:
            cs.search_var.set("P3015")
            pump(app, 8)
            vals = [cs.results.item(i, "values") for i in cs.results.get_children()]
            poultry = [v for v in vals if str(v[0]) == "Meat Cuts: Poultry"]
            self.assertEqual(len(poultry), 1)
            self.assertEqual(poultry[0][1], "P3015 Duck Breast, Boneless")
            iid = next(i for i in cs.results.get_children()
                       if cs.results.item(i, "values")[0] == "Meat Cuts: Poultry")
            cs.results.selection_set(iid)
            cs.show_in_tab()
            pump(app, 8)
            self.assertEqual(cs.nb.tab(cs.nb.select(), "text"), "Meat Cuts")
            self.assertEqual(cs.meat_choice.get(), "Poultry")
            tree = cs.meat_trees["Poultry"]
            self.assertEqual(tree.set(tree.selection()[0], "item"), "P3015")
        finally:
            app.destroy()



class BugReportEmail(unittest.TestCase):
    """0.3.26-beta: cooks without a GitHub account can email bug reports."""
    EMAIL = "brigadeos.app@gmail.com"

    def read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_help_text_and_readme_and_changelog_give_the_email(self):
        from brigadeos import ui_help
        self.assertIn(self.EMAIL, ui_help.BUG_REPORT)
        self.assertIn("GitHub account", ui_help.BUG_REPORT)
        self.assertIn(self.EMAIL, self.read("README.md"))
        log = self.read("CHANGELOG.md")
        self.assertIn("## 0.3.26-beta (not released)", log)
        self.assertIn(self.EMAIL, log.split("## 0.3.25-beta")[0])
        forbidden = ("Der" + "rek").lower()
        for rel in ("brigadeos/ui_help.py", "README.md", "CHANGELOG.md"):
            self.assertNotIn(forbidden, self.read(rel).lower(), rel)


@gui
class BugReportEmailScreen(unittest.TestCase):
    def test_how_to_use_page_shows_the_email_near_the_top(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_help import HowToScreen
        app, db, cs = open_reference()
        try:
            app.show(HomeScreen)
            pump(app, 6)
            app.show(HowToScreen)
            pump(app, 10)
            page = app.current.page
            texts = []
            for w in page.winfo_children():
                if w.winfo_class() == "Label":
                    texts.append(w.cget("text"))
            joined = " ".join(texts)
            self.assertIn("Found a bug?", texts)
            self.assertIn("brigadeos.app@gmail.com", joined)
            self.assertLess(texts.index("Found a bug?"), texts.index("Set it up in this order"))
            lab = next(w for w in page.winfo_children()
                       if w.winfo_class() == "Label" and "brigadeos.app@gmail.com" in w.cget("text"))
            self.assertTrue(lab.winfo_ismapped())
            # near the top of the page, no scrolling needed
            self.assertLess(lab.winfo_y(), 300)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
