# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.6-beta: Title Case labels and headers that fit; Yield % on the Cost Card (Unit Cost is
the EP cost); Inventory > Yields reference page; Baker's Percentage calculator; buying by
volume; btl, keg and half keg; pack size drop-down; bar cost per pour and per beer; SDS on
chemicals; the toque app icon; the Settings credit line."""
import csv
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import __version__, bakers, costing, pdf, rules, sds, units  # noqa: E402
from brigadeos.db import Database, SCHEMA_VERSION, clean_yield  # noqa: E402
from brigadeos.labels import heading_width, title_case  # noqa: E402
from test_031 import dialogs, make_app, texts  # noqa: E402
from test_032 import _walk, gui  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def mem_db():
    db = Database(":memory:")
    db.set_currency("$")
    return db


def file_db():
    db = Database(os.path.join(tempfile.mkdtemp(), "brigadeos.db"))
    db.set_currency("$")
    return db


# ======================================================================
class Version(unittest.TestCase):
    def test_version_is_0_3_6_beta(self):
        # 0.3.7 moved the version on; 0.3.6 stays in the CHANGELOG and its file layout (8)
        # still opens.
        nums = tuple(int(n) for n in __version__.split("-")[0].split("."))
        self.assertGreaterEqual(nums, (0, 3, 6))      # by number: 0.3.10 is after 0.3.6
        self.assertIn("0.3.6-beta", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertGreaterEqual(SCHEMA_VERSION, 8)


# ======================================================================
class TitleCase(unittest.TestCase):
    def test_labels_and_headers(self):
        cases = {"Main item": "Main Item", "Unit cost": "Unit Cost", "Menu item": "Menu Item",
                 "Unit qty": "Unit Qty", "Price per unit": "Price per Unit",
                 "Vendor sells by": "Vendor Sells By", "On hand": "On Hand",
                 "Q-factor %": "Q-Factor %", "COGS %": "COGS %", "Yield %": "Yield %",
                 "Gross Profit (at menu price)": "Gross Profit (At Menu Price)",
                 "Cost per kg": "Cost per kg", "Purchase weight or volume":
                 "Purchase Weight or Volume", "SDS sheet": "SDS Sheet", "#": "#", "": ""}
        for raw, want in cases.items():
            self.assertEqual(title_case(raw), want, raw)

    def test_a_long_hint_in_brackets_is_left_as_written(self):
        self.assertEqual(title_case("Main item (the ingredient you size the batch on)"),
                         "Main Item (the ingredient you size the batch on)")

    def test_title_case_never_changes_the_words_only_capitals(self):
        for raw in ("Price / cost", "Restaurant or kitchen name (optional)", "Hold at"):
            self.assertEqual(title_case(raw).lower(), raw.lower())

    def test_heading_width_fallback_fits_longer_titles(self):
        self.assertGreater(heading_width("Main Item"), heading_width("Main"))


# ======================================================================
class CostCardYieldAndEP(unittest.TestCase):
    def setUp(self):
        self.db = mem_db()
        db = self.db
        self.onion = db.add_item(dict(area="Cold", description="Onions", unit="kg", price=3,
                                      purchase_weight=1, weight_unit="kg", yield_pct=80))
        self.salt = db.add_item(dict(area="Dry", description="Salt", unit="kg", price=1,
                                     purchase_weight=1, weight_unit="kg"))
        self.stock = db.add_item(dict(area="House-Made", description="Stock", unit="L",
                                      cost_per=2, cost_basis="L"))
        self.r = db.add_recipe("Soup", portions=4)
        db.add_costed_line(self.r, self.onion, 400, "g")
        db.add_costed_line(self.r, self.salt, 10, "g")
        db.add_costed_line(self.r, self.stock, 1, "L")
        db.add_text_line(self.r, "Water", 500, "mL")

    def test_each_line_carries_the_items_own_yield(self):
        card = costing.cost_card(self.db, self.r)
        by = {c["name"]: c for c in card["lines"]}
        self.assertEqual(by["Onions"]["yield_pct"], 80)
        self.assertEqual(by["Salt"]["yield_pct"], 100)      # blank Yield % = no waste
        self.assertIsNone(by["Stock"]["yield_pct"])           # House-Made: no Yield %
        self.assertIsNone(by["Water"]["yield_pct"])           # uncosted line

    def test_unit_cost_is_the_ep_cost(self):
        # Onions $3.00/kg AP at 80%: 3.00 / 0.80 = $3.75/kg EP. 400 g = 0.4 x 3.75 = $1.50.
        card = costing.cost_card(self.db, self.r)
        on = [c for c in card["lines"] if c["name"] == "Onions"][0]
        self.assertAlmostEqual(on["unit_cost"] * 1000, 3.75)      # unit cost per g -> per kg
        self.assertAlmostEqual(on["total"], 1.50)
        self.assertAlmostEqual(rules.ep_price_per_unit(self.db.get_item(self.onion)), 3.75)

    def test_cost_card_pdf_has_the_yield_column_and_the_ep_note(self):
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        pdf.cost_card_pdf(self.db, self.r, path)
        data = open(path, "rb").read()
        for needle in (b"Yield %", b"Amount", b"Unit Cost", b"Total Cost",
                       b"(80)", b"(100)", b"Unit Cost is the EP cost"):
            self.assertIn(needle, data)


@gui
class CostCardScreen(unittest.TestCase):
    def test_columns_titles_fit_and_yield_shows(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        on = db.add_item(dict(area="Cold", description="Onions", unit="kg", price=3,
                              purchase_weight=1, weight_unit="kg", yield_pct=80))
        r = db.add_recipe("Soup", portions=4)
        lid = db.add_costed_line(r, on, 400, "g")
        db.update_recipe(r, main_line_id=lid)
        app.show(DishScreen, r, "cost"); app.update()
        tree = app.current.lines
        heads = [tree.heading(c, "text") for c in tree["columns"]]
        self.assertEqual(heads, ["Ingredient", "Amount", "Yield %", "Unit Cost",
                                 "Total Cost", "Main Item"])
        spec = ttk.Style(tree).lookup("Treeview.Heading", "font")
        font = tkfont.Font(root=tree, font=spec)
        for c in tree["columns"]:
            self.assertGreaterEqual(int(tree.column(c, "width")),
                                    font.measure(tree.heading(c, "text")), c)
        vals = tree.item(str(lid), "values")
        self.assertEqual(vals[2], "80")
        self.assertEqual(vals[3], "$0.0037/g")       # $3.75/kg EP = $0.00375 a gram
        self.assertTrue(any("Unit Cost is the EP cost" in t for t in texts(app.current)))
        app.destroy()

    def test_every_list_on_every_screen_has_title_case_headers_that_fit(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_recipes import RecipeListScreen
        from brigadeos.ui_yields import YieldsScreen
        app, db = make_app()
        for screen, args in ((InventoryScreen, ()), (CountScreen, ()), (OrderScreen, ()),
                             (RecipeListScreen, ("cost",)), (YieldsScreen, ())):
            app.show(screen, *args); app.update()
            trees = [w for w in _walk(app.current) if w.winfo_class() == "Treeview"]
            self.assertTrue(trees, screen.__name__)
            for tree in trees:
                font = tkfont.Font(root=tree, font=ttk.Style(tree).lookup(
                    "Treeview.Heading", "font"))
                for c in tree["columns"]:
                    t = tree.heading(c, "text")
                    self.assertEqual(t, title_case(t), (screen.__name__, t))
                    self.assertGreaterEqual(int(tree.column(c, "width")), font.measure(t),
                                            (screen.__name__, t))
        app.destroy()


# ======================================================================
class YieldsData(unittest.TestCase):
    def test_seeded_once_in_three_categories(self):
        db = mem_db()
        rows = db.list_yields()
        self.assertEqual(len(rows), 130)
        self.assertEqual({r["category"] for r in rows}, set(rules.YIELD_CATEGORIES))
        self.assertEqual(rules.YIELD_CATEGORIES,
                         ["Meats & Seafood", "Fruits & Vegetables", "Pastas & Grains"])

    def test_trim_is_never_over_100_and_cooked_has_its_own_column(self):
        db = mem_db()
        for r in db.list_yields():
            self.assertTrue(r["trim_pct"] is not None or r["cooked_pct"] is not None, r)
            if r["trim_pct"] is not None:
                self.assertTrue(0 < r["trim_pct"] <= 100, r)
        cooked = db.list_yields("Pastas & Grains")
        self.assertTrue(all(r["cooked_pct"] and r["trim_pct"] is None for r in cooked))
        self.assertTrue(any(r["cooked_pct"] > 100 for r in cooked))

    def test_only_a_few_common_fish(self):
        db = mem_db()
        names = [r["item"] for r in db.list_yields("Meats & Seafood")]
        fish = [n for n in names if n.split(",")[0].split()[0] in (
            "Catfish", "Cod", "Grouper", "Haddock", "Halibut", "Mahi", "Pollock", "Red",
            "Salmon", "Sea", "Swordfish", "Tilapia", "Trout", "Tuna")]
        self.assertLessEqual(len(fish), 8)
        self.assertTrue(any(n.startswith("Salmon") for n in fish))

    def test_usda_ah102_is_cited_where_it_is_used(self):
        db = mem_db()
        noodles = [r for r in db.list_yields("Pastas & Grains")
                   if r["item"].startswith("Egg noodles")][0]
        self.assertEqual(noodles["cooked_pct"], 262)
        self.assertIn("USDA AH-102", noodles["source"])
        cited = [r for r in db.list_yields() if "USDA AH-102" in (r["notes"] or "")]
        self.assertTrue(cited)
        self.assertIn("Agriculture Handbook No. 102", pdf.USDA_AH102)

    def test_seed_file_is_clean_text(self):
        text = (ROOT / "brigadeos" / "data" / "yields_seed.csv").read_text(encoding="utf-8")
        for ch in text:
            o = ord(ch)
            self.assertFalse((o < 32 and ch not in "\r\n") or 0x200B <= o <= 0x200F or
                             0x202A <= o <= 0x202E or o in (0xFEFF, 0x2060), hex(o))
        rows = list(csv.DictReader(text.splitlines()))
        self.assertEqual(len(rows), 130)

    def test_every_value_can_be_changed_added_and_deleted(self):
        path = os.path.join(tempfile.mkdtemp(), "y.db")
        db = Database(path)
        first = db.list_yields("Fruits & Vegetables")[0]
        db.update_yield(first["id"], dict(first, trim_pct="77.5", notes="my count"))
        for cat in rules.YIELD_CATEGORIES:
            db.add_yield(dict(category=cat, item=f"House {cat}", trim_pct="90"))
        db.add_yield(dict(category="Pastas & Grains", item="Orzo", cooked_pct="250"))
        gone = db.list_yields("Meats & Seafood")[0]
        db.delete_yield(gone["id"])
        db.close()
        again = Database(path)          # reopening never puts the starting list back
        self.assertEqual(again.get_yield(first["id"])["trim_pct"], 77.5)
        self.assertEqual(again.get_yield(first["id"])["notes"], "my count")
        self.assertIsNone(again.get_yield(gone["id"]))
        self.assertEqual(len(again.list_yields()), 130 + 4 - 1)

    def test_plain_messages_for_bad_values(self):
        with self.assertRaises(ValueError) as e:
            clean_yield(dict(category="Pastas & Grains", item="Rice", trim_pct="300"))
        self.assertIn("Cooked Yield %", str(e.exception))
        with self.assertRaises(ValueError):
            clean_yield(dict(category="Pastas & Grains", item="Rice", trim_pct="0"))
        with self.assertRaises(ValueError):
            clean_yield(dict(category="Snacks", item="Chips", trim_pct="90"))
        with self.assertRaises(ValueError):
            clean_yield(dict(category="Pastas & Grains", item="", cooked_pct="300"))
        with self.assertRaises(ValueError):
            clean_yield(dict(category="Pastas & Grains", item="Rice"))
        ok = clean_yield(dict(category="Pastas & Grains", item="Rice", cooked_pct="300"))
        self.assertEqual(ok["cooked_pct"], 300)

    def test_item_yield_pct_still_refuses_over_100(self):
        db = mem_db()
        with self.assertRaises(ValueError):
            db.add_item(dict(area="Dry", description="Rice", unit="kg", yield_pct=300))

    def test_yields_pdf_like_a_recipe_export(self):
        db = mem_db()
        db.add_yield(dict(category="Pastas & Grains", item="Orzo", cooked_pct="250"))
        path = os.path.join(tempfile.mkdtemp(), "y.pdf")
        pdf.yields_pdf(db, path)
        data = open(path, "rb").read()
        self.assertTrue(data.startswith(b"%PDF"))
        for needle in (b"Yields", b"MEATS & SEAFOOD", b"FRUITS & VEGETABLES",
                       b"PASTAS & GRAINS", b"Trim Yield %", b"Cooked Yield %", b"Orzo",
                       b"Agriculture Handbook No. 102"):
            self.assertIn(needle, data)

    def test_source_accepts_a_seeded_name_or_anything_you_type(self):
        db = mem_db()
        self.assertIn("Chef's list", rules.YIELD_SOURCES)
        self.assertIn("USDA AH-102 (1975)", rules.YIELD_SOURCES)
        a = db.add_yield(dict(category="Pastas & Grains", item="Orzo",
                              cooked_pct="250", source="Chef's list"))
        b = db.add_yield(dict(category="Pastas & Grains", item="Farro",
                              cooked_pct="210", source="My trim test"))
        self.assertEqual(db.get_yield(a)["source"], "Chef's list")
        self.assertEqual(db.get_yield(b)["source"], "My trim test")
        path = os.path.join(tempfile.mkdtemp(), "y.pdf")
        pdf.yields_pdf(db, path)
        data = open(path, "rb").read()
        self.assertIn(b"My trim test", data)
        self.assertIn(b"Chef's list", data)

    def test_added_and_edited_items_sort_alphabetically_in_their_category(self):
        db = mem_db()
        cat = "Pastas & Grains"
        before = [r["item"] for r in db.list_yields(cat)]
        self.assertEqual(before, sorted(before, key=lambda s: s.lower()))
        db.add_yield(dict(category=cat, item="AAA test farro", cooked_pct="200",
                          source="My trim test"))
        db.add_yield(dict(category=cat, item="Zucchini orzo", cooked_pct="210"))
        names = [r["item"] for r in db.list_yields(cat)]
        self.assertEqual(names, sorted(names, key=lambda s: s.lower()))
        self.assertEqual(names[0], "AAA test farro")
        self.assertEqual(names[-1], "Zucchini orzo")
        mid = [r for r in db.list_yields(cat) if r["item"].startswith("Egg noodles")][0]
        db.update_yield(mid["id"], dict(mid, item="000 first"))
        names = [r["item"] for r in db.list_yields(cat)]
        self.assertEqual(names, sorted(names, key=lambda s: s.lower()))
        self.assertEqual(names[0], "000 first")

    def test_an_older_file_gets_the_list_and_keeps_its_items(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        db = Database(path)
        iid = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=1))
        db.conn.execute("DROP TABLE yields")
        db.conn.execute("DELETE FROM settings WHERE key='yields_seeded'")
        db.conn.execute("PRAGMA user_version = 7")
        db.conn.commit(); db.close()
        # take the 0.3.6 columns away too, as a 0.3.5 file would be
        c = sqlite3.connect(path)
        cols = [r[1] for r in c.execute("PRAGMA table_info(items)")]
        keep = [x for x in cols if x not in ("pour_size", "pour_unit", "sds")]
        c.executescript(f"CREATE TABLE i2 AS SELECT {','.join(keep)} FROM items; "
                        "DROP TABLE items; ALTER TABLE i2 RENAME TO items;")
        c.commit(); c.close()
        db = Database(path)
        self.assertEqual(db.get_item(iid)["description"], "Flour")
        self.assertIn("sds", db.get_item(iid))
        self.assertEqual(len(db.list_yields()), 130)


@gui
class YieldsScreenGUI(unittest.TestCase):
    def test_inventory_opens_yields_with_tabs_edit_and_export(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_yields import YieldDialog, YieldsScreen
        app, db = make_app()
        app.show(InventoryScreen); app.update()
        # 0.3.14: Inventory > Tools ▾ > Yields
        menu = app.current.tools_menu
        labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
        self.assertIn("Yields", labels)
        menu.invoke(labels.index("Yields")); app.update()
        scr = app.current
        self.assertIsInstance(scr, YieldsScreen)
        self.assertEqual([scr.nb.tab(t, "text") for t in scr.nb.tabs()],
                         rules.YIELD_CATEGORIES)
        all_text = texts(scr)
        for needed in ("Print", "Save PDF…", "Add Item", "Edit", "Delete"):
            self.assertIn(needed, all_text)
        self.assertTrue(any("Agriculture Handbook No. 102" in t for t in all_text))
        heads = [scr.trees["Pastas & Grains"].heading(c, "text")
                 for c in scr.trees["Pastas & Grains"]["columns"]]
        self.assertEqual(heads, ["Item", "Trim Yield %", "Cooked Yield %", "Source", "Notes"])
        # change a value through the dialog
        scr.nb.select(2); app.update()
        tree = scr.trees["Pastas & Grains"]
        first = tree.get_children()[0]
        tree.selection_set(first); app.update()
        scr.edit(); app.update()
        dlg = dialogs(app)[0]
        self.assertIsInstance(dlg, YieldDialog)
        dlg.v["cooked_pct"].set("333"); dlg.save(); app.update()
        self.assertEqual(db.get_yield(int(first))["cooked_pct"], 333)
        self.assertEqual(tree.item(first, "values")[2], "333")
        # add one of your own
        scr.add(); app.update()
        dlg = dialogs(app)[0]
        dlg.v["item"].set("Farro"); dlg.v["cooked_pct"].set("260")
        # Source is a drop-down of common names that also takes anything you type
        src = [w for w in _walk(dlg) if w.winfo_class() == "TCombobox"
               and list(w.cget("values") or []) == rules.YIELD_SOURCES]
        self.assertEqual(len(src), 1)
        self.assertNotEqual(str(src[0].cget("state")), "readonly")
        dlg.v["source"].set("My trim test"); dlg.save(); app.update()
        self.assertTrue(any(r["item"] == "Farro" and r["source"] == "My trim test"
                            for r in db.list_yields("Pastas & Grains")))
        # a new row falls in alphabetically, and stays sorted after a rename
        shown = [tree.item(i, "values")[0] for i in tree.get_children()]
        self.assertEqual(shown, sorted(shown, key=lambda s: s.lower()))
        self.assertIn("Farro", shown)
        farro = [i for i in tree.get_children() if tree.item(i, "values")[0] == "Farro"][0]
        tree.selection_set(farro); app.update()
        scr.edit(); app.update()
        dlg = dialogs(app)[0]
        dlg.v["item"].set("AAA farro"); dlg.save(); app.update()
        shown = [tree.item(i, "values")[0] for i in tree.get_children()]
        self.assertEqual(shown, sorted(shown, key=lambda s: s.lower()))
        self.assertEqual(shown[0], "AAA farro")
        # export works like the recipe export, and includes the custom source
        path = os.path.join(tempfile.mkdtemp(), "Yields.pdf")
        scr.write_pdf(path)
        data = open(path, "rb").read()
        self.assertIn(b"AAA farro", data)
        self.assertIn(b"My trim test", data)
        app.destroy()


# ======================================================================
class BakersMath(unittest.TestCase):
    def test_worked_example_weights_to_percent(self):
        rows = [dict(name=n, flour=f, weight=w) for n, f, w in bakers.EXAMPLE]
        done, flour, dough, total, steps = bakers.percentages(rows)
        self.assertEqual([round(r["pct"], 2) for r in done], [100, 65, 2, 1])
        self.assertEqual((flour, dough, total), (1000, 1680, 168))
        self.assertIn("Water: 650 ÷ 1,000 = 0.65 → × 100 = 65%", steps)
        self.assertIn("Total = 100 + 65 + 2 + 1 = 168%", steps)

    def test_percent_to_weights_for_a_5_kg_batch(self):
        rows = [dict(name="Flour", flour=True, pct=100), dict(name="Water", pct=65),
                dict(name="Salt", pct=2), dict(name="Yeast", pct=1)]
        done, flour, dough, steps = bakers.weights(rows, dough_weight=5000)
        self.assertAlmostEqual(flour, 2976.19, places=2)
        self.assertAlmostEqual(done[1]["weight"], 1934.52, places=2)
        self.assertAlmostEqual(dough, 5000)
        self.assertIn("Flour = 5,000 ÷ 168 × 100 = 2,976.2", steps)
        done, flour, dough, steps = bakers.weights(rows, flour_weight=500)
        self.assertEqual([round(r["weight"], 1) for r in done], [500, 325, 10, 5])

    def test_two_flours_make_the_100(self):
        rows = [dict(name="Bread flour", flour=True, weight=800),
                dict(name="Whole wheat", flour=True, weight=200),
                dict(name="Water", weight=700)]
        done, flour, dough, total, steps = bakers.percentages(rows)
        self.assertEqual(flour, 1000)
        self.assertEqual([round(r["pct"]) for r in done], [80, 20, 70])
        self.assertTrue(steps[0].startswith("Flour total = 800 + 200 = 1,000"))
        with self.assertRaises(bakers.BakersError):
            bakers.weights([dict(name="A", flour=True, pct=80), dict(name="B", flour=True,
                                                                     pct=10)], flour_weight=1)

    def test_plain_errors(self):
        with self.assertRaises(bakers.BakersError):
            bakers.percentages([dict(name="Water", weight=650)])          # no flour ticked
        with self.assertRaises(bakers.BakersError):
            bakers.percentages([dict(name="Flour", flour=True, weight=0)])
        with self.assertRaises(bakers.BakersError):
            bakers.weights([dict(name="Flour", flour=True, pct=100)])      # no batch size

    def test_how_to_is_short_plain_and_has_the_worked_example(self):
        self.assertIn("Flour is always 100%", bakers.HOW_TO)
        self.assertIn("650 ÷ 1,000 = 0.65", bakers.HOW_TO)
        self.assertIn("5,000 g ÷ 168 × 100 = 2,976.2 g", bakers.HOW_TO)
        self.assertLess(len(bakers.HOW_TO.splitlines()), 30)


@gui
class BakersScreenGUI(unittest.TestCase):
    def test_home_button_and_example(self):
        from brigadeos.ui_bakers import BakersScreen
        app, db = make_app()
        btns = [b for b in app.current.menu_buttons if b.cget("text") == "Baker's Percentage"]
        self.assertEqual(len(btns), 1)
        btns[0].invoke(); app.update()
        scr = app.current
        self.assertIsInstance(scr, BakersScreen)
        # 0.3.15: Load Example is gone; type the example in
        for ln, (n, f, w) in zip(scr.lines, bakers.EXAMPLE):
            ln["name"].set(n); ln["flour"].set(f); ln["weight"].set(str(int(w)))
        app.update()
        self.assertEqual([ln["pct"].get() for ln in scr.lines[:4]], ["100", "65", "2", "1"])
        self.assertIn("168%", scr.total.cget("text"))
        self.assertIn("650 ÷ 1,000", scr.steps.cget("text"))
        scr.flour_w.set("2976.2"); scr.work_weights(); app.update()
        self.assertEqual(scr.lines[0]["weight"].get(), "2976.2")    # no comma in a box
        self.assertEqual(scr.lines[1]["weight"].get(), "1934.5")
        scr.lines[2]["weight"].set("lots"); scr.lines[2]["pct"].set("x"); scr.work_pct()
        self.assertIn("must be a number", scr.error.cget("text"))
        scr.show_help(); app.update()
        self.assertTrue(any("Worked example" in t for t in texts(scr.help_win)))   # in a popup now
        scr.help_win.destroy()
        app.destroy()


# ======================================================================
class VolumeAndBarUnits(unittest.TestCase):
    def test_new_units_are_in_the_one_master_list(self):
        for u in ("L", "mL", "gal", "fl oz", "btl", "keg", "half keg"):   # 0.3.8: bottle
            self.assertIn(u, units.MASTER_UNITS)
            units.to_base(1, u)
        self.assertEqual(units.COUNT_UNITS, ["cs", "ea", "dz", "cn", "#10 cn", "btl", "pk", "bg", "jar", "box", "slc", "ctn", "pail", "jug", "blk", "chb", "half cs", "keg", "half keg"])
        self.assertEqual(units.normalize("btl"), "btl")

    def test_buy_by_volume_and_cost_by_volume(self):
        db = mem_db()
        for amt, unit, ml in ((4, "L", 4000), (3785.411784, "mL", 3785.411784),
                              (1, "gal", 3785.411784), (128, "fl oz", 3785.411784)):
            i = db.add_item(dict(area="Chemical", description=f"Sanitizer {unit}",
                                 unit="ea", price=20, purchase_weight=amt, weight_unit=unit))
            dim, per_ml = costing.item_cost_per_base(db, db.get_item(i))
            self.assertEqual(dim, "volume")
            self.assertAlmostEqual(per_ml, 20 / ml)

    def test_a_count_is_now_fine_as_a_purchase_amount(self):
        # 0.3.8: one standard list; 1 case of 12 at $120 is $10 a bottle
        db = mem_db()
        i = db.add_item(dict(area="Bar", description="Wine", unit="btl", price=120,
                             pack_count=12, purchase_weight=1, weight_unit="cs"))
        self.assertEqual(db.get_item(i)["unit"], "btl")
        dim, per_each = costing.item_cost_per_base(db, db.get_item(i))
        self.assertEqual(dim, "count")
        self.assertAlmostEqual(per_each, 10)

    def test_bottle_and_keg_lines(self):
        db = mem_db()
        i = db.add_item(dict(area="Bar", description="Beer", unit="cs", pack_count=24,
                             price=36))
        r = db.add_recipe("Bucket")
        lid = db.add_costed_line(r, i, 6, "btl")
        self.assertAlmostEqual(costing.line_cost(db, db.get_line(lid))["total"], 9.00)
        k = db.add_item(dict(area="Bar", description="Lager", unit="half keg", price=120))
        self.assertIn("half keg", costing.line_unit_choices(db, db.get_item(k)))
        self.assertEqual(rules.unit_label(2, "keg"), "keg")


class PackSizes(unittest.TestCase):
    def test_pick_list_and_amounts(self):
        # 0.3.9: the list is the standard unit list; a typed size is still read
        self.assertEqual(sorted(rules.PACK_SIZE_LABELS), sorted(units.STANDARD_UNITS))  # 0.3.14
        self.assertEqual(rules.pack_size_amount("750 mL bottle"), (750, "mL"))
        self.assertEqual(rules.pack_size_amount("750 mL bottle", "cs", 12), (9000, "mL"))
        self.assertEqual(rules.pack_size_amount("Half keg (15.5 gal)", "half keg"),
                         (15.5, "gal"))
        self.assertIsNone(rules.pack_size_amount("#10 cn"))
        self.assertIsNone(rules.pack_size_amount("my odd tub"))

    def test_a_typed_pack_size_is_kept(self):
        db = mem_db()
        i = db.add_item(dict(area="Dry", description="Tahini", unit="ea",
                             pack_size="  2.2 lb tub "))
        self.assertEqual(db.get_item(i)["pack_size"], "2.2 lb tub")


class PourCost(unittest.TestCase):
    def test_cost_per_pour_from_a_bottle(self):
        # $30.00 / 750 ml = $0.04 a ml; 1.5 fl oz = 44.36 ml; 0.04 x 44.36 = $1.77
        db = mem_db()
        i = db.add_item(dict(area="Bar", description="Vodka", unit="btl", price=30,
                             purchase_weight=750, weight_unit="mL", pour_size=1.5,
                             pour_unit="fl oz"))
        p = costing.pour_cost(db, db.get_item(i))
        self.assertAlmostEqual(p["per_ml"], 0.04)
        self.assertAlmostEqual(p["cost"], 1.7744, places=3)
        self.assertAlmostEqual(p["pours"], 16.9, places=1)
        self.assertEqual(costing.pour_text(db, db.get_item(i), lambda v: f"${v:.2f}"),
                         "$1.77/pour (16.9)")

    def test_cost_per_beer_from_a_half_keg(self):
        # 15.5 gal = 1,984 fl oz; / 16 fl oz = 124 beers; $120 / 124 = $0.97 a beer
        db = mem_db()
        k = db.add_item(dict(area="Bar", description="Lager", unit="half keg", price=120,
                             purchase_weight=15.5, weight_unit="gal", pour_size=16,
                             pour_unit="fl oz"))
        p = costing.pour_cost(db, db.get_item(k))
        self.assertAlmostEqual(p["pours"], 124)
        self.assertAlmostEqual(p["cost"], 120 / 124)
        # 90% yield (foam and line loss): fewer pours, each dearer
        db.update_item(k, dict(db.get_item(k), yield_pct=90))
        p = costing.pour_cost(db, db.get_item(k))
        self.assertAlmostEqual(p["pours"], 111.6)
        self.assertAlmostEqual(p["cost"], 120 / 124 / 0.9)

    def test_plain_reasons_when_it_cannot_be_worked_out(self):
        db = mem_db()
        a = db.add_item(dict(area="Bar", description="Gin", unit="btl", price=25))
        with self.assertRaises(costing.CostError) as e:
            costing.pour_cost(db, db.get_item(a), 1.5, "fl oz")
        self.assertIn("750 mL", str(e.exception))
        with self.assertRaises(costing.CostError):
            costing.pour_cost(db, db.get_item(a))            # no pour size

    def test_pour_size_is_a_bar_volume(self):
        db = mem_db()
        with self.assertRaises(ValueError):
            db.add_item(dict(area="Bar", description="Rum", unit="btl", pour_size=1.5,
                             pour_unit="g"))
        i = db.add_item(dict(area="Dry", description="Oil", unit="L", pour_size=1.5,
                             pour_unit="fl oz"))
        self.assertIsNone(db.get_item(i)["pour_size"])        # only Bar keeps a pour


class SDSSheets(unittest.TestCase):
    def test_only_chemicals_keep_an_sds(self):
        db = mem_db()
        c = db.add_item(dict(area="Chemical", description="Sanitizer", unit="ea",
                             sds=" https://example.com/sds.pdf "))
        d = db.add_item(dict(area="Dry", description="Flour", unit="kg", sds="x.pdf"))
        self.assertEqual(db.get_item(c)["sds"], "https://example.com/sds.pdf")
        self.assertIsNone(db.get_item(d)["sds"])
        self.assertTrue(sds.is_link("https://example.com/sds.pdf"))
        self.assertFalse(sds.is_link("sds/x.pdf"))
        self.assertEqual(sds.describe("https://a.b/c"), "Link")
        self.assertEqual(sds.describe("sds/x.pdf"), "File")

    def test_a_file_is_copied_next_to_the_data_and_never_overwritten(self):
        db = file_db()
        src_dir = tempfile.mkdtemp()
        src = os.path.join(src_dir, "Quat SDS.pdf")
        Path(src).write_bytes(b"%PDF-1.4 one")
        ref1 = sds.attach_file(db, src)
        self.assertEqual(ref1, "sds/Quat SDS.pdf")
        Path(src).write_bytes(b"%PDF-1.4 two")
        ref2 = sds.attach_file(db, src)
        self.assertEqual(ref2, "sds/Quat SDS (2).pdf")
        self.assertEqual(Path(sds.resolve(db, ref1)).read_bytes(), b"%PDF-1.4 one")
        os.remove(src)                                   # the copy survives the original
        self.assertTrue(os.path.exists(sds.resolve(db, ref2)))
        with self.assertRaises(sds.SDSError):
            sds.attach_file(db, os.path.join(src_dir, "missing.pdf"))
        with self.assertRaises(sds.SDSError):
            sds.attach_file(mem_db(), __file__)


@gui
class ItemFormGUI(unittest.TestCase):
    def test_bar_form_shows_cost_per_pour_live(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Bar", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        for k, v in (("description", "Vodka"), ("unit", "btl"), ("price", "30"),
                     ("purchase_weight", "750"), ("weight_unit", "mL"), ("pour_size", "1.5"),
                     ("pour_unit", "fl oz")):
            dlg.v[k].set(v)
        app.update()
        self.assertEqual(dlg.pour_info.cget("text"), "= $1.77 a pour, 16.9 pours")
        dlg.save(); app.update()
        it = [i for i in db.list_items("Bar") if i["description"] == "Vodka"][0]
        self.assertEqual((it["pour_size"], it["pour_unit"]), (1.5, "fl oz"))
        app.destroy()

    def test_pack_size_drop_down_fills_the_purchase_amount(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Bar", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        self.assertEqual(list(dlg.pack_cb.cget("values")), rules.PACK_SIZE_LABELS)
        self.assertNotEqual(str(dlg.pack_cb.cget("state")), "readonly")   # typing allowed
        dlg.v["unit"].set("cs"); dlg.v["pack_count"].set("12")
        dlg.v["pack_size"].set("btl")
        dlg.v["each_size"].set("750")
        dlg.v["each_unit"].set("mL")
        dlg.v["pack_count"].set("12")
        self.assertEqual((dlg.v["each_size"].get(), dlg.v["each_unit"].get()),
                         ("750", "mL"))
        # 0.3.11: the size of each is typed; Save stores the total (12 x 750 = 9,000 mL)
        dlg.v["price"].set("36")
        dlg.v["description"].set("Wine")
        dlg.save(); app.update()
        it = db.list_items("Bar")[0]
        self.assertEqual((it["pack_count"], it["pack_size"], it["purchase_weight"], it["weight_unit"]),
                         (12.0, "btl", 9000.0, "mL"))
        app.destroy()

    def test_sds_row_only_on_chemical_items(self):
        from brigadeos.ui import InventoryScreen, ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        has_sds = lambda: any("Paste the web link" in t for t in texts(dlg))  # noqa: E731
        self.assertFalse(has_sds())     # 0.3.7: a link box only (no Attach File… button)
        dlg.v["area"].set("Chemical"); app.update()
        self.assertTrue(has_sds())
        self.assertIn("SDS Sheet", texts(dlg))
        dlg.v["area"].set("Cold"); app.update()
        self.assertFalse(has_sds())
        dlg.destroy()
        db.add_item(dict(area="Chemical", description="Quat", unit="ea",
                         sds="https://example.com/q.pdf"))
        db.add_item(dict(area="Bar", description="Lager", unit="half keg", price=120,
                         purchase_weight=15.5, weight_unit="gal", pour_size=16,
                         pour_unit="fl oz"))
        app.show(InventoryScreen); app.update()
        scr = app.current
        chem, bar, dry = scr.trees["Chemical"], scr.trees["Bar"], scr.trees["Dry"]
        self.assertIn("sds", chem["displaycolumns"])
        self.assertNotIn("sds", dry["displaycolumns"])
        self.assertIn("pour", bar["displaycolumns"])
        self.assertNotIn("pour", chem["displaycolumns"])
        row = chem.item(chem.get_children()[0], "values")
        self.assertEqual(row[list(chem["columns"]).index("sds")], "Link")
        row = bar.item(bar.get_children()[0], "values")
        self.assertEqual(row[list(bar["columns"]).index("pour")], "$0.97/pour (124)")
        app.destroy()


# ======================================================================
class AppIcon(unittest.TestCase):
    def test_icon_files_at_every_size(self):
        from PIL import Image  # noqa: F401  (Pillow is only needed to check the files)
        folder = ROOT / "brigadeos" / "assets" / "icon"
        for s in (16, 24, 32, 48, 64, 128, 256, 512):
            with Image.open(folder / f"brigadeos-{s}.png") as im:
                self.assertEqual(im.size, (s, s))
        self.assertTrue((folder / "brigadeos.ico").exists())
        self.assertTrue((folder / "brigadeos-toque.svg").exists())
        svg = (folder / "brigadeos-toque.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 679 679"', svg)
        self.assertIn("#2A4F81", svg)
        self.assertIn("M 339.49,94.32", svg)
        self.assertIn("Icon=$DIR/brigadeos/assets/icon/brigadeos-256.png",
                      (ROOT / "install-launcher.sh").read_text())
        with Image.open(folder / "brigadeos.ico") as ico:
            sizes = ico.ico.sizes() if callable(getattr(ico.ico, "sizes", None)) else ico.ico.sizes
            self.assertGreaterEqual(len(sizes), 6)

    def test_icon_is_derreks_tall_toque_on_blue(self):
        from PIL import Image
        im = Image.open(ROOT / "brigadeos" / "assets" / "icon" / "brigadeos-256.png")
        r, g, b, a = im.convert("RGBA").getpixel((100, 90))     # white body of the toque
        self.assertTrue(r > 200 and g > 200 and b > 200)
        r, g, b, a = im.convert("RGBA").getpixel((20, 128))     # the blue square
        self.assertTrue(b > r + 60 and a == 255)
        # 16 px keeps a white interior (the outline must not collapse the hat)
        s16 = Image.open(ROOT / "brigadeos" / "assets" / "icon" / "brigadeos-16.png").convert("RGBA")
        whites = sum(1 for px in s16.getdata() if px[0] > 200 and px[1] > 200 and px[3] > 200)
        self.assertGreater(whites, 8)


try:
    import PIL  # noqa: F401
except ImportError:   # Pillow is not needed to run BrigadeOS, only for these two checks
    AppIcon = unittest.skip("Pillow not installed")(AppIcon)


@gui
class AppIconGUI(unittest.TestCase):
    def test_window_uses_the_icon(self):
        app, db = make_app()
        self.assertEqual(len(app._icons), 7)      # 0.3.7 added the 24 px size
        app.destroy()


@gui
class SettingsCredit(unittest.TestCase):
    def test_credit_line_exact_small_grey_italic_lower_right(self):
        import tkinter.font as tkfont
        from brigadeos.ui_common import STEEL
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        app.show(SettingsScreen); app.update()
        scr = app.current
        cr = scr.credit
        self.assertEqual(cr.cget("text"), "Cooked up by Robert & Grok Bot")
        self.assertEqual(cr.cget("fg"), STEEL)
        f = tkfont.Font(root=cr, font=cr.cget("font"))
        self.assertEqual(f.actual("slant"), "italic")
        saves = [w for w in _walk(scr) if w.winfo_class() == "Label"
                 and w.cget("text") == "All changes save as you make them."][0]
        f2 = tkfont.Font(root=saves, font=saves.cget("font"))
        self.assertEqual(abs(f.actual("size")), abs(f2.actual("size")) - 1)
        self.assertIs(cr.master, saves.master)
        self.assertGreater(cr.winfo_y(), saves.winfo_y())                    # below it
        self.assertGreater(cr.winfo_x() + cr.winfo_width(),
                           saves.winfo_x() + saves.winfo_width())             # to the right
        self.assertEqual(cr.pack_info()["anchor"], "e")
        app.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
