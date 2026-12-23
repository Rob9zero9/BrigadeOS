# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.9-beta: one Pack Size list with plain help, the new Home menu order, a crisper
taskbar icon, allergens (item box, Inventory column, Contains: line on recipes, cost cards
and printouts), a cross-contact note, tighter Method rows, and CAD / AUD / NZD."""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from brigadeos import costing, pdf, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import dialogs, make_app, texts  # noqa: E402
from test_032 import gui  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STANDARD = ["g", "kg", "oz", "lb", "mL", "cL", "L", "fl oz", "qt", "gal", "cs", "ea", "dz", "cn", "#10 cn", "btl", "pk", "bg", "jar", "box", "slc", "ctn", "pail", "jug", "blk", "chb", "half cs", "keg", "half keg"]   # 0.3.14 short names


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def item_dialog(app, area="Dry", item=None):
    from brigadeos.ui import ItemDialog
    ItemDialog(app, area, item, lambda: None)
    app.update()
    return dialogs(app)[-1]


def allergen_dish(db):
    """Grilled cheese: bread (Wheat), cheese (Milk), a house-made aioli (made with egg and
    mustard), and salt (none)."""
    bread = db.add_item(dict(area="Dry", description="Bread", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg", allergens="wheat, soy"))
    cheese = db.add_item(dict(area="Cold", description="Cheddar", unit="kg", price=12,
                              purchase_weight=1, weight_unit="kg", allergens="Milk"))
    egg = db.add_item(dict(area="Cold", description="Egg yolk", unit="kg", price=8,
                           purchase_weight=1, weight_unit="kg", allergens="eggs, Mustard"))
    salt = db.add_item(dict(area="Dry", description="Salt", unit="kg", price=1,
                            purchase_weight=1, weight_unit="kg"))
    aioli_r = db.add_recipe("Aioli", portions=1)
    db.add_costed_line(aioli_r, egg, 100, "g")
    aioli = db.add_item(dict(area="House-Made", description="Aioli", unit="kg",
                             recipe_id=aioli_r))
    r = db.add_recipe("Grilled cheese", portions=2)
    db.add_costed_line(r, bread, 200, "g")
    db.add_costed_line(r, cheese, 100, "g")
    db.add_costed_line(r, aioli, 20, "g")
    db.add_costed_line(r, salt, 2, "g")
    db.add_step(r, "Butter the bread.")
    db.add_step(r, "Grill until golden and the cheese melts, about 3 minutes a side, then "
                   "rest for one minute before cutting.")
    return r, dict(bread=bread, cheese=cheese, egg=egg, salt=salt, aioli=aioli)


# ======================================================================
class PackSizeList(unittest.TestCase):
    def test_pack_size_is_the_one_standard_list(self):
        # 0.3.14: the same units, containers first
        self.assertEqual(sorted(rules.PACK_SIZE_LABELS), sorted(STANDARD))
        self.assertEqual(rules.PACK_SIZE_LABELS, list(units.PACK_UNITS))
        for label in rules.PACK_SIZE_LABELS:          # no sizes built in, no keg sizes
            if label != "#10 cn":                       # 0.3.13: the one unit with a number
                self.assertFalse(any(ch.isdigit() for ch in label), label)
            self.assertNotIn("Case of", label)

    def test_help_says_what_each_field_means(self):
        h = rules.PACK_SIZE_HELP
        self.assertIn("Pack Count = how many units come in what you buy", h)
        self.assertIn("Pack Size = what each unit is", h)
        self.assertIn("Purchase Weight or Volume", h)

    def test_a_typed_size_still_counts_for_the_math(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Bar", description="Stout", unit="btl", price=6,
                             pack_size="1 L bottle", net_weight=1100, net_weight_unit="g",
                             purchase_weight=1, weight_unit="btl"))
        self.assertAlmostEqual(costing.grams_per_ml(db.get_item(i)), 1.1)


@gui
class PackSizeOnScreen(unittest.TestCase):
    def test_drop_down_help_and_typing_your_own(self):
        app, db = make_app()
        try:
            dlg = item_dialog(app, "Bar")
            self.assertEqual(sorted(dlg.pack_cb.cget("values")), sorted(STANDARD))  # 0.3.14 order
            self.assertNotEqual(str(dlg.pack_cb.cget("state")), "readonly")   # type your own
            self.assertEqual(int(dlg.pack_cb.cget("height")), len(STANDARD))
            t = " ".join(texts(dlg))
            self.assertIn("Bought As", t)
            # picking a plain unit fills nothing; typing your own fills nothing either
            dlg.v["pack_size"].set("cn")
            dlg.pack_cb.event_generate("<<ComboboxSelected>>")
            app.update()
            self.assertEqual(dlg.v["purchase_weight"].get(), "")
            dlg.v["pack_size"].set("750 mL bottle")
            dlg.v["unit"].set("cs")
            dlg.v["pack_count"].set("12")
            app.update()
            self.assertEqual(dlg.v["purchase_weight"].get(), "")
            # it saves as typed
            dlg.v["description"].set("Red wine")
            dlg.save()
            app.update()
            it = [i for i in db.list_items("Bar") if i["description"] == "Red wine"][0]
            self.assertEqual(it["pack_size"], "750 mL bottle")
        finally:
            app.destroy()


# ======================================================================
class HomeMenuOrder(unittest.TestCase):
    ORDER = ["Inventory", "Recipe Manager", "Cost Cards", "Menu", "Catering", "Prime Cost & P&L",
             "Inventory Count", "Order Sheet", "Nutrition", "Recipe Book", "Baker's Percentage",
             "Settings & Backup", "How to Use BrigadeOS"]

    def test_menu_order(self):
        self.assertEqual([m[0] for m in rules.MENU], self.ORDER)

    def test_how_to_page_lists_the_same_order(self):
        from brigadeos import ui_help
        self.assertIn(", ".join(self.ORDER[:-1]) + ", How to Use BrigadeOS", ui_help.INTRO)
        names = [n for n, _ in ui_help.SETUP]
        self.assertLess(names.index("Recipe Manager"), names.index("Cost Cards"))
        text = " ".join(t for _, t in ui_help.SETUP) + " ".join(ui_help.NEW_036)
        self.assertIn("Bought as", text)
        self.assertNotIn("Case of 750 mL bottles", text)
        self.assertIn("Contains:", text)
        self.assertIn("CAD", text)

    @gui
    def test_home_buttons(self):
        from brigadeos.ui import HomeScreen
        app, db = make_app()
        try:
            app.show(HomeScreen)
            app.update()
            got = [b.cget("text") for b in app.current.menu_buttons]
            self.assertEqual(got, self.ORDER)
        finally:
            app.destroy()


# ======================================================================
class CrispIcon(unittest.TestCase):
    def load(self, size):
        from PIL import Image
        return Image.open(os.path.join(ROOT, "brigadeos", "assets", "icon",
                                       f"brigadeos-{size}.png")).convert("RGBA")

    def test_24_32_48_have_a_strong_pixel_aligned_outline(self):
        black = (0, 0, 0, 255)
        for size, want in ((24, 2), (32, 2), (48, 3)):
            im = self.load(size)
            px = im.load()
            y = size // 2
            row = [px[x, y] for x in range(size)]
            first = row.index(black)
            run = 0
            while row[first + run] == black:
                run += 1
            self.assertGreaterEqual(run, want, size)            # thick outline, left side
            self.assertEqual(row, row[::-1], size)              # mirrored, no half pixels
            for p in im.getdata():                              # no grey or soft pixels
                self.assertIn(p[3], (0, 255))
                if p[3] and p[:3] not in ((0, 0, 0), (255, 255, 255)):
                    self.assertIn("#%02X%02X%02X" % p[:3], ("#2A4F81", "#345A8B"), size)

    def test_ico_has_the_new_small_sizes(self):
        from PIL import Image
        ico = Image.open(os.path.join(ROOT, "brigadeos", "assets", "icon", "brigadeos.ico"))
        self.assertTrue({(24, 24), (32, 32), (48, 48)} <= set(ico.info["sizes"]))
        ico.size = (32, 32)
        self.assertEqual(ico.convert("RGBA").tobytes(), self.load(32).tobytes())


# ======================================================================
class AllergenRules(unittest.TestCase):
    def test_big_9_and_your_own_words(self):
        self.assertEqual(rules.BIG_9, ["Milk", "Eggs", "Fish", "Shellfish", "Tree Nuts",
                                       "Peanuts", "Wheat", "Soy", "Sesame"])
        self.assertEqual(rules.split_allergens(" milk,wheat ,, Tree nuts; mustard, MILK"),
                         ["Milk", "Wheat", "Tree Nuts", "mustard"])
        self.assertEqual(rules.join_allergens(["Mustard", "wheat", "milk", "celery"]),
                         "Milk, Wheat, celery, Mustard")
        self.assertEqual(rules.split_allergens(""), [])

    def test_saved_on_any_item_and_tidied(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="Bread", unit="kg", allergens="wheat, soy"))
        it = db.get_item(i)
        self.assertEqual(it["allergens"], "Wheat, Soy")
        self.assertEqual(it["allergen"], 1)
        j = db.add_item(dict(area="Dry", description="Salt", unit="kg", allergens="  "))
        self.assertIsNone(db.get_item(j)["allergens"])
        self.assertEqual(db.get_item(j)["allergen"], 0)
        h = db.add_item(dict(area="House-Made", description="Pesto", unit="kg",
                             allergens="tree nuts, milk"))
        self.assertEqual(db.get_item(h)["allergens"], "Milk, Tree Nuts")

    def test_contains_rolls_up_from_every_ingredient(self):
        db = Database(":memory:")
        r, ids = allergen_dish(db)
        self.assertEqual(costing.recipe_allergens(db, r),
                         ["Milk", "Eggs", "Wheat", "Soy", "Mustard"])
        card = costing.cost_card(db, r)
        self.assertEqual(card["contains"], ["Milk", "Eggs", "Wheat", "Soy", "Mustard"])
        self.assertEqual(costing.contains_text(card["contains"]),
                         "Contains: Milk, Eggs, Wheat, Soy, Mustard")
        self.assertEqual(costing.contains_text([]), "")
        # a dish with no allergens shows nothing
        plain = db.add_recipe("Brine")
        db.add_costed_line(plain, ids["salt"], 10, "g")
        self.assertEqual(costing.cost_card(db, plain)["contains"], [])

    def test_a_dish_already_looked_at_is_not_read_twice(self):
        db = Database(":memory:")
        r, _ = allergen_dish(db)
        self.assertEqual(costing.recipe_allergens(db, r, _seen={r}), [])


class AllergenUpgrade(unittest.TestCase):
    def old_file(self):
        """A 0.3.8 file: no allergens column, no cross-contact note, one House-Made item with
        the old allergen box ticked."""
        d = tempfile.mkdtemp()
        path = os.path.join(d, "brigadeos.db")
        db = Database(path)
        r = db.add_recipe("Ranch", portions=1)
        db.add_item(dict(area="House-Made", description="Ranch", unit="L", recipe_id=r,
                         allergen=True))
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        db.conn.close()
        con = sqlite3.connect(path)
        con.execute("UPDATE items SET allergens=NULL")
        con.execute("ALTER TABLE items DROP COLUMN allergens")
        con.execute("ALTER TABLE recipes DROP COLUMN cross_contact")
        con.execute("PRAGMA user_version = 10")
        con.commit()
        con.close()
        return d, path

    def test_columns_added_after_a_safety_copy(self):
        d, path = self.old_file()
        db = Database(path)
        icols = {r["name"] for r in db.conn.execute("PRAGMA table_info(items)")}
        rcols = {r["name"] for r in db.conn.execute("PRAGMA table_info(recipes)")}
        self.assertIn("allergens", icols)
        self.assertIn("cross_contact", rcols)
        self.assertGreaterEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], 11)
        items = {i["description"]: i for i in db.list_items()}
        self.assertEqual(items["Ranch"]["allergens"], db.UNNAMED_ALLERGEN)
        self.assertIsNone(items["Flour"]["allergens"])
        snaps = os.listdir(os.path.join(d, "snapshots"))
        self.assertTrue(any(s.startswith("before-upgrade-") for s in snaps), snaps)
        old = sqlite3.connect(os.path.join(d, "snapshots", sorted(snaps)[0]))
        cols = {r[1] for r in old.execute("PRAGMA table_info(items)")}
        self.assertNotIn("allergens", cols)               # the copy is the file as it was
        old.close()
        db.conn.close()
        again = Database(path)                            # opening again changes nothing
        self.assertEqual(len(os.listdir(os.path.join(d, "snapshots"))), len(snaps))
        again.conn.close()

    def test_a_new_file_needs_no_copy(self):
        d = tempfile.mkdtemp()
        db = Database(os.path.join(d, "brigadeos.db"))
        self.assertFalse(os.path.isdir(os.path.join(d, "snapshots")))
        self.assertGreaterEqual(SCHEMA_VERSION, 11)
        db.conn.close()


@gui
class AllergensOnScreen(unittest.TestCase):
    def test_edit_item_has_one_allergens_box_under_description(self):
        app, db = make_app()
        try:
            dlg = item_dialog(app, "Dry")
            labels = {w.cget("text"): int(w.grid_info()["row"]) for w in dlg.body.winfo_children()
                      if w.winfo_class() == "Label" and w.grid_info()
                      and int(w.grid_info()["column"]) == 0}
            self.assertIn("Allergens", labels)
            self.assertTrue(dlg.allergen_entry.winfo_ismapped())
            self.assertNotIn("Allergen", labels)                 # the old House-Made box
            for area in ("House-Made", "Bar", "Chemical"):
                dlg.v["area"].set(area)
                app.update()
                self.assertTrue(dlg.allergen_entry.winfo_ismapped(), area)
            dlg.v["area"].set("Cold")
            # pick from the Big 9 list, keep your own words
            dlg.v["allergens"].set("Mustard")
            dlg.toggle_allergen("Milk")
            dlg.toggle_allergen("Wheat")
            self.assertEqual(dlg.v["allergens"].get(), "Milk, Wheat, Mustard")
            dlg.toggle_allergen("Wheat")
            self.assertEqual(dlg.v["allergens"].get(), "Milk, Mustard")
            dlg.sync_allergen_checks()
            self.assertTrue(dlg.allergen_checks["Milk"].get())
            self.assertFalse(dlg.allergen_checks["Wheat"].get())
            self.assertEqual(dlg.allergen_menu.index("end") + 1, 9)
            dlg.v["description"].set("Butter")
            dlg.v["unit"].set("kg")
            dlg.save()
            app.update()
            it = [i for i in db.list_items("Cold") if i["description"] == "Butter"][0]
            self.assertEqual(it["allergens"], "Milk, Mustard")
        finally:
            app.destroy()

    def test_inventory_has_an_allergens_column(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            i = db.add_item(dict(area="Dry", description="Bread", unit="kg", allergens="Wheat"))
            app.show(InventoryScreen)
            app.update()
            tree = app.current.trees["Dry"]
            self.assertIn("allergens", tree.cget("displaycolumns"))
            self.assertEqual(tree.heading("allergens")["text"], "Allergens")
            self.assertEqual(tree.set(str(i), "allergens"), "Wheat")
        finally:
            app.destroy()

    def test_recipe_view_contains_line_cross_contact_and_tight_rows(self):
        from brigadeos.ui_common import LOW_BG, LOW_FG
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            r, _ = allergen_dish(db)
            app.show(DishScreen, r, "recipe")
            app.update()
            scr = app.current
            lab = scr.contains
            self.assertTrue(lab.winfo_ismapped())
            self.assertEqual(lab.cget("text"), "Contains: Milk, Eggs, Wheat, Soy, Mustard")
            self.assertEqual((str(lab.cget("bg")), str(lab.cget("fg"))), (LOW_BG, LOW_FG))
            # right under the Ingredients header
            left = scr.contains_box.master
            kids = left.pack_slaves()
            head = [k for k in kids if k.winfo_class() == "Label"
                    and k.cget("text") == "Ingredients"][0]
            self.assertIs(kids[kids.index(head) + 1], scr.contains_box)
            self.assertLess(lab.winfo_rooty(), scr.lines.winfo_rooty())
            # cross-contact above Step 1, saved as you type
            self.assertLess(scr.cross_entry.winfo_rooty(), scr.steps.winfo_rooty())
            self.assertEqual(scr.cross_entry.winfo_class(), "Text")    # wraps, 2 lines
            scr.cross_entry.insert("1.0", "Shared fryer with fish")
            scr.save_cross_contact()
            self.assertEqual(db.get_recipe(r)["cross_contact"], "Shared fryer with fish")
            # tighter Method rows: one line of the font per wrapped line, plus a small gap
            from tkinter import ttk
            rh = int(ttk.Style(app).lookup("Steps.Treeview", "rowheight"))
            line_h = scr._wrap_font.metrics("linespace")
            lines = max(scr.steps.set(i, "text").count("\n") + 1
                        for i in scr.steps.get_children())
            self.assertEqual(rh, line_h * lines + 6)
            self.assertLess(rh, 20 * lines + 10)               # 0.3.8 was 20 a line + 10
        finally:
            app.destroy()

    def test_cost_card_and_recipe_list_show_the_allergens(self):
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        app, db = make_app()
        try:
            r, _ = allergen_dish(db)
            app.show(DishScreen, r, "cost")
            app.update()
            self.assertEqual(app.current.contains.cget("text"),
                             "Contains: Milk, Eggs, Wheat, Soy, Mustard")
            self.assertTrue(app.current.contains.winfo_ismapped())
            app.show(RecipeListScreen, "recipe")
            app.update()
            tree = app.current.tree
            self.assertEqual(tree.heading("flag")["text"], "Allergens")
            self.assertEqual(tree.set(str(r), "flag"), "Milk, Eggs, Wheat, Soy, Mustard")
        finally:
            app.destroy()

    def test_no_allergens_no_line(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            r = db.add_recipe("Water")
            app.show(DishScreen, r, "recipe")
            app.update()
            self.assertFalse(app.current.contains.winfo_ismapped())
        finally:
            app.destroy()


class AllergensInPrint(unittest.TestCase):
    def drawn(self, fn, db, r):
        seen = []
        real = pdf.PDF.text

        def spy(self, x, y, s, *a, **k):
            seen.append(s)
            return real(self, x, y, s, *a, **k)
        path = os.path.join(tempfile.mkdtemp(), "out.pdf")
        with mock.patch.object(pdf.PDF, "text", spy):
            fn(db, r, path)
        self.assertTrue(os.path.getsize(path) > 500)
        return seen

    def test_recipe_pdf(self):
        db = Database(":memory:")
        db.set_currency("$")
        r, _ = allergen_dish(db)
        db.update_recipe(r, cross_contact="Shared grill with fish")
        seen = self.drawn(pdf.recipe_pdf, db, r)
        ing = seen.index("INGREDIENTS")
        con = seen.index("Contains: Milk, Eggs, Wheat, Soy, Mustard")
        self.assertEqual(con, ing + 1)                      # right under the header
        meth = seen.index("METHOD")
        cc = seen.index("Cross-contact: ")
        self.assertEqual(seen[cc + 1], "Shared grill with fish")
        self.assertLess(meth, cc)
        self.assertLess(cc, seen.index("1."))               # above Step 1

    def test_cost_card_pdf(self):
        db = Database(":memory:")
        db.set_currency("$")
        r, _ = allergen_dish(db)
        db.update_recipe(r, cross_contact="Shared fryer")
        seen = self.drawn(pdf.cost_card_pdf, db, r)
        self.assertIn("Contains: Milk, Eggs, Wheat, Soy, Mustard", seen)
        self.assertIn("Shared fryer", seen)
        self.assertLess(seen.index("Contains: Milk, Eggs, Wheat, Soy, Mustard"),
                        seen.index("Ingredient"))

    def test_no_allergens_nothing_printed(self):
        db = Database(":memory:")
        r = db.add_recipe("Water")
        seen = self.drawn(pdf.recipe_pdf, db, r)
        self.assertFalse(any(s.startswith("Contains:") for s in seen))
        self.assertNotIn("Cross-contact: ", seen)


# ======================================================================
class Currencies(unittest.TestCase):
    def test_cad_aud_nzd_are_dollars_with_two_decimals(self):
        for code in ("CAD", "AUD", "NZD"):
            self.assertIn(code, rules.CURRENCY_ORDER)
            sign, _name = rules.CURRENCY_CODES[code]
            self.assertEqual(sign, "$")
            self.assertEqual(rules.format_money(1394.2, sign), "$1,394.20")
        self.assertEqual(rules.CURRENCY_LABELS[:4], [
            "$  USD  US dollar", "$  CAD  Canadian dollar", "$  AUD  Australian dollar",
            "$  NZD  New Zealand dollar"])
        self.assertEqual(len(set(rules.CURRENCY_LABELS)), len(rules.CURRENCY_LABELS))

    def test_saved_with_its_code(self):
        db = Database(":memory:")
        db.set_currency("NZD")
        self.assertEqual((db.currency(), db.currency_code()), ("$", "NZD"))
        db.set_currency("$  AUD  Australian dollar")
        self.assertEqual((db.currency(), db.currency_code()), ("$", "AUD"))
        db.set_currency("₩")
        self.assertEqual((db.currency(), db.currency_code()), ("₩", "KRW"))
        with self.assertRaises(ValueError):
            db.set_currency("JPY")
        self.assertEqual(db.currency_code(), "KRW")

    def test_an_older_file_with_only_the_sign_reads_as_usd(self):
        db = Database(":memory:")
        db.set_setting("currency", "$")
        self.assertEqual(db.currency_code(), "USD")
        db.set_setting("currency", "€")
        self.assertEqual(db.currency_code(), "EUR")

    @gui
    def test_settings_list_tells_the_dollars_apart(self):
        from brigadeos import ui_common
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        try:
            app.show(SettingsScreen)
            app.update()
            scr = app.current
            vals = list(scr.cur_cb.cget("values"))
            for code in ("USD", "CAD", "AUD", "NZD"):
                self.assertTrue(any(f"$  {code}" in v for v in vals), code)
            scr.cur_var.set("$  CAD  Canadian dollar")
            scr.change_currency()
            app.update()
            title, msg = ui_common.CONFIRM_LOG[-1]
            self.assertIn("USD", msg)
            self.assertIn("CAD", msg)
            self.assertEqual(db.currency_code(), "CAD")
            self.assertIn("Canadian dollar (CAD)", scr.cur_name.cget("text"))
            self.assertIn("$1,394.20", scr.cur_name.cget("text"))
            self.assertEqual(app.money(45), "$45.00")
            app.show(SettingsScreen)                       # comes back as CAD, not USD
            app.update()
            self.assertEqual(app.current.cur_var.get(), "$  CAD  Canadian dollar")
        finally:
            app.destroy()


# ======================================================================
class Version(unittest.TestCase):
    def test_version_schema_changelog_and_credit(self):
        from brigadeos import __version__
        self.assertTrue(__version__.startswith("0.3."))   # 0.3.9 or a later patch
        self.assertGreaterEqual(SCHEMA_VERSION, 11)
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.9-beta", log)
        self.assertLess(log.index("0.3.9-beta"), log.index("0.3.8-beta"))
        with open(os.path.join(ROOT, "brigadeos", "ui_settings.py"), encoding="utf-8") as fh:
            self.assertIn("Cooked up by Robert & Grok Bot", fh.read())


if __name__ == "__main__":
    unittest.main()
